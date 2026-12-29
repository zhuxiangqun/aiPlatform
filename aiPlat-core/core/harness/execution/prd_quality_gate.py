"""PRD quality gate — pack-driven checks + repairs (zero LLM).

Pack locations (later wins):
  - core/harness/execution/prd_gate_packs/  (kernel-only: _common)
  - core/workspace_seeds/prd_gates/        (vertical domains, e.g. media)
  - ~/.aiplat/prd_gates/                   (user overrides / extra domains)

Harness only interprets packs; do not hardcode vertical product rules here.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from core.harness.execution.prd_gate_loader import load_prd_gate_packs

# ── Text helpers ──────────────────────────────────────────────────────────────


def _prd_min_fr_count() -> int:
    """Minimum functional_requirements for finalize (AGENT.md ≥3; env override).

    Returns:
        At least 1; default 3 via ``AIPLAT_PRD_MIN_FR``.
    """
    raw = str(os.environ.get("AIPLAT_PRD_MIN_FR", "3") or "3").strip()
    try:
        n = int(raw)
    except ValueError:
        n = 3
    return max(1, n)


# Overview「能力枚举」拆词时忽略的填充语（非垂直业务词表）。
_OVERVIEW_CAP_FILLER = frozenset(
    {
        "统一",
        "入口",
        "用户",
        "团队",
        "最终",
        "输出",
        "支持",
        "通过",
        "进行",
        "多维度分析",
        "目标用户",
        "内容运营",
        "知识管理",
        "本地",
        "文件",
    }
)
# 媒体垂直 filler；仅 pack 开时并入
_OVERVIEW_CAP_FILLER_MEDIA = frozenset({"媒体审核"})

_OVERVIEW_ENUM_RES = (
    re.compile(r"[：:]\s*([^。；;\n]{6,140}(?:[、,，/][^。；;\n]+){1,})"),
    re.compile(
        r"(?:进行|包括|完成|提供|覆盖)(?:多维度分析|能力|功能)?"
        r"[：:\s]*([^。；;\n]{6,140})"
    ),
    re.compile(
        r"(?:输出|生成)([^。；;\n]{4,100}(?:[、,，与和/][^。；;\n]+){1,})"
    ),
)


def _split_overview_cap_tokens(chunk: str) -> List[str]:
    parts = re.split(r"[、,，/]|以及|与|和", str(chunk or ""))
    out: List[str] = []
    for p in parts:
        t = re.sub(r"[（(][^）)]*[）)]", "", p).strip()
        # 通用前缀；媒体「对视频|视频」仅 pack 开时剥离
        t = re.sub(r"^(?:对内容|对用户)", "", t).strip()
        try:
            from core.apps.multimodal.media_pack_api import media_pack_enabled

            if media_pack_enabled():
                t = re.sub(r"^(?:对视频|视频)", "", t).strip()
        except Exception:
            pass  # noqa: cleanup-best-effort
        # 「…，最终输出…」被逗号切开后的前缀噪声
        t = re.sub(r"^(?:最终)?(?:输出|生成)", "", t).strip()
        if not (2 <= len(t) <= 24):
            continue
        filler = set(_OVERVIEW_CAP_FILLER)
        try:
            from core.apps.multimodal.media_pack_api import media_pack_enabled

            if media_pack_enabled():
                filler |= set(_OVERVIEW_CAP_FILLER_MEDIA)
        except Exception:
            pass  # noqa: cleanup-best-effort
        if t in filler:
            continue
        if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", t):
            continue
        out.append(t)
    return out


def extract_overview_capability_tokens(prd: Dict[str, Any]) -> List[str]:
    """从概述/描述中抽取「顿号枚举」能力点（通用，不绑垂直域）。

    Args:
        prd: PRD 对象（读 description/overview/summary）。
    """
    text = " ".join(
        str(prd.get(k) or "") for k in ("description", "overview", "summary")
    )
    found: List[str] = []
    for rx in _OVERVIEW_ENUM_RES:
        for m in rx.finditer(text):
            found.extend(_split_overview_cap_tokens(m.group(1)))
    seen: set = set()
    uniq: List[str] = []
    for t in found:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def _fr_coverage_corpus(prd: Dict[str, Any]) -> str:
    parts: List[str] = []
    for fr in prd.get("functional_requirements") or []:
        if not isinstance(fr, dict):
            parts.append(str(fr))
            continue
        parts.append(str(fr.get("name") or ""))
        parts.append(str(fr.get("description") or ""))
        for ac in fr.get("acceptance_criteria") or []:
            parts.append(str(ac))
    return "\n".join(parts)


def _capability_token_covered(tok: str, corpus: str, lines: List[str]) -> bool:
    """概述能力点是否已被 FR 语料覆盖（含定稿改写后的近义名）。

    Args:
        tok: 概述抽取的能力点。
        corpus: FR 名称/描述/AC 拼接文本。
        lines: 按行拆分的 FR 字段，用于子串互含。
    """
    t = str(tok or "").strip()
    if not t:
        return True
    if t in corpus:
        return True
    if any(t in ln or (len(ln) >= 2 and ln in t) for ln in lines):
        return True
    # 「语音特征分析」↔ 定稿改写「语音声学特征分析」：剥后缀后比 stem / 关键词
    stem = t
    for suf in ("分析", "提取", "功能", "能力"):
        if stem.endswith(suf) and len(stem) > len(suf) + 1:
            stem = stem[: -len(suf)]
            break
    if len(stem) >= 2 and stem in corpus:
        return True
    # 媒体近义（语音/字幕/画面）仅 pack 开时生效
    try:
        from core.apps.multimodal.media_pack_api import media_overview_token_covered

        if media_overview_token_covered(t, corpus):
            return True
    except Exception:
        pass  # noqa: cleanup-best-effort
    return False


def uncovered_overview_capabilities(prd: Dict[str, Any]) -> List[str]:
    """概述能力点未在任一 FR 名称/描述/AC 中出现的列表。

    Args:
        prd: PRD 对象。
    """
    corpus = _fr_coverage_corpus(prd)
    lines = [ln.strip() for ln in corpus.split("\n") if ln.strip()]
    miss: List[str] = []
    for tok in extract_overview_capability_tokens(prd):
        if _capability_token_covered(tok, corpus, lines):
            continue
        miss.append(tok)
    return miss


def _prd_blob(prd: Dict[str, Any]) -> str:
    parts: List[str] = []
    for key in ("title", "description", "scope", "target_state"):
        v = prd.get(key)
        if v:
            parts.append(str(v))
    for fr in prd.get("functional_requirements") or []:
        if not isinstance(fr, dict):
            continue
        parts.append(str(fr.get("name") or ""))
        parts.append(str(fr.get("description") or ""))
        for ac in fr.get("acceptance_criteria") or []:
            parts.append(str(ac))
    for us in prd.get("user_stories") or []:
        if isinstance(us, dict):
            parts.append(str(us.get("story") or us.get("description") or us.get("name") or ""))
        else:
            parts.append(str(us))
    cons = prd.get("constraints")
    if isinstance(cons, dict):
        for v in cons.values():
            if isinstance(v, list):
                parts.extend(str(x) for x in v)
            elif v:
                parts.append(str(v))
    elif cons:
        parts.append(str(cons))
    dec = prd.get("decisions")
    if isinstance(dec, dict):
        for k, v in dec.items():
            parts.append(f"{k}={v}")
    oq = prd.get("open_questions")
    if isinstance(oq, list):
        parts.extend(str(x) for x in oq)
    return "\n".join(parts)


def _domain_blob(prd: Dict[str, Any]) -> str:
    """FR/US/title only — used for pack trigger matching (ignore auto constraints)."""
    parts: List[str] = []
    for key in ("title", "description", "scope"):
        v = prd.get(key)
        if v:
            parts.append(str(v))
    for fr in prd.get("functional_requirements") or []:
        if not isinstance(fr, dict):
            continue
        parts.append(str(fr.get("name") or ""))
        parts.append(str(fr.get("description") or ""))
        for ac in fr.get("acceptance_criteria") or []:
            parts.append(str(ac))
    for us in prd.get("user_stories") or []:
        if isinstance(us, dict):
            parts.append(str(us.get("story") or us.get("description") or us.get("name") or ""))
        else:
            parts.append(str(us))
    return "\n".join(parts)


def _issue(
    code: str,
    message: str,
    *,
    severity: str = "error",
    fr_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {"code": code, "severity": severity, "message": message}
    if fr_ids:
        out["fr_ids"] = fr_ids
    return out


def _decision_value(prd: Dict[str, Any], key: str) -> str:
    dec = prd.get("decisions")
    if isinstance(dec, dict) and dec.get(key) not in (None, ""):
        return str(dec.get(key)).strip()
    return ""


def _open_questions_list(prd: Dict[str, Any]) -> List[str]:
    oq = prd.get("open_questions")
    if isinstance(oq, list):
        return [str(x).strip() for x in oq if str(x).strip()]
    if isinstance(oq, str) and oq.strip():
        return [oq.strip()]
    return []


def _ensure_list_field(cons: Dict[str, Any], key: str) -> List[Any]:
    raw = cons.get(key)
    if isinstance(raw, list):
        return list(raw)
    if raw:
        return [raw]
    return []


# ── Constraint normalization ──────────────────────────────────────────────────

_SCOPE_LINE_RE = re.compile(
    r"^\s*[-*]?\s*(平台|性能|安全|其他|platform|performance|security|other)\s*[：:]\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
# Bold / heading blocks: **性能** / **安全** / **平台范围** then bullet lines
# Require whitespace after list marker so ``**性能**`` is not treated as a ``*`` bullet.
_SCOPE_BLOCK_RE = re.compile(
    r"(?:\*\*|#{2,3}\s*)(平台(?:范围)?|性能|安全|其他|platform|performance|security|other)"
    r"(?:\*\*)?[ \t]*\n"
    r"((?:[ \t]*[-*][ \t]+.+\n?)*)",
    re.IGNORECASE,
)


def normalize_constraints(prd: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure prd['constraints'] is a structured dict; lift bullets from scope when needed.

    Args:
        prd: prd 参数。
    """
    out = dict(prd)
    cons = out.get("constraints")
    if not isinstance(cons, dict):
        cons = {}
    else:
        cons = dict(cons)

    scope = str(out.get("scope") or "")
    if scope:
        key_map = {
            "平台": "platform", "平台范围": "platform", "platform": "platform",
            "性能": "performance", "performance": "performance",
            "安全": "security", "security": "security",
            "其他": "other", "other": "other",
        }

        def _canon(raw_key: str) -> str:
            rk = (raw_key or "").strip()
            if rk.lower() in key_map:
                return key_map[rk.lower()]
            return key_map.get(rk, rk)

        def _append(canon: str, val: str) -> None:
            val = (val or "").strip()
            if not val:
                return
            if canon == "platform":
                if not cons.get("platform"):
                    cons["platform"] = val
                return
            if canon in ("performance", "security", "other"):
                existing = cons.get(canon)
                items = list(existing) if isinstance(existing, list) else ([existing] if existing else [])
                if val not in items:
                    items.append(val)
                cons[canon] = items

        for m in _SCOPE_LINE_RE.finditer(scope):
            _append(_canon(m.group(1)), m.group(2))
        for m in _SCOPE_BLOCK_RE.finditer(scope):
            canon = _canon(m.group(1))
            bullets = re.findall(r"^[ \t]*[-*][ \t]+(.+)$", m.group(2) or "", re.MULTILINE)
            if bullets:
                for b in bullets:
                    _append(canon, b)
            elif canon == "platform" and not cons.get("platform"):
                # bare **平台** heading with no bullets — leave for Web heuristic
                pass

    if "platform" not in cons and re.search(r"\bWeb\b|网页|前端", _prd_blob(out), re.I):
        cons.setdefault("platform", "Web")

    out["constraints"] = cons
    return out


# ── Pack matching / condition eval ────────────────────────────────────────────

_RE_CACHE: Dict[str, re.Pattern] = {}


def _re(pattern: str) -> re.Pattern:
    compiled = _RE_CACHE.get(pattern)
    if compiled is None:
        compiled = re.compile(pattern, re.IGNORECASE)
        _RE_CACHE[pattern] = compiled
    return compiled


def _pack_matches(pack: Dict[str, Any], domain_text: str) -> bool:
    if pack.get("always"):
        return True
    triggers = pack.get("triggers") or []
    if not triggers:
        return False
    for t in triggers:
        try:
            if _re(str(t)).search(domain_text):
                return True
        except re.error:
            if str(t).lower() in domain_text.lower():
                return True
    return False


def _anchor_text_for_pack_match(text: str) -> str:
    """Strip domain trigger tokens that only appear under out-of-scope negation.

    Example: 「明确不做：OCR、ASR」must not activate the media pack.
    Positive requirements like 「智能视频内容理解」keep their triggers.
    Scrub pattern lives in media pack（``scrub_out_of_scope_pack_triggers``）.
    """
    s = str(text or "")
    if not s.strip():
        return s

    try:
        from core.apps.multimodal.media_pack_api import (
            scrub_out_of_scope_pack_triggers,
        )

        _scrub_clause = scrub_out_of_scope_pack_triggers
    except Exception:
        def _scrub_clause(clause: str) -> str:
            return str(clause or "")

    # 「不转写 / 无转写 / 非转写」— token 转写 alone must not fire media pack
    s = re.sub(r"(不|无|非)\s*转写", r"\1·写", s, flags=re.IGNORECASE)

    # 「明确不做：…」「不要 …」— scrub triggers in the following short clause
    s = re.sub(
        r"((?:明确)?不做|不要|禁止|不支持|不得)([：:\s]*)([^。；;\n]{0,64})",
        lambda m: m.group(1) + m.group(2) + _scrub_clause(m.group(3)),
        s,
        flags=re.IGNORECASE,
    )
    # 「OCR、ASR：明确不做」— scrub triggers in the preceding short clause
    s = re.sub(
        r"([^。；;\n]{0,64})([：:\s]*)(明确不做)",
        lambda m: _scrub_clause(m.group(1)) + m.group(2) + m.group(3),
        s,
        flags=re.IGNORECASE,
    )
    return s


def matched_domain_packs(
    prd: Dict[str, Any],
    *,
    input_text: str = "",
) -> List[Dict[str, Any]]:
    """Return gate packs that match this PRD.

    Args:
        prd: prd 参数。
        input_text: input_text 参数。
    """
    prd_text = _domain_blob(prd)
    in_text = str(input_text or "").strip()
    out: List[Dict[str, Any]] = []
    for p in load_prd_gate_packs():
        if p.get("always"):
            out.append(p)
            continue
        if in_text:
            anchor = _anchor_text_for_pack_match(in_text)
        else:
            anchor = prd_text
        if _pack_matches(p, anchor):
            out.append(p)
    return out


def matched_packs_for_text(text: str) -> List[Dict[str, Any]]:
    """Match gate packs against free text (chat history / user requirement).

    Args:
        text: text 参数。
    """
    blob = str(text or "")
    if not blob.strip():
        return [p for p in load_prd_gate_packs() if p.get("always")]
    return [p for p in load_prd_gate_packs() if _pack_matches(p, blob)]


def format_pm_gate_guidance(text: str, *, max_hints: int = 20) -> str:
    """Build generation-time constraints from matched packs' ``pm_hints``.

    Args:
        text: text 参数。
        max_hints: max_hints 参数。
    """
    packs = matched_packs_for_text(text)
    if not packs:
        return ""
    lines: List[str] = [
        "## PRD 域质量约束（生成前必须遵守）",
        "以下规则来自平台 PRD 质量门禁 pack；输出 Markdown PRD / `<!-- PRD_READY -->` 前必须满足。",
        "产品边界优先写入「决策」节（英文 snake_case 枚举）。",
        "**通用性**：不要求人工手写金稿。缺 decisions/constraints 时，"
        "`factory_finalize_prd` 按匹配域 pack 自动补全可推断项；"
        "仅 `block_finalize_wash` 语义矛盾必须首稿按 GOOD 改写（洗绿不可替代）。",
    ]
    seen: set = set()
    count = 0
    for pack in packs:
        hints = pack.get("pm_hints") or []
        if not isinstance(hints, list) or not hints:
            continue
        did = str(pack.get("domain_id") or "pack")
        lines.append(f"### {did}")
        for h in hints:
            tip = str(h or "").strip()
            if not tip or tip in seen:
                continue
            seen.add(tip)
            lines.append(f"- {tip}")
            count += 1
            if count >= max_hints:
                break
        if count >= max_hints:
            break
    enum_block = format_decision_enum_catalog(text)
    if enum_block:
        lines.append(enum_block)
    if count == 0 and not enum_block:
        return ""
    lines.append(
        "**重要**：语义矛盾（BAD 口径）须首稿写对；缺枚举决策可由工厂 finalize 归一/补全后再 READY。"
    )
    return "\n".join(lines)


def collect_decision_enum_catalog(text: str = "") -> Dict[str, List[str]]:
    """Collect allowed decision enums from matched packs (checks + normalize repairs).

    Args:
        text: text 参数。
    """
    packs = matched_packs_for_text(text) if text else load_prd_gate_packs()
    catalog: Dict[str, List[str]] = {}

    def _add(key: str, values: List[Any]) -> None:
        k = str(key or "").strip()
        if not k:
            return
        bucket = catalog.setdefault(k, [])
        for v in values or []:
            s = str(v).strip()
            if s and s not in bucket:
                bucket.append(s)

    for pack in packs:
        for check in pack.get("checks") or []:
            if not isinstance(check, dict):
                continue
            # Walk when-tree for not_decision_in / decision_in
            stack = [check.get("when")]
            while stack:
                cond = stack.pop()
                if not isinstance(cond, dict):
                    continue
                if "all" in cond:
                    stack.extend(cond.get("all") or [])
                if "any" in cond:
                    stack.extend(cond.get("any") or [])
                for node_key in ("not_decision_in", "decision_in"):
                    spec = cond.get(node_key)
                    if isinstance(spec, dict) and spec.get("key"):
                        _add(str(spec["key"]), list(spec.get("values") or []))
        for repair in pack.get("repairs") or []:
            if not isinstance(repair, dict):
                continue
            for action in repair.get("actions") or []:
                if not isinstance(action, dict):
                    continue
                norm = action.get("normalize_decision")
                if isinstance(norm, dict) and norm.get("key"):
                    _add(str(norm["key"]), list(norm.get("allowed") or []))
    return catalog


def format_decision_enum_catalog(text: str = "") -> str:
    """Human-readable enum catalog for PM / auto-repair prompts.

    Args:
        text: text 参数。
    """
    catalog = collect_decision_enum_catalog(text)
    if not catalog:
        return ""
    lines = [
        "### 决策枚举（value 只能是下列之一；说明写在 FR/范围，勿写入 value）",
    ]
    for key in sorted(catalog.keys()):
        vals = "|".join(catalog[key])
        lines.append(f"- `{key}`: {vals}")
    return "\n".join(lines)


def is_media_prd(prd: Dict[str, Any]) -> bool:
    """True when the workspace-seeded ``media`` pack triggers (not a core builtin).

    Args:
        prd: prd 参数。
    """
    return any(p.get("domain_id") == "media" for p in matched_domain_packs(prd))


def _eval_cond(cond: Any, *, prd: Dict[str, Any], blob: str) -> bool:
    if cond is True or cond == {"always": True} or (isinstance(cond, dict) and cond.get("always") is True):
        return True
    if not isinstance(cond, dict):
        return False

    if "all" in cond:
        return all(_eval_cond(c, prd=prd, blob=blob) for c in (cond.get("all") or []))
    if "any" in cond:
        return any(_eval_cond(c, prd=prd, blob=blob) for c in (cond.get("any") or []))

    if "blob_match" in cond:
        return bool(_re(str(cond["blob_match"])).search(blob))
    if "not_blob_match" in cond:
        return not bool(_re(str(cond["not_blob_match"])).search(blob))
    if "not_decision" in cond:
        return not bool(_decision_value(prd, str(cond["not_decision"])))
    if "has_decision" in cond:
        return bool(_decision_value(prd, str(cond["has_decision"])))
    if "decision_in" in cond:
        spec = cond["decision_in"] or {}
        val = _decision_value(prd, str(spec.get("key") or "")).lower()
        values = [str(x).lower() for x in (spec.get("values") or [])]
        return val in values
    if "not_decision_in" in cond:
        spec = cond["not_decision_in"] or {}
        val = _decision_value(prd, str(spec.get("key") or "")).lower()
        values = [str(x).lower() for x in (spec.get("values") or [])]
        return val not in values
    if "not_constraint" in cond:
        cons = prd.get("constraints") if isinstance(prd.get("constraints"), dict) else {}
        key = str(cond["not_constraint"])
        return not bool(cons.get(key))
    return False


# ── AC mutation helpers ───────────────────────────────────────────────────────


def _annotate_fr_acs(prd: Dict[str, Any], match_re: re.Pattern, note: str) -> int:
    n = 0
    frs = prd.get("functional_requirements")
    if not isinstance(frs, list):
        return 0
    for fr in frs:
        if not isinstance(fr, dict):
            continue
        acs = fr.get("acceptance_criteria")
        if not isinstance(acs, list):
            continue
        new_acs = []
        for ac in acs:
            s = str(ac)
            if match_re.search(s) and note not in s:
                new_acs.append(s.rstrip("。.;；") + note)
                n += 1
            else:
                new_acs.append(ac)
        fr["acceptance_criteria"] = new_acs
    return n


def _replace_fr_acs(prd: Dict[str, Any], match_re: re.Pattern, replacement: str) -> int:
    """Replace matching acceptance-criteria lines; de-dupe. Prose is `scrub_prose`."""
    n = 0
    frs = prd.get("functional_requirements")
    if not isinstance(frs, list):
        return 0
    for fr in frs:
        if not isinstance(fr, dict):
            continue
        acs = fr.get("acceptance_criteria")
        if not isinstance(acs, list):
            continue
        clean: List[str] = []
        seen: set = set()
        for ac in acs:
            s = str(ac)
            if match_re.search(s) and s.strip() != replacement:
                s = replacement
                n += 1
            key = s.strip()
            if key in seen:
                continue
            seen.add(key)
            clean.append(s)
        fr["acceptance_criteria"] = clean
    return n


def _scrub_prose_fields(prd: Dict[str, Any], match_re: re.Pattern, replacement: str) -> int:
    """Token-replace in title/description/FR prose/user stories; do not rewrite ACs."""
    n = 0

    def _one(obj: Dict[str, Any], key: str) -> None:
        nonlocal n
        val = obj.get(key)
        if not isinstance(val, str) or not val:
            return
        new = match_re.sub(replacement, val)
        if new != val:
            obj[key] = new
            n += 1

    for key in ("title", "description", "background", "scope"):
        _one(prd, key)
    for fr in prd.get("functional_requirements") or []:
        if isinstance(fr, dict):
            for key in ("name", "description"):
                _one(fr, key)
    for us in prd.get("user_stories") or []:
        if isinstance(us, dict):
            for key in ("story", "description", "name"):
                _one(us, key)
    return n


def _ensure_ac_on_fr(prd: Dict[str, Any], fr_name_re: re.Pattern, ac_text: str) -> bool:
    frs = prd.get("functional_requirements")
    if not isinstance(frs, list):
        return False
    for fr in frs:
        if not isinstance(fr, dict):
            continue
        hay = f"{fr.get('name') or ''} {fr.get('description') or ''} " + " ".join(
            str(x) for x in (fr.get("acceptance_criteria") or [])
        )
        if not fr_name_re.search(hay):
            continue
        acs = list(fr.get("acceptance_criteria") or [])
        if any(ac_text[:24] in str(a) for a in acs):
            return False
        acs.append(ac_text)
        fr["acceptance_criteria"] = acs
        return True
    return False


def _ensure_ac_anywhere(
    prd: Dict[str, Any], ac_text: str, prefer_fr_re: Optional[re.Pattern],
) -> bool:
    blob = _prd_blob(prd)
    if ac_text[:20] in blob:
        return False
    if prefer_fr_re and _ensure_ac_on_fr(prd, prefer_fr_re, ac_text):
        return True
    frs = prd.get("functional_requirements")
    if isinstance(frs, list) and frs and isinstance(frs[0], dict):
        acs = list(frs[0].get("acceptance_criteria") or [])
        acs.append(ac_text)
        frs[0]["acceptance_criteria"] = acs
        return True
    return False


def _apply_action(
    action: Dict[str, Any],
    *,
    out: Dict[str, Any],
    decisions: Dict[str, Any],
    cons: Dict[str, Any],
    notes: List[str],
    pack_id: str,
) -> None:
    if not isinstance(action, dict) or not action:
        return
    kind, payload = next(iter(action.items()))

    if kind == "set_decision" and isinstance(payload, dict):
        key = str(payload.get("key") or "")
        if key and not decisions.get(key):
            decisions[key] = payload.get("value")
            notes.append(f"auto:{pack_id}:set_decision:{key}")

    elif kind == "rename_decision" and isinstance(payload, dict):
        src = str(payload.get("from") or payload.get("src") or "")
        dst = str(payload.get("to") or payload.get("dst") or "")
        if src and dst and decisions.get(src) not in (None, "") and decisions.get(dst) in (None, ""):
            decisions[dst] = decisions.pop(src)
            notes.append(f"auto:{pack_id}:rename_decision:{src}->{dst}")

    elif kind == "normalize_decision" and isinstance(payload, dict):
        key = str(payload.get("key") or "")
        allowed_raw = payload.get("allowed") or []
        if not isinstance(allowed_raw, list):
            allowed_raw = []
        allowed = [str(x).strip() for x in allowed_raw if str(x).strip()]
        allowed_l = [a.lower() for a in allowed]
        raw = str(decisions.get(key) or "").strip()
        if key and raw and allowed:
            # Strip ``enum`` fences / trailing CJK notes before matching
            raw_token = raw
            _m = _re(r"`([a-zA-Z][\w]*)`").search(raw)
            if _m:
                raw_token = _m.group(1)
            else:
                _m = _re(r"^([a-zA-Z][\w]*)").match(raw.strip("`").strip())
                if _m:
                    raw_token = _m.group(1)
            raw_l = raw_token.lower()
            chosen = None
            if raw_l in allowed_l:
                chosen = allowed[allowed_l.index(raw_l)]
            else:
                # Prefer longest enum token that prefixes/embeds as a discrete token
                full_l = raw.lower()
                for a, a_l in sorted(zip(allowed, allowed_l), key=lambda t: len(t[1]), reverse=True):
                    if (
                        full_l.startswith(a_l + "（")
                        or full_l.startswith(a_l + "(")
                        or full_l.startswith(a_l + " ")
                        or full_l.startswith(a_l + "：")
                        or full_l.startswith(a_l + ":")
                        or full_l.startswith(a_l + "`")
                        or full_l == a_l
                        or raw_l == a_l
                    ):
                        chosen = a
                        break
                if chosen is None:
                    for fb in payload.get("fallback_if_match") or []:
                        if not isinstance(fb, dict):
                            continue
                        pat = str(fb.get("pattern") or "")
                        val = str(fb.get("value") or "").strip()
                        if pat and val and _re(pat).search(raw):
                            chosen = val
                            break
            if chosen and str(decisions.get(key)) != chosen:
                decisions[key] = chosen
                notes.append(f"auto:{pack_id}:normalize_decision:{key}={chosen}")

    elif kind == "replace_ac" and isinstance(payload, dict):
        c = _replace_fr_acs(out, _re(str(payload.get("match") or "")), str(payload.get("text") or ""))
        if c:
            notes.append(f"auto:{pack_id}:replace_ac×{c}")

    elif kind == "scrub_prose" and isinstance(payload, dict):
        c = _scrub_prose_fields(
            out,
            _re(str(payload.get("match") or "")),
            str(payload.get("text") or ""),
        )
        if c:
            notes.append(f"auto:{pack_id}:scrub_prose×{c}")

    elif kind == "annotate_ac" and isinstance(payload, dict):
        c = _annotate_fr_acs(out, _re(str(payload.get("match") or "")), str(payload.get("note") or ""))
        if c:
            notes.append(f"auto:{pack_id}:annotate_ac×{c}")

    elif kind == "append_ac" and isinstance(payload, dict):
        prefer = str(payload.get("prefer_fr_match") or "")
        text = str(payload.get("text") or "")
        pref_re = _re(prefer) if prefer else None
        if text and _ensure_ac_anywhere(out, text, pref_re):
            notes.append(f"auto:{pack_id}:append_ac")

    elif kind == "append_constraint" and isinstance(payload, dict):
        key = str(payload.get("key") or "")
        val = str(payload.get("value") or "")
        if key and val:
            items = _ensure_list_field(cons, key)
            if val not in items and not any(val[:16] in str(x) for x in items):
                items.append(val)
                cons[key] = items
                notes.append(f"auto:{pack_id}:append_constraint:{key}")

    elif kind == "ensure_constraint_platform":
        if not cons.get("platform"):
            cons["platform"] = str(payload or "Web")
            notes.append(f"auto:{pack_id}:platform")

    elif kind == "ensure_constraint_performance_generic":
        if not _ensure_list_field(cons, "performance"):
            cons["performance"] = [str(payload or "P95 response within product-acceptable latency")]
            notes.append(f"auto:{pack_id}:performance_generic")

    elif kind == "ensure_constraint_security_generic":
        if not _ensure_list_field(cons, "security"):
            cons["security"] = [str(payload or "HTTPS + authentication")]
            notes.append(f"auto:{pack_id}:security_generic")

    elif kind == "ensure_constraint_performance_from_decision" and isinstance(payload, dict):
        key = str(payload.get("key") or "analysis_sla")
        fallback = str(payload.get("fallback") or "")
        sla = str(decisions.get(key) or fallback)
        perf = _ensure_list_field(cons, "performance")
        if not perf:
            cons["performance"] = [sla]
            notes.append(f"auto:{pack_id}:performance_from_decision")
        elif sla and sla not in perf and not any("P95" in str(x) for x in perf):
            perf.append(sla)
            cons["performance"] = perf
            notes.append(f"auto:{pack_id}:performance+=sla")

    elif kind == "ensure_constraint_security_ssrf":
        sec = _ensure_list_field(cons, "security")
        marker = "SSRF: reject private IPs and file:// on URL import"
        if not any("SSRF" in str(x) or "内网" in str(x) for x in sec):
            if not sec:
                cons["security"] = [marker]
            else:
                sec.append(marker)
                cons["security"] = sec
            notes.append(f"auto:{pack_id}:security_ssrf")

    elif kind == "upsert_fr" and isinstance(payload, dict):
        _upsert_fr(out, payload, notes=notes, pack_id=pack_id)

    elif kind == "upsert_us" and isinstance(payload, dict):
        _upsert_us(out, payload, notes=notes, pack_id=pack_id)

    else:
        # media pack infer_*（speech_pipeline / url_scope）；未知 kind 忽略
        try:
            from core.apps.multimodal.media_pack_api import (
                apply_media_prd_infer,
                media_prd_infer_kinds,
            )

            if kind in media_prd_infer_kinds():
                suffix = apply_media_prd_infer(
                    kind, blob=_prd_blob(out), decisions=decisions
                )
                if suffix:
                    notes.append(f"auto:{pack_id}:{kind}={suffix}")
        except Exception:
            pass  # noqa: cleanup-best-effort


def _upsert_fr(
    out: Dict[str, Any],
    payload: Dict[str, Any],
    *,
    notes: List[str],
    pack_id: str,
) -> None:
    """Replace or append a functional requirement from a pack template."""
    # 为什么：默认 match 不得写死媒体中文；须由域 pack payload.match 提供
    raw_match = str(payload.get("match") or "").strip()
    if not raw_match:
        return
    match_re = _re(raw_match)
    fr_tpl = payload.get("fr") if isinstance(payload.get("fr"), dict) else {}
    if not fr_tpl:
        return
    frs = out.get("functional_requirements")
    if not isinstance(frs, list):
        frs = []
        out["functional_requirements"] = frs
    target = None
    for fr in frs:
        if not isinstance(fr, dict):
            continue
        blob = f"{fr.get('id','')} {fr.get('name','')} {fr.get('description','')}"
        if match_re.search(blob):
            target = fr
            break
    if target is None:
        target = {"id": str(fr_tpl.get("id") or f"FR-S{len(frs)+1}")}
        frs.append(target)
    for key in ("id", "name", "description", "priority"):
        if key in fr_tpl and fr_tpl[key] is not None:
            target[key] = fr_tpl[key]
    if isinstance(fr_tpl.get("acceptance_criteria"), list):
        new_acs = list(fr_tpl["acceptance_criteria"])
        preserve_re = _re(str(payload.get("preserve_ac_match") or ""))
        if preserve_re.pattern and isinstance(target.get("acceptance_criteria"), list):
            for old in target["acceptance_criteria"]:
                s = str(old)
                if preserve_re.search(s) and not any(s[:24] in str(n) for n in new_acs):
                    new_acs.append(old)
        target["acceptance_criteria"] = new_acs
    notes.append(f"auto:{pack_id}:upsert_fr:{target.get('id')}")


def _upsert_us(
    out: Dict[str, Any],
    payload: Dict[str, Any],
    *,
    notes: List[str],
    pack_id: str,
) -> None:
    """Replace or append a user story from a pack template."""
    raw_match = str(payload.get("match") or "").strip()
    if not raw_match:
        return
    match_re = _re(raw_match)
    story = str(payload.get("story") or "")
    if not story:
        return
    related = payload.get("related_fr")
    us_id = str(payload.get("id") or "")
    stories = out.get("user_stories")
    if not isinstance(stories, list):
        stories = []
        out["user_stories"] = stories
    target = None
    for us in stories:
        if not isinstance(us, dict):
            continue
        rel = us.get("related_fr") or []
        rel_s = " ".join(str(x) for x in rel) if isinstance(rel, list) else str(rel)
        blob = f"{us.get('id','')} {us.get('story','')} {rel_s}"
        if match_re.search(blob):
            target = us
            break
    if target is None:
        target = {"id": us_id or f"US-S{len(stories)+1}"}
        stories.append(target)
    if us_id:
        target["id"] = us_id
    target["story"] = story
    if isinstance(related, list):
        target["related_fr"] = list(related)
    if payload.get("priority"):
        target["priority"] = payload["priority"]
    notes.append(f"auto:{pack_id}:upsert_us:{target.get('id')}")


def _apply_structural_repairs(
    prd: Dict[str, Any],
    wash_blocked_codes: List[str],
) -> Tuple[Dict[str, Any], List[str], List[str]]:
    """Apply pack ``structural_repairs`` for wash-blocked codes (full FR/US rewrite).

    Unlike scrub enrich, a successful structural repair may clear wash blocks after
    re-assess verifies the contradiction codes no longer fire.

    Returns (prd, repair_notes, cleared_code_candidates).
    """
    out = dict(prd) if isinstance(prd, dict) else {}
    codes = {str(c) for c in wash_blocked_codes if c}
    if not codes:
        return out, [], []
    notes: List[str] = []
    cleared: List[str] = []
    decisions = dict(out.get("decisions") or {}) if isinstance(out.get("decisions"), dict) else {}
    cons = dict(out.get("constraints") or {}) if isinstance(out.get("constraints"), dict) else {}
    out["decisions"] = decisions
    out["constraints"] = cons

    for pack in matched_domain_packs(out):
        pack_id = str(pack.get("domain_id") or "pack")
        for repair in pack.get("structural_repairs") or []:
            if not isinstance(repair, dict):
                continue
            clears = [str(x) for x in (repair.get("clears_codes") or []) if x]
            if not clears or not codes.intersection(clears):
                continue
            when = repair.get("when")
            if when is not None and not _eval_cond(when, prd=out, blob=_prd_blob(out)):
                continue
            before = len(notes)
            for action in repair.get("actions") or []:
                if isinstance(action, dict):
                    _apply_action(
                        action, out=out, decisions=decisions, cons=cons, notes=notes, pack_id=pack_id
                    )
            if len(notes) > before:
                for c in clears:
                    if c not in cleared:
                        cleared.append(c)
                notes.append(f"structural:{pack_id}:{repair.get('id') or 'repair'}")
    out["decisions"] = decisions
    out["constraints"] = cons
    return out, notes, cleared


# ── Public API ────────────────────────────────────────────────────────────────


def _normalize_assessment_round(raw: Any) -> str:
    """Return ``draft`` or ``finalize`` (default finalize for confirm/READY paths)."""
    s = str(raw or "").strip().lower()
    if s in ("draft", "draft_round", "wip", "oral", "smoke"):
        return "draft"
    if s in ("finalize", "final", "ready", "confirm", "prd_ready", ""):
        return "finalize"
    return "finalize"


def assess_prd(
    prd: Dict[str, Any],
    *,
    assessment_round: str = "finalize",
    input_text: str = "",
) -> Dict[str, Any]:
    """Assess PRD via matched gate packs. Does not mutate input.

    Args:
        prd: prd 参数。
        assessment_round: assessment_round 参数。
        input_text: input_text 参数。
    """
    if not isinstance(prd, dict):
        return {
            "ok": False,
            "issues": [_issue("invalid_prd", "PRD 必须是 JSON 对象")],
            "domain_flags": [],
            "open_decisions": [],
            "normalized_prd": {},
            "scores": {"consistency": 0.0, "open_questions_closed": 0.0, "constraints_structured": 0.0},
            "assessment_round": _normalize_assessment_round(assessment_round),
        }

    round_kind = _normalize_assessment_round(assessment_round)
    normalized = normalize_constraints(prd)
    blob = _prd_blob(normalized)
    packs = matched_domain_packs(normalized, input_text=input_text)
    domain_flags = [str(p.get("domain_id")) for p in packs if p.get("domain_id") and p.get("domain_id") != "_common"]
    issues: List[Dict[str, Any]] = []
    open_decisions: List[str] = []

    # Universal structural checks (not domain-specific)
    frs = normalized.get("functional_requirements")
    if not isinstance(frs, list) or len(frs) == 0:
        issues.append(_issue(
            "prd_incomplete_no_fr",
            "PRD 缺少 functional_requirements；禁止空壳定稿（仅标题/范围不可 READY）",
            severity="error",
        ))
    else:
        min_fr = _prd_min_fr_count()
        n_fr = len([x for x in frs if x is not None and str(x).strip() != ""])
        if n_fr < min_fr:
            sev = "warning" if round_kind == "draft" else "error"
            issues.append(_issue(
                "prd_too_few_fr",
                f"functional_requirements 仅 {n_fr} 条，定稿至少 {min_fr} 条"
                f"（与 AGENT 定稿最低结构一致；可用 AIPLAT_PRD_MIN_FR 调整）",
                severity=sev,
            ))
        uncovered = uncovered_overview_capabilities(normalized)
        # 仅当概述出现明确枚举（≥2 点）才强制对齐，避免短描述误伤
        overview_caps = extract_overview_capability_tokens(normalized)
        if len(overview_caps) >= 2 and uncovered:
            sev = "warning" if round_kind == "draft" else "error"
            preview = "、".join(uncovered[:8])
            more = f" 等{len(uncovered)}项" if len(uncovered) > 8 else ""
            issues.append(_issue(
                "prd_overview_caps_uncovered",
                "概述/描述中的能力点未落入任一 FR（名称/描述/AC）："
                f"{preview}{more}；禁止「概述很满、FR 只有导入」式薄稿定稿",
                severity=sev,
            ))

    title = str(normalized.get("title") or "").strip()
    if re.search(r"^步骤\s*\d|^分析关键约束|方案比较|列出.*可行方案", title):
        issues.append(_issue(
            "prd_meta_title",
            "标题像推理步骤而非产品名（如「步骤1：分析约束」）；须使用真实项目名称",
            severity="error",
        ))

    cons = normalized.get("constraints") if isinstance(normalized.get("constraints"), dict) else {}
    has_perf = bool(cons.get("performance"))
    has_sec = bool(cons.get("security"))
    media_like = bool(domain_flags)
    if not has_perf and not has_sec:
        issues.append(_issue(
            "constraints_thin",
            "constraints 缺少 performance/security；请写入结构化非功能约束，勿只写功能 AC",
            severity="warning" if not media_like else "error",
        ))
    elif not has_perf or not has_sec:
        issues.append(_issue(
            "constraints_partial",
            "constraints 仅部分填充（需要 performance 与 security）",
            severity="warning",
        ))

    oqs = _open_questions_list(normalized)
    if oqs and round_kind == "finalize":
        # Draft rounds are expected to keep open_questions; hard-fail only on finalize.
        issues.append(_issue(
            "open_questions_present",
            f"仍有 {len(oqs)} 个未关闭的 open_questions，确认前必须关闭或移入 decisions",
            severity="error",
        ))

    for pack in packs:
        for check in pack.get("checks") or []:
            if not isinstance(check, dict):
                continue
            when = check.get("when") or {}
            if not _eval_cond(when, prd=normalized, blob=blob):
                continue
            code = str(check.get("id") or "pack_check")
            sev = str(check.get("severity") or "error")
            msg = str(check.get("message") or code)
            # Draft: open decisions / key-mgmt uncertainty are expected, not READY blockers.
            if round_kind == "draft" and (
                code.endswith("_open")
                or "encryption_key_mgmt" in code
                or ("加密" in msg and "密钥" in msg)
            ):
                sev = "warning"
                msg = f"[草稿轮] {msg}"
            issues.append(_issue(
                code,
                msg,
                severity=sev,
            ))
            # Track missing decision keys mentioned in message/code
            if "open" in code or code.endswith("_open"):
                # best-effort: extract decision key from id prefixes like media_url_scope_open
                _open_keys = [
                    "url_source_scope",
                    "analysis_sla",
                    "encryption_key_mgmt",
                    "confidence_empty_policy",
                ]
                try:
                    from core.apps.multimodal.media_pack_api import (
                        media_open_decision_keys,
                    )

                    for mk in media_open_decision_keys():
                        if mk not in _open_keys:
                            _open_keys.append(mk)
                except Exception:
                    pass  # noqa: cleanup-best-effort
                for key in _open_keys:
                    if key.replace("_", "") in code.replace("_", "") or key in code:
                        if key not in open_decisions and not _decision_value(normalized, key):
                            open_decisions.append(key)

    error_n = sum(1 for i in issues if i.get("severity") == "error")
    warn_n = sum(1 for i in issues if i.get("severity") == "warning")
    consistency = max(0.0, 10.0 - error_n * 3.5 - warn_n * 1.0)
    open_n = len(oqs) + len(open_decisions)
    # Draft scoring: open questions are intentional, do not tank open_questions_closed.
    if round_kind == "draft":
        open_closed = 10.0 if not open_decisions else max(0.0, 10.0 - len(open_decisions) * 2.5)
    else:
        open_closed = 10.0 if open_n == 0 else max(0.0, 10.0 - open_n * 2.5)
    cons_score = 10.0 if (has_perf and has_sec) else (6.0 if (has_perf or has_sec) else 2.0)
    if media_like and open_decisions and round_kind == "finalize":
        open_closed = min(open_closed, 4.0)

    return {
        "ok": error_n == 0,
        "issues": issues,
        "domain_flags": domain_flags,
        "open_decisions": open_decisions,
        "normalized_prd": normalized,
        "assessment_round": round_kind,
        "scores": {
            "consistency": round(consistency, 1),
            "open_questions_closed": round(open_closed, 1),
            "constraints_structured": round(cons_score, 1),
        },
    }


def enrich_prd(prd: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Apply matched pack repairs deterministically.

    Args:
        prd: prd 参数。
    """
    if not isinstance(prd, dict):
        return {}, ["invalid_prd"]

    out = normalize_constraints(dict(prd))
    if isinstance(out.get("functional_requirements"), list):
        out["functional_requirements"] = [
            dict(fr) if isinstance(fr, dict) else fr
            for fr in out["functional_requirements"]
        ]
        for fr in out["functional_requirements"]:
            if isinstance(fr, dict) and isinstance(fr.get("acceptance_criteria"), list):
                fr["acceptance_criteria"] = list(fr["acceptance_criteria"])

    notes: List[str] = []
    decisions = dict(out["decisions"]) if isinstance(out.get("decisions"), dict) else {}
    cons = dict(out["constraints"]) if isinstance(out.get("constraints"), dict) else {}
    out["decisions"] = decisions
    out["constraints"] = cons

    packs = matched_domain_packs(out)
    for pack in packs:
        pack_id = str(pack.get("domain_id") or "pack")
        for repair in pack.get("repairs") or []:
            if not isinstance(repair, dict):
                continue
            when = repair.get("when") or {"always": True}
            # Evaluate against live blob after prior repairs
            blob = _prd_blob(out)
            if not _eval_cond(when, prd=out, blob=blob):
                continue
            repair_id = str(repair.get("id") or "repair")
            n_before = len(notes)
            for action in repair.get("actions") or []:
                if isinstance(action, dict):
                    _apply_action(
                        action, out=out, decisions=decisions, cons=cons,
                        notes=notes, pack_id=pack_id,
                    )
            if len(notes) > n_before:
                notes.insert(n_before, f"auto:{pack_id}:{repair_id}")
            # keep decisions/constraints synced on out for next when-eval
            out["decisions"] = decisions
            out["constraints"] = cons

    # If encryption claimed and key mgmt set, mirror into security list
    blob = _prd_blob(out)
    key_mgmt = str(decisions.get("encryption_key_mgmt") or "")
    key_is_na = key_mgmt.upper() in ("N/A", "NA", "NONE", "")
    if key_mgmt and not key_is_na:
        sec = _ensure_list_field(cons, "security")
        if not any("KMS" in str(x) or key_mgmt[:20] in str(x) for x in sec):
            if re.search(r"AES-?256|加密存储", blob, re.I):
                sec.append(f"AES-256; {key_mgmt}")
                cons["security"] = sec
                notes.append("auto:mirror_key_mgmt_to_security")

    if not isinstance(out.get("open_questions"), list):
        out["open_questions"] = []
    out["_prd_enrichment"] = {"repairs": notes, "packs": [p.get("domain_id") for p in packs]}
    return out, notes


def _wash_blocked_issues_from_raw(
    prd: Dict[str, Any],
    raw_report: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Raw error issues whose pack check has ``block_finalize_wash: true``.

    Config-driven: packs declare which contradictions must not be green-washed
    by enrich/scrub alone — PM must rewrite the first draft.
    """
    fired = {
        str(i.get("code") or ""): i
        for i in (raw_report.get("issues") or [])
        if isinstance(i, dict) and i.get("severity") == "error" and i.get("code")
    }
    if not fired:
        return []
    blocked: List[Dict[str, Any]] = []
    seen: set = set()
    for pack in matched_domain_packs(prd if isinstance(prd, dict) else {}):
        for check in pack.get("checks") or []:
            if not isinstance(check, dict) or not check.get("block_finalize_wash"):
                continue
            code = str(check.get("id") or "")
            if not code or code not in fired or code in seen:
                continue
            seen.add(code)
            blocked.append(dict(fired[code]))
    return blocked


def _reapply_wash_blocks(
    report: Dict[str, Any],
    wash_blocked: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Force ok=False and keep wash-blocked codes even if scrub cleared blob matches."""
    if not wash_blocked:
        return report
    issues = [dict(i) for i in (report.get("issues") or []) if isinstance(i, dict)]
    by_code = {str(i.get("code") or ""): i for i in issues}
    wash_codes: List[str] = []
    for bi in wash_blocked:
        code = str(bi.get("code") or "")
        if not code:
            continue
        wash_codes.append(code)
        base_msg = str(bi.get("message") or code)
        wash_msg = (
            f"{base_msg}（首稿语义矛盾：门禁洗绿不可放行，请按域约束 GOOD 口径重写首稿后再 PRD_READY）"
        )
        if code in by_code:
            by_code[code]["message"] = wash_msg
            by_code[code]["wash_blocked"] = True
            by_code[code]["severity"] = "error"
        else:
            ni = _issue(code, wash_msg, severity="error")
            ni["wash_blocked"] = True
            issues.append(ni)
            by_code[code] = ni
    return {
        **report,
        "ok": False,
        "issues": issues,
        "wash_blocked": wash_codes,
    }


def factory_finalize_prd(prd: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Factory generation post-process: enrich → optional structural repair → assess.

    Args:
        prd: prd 参数。
    """
    raw_src = prd if isinstance(prd, dict) else {}
    raw_report = assess_prd(raw_src)
    wash_blocked = _wash_blocked_issues_from_raw(raw_src, raw_report)
    wash_codes = [str(i.get("code") or "") for i in wash_blocked if i.get("code")]

    enriched, repairs = enrich_prd(prd)
    structural_notes: List[str] = []
    cleared_candidates: List[str] = []
    if wash_codes:
        enriched, structural_notes, cleared_candidates = _apply_structural_repairs(
            enriched, wash_codes
        )
        repairs = list(repairs or []) + list(structural_notes)

    report = assess_prd(enriched)
    out = dict(report["normalized_prd"])
    out["decisions"] = enriched.get("decisions") or out.get("decisions") or {}
    out["constraints"] = enriched.get("constraints") or out.get("constraints") or {}
    if isinstance(enriched.get("functional_requirements"), list):
        out["functional_requirements"] = enriched["functional_requirements"]
    if isinstance(enriched.get("user_stories"), list):
        out["user_stories"] = enriched["user_stories"]
    out["open_questions"] = (
        enriched.get("open_questions")
        if isinstance(enriched.get("open_questions"), list)
        else []
    )
    report = assess_prd(out)

    fired_errors = {
        str(i.get("code") or "")
        for i in (report.get("issues") or [])
        if isinstance(i, dict) and i.get("severity") == "error" and i.get("code")
    }
    cleared_set = set(cleared_candidates)
    # Structurally cleared + no longer firing → drop; scrub-only clear still blocked
    still_blocked = [
        bi
        for bi in wash_blocked
        if not (
            str(bi.get("code") or "") in cleared_set
            and str(bi.get("code") or "") not in fired_errors
        )
    ]
    report = _reapply_wash_blocks(report, still_blocked)
    out = dict(report["normalized_prd"])
    out["decisions"] = enriched.get("decisions") or out.get("decisions") or {}
    out["constraints"] = enriched.get("constraints") or out.get("constraints") or {}
    if isinstance(enriched.get("functional_requirements"), list):
        out["functional_requirements"] = enriched["functional_requirements"]
    if isinstance(enriched.get("user_stories"), list):
        out["user_stories"] = enriched["user_stories"]
    out.setdefault("open_questions", [])
    enrich_meta = dict(enriched.get("_prd_enrichment") or {"repairs": repairs})
    enrich_meta["repairs"] = repairs
    if structural_notes:
        enrich_meta["structural_repairs"] = structural_notes
        enrich_meta["structural_cleared"] = [
            c for c in cleared_candidates if c not in fired_errors
        ]
    out["_prd_enrichment"] = enrich_meta
    out["_prd_gate"] = {
        "ok": report["ok"],
        "issues": report["issues"],
        "domain_flags": report["domain_flags"],
        "open_decisions": report["open_decisions"],
        "scores": report["scores"],
        "forced": False,
        "factory_finalized": True,
        "wash_blocked": list(report.get("wash_blocked") or []),
        "structural_cleared": list(enrich_meta.get("structural_cleared") or []),
    }
    report = {**report, "normalized_prd": out, "repairs": repairs}
    return out, report


def looks_like_prd(obj: Any) -> bool:
    """looks_like_prd。

    Args:
        obj: obj 参数。
    """
    if not isinstance(obj, dict):
        return False
    frs = obj.get("functional_requirements")
    return isinstance(frs, list) and len(frs) > 0


# Optional Markdown→dict parser registered by platform (Builder). Core must not
# import platform; pipeline materialize uses this hook when LLM returns Markdown.
_prd_markdown_parser: Optional[Callable[[str], Dict[str, Any]]] = None


def set_prd_markdown_parser(fn: Optional[Callable[[str], Dict[str, Any]]]) -> None:
    """Register/clear platform Markdown PRD parser for pipeline materialize.

    Args:
        fn: fn 参数。
    """
    global _prd_markdown_parser
    _prd_markdown_parser = fn


def _strip_llm_fences(raw: str) -> str:
    text = str(raw or "").strip()
    if text.startswith("```"):
        text = text.replace("```json", "").replace("```markdown", "").replace("```", "").strip()
    return text


def _try_parse_prd_json(text: str) -> Optional[Dict[str, Any]]:
    s = text.strip()
    if not s.startswith("{"):
        # embedded JSON object
        start, end = s.find("{"), s.rfind("}")
        if 0 <= start < end:
            s = s[start : end + 1]
        else:
            return None
    try:
        obj = json.loads(s)
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def materialize_prd_artifact(
    raw: str,
    *,
    elapsed_sec: float = 0.0,
) -> Optional[Dict[str, Any]]:
    """Parse LLM PRD text (JSON or Markdown) → finalize → structured stage artifact.

    Args:
        raw: raw 参数。
        elapsed_sec: elapsed_sec 参数。
    """
    text = _strip_llm_fences(raw)
    if not text or len(text) < 40:
        return None

    draft = _try_parse_prd_json(text)
    if draft is None:
        if ("## 项目名称" in text) or ("### FR-" in text) or ("functional_requirements" in text):
            try:
                if _prd_markdown_parser is not None:
                    parsed = _prd_markdown_parser(text)
                else:
                    from core.harness.execution.prd_markdown import parse_prd_markdown

                    parsed = parse_prd_markdown(text)
                if isinstance(parsed, dict) and (looks_like_prd(parsed) or parsed.get("title")):
                    draft = parsed
            except Exception:
                logging.getLogger(__name__).debug(
                    "prd markdown parser failed", exc_info=True
                )
    if not isinstance(draft, dict):
        return None
    if not (looks_like_prd(draft) or draft.get("title")):
        return None

    try:
        normalized, report = factory_finalize_prd(draft)
    except Exception:
        report = assess_prd(draft)
        normalized = dict(report.get("normalized_prd") or draft)

    body = {
        k: v
        for k, v in normalized.items()
        if not str(k).startswith("_")
    }
    md = render_prd_markdown(body)
    art: Dict[str, Any] = dict(body)
    art["raw_output"] = json.dumps(body, ensure_ascii=False, indent=2)
    art["markdown"] = md
    art["elapsed_sec"] = elapsed_sec
    art["_prd_gate"] = {
        "ok": bool(report.get("ok")),
        "issues": report.get("issues") or [],
        "domain_flags": report.get("domain_flags") or [],
        "factory_finalized": True,
    }
    return art


# 确认基线落盘名：get_full_state 只还原阶段产物，须用此文件回填 prd_data。
_PRD_DATA_BASENAME = "prd_data.json"


def _prd_data_file_path(state: Dict[str, Any]) -> str:
    """``output_dir/prd_data.json``；无 output_dir 则空串。

    Args:
        state: pipeline state。
    """
    base = str((state or {}).get("output_dir") or "").strip()
    if not base:
        return ""
    return os.path.join(base, _PRD_DATA_BASENAME)


def _persist_prd_data_file(state: Dict[str, Any], prd_data: Dict[str, Any]) -> None:
    """把确认基线写到 output_dir，供读路径 / 跨 worker 恢复。

    Args:
        state: pipeline state（取 output_dir）。
        prd_data: 确认 PRD dict。
    """
    path = _prd_data_file_path(state)
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(prd_data, fh, ensure_ascii=False, indent=2, default=str)
    except Exception:
        logging.getLogger(__name__).debug(
            "persist prd_data.json skipped", exc_info=True
        )


def restore_prd_data_baseline(state: Dict[str, Any]) -> bool:
    """若 state 无可用 ``prd_data``，从 ``output_dir/prd_data.json`` 回填。

    为什么：``get_full_state`` / DB 恢复不带项目基线，hydrate 与 L1 会误报
    「确认基线在 state 中缺失」，驳回反馈也变成接线噪音。

    Args:
        state: pipeline state（原地修改）。

    Returns:
        True 表示 state 现已有可用基线（原本就有或刚回填）。
    """
    if not isinstance(state, dict):
        return False
    existing = state.get("prd_data")
    if isinstance(existing, dict) and (
        existing.get("title") or looks_like_prd(existing)
    ):
        return True
    path = _prd_data_file_path(state)
    if not path or not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as fh:
            loaded = json.load(fh)
    except Exception:
        logging.getLogger(__name__).debug(
            "restore prd_data.json skipped", exc_info=True
        )
        return False
    if not isinstance(loaded, dict):
        return False
    if not (loaded.get("title") or looks_like_prd(loaded)):
        return False
    state["prd_data"] = loaded
    return True


def seed_confirmed_prd_into_state(state: Dict[str, Any], prd_data: Any) -> bool:
    """Attach confirmed PRD as ``prd_data`` baseline for rebuild regeneration.

    Args:
        state: state 参数。
        prd_data: prd_data 参数。
    """
    if not isinstance(state, dict) or not isinstance(prd_data, dict):
        return False
    if not (prd_data.get("title") or looks_like_prd(prd_data)):
        return False
    state["prd_data"] = prd_data
    _persist_prd_data_file(state, prd_data)
    desc = state.get("description")
    title = prd_data.get("title")
    if isinstance(desc, str) and title and "confirmed_prd" not in desc:
        state["description"] = f"{desc}\n\n[confirmed_prd_baseline:{title}]".strip()
    return True


def apply_gate_to_prd(
    prd: Dict[str, Any],
    *,
    force: bool = False,
    enrich: bool = True,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Enrich (factory default) then assess. Raises ValueError if still failing.

    Args:
        prd: prd 参数。
        force: 是否强制。
        enrich: enrich 参数。
    """
    if enrich:
        normalized, report = factory_finalize_prd(prd if isinstance(prd, dict) else {})
    else:
        report = assess_prd(prd)
        normalized = dict(report["normalized_prd"])
        normalized["_prd_gate"] = {
            "ok": report["ok"],
            "issues": report["issues"],
            "domain_flags": report["domain_flags"],
            "open_decisions": report["open_decisions"],
            "scores": report["scores"],
            "forced": bool(force),
        }
    gate_meta = dict(normalized.get("_prd_gate") or {})
    gate_meta["forced"] = bool(force)
    normalized["_prd_gate"] = gate_meta
    if report["ok"] and not _open_questions_list(normalized):
        normalized.setdefault("open_questions", [])
    if not report["ok"] and not force:
        msgs = [i["message"] for i in report["issues"] if i.get("severity") == "error"]
        raise ValueError(
            "PRD 质量门禁未通过：\n- " + "\n- ".join(msgs[:8])
            + ("\n(传入 force_confirm=true 可强制确认并保留风险标记)" if msgs else "")
        )
    return normalized, report


def followup_questions_from_report(report: Dict[str, Any], *, context_text: str = "") -> str:
    """Render remaining gate errors as PM follow-up questions.

    Args:
        report: report 参数。
        context_text: context_text 参数。
    """
    errs = [i for i in (report.get("issues") or []) if i.get("severity") == "error"]
    if not errs:
        return ""
    lines = [
        "",
        "---",
        "PRD 尚未闭合。可回复「生成完整 PRD」：工厂会按域 pack 补全可推断的 decisions/constraints；",
        "仅下列仍失败的项需要改写（语义矛盾不可洗绿）：",
    ]
    for i, issue in enumerate(errs[:6], 1):
        lines.append(f"{i}. {issue.get('message', '')}")
    blob = context_text or " ".join(str(i.get("message") or "") for i in errs)
    # 枚举目录由错误文案触发；禁止硬塞媒体中文 fallback
    enum_block = format_decision_enum_catalog(blob)
    if enum_block and any(
        "decision" in str(i.get("code") or "")
        or "speech_pipeline" in str(i.get("code") or "")
        or "url_source" in str(i.get("code") or "")
        or "subtitle" in str(i.get("code") or "")
        or "canonical" in str(i.get("code") or "")
        or "open" in str(i.get("code") or "")
        for i in errs
    ):
        lines.append("")
        lines.append(enum_block)
    return "\n".join(lines)


def render_prd_markdown(prd: Dict[str, Any], *, include_ready_marker: bool = True) -> str:
    """Render a structured PRD dict as Markdown matching pm_agent output format.

    Args:
        prd: prd 参数。
        include_ready_marker: include_ready_marker 参数。
    """
    if not isinstance(prd, dict):
        return ""

    lines: List[str] = []
    title = str(prd.get("title") or "未命名项目").strip()
    lines.append(f"## 项目名称：{title}")
    lines.append("")

    bg = str(prd.get("description") or prd.get("background") or "").strip()
    if bg:
        lines.append("## 项目背景")
        lines.append(bg)
        lines.append("")

    frs = prd.get("functional_requirements") or []
    if isinstance(frs, list) and frs:
        lines.append("## 功能需求")
        for i, fr in enumerate(frs, 1):
            if not isinstance(fr, dict):
                continue
            fr_id = str(fr.get("id") or f"FR-{i:02d}").strip()
            name = str(fr.get("name") or fr_id).strip()
            lines.append(f"### {fr_id}: {name}")
            desc = str(fr.get("description") or "").strip()
            if desc:
                lines.append(f"- **描述**: {desc}")
            pri = str(fr.get("priority") or "").strip()
            if pri:
                lines.append(f"- **优先级**: {pri}")
            acs = fr.get("acceptance_criteria") or []
            if isinstance(acs, list) and acs:
                lines.append("- **验收标准**:")
                for j, ac in enumerate(acs, 1):
                    lines.append(f"  - AC{j}: {ac}")
            lines.append("")

    stories = prd.get("user_stories") or []
    if isinstance(stories, list) and stories:
        # Skip if identical to FRs (markdown parser sometimes aliases them)
        same_as_fr = (
            isinstance(frs, list)
            and len(stories) == len(frs)
            and all(
                isinstance(a, dict) and isinstance(b, dict) and a.get("id") == b.get("id")
                for a, b in zip(stories, frs)
            )
        )
        if not same_as_fr:
            lines.append("## 用户故事")
            for i, us in enumerate(stories, 1):
                if isinstance(us, dict):
                    us_id = str(us.get("id") or f"US-{i:02d}").strip()
                    text = str(
                        us.get("story") or us.get("description") or us.get("name") or ""
                    ).strip()
                    lines.append(f"### {us_id}: {text}")
                    rel = us.get("related_fr") or us.get("related_frs") or us.get("fr")
                    if rel:
                        if isinstance(rel, list):
                            rel = ", ".join(str(x) for x in rel)
                        lines.append(f"- **关联需求**: {rel}")
                    pri = str(us.get("priority") or "").strip()
                    if pri:
                        lines.append(f"- **优先级**: {pri}")
                else:
                    lines.append(f"### US-{i:02d}: {us}")
                lines.append("")

    decisions = prd.get("decisions")
    if isinstance(decisions, dict) and decisions:
        lines.append("## 决策")
        for k, v in decisions.items():
            if str(k).startswith("_"):
                continue
            lines.append(f"- {k}: {v}")
        lines.append("")

    oqs = _open_questions_list(prd)
    lines.append("## 待确认问题")
    if oqs:
        for q in oqs:
            lines.append(f"- {q}")
    else:
        lines.append("（无）")
    lines.append("")

    cons = prd.get("constraints")
    scope = str(prd.get("scope") or "").strip()
    lines.append("## 范围")
    if scope:
        lines.append(scope)
    elif isinstance(cons, dict) and cons:
        plat = cons.get("platform") or "Web"
        lines.append(f"- 平台: {plat}")
        perf = cons.get("performance")
        if isinstance(perf, list) and perf:
            lines.append("- 性能: " + str(perf[0]))
        elif perf:
            lines.append("- 性能: " + str(perf))
        sec = cons.get("security")
        if isinstance(sec, list) and sec:
            lines.append("- 安全: " + "; ".join(str(x) for x in sec))
        elif sec:
            lines.append("- 安全: " + str(sec))
    else:
        lines.append("- 平台: Web")
    lines.append("")

    repairs = []
    enrich = prd.get("_prd_enrichment")
    if isinstance(enrich, dict):
        repairs = list(enrich.get("repairs") or [])
    gate = prd.get("_prd_gate")
    if isinstance(gate, dict) and gate.get("factory_finalized") and repairs:
        lines.append("---")
        lines.append(f"（已由 PRD 质量门禁自动改写 {len(repairs)} 项矛盾/缺口）")
        lines.append("")

    body = "\n".join(lines).rstrip() + "\n"
    if include_ready_marker and not oqs:
        body = body + "\n<!-- PRD_READY -->\n"
    return body
