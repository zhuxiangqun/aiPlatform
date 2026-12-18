"""srs_delivery_review handler — R1 迁核：Step0–5 审阅管线。

唯一执行源；Facade / 旧 service 均应调用本模块。
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.engine.skills.srs_delivery_review.excerpt import prepare_requirement_review_excerpt
from core.engine.skills.srs_delivery_review.normalize import normalize_requirement_review
from core.engine.skills.srs_delivery_review.toc import build_toc_map

logger = logging.getLogger("srs_delivery_review")

_SKILL_VERSION = "0.1.0-r1"
_RUBRIC_VERSION = "1.0.1"
_STRONG_SIGNALS = ("范围", "角色", "FR-", "验收", "成功标准", "功能需求", "开放问题")
_DEPTHS = ("standard", "deep")


def requirement_text_sha256(text: str) -> str:
    """需求正文哈希。

    Args:
        text: 正文。
    """
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _load_judge_prompt() -> str:
    """加载 Step3 判定 prompt。"""
    return (Path(__file__).resolve().parent / "judge_prompt.md").read_text(encoding="utf-8")


def _parse_llm_json(content: str) -> Optional[Dict[str, Any]]:
    """解析模型 JSON。

    Args:
        content: LLM 原文。
    """
    text = (content or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].lstrip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except Exception:
        pass  # noqa: brace extract
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            return data if isinstance(data, dict) else None
        except Exception:
            return None
    return None


def _short_circuit(text: str, sha: str, depth: str) -> Optional[Dict[str, Any]]:
    """Step0：过短或 soft_min 下无强信号。

    Args:
        text: 正文。
        sha: 哈希。
        depth: 深度。
    """
    if len(text) < 20:
        return _envelope(
            review=normalize_requirement_review(
                {
                    "summary": "正文过短，无法审阅",
                    "doc_kind": "unclear",
                    "readiness": "insufficient",
                    "score": 0,
                    "gaps": [
                        {
                            "id": "too-short",
                            "severity": "high",
                            "title": "需求正文不足 20 字",
                            "detail": "无法作为交付计划基准",
                            "suggestion": "粘贴或上传完整需求后再审阅",
                            "evidence": "len<20",
                        }
                    ],
                    "checklist": [],
                }
            ),
            sha=sha,
            depth=depth,
            mode="short_circuit",
            ok=False,
            error="requirement_text_too_short",
            trace={"toc_confidence": 0, "toc_basis": "short", "windows_read": [], "gaps_merged": [], "budget": {}},
        )
    if len(text) < 200 and not any(s in text for s in _STRONG_SIGNALS):
        return _envelope(
            review=normalize_requirement_review(
                {
                    "summary": "信息量不足且无结构化主项强信号",
                    "doc_kind": "unclear",
                    "readiness": "insufficient",
                    "score": 0,
                    "gaps": [
                        {
                            "id": "too-thin",
                            "severity": "high",
                            "title": "无可审的需求主项",
                            "detail": "短文本且无范围/角色/FR/验收等强信号",
                            "suggestion": "提供完整需求或正式 SRS",
                            "evidence": "soft_min+no_strong_signal",
                        }
                    ],
                    "checklist": [],
                }
            ),
            sha=sha,
            depth=depth,
            mode="short_circuit",
            ok=False,
            error="requirement_text_too_thin",
            trace={"toc_confidence": 0, "toc_basis": "thin", "windows_read": [], "gaps_merged": [], "budget": {}},
        )
    return None


def _heuristic_review(text: str) -> Dict[str, Any]:
    """LLM 失败时的确定性粗检（不得产 high gap；readiness≤needs_work）。

    Args:
        text: 正文。
    """
    signals = {
        "scope": ("范围", "目标", "本期", "一期"),
        "actors": ("客户", "角色", "用户", "甲方"),
        "out_of_scope": ("范围外", "不做", "不承接", "非目标"),
        "functional": ("功能", "FR-", "需求", "流程"),
        "nfr": ("性能", "可用", "私有部署", "非功能"),
        "data": ("数据", "资产", "字段"),
        "compliance": ("合规", "等保", "GDPR", "跨境", "数据主权"),
        "acceptance": ("验收", "成功标准", "指标"),
        "open_questions": ("开放问题", "待确认", "Q-", "【待"),
    }
    checks = []
    missing = 0
    for cid, keys in signals.items():
        hit = any(k in text for k in keys)
        if not hit:
            missing += 1
        checks.append(
            {
                "id": cid,
                "label": cid,
                "status": "present" if hit else "missing",
                "note": "启发式关键词" if hit else "未检出（降级审阅）",
                "evidence": keys[0] if hit else "",
            }
        )
    readiness = "needs_work" if missing <= 5 else "needs_work"
    # rubric：heuristic 不得高于 needs_work；极空仍 needs_work（短输入已 short_circuit）
    score = max(20, min(84, 70 - missing * 8))
    return normalize_requirement_review(
        {
            "summary": "降级审阅：LLM 不可用或 JSON 校验失败，已做关键词粗检，请人工通读后确认",
            "doc_kind": "mixed" if len(text) > 2000 else "notes",
            "readiness": readiness,
            "score": score,
            "strengths": ["正文长度足够做粗检"] if len(text) > 500 else [],
            "gaps": [
                {
                    "id": "llm-fallback",
                    "severity": "medium",
                    "title": "未能完成语义审阅",
                    "detail": "请人工核对范围、验收与开放问题",
                    "suggestion": "通读后勾选确认再生成计划，或稍后重试审阅",
                    "evidence": "heuristic_fallback",
                }
            ],
            "checklist": checks,
        }
    )


def _envelope(
    *,
    review: Dict[str, Any],
    sha: str,
    depth: str,
    mode: str,
    ok: bool,
    error: Optional[str],
    trace: Dict[str, Any],
) -> Dict[str, Any]:
    """组装对外信封。

    Args:
        review: 归一化审阅。
        sha: 正文哈希。
        depth: 深度。
        mode: 模式。
        ok: 是否成功路径。
        error: 错误码。
        trace: review_trace。
    """
    merge_meta = review.pop("_gaps_merged", []) if isinstance(review, dict) else []
    if merge_meta and isinstance(trace, dict):
        trace = {**trace, "gaps_merged": merge_meta}
    # 挂元数据到 review 供前端/契约
    out_review = dict(review)
    out_review["skill_version"] = _SKILL_VERSION
    out_review["rubric_version"] = _RUBRIC_VERSION
    out_review["depth"] = depth
    out_review["mode"] = mode
    out_review["text_sha256"] = sha
    out_review["review_trace"] = trace
    return {
        "ok": ok,
        "text_sha256": sha,
        "review": out_review,
        "mode": mode,
        "depth": depth,
        "skill_version": _SKILL_VERSION,
        "rubric_version": _RUBRIC_VERSION,
        "error": error,
    }


async def _llm_judge(
    *,
    excerpt: str,
    title: str,
    customer_namespace: str,
    toc_summary: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
    """Step3 LLM 判定；返回 (data, err, llm_calls)。

    Args:
        excerpt: 抽样正文。
        title: 标题。
        customer_namespace: 命名空间。
        toc_summary: 结构摘要。
    """
    calls = 0
    try:
        from core.api.core_facade import best_model_for_purpose, sys_llm_generate

        prompt = (
            _load_judge_prompt()
            .replace("${title}", title or "")
            .replace("${customer_namespace}", customer_namespace or "")
            .replace("${toc_summary}", toc_summary or "")
            .replace("${requirement_text}", excerpt)
        )
        model_name = best_model_for_purpose("skill_execution")
        # 为什么：交付审阅一次性 JSON，禁会话组装（minimal-ok: srs review）
        result = await sys_llm_generate(
            None,
            [{"role": "user", "content": prompt}],
            model_name=model_name,
            temperature=0.2,
            max_tokens=3500,
            purpose="skill_execution",
            gate_mode="minimal",  # minimal-ok: envelope
            trace_context={"skip_claude_md": True, "purpose": "skill_execution"},
        )
        calls = 1
        content = (
            result.get("content", "")
            if isinstance(result, dict)
            else str(getattr(result, "content", "") or result)
        )
        data = _parse_llm_json(content)
        if data:
            return data, None, calls
        # JSON 修复重试占 toc 额度（合计仍计 1 次额外）
        # 为什么：JSON 修复短调用，禁会话组装（minimal-ok: srs repair）
        repair = await sys_llm_generate(
            None,
            [
                {
                    "role": "user",
                    "content": "将下列内容修复为单个合法 JSON 对象（不要围栏）：\n" + content[:8000],
                }
            ],
            model_name=model_name,
            temperature=0.0,
            max_tokens=3500,
            purpose="skill_execution",
            gate_mode="minimal",  # minimal-ok: envelope
            trace_context={"skip_claude_md": True, "purpose": "skill_execution"},
        )
        calls = 2
        content2 = (
            repair.get("content", "")
            if isinstance(repair, dict)
            else str(getattr(repair, "content", "") or repair)
        )
        data2 = _parse_llm_json(content2)
        if data2:
            return data2, None, calls
        return None, "llm_json_parse_failed", calls
    except Exception as e:
        logger.warning("srs_delivery_review llm failed: %s", e)
        return None, str(e)[:200], calls


async def execute(params: Dict[str, Any]) -> Dict[str, Any]:
    """Skill 入口：完整审阅管线。

    Args:
        params: requirement_text / title / customer_namespace / depth / focus_sections。

    Returns:
        ``{ok, review, text_sha256, mode, depth, skill_version, rubric_version, error?}``。
    """
    text = str(params.get("requirement_text") or "").strip()
    title = str(params.get("title") or "").strip()
    ns = str(params.get("customer_namespace") or "").strip()
    depth = str(params.get("depth") or "standard").strip().lower()
    if depth not in _DEPTHS:
        depth = "standard"
    sha = requirement_text_sha256(text)

    sc = _short_circuit(text, sha, depth)
    if sc is not None:
        return sc

    toc = build_toc_map(text)
    excerpt, windows_meta = prepare_requirement_review_excerpt(text, depth=depth)
    # 窗口 content_sha256（脱敏：不回传原文）
    windows_public: List[dict] = []
    for w in windows_meta:
        windows_public.append(
            {
                "id": w.get("id"),
                "label": w.get("label"),
                "char_count": w.get("char_count"),
                "content_sha256": hashlib.sha256(
                    f"{w.get('id')}:{w.get('char_count')}".encode()
                ).hexdigest()[:16],
            }
        )

    toc_summary = (
        f"confidence={toc['toc_confidence']}; basis={toc['toc_basis']}; "
        f"proves={toc['proves']}; delivery_plan_signal={toc['has_delivery_plan_signal']}"
    )
    if depth == "deep":
        excerpt = (
            "本轮为「重点章重评」：抽样已优先覆盖功能需求/开放问题/交付计划。\n"
            "勿再仅因标准抽样未见而标 weak。\n\n"
            + excerpt
        )

    raw, err, llm_calls = await _llm_judge(
        excerpt=excerpt,
        title=title,
        customer_namespace=ns,
        toc_summary=toc_summary,
    )
    budget = {
        "max_windows": 12 if depth == "deep" else 7,
        "max_chars": 48000 if depth == "deep" else 28000,
        "llm_calls": llm_calls,
    }
    trace = {
        "toc_confidence": toc["toc_confidence"],
        "toc_basis": toc["toc_basis"],
        "windows_read": windows_public,
        "gaps_merged": [],
        "budget": budget,
    }

    if raw is not None:
        review = normalize_requirement_review(
            raw,
            toc_confidence=float(toc["toc_confidence"]),
            toc_proves=list(toc["proves"]),
            has_delivery_plan_signal=bool(toc["has_delivery_plan_signal"]),
        )
        return _envelope(
            review=review,
            sha=sha,
            depth=depth,
            mode="llm",
            ok=True,
            error=None,
            trace=trace,
        )

    heuristic = _heuristic_review(text)
    return _envelope(
        review=heuristic,
        sha=sha,
        depth=depth,
        mode="heuristic_fallback",
        ok=True,
        error=err or "llm_failed",
        trace=trace,
    )


async def review_requirement_for_delivery(
    *,
    requirement_text: str,
    customer_namespace: str = "",
    title: str = "",
    depth: str = "standard",
) -> Dict[str, Any]:
    """公共 Python 入口（与历史签名兼容）。

    Args:
        requirement_text: 需求正文。
        customer_namespace: 客户命名空间。
        title: 标题。
        depth: standard|deep。
    """
    return await execute(
        {
            "requirement_text": requirement_text,
            "customer_namespace": customer_namespace,
            "title": title,
            "depth": depth,
        }
    )
