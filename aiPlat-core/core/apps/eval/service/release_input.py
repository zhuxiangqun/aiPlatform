"""Harness ``release_input`` → 评测 Phase D 消费（P0-R 最小切片）。

职责：规范化 V1/V2/S1 输入合同；对 release 门施加一票否决
（``pack_pass`` / 契约门 / 诚实锁）。**不**实现独立发布执行器。

非目标：不翻 ``accuracy_claim``；不授权 process_split。
V1 pack 执行见 ``core.harness.meta.skill_pack_v1.run_skill_verification_pack``。

读序：``docs/architecture/plans/harness-release-input-vs-eval-phase-d.md``。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_ARCH_CHOICES = frozenset(
    {"single_agent_skills", "multi", "pipeline_heavy", "mixed", ""}
)


def normalize_release_input(raw: Any) -> Optional[Dict[str, Any]]:
    """规范化 ``release_input``；非法/空 → None。

    Args:
        raw: 上游 YAML/JSON 或 dict。

    Returns:
        规范化 dict，或 None（表示未提供）。
    """
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return None
    src = raw.get("release_input") if isinstance(raw.get("release_input"), dict) else raw
    if not isinstance(src, dict):
        return None

    ver = src.get("verification") if isinstance(src.get("verification"), dict) else {}
    sel = src.get("selection") if isinstance(src.get("selection"), dict) else {}
    gates = (
        src.get("contract_gates") if isinstance(src.get("contract_gates"), dict) else {}
    )
    honesty = src.get("honesty") if isinstance(src.get("honesty"), dict) else {}

    arch = str(sel.get("chosen_architecture") or "").strip()
    if arch and arch not in _ARCH_CHOICES:
        arch = "mixed"

    out: Dict[str, Any] = {
        "verification": {
            "skill_pack_id": str(ver.get("skill_pack_id") or "").strip(),
            "pack_pass": bool(ver.get("pack_pass")) if "pack_pass" in ver else None,
        },
        "selection": {
            "experiment_id": str(sel.get("experiment_id") or "").strip(),
            "chosen_architecture": arch or "",
            "simpler_wins_within_noise": bool(sel.get("simpler_wins_within_noise"))
            if "simpler_wins_within_noise" in sel
            else None,
        },
        "contract_gates": {
            "skill_routing_has_files": bool(gates.get("skill_routing_has_files"))
            if "skill_routing_has_files" in gates
            else None,
            "harness_intent_present": bool(gates.get("harness_intent_present"))
            if "harness_intent_present" in gates
            else None,
        },
        "honesty": {
            "accuracy_claim": False,
        },
    }
    # 为什么：诚实锁 — 上游 accuracy_claim=true 不得进合同；标 spoof 供 veto 一票否决
    if honesty.get("accuracy_claim") is True:
        out["_accuracy_claim_spoof_rejected"] = True
    return out


def apply_release_input_veto(
    *,
    decision_info: Dict[str, Any],
    release_input: Optional[Dict[str, Any]],
    mode: str,
) -> Tuple[Dict[str, Any], List[str]]:
    """对 E5 ``_decide`` 结果施加 release_input 一票否决（仅 release 模式）。

    Args:
        decision_info: ``_decide`` 返回的 decision 块（就地复制后返回）。
        release_input: ``normalize_release_input`` 结果；None=不介入。
        mode: 门模式（仅 ``release`` 生效）。

    Returns:
        ``(updated_decision_info, veto_reasons)``。
    """
    info = dict(decision_info or {})
    reasons: List[str] = []
    if str(mode or "").strip().lower() != "release":
        return info, reasons
    if not isinstance(release_input, dict):
        return info, reasons

    ver = release_input.get("verification") or {}
    gates = release_input.get("contract_gates") or {}

    if release_input.get("_accuracy_claim_spoof_rejected"):
        reasons.append("accuracy_claim_spoof_rejected")
    if ver.get("pack_pass") is False:
        reasons.append("verification_pack_pass_false")
    if gates.get("skill_routing_has_files") is False:
        reasons.append("contract_skill_routing_missing_files")
    # harness_intent_present False → 警告性否决（Phase 0 后应有 intent）
    if gates.get("harness_intent_present") is False:
        reasons.append("contract_harness_intent_missing")

    if not reasons:
        info["release_input_applied"] = True
        return info, reasons

    # 为什么：发布门一票否决 — 验证/契约失败时禁止 advisory_pass 冒充生产就绪
    info["decision"] = "fail"
    info["engineering_pass"] = False
    info["gate_claim"] = False
    info["accuracy_claim"] = False
    info["release_input_veto"] = list(reasons)
    note = str(info.get("note") or "")
    info["note"] = (
        f"{note}; release_input veto: {','.join(reasons)}"
        if note
        else f"release_input veto: {','.join(reasons)}"
    )
    info["release_input_applied"] = True
    return info, reasons


def run_pack_and_normalize_release_input(
    pack_id: str,
    *,
    context: Optional[Dict[str, Any]] = None,
    packs_dir: Optional[Path] = None,
    selection: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """一站式：跑 V1 Skill 验证包 → 规范化 ``release_input``（apps→harness）。

    Args:
        pack_id: 包 id 或路径。
        context: ``architecture`` / ``skill_files`` 等。
        packs_dir: 可选 pack 目录。
        selection: 可选 S1 选型块。

    Returns:
        ``(pack_result, normalized_release_input)``。
    """
    from core.harness.meta.skill_pack_v1 import (
        build_release_input_from_pack_result,
        run_skill_verification_pack,
    )

    result = run_skill_verification_pack(
        pack_id, context=context, packs_dir=packs_dir
    )
    raw_ri = build_release_input_from_pack_result(result, selection=selection)
    return result, normalize_release_input(raw_ri)


def run_s1_and_normalize_release_input(
    experiment_id: str,
    *,
    experiments_dir: Optional[Path] = None,
    verification: Optional[Dict[str, Any]] = None,
    contract_gates: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """一站式：跑 S1 同模架构实验 → 规范化 ``release_input``（apps→harness）。

    Args:
        experiment_id: 实验 id 或路径。
        experiments_dir: 可选目录。
        verification: 可选 V1 verification 块。
        contract_gates: 可选契约门。

    Returns:
        ``(s1_result, normalized_release_input)``。
    """
    from core.harness.meta.architecture_experiment_s1 import (
        build_release_input_selection_from_s1,
        run_architecture_experiment_s1,
    )

    result = run_architecture_experiment_s1(
        experiment_id, experiments_dir=experiments_dir
    )
    raw: Dict[str, Any] = {
        "selection": build_release_input_selection_from_s1(result),
        "honesty": {"accuracy_claim": False},
    }
    if isinstance(verification, dict) and verification:
        raw["verification"] = dict(verification)
    if isinstance(contract_gates, dict) and contract_gates:
        raw["contract_gates"] = dict(contract_gates)
    return result, normalize_release_input(raw)


def run_v2_and_normalize_release_input(
    *,
    context: Optional[Dict[str, Any]] = None,
    verification: Optional[Dict[str, Any]] = None,
    selection: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """一站式：跑 V2 契约健壮性 → 规范化 ``release_input``（apps→harness）。

    Args:
        context: ``architecture`` / ``skill_files`` / ``agent_app_raw``。
        verification: 可选 V1 verification。
        selection: 可选 S1 selection。

    Returns:
        ``(v2_result, normalized_release_input)``。
    """
    from core.harness.meta.contract_gates_v2 import (
        build_release_input_from_v2,
        run_contract_robustness_v2,
    )

    result = run_contract_robustness_v2(context=context)
    raw_ri = build_release_input_from_v2(
        result, verification=verification, selection=selection
    )
    return result, normalize_release_input(raw_ri)
