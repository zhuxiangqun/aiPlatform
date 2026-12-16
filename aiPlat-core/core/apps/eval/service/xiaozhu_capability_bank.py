"""小朱能力 Case Bank：策展种子（draft/frozen，claim=false）。

职责
----
从 ``workspace_seeds/eval/xiaozhu_capability/`` 加载 pack/cases/profile，
经 XiaozhuSubjectAdapter 校验/smoke；回归盘配额 vs 库存。

非目标
------
- 不做 live 准确率宣称
- 不开放 claim / certification
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from core.apps.eval.service.capability_id_map import (
    resolve_capability_id,
    resolve_capability_ids,
)
from core.apps.eval.service.subject_adapter import (
    XIAOZHU_V1_CAPS,
    get_subject_adapter,
)

PACK_SCHEMA = "eval.case_pack.v1"
PACK_ID = "xiaozhu.capability"
PACK_VERSION = "0.1.0"
PROFILE_ID_SMOKE = "xiaozhu.smoke.v1"
PROFILE_ID_REGRESSION = "xiaozhu.regression.v1"
_PURPOSE_OK = frozenset({"purpose_ok", "reviewed", "approved", "frozen"})

# 意图槽 × PURPOSE 面：只列缺口，不自动灌题
_ORIENTATION_SLOTS = (
    "where_am_i",
    "screen_howto",
    "clarify_skip_with_page",
    "expect_none_no_evidence",
    "honesty_absence",
)


class XiaozhuCapabilityBankError(ValueError):
    """Seed bank load / validate failure (fail closed)."""


def default_seed_dir() -> Path:
    """返回本 Case Bank 默认种子目录路径。"""
    return (
        Path(__file__).resolve().parents[4]
        / "workspace_seeds"
        / "eval"
        / "xiaozhu_capability"
    )


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise XiaozhuCapabilityBankError(f"seed missing: {path}") from exc
    except json.JSONDecodeError as exc:
        raise XiaozhuCapabilityBankError(f"seed JSON invalid: {path}: {exc}") from exc


def load_pack_meta(*, seed_dir: Optional[Path] = None) -> Dict[str, Any]:
    """读取并返回 ``pack.meta.json``。

    Args:
        seed_dir: 种子根目录；``None`` 时用 ``default_seed_dir()``。
    """
    root = Path(seed_dir) if seed_dir else default_seed_dir()
    meta = _read_json(root / "pack.meta.json")
    if not isinstance(meta, Mapping):
        raise XiaozhuCapabilityBankError("pack.meta.json must be an object")
    return dict(meta)


def build_xiaozhu_capability_cases(
    *, seed_dir: Optional[Path] = None
) -> List[Dict[str, Any]]:
    """加载并规范化全部 xiaozhu capability case。

    Args:
        seed_dir: 种子根目录；``None`` 时用 ``default_seed_dir()``。
    """
    root = Path(seed_dir) if seed_dir else default_seed_dir()
    cases_dir = root / "cases"
    if not cases_dir.is_dir():
        raise XiaozhuCapabilityBankError(f"cases dir missing: {cases_dir}")
    out: List[Dict[str, Any]] = []
    for path in sorted(cases_dir.glob("*.json")):
        raw = _read_json(path)
        if not isinstance(raw, list):
            raise XiaozhuCapabilityBankError(f"cases file must be a list: {path}")
        for row in raw:
            if not isinstance(row, Mapping):
                raise XiaozhuCapabilityBankError(f"case must be object in {path}")
            case = dict(row)
            case["capabilities"] = resolve_capability_ids(
                list(case.get("capabilities") or []), fail_closed=True
            )
            case.setdefault("applies_to", {"subject_kinds": ["xiaozhu"]})
            case.setdefault("pack", PACK_ID)
            out.append(case)
    return out


def validate_xiaozhu_capability_bank(
    *, seed_dir: Optional[Path] = None
) -> Dict[str, Any]:
    """校验 pack 元数据与全部 case（经 SubjectAdapter）。

    Args:
        seed_dir: 种子根目录；``None`` 时用 ``default_seed_dir()``。
    """
    root = Path(seed_dir) if seed_dir else default_seed_dir()
    meta = load_pack_meta(seed_dir=root)
    adapter = get_subject_adapter("xiaozhu")
    cases = build_xiaozhu_capability_cases(seed_dir=root)
    errors: List[str] = []
    if str(meta.get("pack_id") or "") != PACK_ID:
        errors.append(f"pack_id_mismatch:{meta.get('pack_id')}")
    if meta.get("claim_eligible") is not False:
        errors.append("claim_eligible_must_be_false")
    subjects = list(meta.get("subject_kinds") or meta.get("object_types") or [])
    if "xiaozhu" not in subjects:
        errors.append("subject_kinds_missing_xiaozhu")
    for case in cases:
        for e in adapter.validate_case(case):
            errors.append(f"{case.get('case_id')}:{e}")
    return {
        "ok": not errors,
        "pack_id": PACK_ID,
        "version": str(meta.get("version") or PACK_VERSION),
        "case_count": len(cases),
        "errors": errors,
        "claim_eligible": False,
        "seed_dir": str(root),
    }


def xiaozhu_smoke_profile(*, seed_dir: Optional[Path] = None) -> Dict[str, Any]:
    """加载 smoke profile，强制 ``claim_eligible=False``。

    Args:
        seed_dir: 种子根目录。
    """
    root = Path(seed_dir) if seed_dir else default_seed_dir()
    raw = _read_json(root / "profile.xiaozhu.smoke.v1.json")
    if not isinstance(raw, Mapping):
        raise XiaozhuCapabilityBankError("smoke profile must be an object")
    out = dict(raw)
    out["claim_eligible"] = False
    return out


def xiaozhu_regression_profile(*, seed_dir: Optional[Path] = None) -> Dict[str, Any]:
    """加载回归 profile，校验 ``profile_id`` 与 ``quotas``。

    Args:
        seed_dir: 种子根目录。
    """
    root = Path(seed_dir) if seed_dir else default_seed_dir()
    path = root / "profile.xiaozhu.regression.v1.json"
    raw = _read_json(path)
    if not isinstance(raw, Mapping):
        raise XiaozhuCapabilityBankError("regression profile must be an object")
    out = dict(raw)
    out["claim_eligible"] = False
    if str(out.get("profile_id") or "") != PROFILE_ID_REGRESSION:
        raise XiaozhuCapabilityBankError(
            f"profile_id_mismatch:{out.get('profile_id')}"
        )
    quotas = out.get("quotas") if isinstance(out.get("quotas"), Mapping) else {}
    if not quotas:
        raise XiaozhuCapabilityBankError("regression profile.quotas required")
    return out


def xiaozhu_orientation_coverage_draft(
    *,
    purposes: Optional[Mapping[str, str]] = None,
    layer_a_routes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """PURPOSE × 意图槽缺口清单（只列缺，不自动灌题）。

    Args:
        purposes: route → 本页目的；默认空（调用方可注入 PAGE_PURPOSE 快照）。
        layer_a_routes: Layer A deep 路由列表；优先列这些。
    """
    routes = list(layer_a_routes or [])
    purpose_map = dict(purposes or {})
    for r in purpose_map:
        if r not in routes:
            routes.append(r)
    drafts: List[Dict[str, Any]] = []
    for route in routes:
        purpose = str(purpose_map.get(route) or "").strip()
        for slot in _ORIENTATION_SLOTS:
            drafts.append(
                {
                    "route": route,
                    "slot": slot,
                    "purpose": purpose,
                    "status": "draft_gap",
                    "note": "人审后写入 xiaozhu_capability cases；禁止自动 DOM dump",
                }
            )
    return {
        "schema": "eval.xiaozhu_orientation_coverage_draft.v1",
        "ok": True,
        "route_count": len(routes),
        "slot_count": len(_ORIENTATION_SLOTS),
        "draft_count": len(drafts),
        "drafts": drafts[:200],
        "truncated": len(drafts) > 200,
        "claim_eligible": False,
        "honesty": "inventory draft only — not an exam result; claim=false",
    }


def xiaozhu_regression_status(
    *,
    seed_dir: Optional[Path] = None,
    draft_sample_limit: int = 5,
) -> Dict[str, Any]:
    """诚实快照：回归配额与库存计数对比（claim 保持 false）。

    Args:
        seed_dir: 种子根目录。
        draft_sample_limit: 每个 capability 最多收录的 draft case_id 样本数。
    """
    root = Path(seed_dir) if seed_dir else default_seed_dir()
    meta = load_pack_meta(seed_dir=root)
    profile = xiaozhu_regression_profile(seed_dir=root)
    cases = build_xiaozhu_capability_cases(seed_dir=root)
    quotas_raw = profile.get("quotas") if isinstance(profile.get("quotas"), Mapping) else {}
    quotas: Dict[str, int] = {}
    for k, v in quotas_raw.items():
        cid = resolve_capability_id(str(k), fail_closed=True)
        quotas[cid] = int(v)

    counts: Counter = Counter()
    review_counts: Counter = Counter()
    draft_by_cap: Dict[str, List[str]] = defaultdict(list)
    draft_counts: Counter = Counter()
    live_ids: List[str] = []
    sample_lim = max(0, int(draft_sample_limit or 0))
    for c in cases:
        caps = list(c.get("capabilities") or [])
        try:
            cap = resolve_capability_id(str(caps[0]), fail_closed=True) if caps else ""
        except Exception:
            cap = str(caps[0]).strip() if caps else ""
        if not cap:
            cap = "(unknown)"
        counts[cap] += 1
        if str(c.get("runtime") or "").strip().lower() == "live":
            live_ids.append(str(c.get("case_id") or ""))
        rev = c.get("review") if isinstance(c.get("review"), dict) else {}
        st = str((rev or {}).get("status") or "draft").strip().lower() or "draft"
        review_counts[st] += 1
        if st not in _PURPOSE_OK:
            draft_counts[cap] += 1
            cid = str(c.get("case_id") or "")
            if cid and len(draft_by_cap[cap]) < sample_lim:
                draft_by_cap[cap].append(cid)

    gaps: List[Dict[str, Any]] = []
    for cap, need in sorted(quotas.items()):
        have = int(counts.get(cap, 0))
        if have < need:
            gaps.append({"capability_id": cap, "quota": need, "have": have})
    missing_caps = sorted(set(XIAOZHU_V1_CAPS) - set(quotas.keys()))
    purpose_ok_n = (
        int(review_counts.get("purpose_ok", 0))
        + int(review_counts.get("reviewed", 0))
        + int(review_counts.get("approved", 0))
        + int(review_counts.get("frozen", 0))
    )
    draft_checklist = [
        {
            "capability_id": cap,
            "draft_count": int(draft_counts[cap]),
            "sample_case_ids": list(draft_by_cap.get(cap) or []),
        }
        for cap in sorted(draft_counts.keys())
    ]
    quota_ok = not gaps and not missing_caps
    pack_frozen = str(meta.get("status") or "").strip().lower() == "frozen"
    profile_complete = bool(quota_ok and purpose_ok_n == len(cases) and pack_frozen)
    return {
        "schema": "eval.xiaozhu_regression_status.v1",
        "ok": True,
        "profile_id": PROFILE_ID_REGRESSION,
        "pack_id": PACK_ID,
        "pack_version": str(meta.get("version") or PACK_VERSION),
        "pack_status": str(meta.get("status") or "draft"),
        "quota_inventory_ok": quota_ok,
        "profile_complete": profile_complete,
        "case_count": len(cases),
        "quotas": quotas,
        "counts_by_capability": dict(sorted(counts.items())),
        "gaps": gaps,
        "missing_profile_capabilities": missing_caps,
        "review_status_counts": dict(sorted(review_counts.items())),
        "purpose_ok_or_better": purpose_ok_n,
        "draft_pending": int(sum(draft_counts.values())),
        "draft_by_capability": draft_checklist,
        "live_holdout_case_ids": live_ids[:8],
        "live_holdout_count": len(live_ids),
        "next_action": (
            "claim/Certification remain closed; optional thin live smoke on holdout"
            if profile_complete
            else (
                "Expand/review xiaozhu.capability cases → purpose_ok/freeze; "
                "fixture gold ≠ live generate_answer accuracy"
            )
        ),
        "review_links": {
            "case_packs_tab": "/eval?tab=case-packs",
            "pipe_tab": "/eval?tab=pipe",
            "xiaozhu_gold": "workspace_seeds/eval/xiaozhu_answer_gold",
        },
        "accuracy_claim": False,
        "claim_eligible": False,
        "certification_eligible": False,
        "honesty": (
            "Xiaozhu regression quotas are inventory-only; "
            + (
                "seed pack.meta frozen + purpose_ok; "
                if pack_frozen
                else "human purpose_ok/freeze still required for profile_complete; "
            )
            + "guides/verify_gate fixture ≠ live generate_answer; claim/cert stay false."
        ),
    }


def run_xiaozhu_capability_smoke(
    *, seed_dir: Optional[Path] = None, limit: int = 40
) -> Dict[str, Any]:
    """跑 xiaozhu capability smoke（fixture）；永不解锁 claim。

    Args:
        seed_dir: 种子根目录。
        limit: 最多跑多少 case。
    """
    adapter = get_subject_adapter("xiaozhu")
    cases = [
        c
        for c in build_xiaozhu_capability_cases(seed_dir=seed_dir)
        if str(c.get("runtime") or "").strip().lower() != "live"
    ][: max(0, int(limit))]
    rows: List[Dict[str, Any]] = []
    passed = 0
    for case in cases:
        result = adapter.execute(case)
        judgment = adapter.judge(case, result)
        normalized = adapter.normalize(case, result, judgment)
        ok = bool(normalized.get("passed"))
        if ok:
            passed += 1
        rows.append(
            {
                "case_id": case.get("case_id"),
                "passed": ok,
                "errors": normalized.get("errors") or [],
                "claim_eligible": False,
            }
        )
    return {
        "ok": passed == len(cases) and len(cases) > 0,
        "passed": passed,
        "total": len(cases),
        "rows": rows,
        "claim_eligible": False,
        "accuracy_claim": False,
    }


_LIVE_HOLDOUT_CAP = 8


def run_xiaozhu_capability_live_smoke(
    *,
    seed_dir: Optional[Path] = None,
    limit: int = 4,
    tenant_id: str = "eval-v1",
    session_id: str = "xiaozhu-eval-live",
) -> Dict[str, Any]:
    """薄 B：对 runtime=live holdout 真调 generate_answer；claim 恒 false。

    Args:
        seed_dir: 种子根目录。
        limit: 最多跑几题（默认 4，硬顶 8）。
        tenant_id: 传给热路径。
        session_id: 会话 id。
    """
    adapter = get_subject_adapter("xiaozhu")
    holdouts = [
        c
        for c in build_xiaozhu_capability_cases(seed_dir=seed_dir)
        if str(c.get("runtime") or "").strip().lower() == "live"
    ]
    # 原则门禁题优先进薄 B（评测中心默认 limit=4 也能跑到）
    holdouts.sort(
        key=lambda c: (
            0 if bool(c.get("principle_gate")) else 1,
            str(c.get("case_id") or ""),
        )
    )
    cap = min(_LIVE_HOLDOUT_CAP, max(0, int(limit or 0)))
    cases = holdouts[:cap]
    env = {"live": True, "tenant_id": tenant_id, "session_id": session_id}
    rows: List[Dict[str, Any]] = []
    passed = 0
    for case in cases:
        result = adapter.execute(case, env=env)
        judgment = adapter.judge(case, result)
        normalized = adapter.normalize(case, result, judgment)
        ok = bool(normalized.get("passed"))
        if ok:
            passed += 1
        preview = str(result.get("answer") or "")[:240]
        rows.append(
            {
                "case_id": case.get("case_id"),
                "passed": ok,
                "errors": list(normalized.get("errors") or result.get("errors") or []),
                "runtime_tier": "live",
                "answer_preview": preview,
                "claim_eligible": False,
            }
        )
    return {
        "ok": bool(cases) and passed == len(cases),
        "passed": passed,
        "total": len(cases),
        "holdout_available": len(holdouts),
        "rows": rows,
        "runtime_tier": "live",
        "claim_eligible": False,
        "accuracy_claim": False,
        "honesty": (
            "thin live smoke via generate_answer ≠ accuracy / Certification; "
            "claim stays false"
        ),
    }
