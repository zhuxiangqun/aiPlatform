"""Harness V2：契约/分支健壮性（skill_routing→SKILL.md 等）。

职责：对 architecture + skill 文件集做确定性契约检查，产出
``contract_gates`` 供 ``release_input`` / Phase D 否决消费。
非目标：不跑 live LLM；不改产物；不实现第二发布执行器。

读序：``docs/architecture/plans/harness-release-input-vs-eval-phase-d.md``。
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Set

from core.harness.meta.skill_pack_v1 import (
    extract_skill_files_from_agent_app,
)

logger = logging.getLogger("aiplat.contract_gates_v2")


def _skill_set(ctx: Dict[str, Any]) -> Set[str]:
    files = ctx.get("skill_files")
    out: Set[str] = set()
    if isinstance(files, (list, set, tuple, frozenset)):
        out |= {str(x).strip() for x in files if str(x).strip()}
    elif isinstance(files, dict):
        out |= {str(k).strip() for k in files.keys() if str(k).strip()}
    raw = ctx.get("agent_app_raw")
    if isinstance(raw, str) and raw.strip():
        out |= extract_skill_files_from_agent_app(raw)
    return out


def _architecture(ctx: Dict[str, Any]) -> Dict[str, Any]:
    arch = ctx.get("architecture")
    if isinstance(arch, dict):
        return arch
    raw = ctx.get("architecture_raw")
    if isinstance(raw, str) and raw.strip():
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError as e:
            logger.debug("contract_gates_v2: architecture_raw not JSON: %s", e)
    return {}


def _routing_keys(arch: Dict[str, Any]) -> Set[str]:
    routing = arch.get("skill_routing")
    if not isinstance(routing, dict):
        return set()
    return {str(k).strip() for k in routing.keys() if str(k).strip()}


def run_contract_robustness_v2(
    *,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """执行 V2 契约/分支健壮性检查（离线确定性）。

    Args:
        context: ``architecture`` / ``skill_files`` / ``agent_app_raw`` 等。

    Returns:
        ``{ok, contract_gates, checks, accuracy_claim=false}``。
        ``ok`` 表示检查器本身跑通；门是否通过看 ``gates_pass``。
    """
    ctx = context if isinstance(context, dict) else {}
    skill_files = _skill_set(ctx)
    arch = _architecture(ctx)
    checks: List[Dict[str, Any]] = []

    keys = _routing_keys(arch)
    if not keys:
        # 无 routing：不算 False（留给缺省）；标 missing_routing 供审计
        skill_routing_has_files: Optional[bool] = None
        checks.append(
            {
                "id": "skill_routing_has_files",
                "ok": True,
                "reason": "no_skill_routing",
                "gate_value": None,
            }
        )
    else:
        missing = sorted(k for k in keys if k not in skill_files)
        skill_routing_has_files = not missing
        checks.append(
            {
                "id": "skill_routing_has_files",
                "ok": skill_routing_has_files,
                "reason": "ok" if skill_routing_has_files else "routing_skill_files_missing",
                "missing": missing,
                "routing_keys": sorted(keys),
                "gate_value": skill_routing_has_files,
            }
        )

    hi = arch.get("harness_intent")
    if not arch:
        harness_intent_present: Optional[bool] = None
        checks.append(
            {
                "id": "harness_intent_present",
                "ok": True,
                "reason": "no_architecture",
                "gate_value": None,
            }
        )
    else:
        harness_intent_present = isinstance(hi, dict) and bool(hi)
        checks.append(
            {
                "id": "harness_intent_present",
                "ok": harness_intent_present,
                "reason": "ok" if harness_intent_present else "harness_intent_missing",
                "gate_value": harness_intent_present,
            }
        )

    # 分支健壮：空 skills catalog 占位（有 routing 时禁止空 catalog）
    catalog = arch.get("skills") if arch else None
    empty_catalog = catalog in (None, [], {}, "")
    if keys and empty_catalog and "skills" in arch:
        # 显式空 catalog + 有 routing → 失败分支
        branch_ok = False
        branch_reason = "empty_skills_catalog_with_routing"
    elif keys and empty_catalog and "skills" not in arch:
        # 未声明 skills 字段：不硬拦（routing→files 已覆盖）
        branch_ok = True
        branch_reason = "skills_field_absent_ok"
    else:
        branch_ok = True
        branch_reason = "ok"
    checks.append(
        {
            "id": "branch_empty_catalog",
            "ok": branch_ok,
            "reason": branch_reason,
        }
    )

    # 负例分支：占位 skill 名不得出现在 routing
    placeholder_hits = sorted(
        k for k in keys if k.startswith("__") or k in ("placeholder", "todo")
    )
    ph_ok = not placeholder_hits
    checks.append(
        {
            "id": "branch_no_placeholder_routing",
            "ok": ph_ok,
            "reason": "ok" if ph_ok else "placeholder_in_routing",
            "hits": placeholder_hits,
        }
    )

    # 为什么：Phase D 只否决 contract_gates 两字段；占位/空 catalog
    # 失败若不折进 skill_routing_has_files，release 门会把失败当通过。
    if not branch_ok or not ph_ok:
        skill_routing_has_files = False

    failed = [c for c in checks if not c.get("ok")]
    gates_pass = len(failed) == 0 and (
        skill_routing_has_files is not False
    ) and (harness_intent_present is not False)

    return {
        "ok": True,
        "gates_pass": gates_pass,
        "contract_gates": {
            "skill_routing_has_files": skill_routing_has_files,
            "harness_intent_present": harness_intent_present,
        },
        "checks": checks,
        "failed_check_ids": [str(c.get("id")) for c in failed],
        "skill_files": sorted(skill_files),
        "accuracy_claim": False,
    }


def build_release_input_from_v2(
    v2_result: Dict[str, Any],
    *,
    verification: Optional[Dict[str, Any]] = None,
    selection: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """把 V2 结果压成 ``release_input`` 草稿。

    Args:
        v2_result: ``run_contract_robustness_v2`` 返回值。
        verification: 可选 V1 verification。
        selection: 可选 S1 selection。
    """
    gates = (
        v2_result.get("contract_gates")
        if isinstance(v2_result.get("contract_gates"), dict)
        else {}
    )
    out: Dict[str, Any] = {
        "contract_gates": {
            "skill_routing_has_files": gates.get("skill_routing_has_files"),
            "harness_intent_present": gates.get("harness_intent_present"),
        },
        "honesty": {"accuracy_claim": False},
    }
    if isinstance(verification, dict) and verification:
        out["verification"] = dict(verification)
    if isinstance(selection, dict) and selection:
        out["selection"] = dict(selection)
    return out
