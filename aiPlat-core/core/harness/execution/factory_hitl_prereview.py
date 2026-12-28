"""工厂 HITL 自动预审（L0 结构门 + 可选 L1 Ollaya）。

非目标：不代替人审通过/驳回；默认不自动驳回（§10.4）。
无 Ollaya endpoint 时 L1 诚实标记 skipped。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

_log = logging.getLogger(__name__)


def factory_hitl_prereview(
    *,
    artifact_key: str = "",
    payload: Any = None,
    stage_id: str = "",
    state: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """对人审产物做 L0 结构预审，可选 L1 独立裁决意见。

    Args:
        artifact_key: 待审产物键（prd/architecture/test_cases…）。
        payload: 产物原文或 dict。
        stage_id: 阶段 id。
        state: 可选 pipeline state（读 inventory / 邻接产物）。

    Returns:
        ``{ok, level0, level1, recommendation, feedback_blob, auto_reject:false}``。
    """
    key = str(artifact_key or "").strip()
    text = _payload_text(payload)
    obj = _try_obj(text) if text else (_try_obj(payload) if isinstance(payload, dict) else None)

    l0 = _run_l0(key, text, obj, state=state if isinstance(state, dict) else None)
    l1 = _run_l1(key, text, l0, stage_id=stage_id)

    findings = list(l0.get("findings") or [])
    severity = str(l0.get("severity") or "info")
    if findings and severity == "info":
        severity = "warn"
    # 为什么：§10.4 预审默认不当法官；除非显式 flag 才允许 auto_reject
    auto_reject = False
    try:
        import os

        if str(os.environ.get("AIPLAT_FACTORY_HITL_PREREVIEW_AUTO_REJECT") or "").strip() in (
            "1",
            "true",
            "yes",
        ):
            auto_reject = severity == "block" and bool(findings)
    except Exception:
        auto_reject = False

    recommendation = "reject" if severity == "block" else ("revise" if findings else "approve")
    feedback_blob = _format_feedback(l0, l1, recommendation=recommendation)

    return {
        "ok": True,
        "artifact_key": key,
        "stage_id": str(stage_id or ""),
        "level0": l0,
        "level1": l1,
        "severity": severity,
        "recommendation": recommendation,
        "findings": findings[:30],
        "feedback_blob": feedback_blob,
        "auto_reject": auto_reject,
        # 人点「同意预审建议并驳回」时用：只附反馈，不自动改产物
        "adopt_mode": "reject_with_feedback",
    }


def attach_hitl_prereview(state: Dict[str, Any], *, stage: Any = None) -> Dict[str, Any]:
    """在 HITL 暂停时写入 ``state['_hitl_prereview']``。

    Args:
        state: pipeline state（原地修改）。
        stage: 可选 PipelineStageConfig。

    Returns:
        预审结果 dict。
    """
    art_key = str(
        state.get("_hitl_output_artifact")
        or (getattr(stage, "output_artifact", "") if stage is not None else "")
        or ""
    ).strip()
    stage_id = str(
        state.get("_hitl_stage_id")
        or (getattr(stage, "id", "") if stage is not None else "")
        or ""
    ).strip()
    payload = state.get(art_key) if art_key else None
    result = factory_hitl_prereview(
        artifact_key=art_key,
        payload=payload,
        stage_id=stage_id,
        state=state,
    )
    state["_hitl_prereview"] = result
    return result


def _payload_text(payload: Any) -> str:
    if isinstance(payload, dict):
        raw = payload.get("raw_output")
        if isinstance(raw, str):
            return raw
        try:
            return json.dumps(payload, ensure_ascii=False)
        except Exception:
            return str(payload)
    if isinstance(payload, str):
        return payload
    return "" if payload is None else str(payload)


def _try_obj(text_or_obj: Any) -> Optional[Dict[str, Any]]:
    if isinstance(text_or_obj, dict):
        if isinstance(text_or_obj.get("raw_output"), str):
            nested = _try_obj(text_or_obj["raw_output"])
            return nested if nested is not None else text_or_obj
        return text_or_obj
    if not isinstance(text_or_obj, str):
        return None
    s = text_or_obj.strip()
    if not s.startswith("{"):
        # 尝试从 markdown fence 抽 JSON
        m = re.search(r"\{[\s\S]*\}", s)
        if not m:
            return None
        s = m.group(0)
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _run_l0(
    key: str,
    text: str,
    obj: Optional[Dict[str, Any]],
    *,
    state: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """结构级预审（确定性，无 LLM）。"""
    findings: List[Dict[str, str]] = []
    k = key.lower()

    if not (text or "").strip() and not obj:
        findings.append(
            {
                "code": "empty_artifact",
                "severity": "block",
                "message": "artifact under review is empty",
            }
        )
        return {"ok": False, "severity": "block", "findings": findings}

    if "prd" in k or k.endswith("requirement"):
        fr = None
        if isinstance(obj, dict):
            fr = obj.get("functional_requirements") or obj.get("requirements")
        if isinstance(fr, list) and len(fr) == 0:
            findings.append(
                {
                    "code": "prd_no_fr",
                    "severity": "block",
                    "message": "PRD missing functional_requirements",
                }
            )
        elif fr is None and len(text) < 80:
            findings.append(
                {
                    "code": "prd_too_short",
                    "severity": "warn",
                    "message": "PRD too short; may be a shell",
                }
            )

    if "arch" in k:
        bom = obj.get("capability_bom") if isinstance(obj, dict) else None
        if not isinstance(bom, list) or not bom:
            findings.append(
                {
                    "code": "arch_no_bom",
                    "severity": "warn",
                    "message": "architecture missing capability_bom[]",
                }
            )
        agents = obj.get("agents") if isinstance(obj, dict) else None
        if isinstance(agents, list) and len(agents) == 0:
            findings.append(
                {
                    "code": "arch_no_agents",
                    "severity": "warn",
                    "message": "architecture agents is empty",
                }
            )

    if "test" in k and "report" not in k:
        qs = obj.get("test_questions") if isinstance(obj, dict) else None
        if not isinstance(qs, list) or len(qs) == 0:
            findings.append(
                {
                    "code": "tests_empty",
                    "severity": "block",
                    "message": "test_questions is empty",
                }
            )
        elif isinstance(qs, list):
            empty_assert = 0
            for q in qs[:40]:
                if not isinstance(q, dict):
                    continue
                asserts = q.get("asserts")
                if not isinstance(asserts, list) or not asserts:
                    empty_assert += 1
            if empty_assert:
                findings.append(
                    {
                        "code": "tests_empty_asserts",
                        "severity": "warn",
                        "message": f"{empty_assert} cases missing asserts",
                    }
                )

    if "agent_app" in k or k in ("agent_app", "code"):
        if "## FILE:" not in text and "SKILL.md" not in text:
            findings.append(
                {
                    "code": "agent_app_no_files",
                    "severity": "warn",
                    "message": "agent_app has no ## FILE blocks",
                }
            )

    # 邻接：若 state 能读到 app 名，提示仅落盘（不在此改 BOM）
    if isinstance(state, dict):
        try:
            app = str(
                state.get("app_name")
                or state.get("project_id")
                or state.get("factory_app_name")
                or ""
            ).strip()
            arch_key = ""
            for cand in ("architecture", "architecture_design"):
                if state.get(cand):
                    arch_key = cand
                    break
            if app and arch_key:
                from core.harness.maintenance.asset_admit import (
                    list_factory_app_asset_inventory,
                )

                inv = list_factory_app_asset_inventory(
                    app, architecture=state.get(arch_key)
                )
                n = int(inv.get("disk_only_count") or 0)
                if n > 0:
                    names = [
                        f"{x.get('kind')}:{x.get('name')}"
                        for x in (inv.get("disk_only") or [])[:8]
                    ]
                    findings.append(
                        {
                            "code": "disk_only_assets",
                            "severity": "block"
                            if inv.get("deploy_blocked")
                            else "warn",
                            "message": (
                                f"{n} disk-only asset(s) (not in BOM): "
                                + ", ".join(names)
                                + ". Backfill BOM or reject and redo."
                            ),
                        }
                    )
        except Exception:
            _log.debug("prereview disk_only check skipped", exc_info=True)

    sev = "info"
    for f in findings:
        s = str(f.get("severity") or "")
        if s == "block":
            sev = "block"
            break
        if s == "warn":
            sev = "warn"
    return {"ok": True, "severity": sev, "findings": findings}


def _prereview_judge_mode() -> str:
    """L1 开关：``off`` | ``ollaya`` | ``llm``（当前仅 ollaya 接线）。

    环境变量 ``AIPLAT_FACTORY_PREREVIEW_JUDGE``；未设时有 endpoint → ollaya，否则 off。
    """
    import os

    raw = str(os.environ.get("AIPLAT_FACTORY_PREREVIEW_JUDGE") or "").strip().lower()
    if raw in ("0", "off", "false", "no"):
        return "off"
    if raw in ("ollaya", "llm", "on", "1", "true"):
        return "ollaya" if raw in ("on", "1", "true", "ollaya") else raw
    # 默认：有 endpoint 才开
    try:
        from core.harness.decision_shadow.config import load_decision_shadow_config

        return "ollaya" if (load_decision_shadow_config().endpoint or "").strip() else "off"
    except Exception:
        return "off"


def _run_l1(
    key: str,
    text: str,
    l0: Dict[str, Any],
    *,
    stage_id: str,
) -> Dict[str, Any]:
    """可选 Ollaya 独立意见；off / 无 endpoint / 超时 → skipped + 可读文案。"""
    mode = _prereview_judge_mode()
    if mode == "off":
        return {
            "ok": False,
            "status": "skipped",
            "reason": "judge_off",
            "note": "Independent judge off (AIPLAT_FACTORY_PREREVIEW_JUDGE=off/unset). L0 only.",
        }
    if mode == "llm":
        return {
            "ok": False,
            "status": "skipped",
            "reason": "llm_judge_not_wired",
            "note": "L1=llm not wired; use ollaya or L0 only.",
        }
    try:
        from dataclasses import replace

        from core.harness.decision_shadow.client import DecisionClient
        from core.harness.decision_shadow.config import load_decision_shadow_config
    except Exception:
        return {
            "ok": False,
            "status": "skipped",
            "reason": "decision_shadow_unavailable",
            "note": "Decision client unavailable; L0 only.",
        }

    cfg = load_decision_shadow_config()
    if not (cfg.endpoint or "").strip():
        return {
            "ok": False,
            "status": "skipped",
            "reason": "ollaya_endpoint_unconfigured",
            "note": "Ollaya endpoint not configured; L0 only.",
        }

    judge_cfg = replace(cfg, enabled=True, sample_rate=1.0)
    # §B.4：短超时优先，避免拖慢 HITL；上限 4s
    import os

    try:
        want = int(os.environ.get("AIPLAT_FACTORY_PREREVIEW_TIMEOUT_MS") or 2500)
    except (TypeError, ValueError):
        want = 2500
    timeout = max(800, min(want, 4000))
    judge_cfg = replace(judge_cfg, timeout_ms=timeout)

    findings = l0.get("findings") or []
    finding_lines = [
        f"- {f.get('code')}: {f.get('message')}"
        for f in findings[:12]
        if isinstance(f, dict)
    ]
    state_txt = (
        "Factory HITL advisory prereview (not final approval).\n"
        f"artifact={key} stage={stage_id}\n"
        "Pick ONE of: approve | revise | reject\n"
        "L0 findings:\n"
        + ("\n".join(finding_lines) if finding_lines else "(none)")
        + "\nArtifact excerpt:\n"
        + (text or "")[:3500]
    )
    client = DecisionClient(judge_cfg)
    scored = client.score(
        {
            "kind": "factory_hitl_prereview",
            "trigger": "factory_hitl_prereview",
            "candidates": ["approve", "revise", "reject"],
            "candidate_labels": {
                "approve": "approve",
                "revise": "revise",
                "reject": "reject",
            },
            "decision_state": state_txt[:7500],
            "query_hash": f"hitl_prereview:{key}:{stage_id}",
        }
    )
    if not scored.get("ok"):
        drop = str(scored.get("drop_reason") or "ollaya_drop")
        note = "Independent judge returned no result; L0 only."
        if "timeout" in drop.lower():
            note = f"Independent judge timed out ({timeout}ms); L0 only; retry later."
        elif "endpoint" in drop.lower() or "down" in drop.lower():
            note = "Independent judge unreachable; L0 only."
        return {
            "ok": False,
            "status": "skipped",
            "reason": drop,
            "note": note,
        }
    choice = str(scored.get("shadow_choice") or "").strip().lower()
    if choice not in {"approve", "revise", "reject"}:
        return {
            "ok": False,
            "status": "skipped",
            "reason": "invalid_choice",
            "note": "",
        }
    note = str(
        scored.get("rationale")
        or scored.get("reason")
        or scored.get("explain")
        or ""
    ).strip()
    return {
        "ok": True,
        "status": "ok",
        "choice": choice,
        "note": note[:800],
        "reason": "",
    }


def _format_feedback(
    l0: Dict[str, Any],
    l1: Dict[str, Any],
    *,
    recommendation: str,
) -> str:
    """拼装可直接写入 HITL 驳回反馈的文本。"""
    lines: List[str] = [
        "[auto prereview — advisory only; did not mutate artifact]",
        f"recommendation={recommendation}",
    ]
    for f in l0.get("findings") or []:
        if isinstance(f, dict):
            lines.append(f"- [{f.get('severity')}] {f.get('code')}: {f.get('message')}")
    if l1.get("status") == "ok":
        lines.append(f"L1(Ollaya)={l1.get('choice')}: {l1.get('note') or ''}")
    elif l1.get("status") == "skipped":
        lines.append(f"L1 skipped: {l1.get('reason') or l1.get('note') or ''}")
    return "\n".join(lines)[:4000]
