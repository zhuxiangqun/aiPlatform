"""行为教训最小对照验证（EV20 / P-prog-2）。

将 ``behavior-validate-template`` 个案经 EvaluatePort 复跑，产出可交给
``record_verification`` 的 ``outcome``。不改写 SKILL.md；不宣称 certified。
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger("aiplat.digital_human.behavior_validate")

EvaluateFn = Callable[..., Dict[str, Any]]


def _default_evaluate(*, candidate: Dict[str, Any], partition: str = "validate") -> Dict[str, Any]:
    """默认走假宿主 EvaluatePort（夹具；非第二宿主认证）。"""
    from core.harness.evo_compute.stub_host import stub_evaluate_port

    return stub_evaluate_port(candidate=candidate, partition=partition)


def _as_candidate(arm: Dict[str, Any], *, case_id: str, arm_name: str) -> Dict[str, Any]:
    """control/treatment → EvaluatePort candidate。"""
    fixture = arm.get("command_or_fixture")
    genes: Dict[str, Any] = {}
    if isinstance(fixture, dict):
        genes = dict(fixture.get("genes") or fixture)
    elif isinstance(fixture, str) and fixture.strip():
        genes = {"fixture_id": fixture.strip()}
    return {
        "candidate_id": f"bv-{case_id}-{arm_name}",
        "genes": genes,
        "meta": {
            "behavior_validate": True,
            "arm": arm_name,
            "description": str(arm.get("description") or "")[:200],
        },
    }


def _arm_pass(arm: Dict[str, Any], result: Dict[str, Any]) -> bool:
    """按 expect 判定 arm 是否达标。"""
    expect = str(arm.get("expect") or "pass").strip().lower()
    ok = bool(result.get("ok"))
    if expect in ("pass", "ok", "success"):
        return ok
    if expect in ("fail", "error"):
        return not ok
    if expect == "metric":
        fitness = result.get("fitness") if isinstance(result.get("fitness"), dict) else {}
        actual = arm.get("actual")
        if actual is None:
            # 无显式阈值时：夹具 ok + quality≥0 即过
            return ok and float(fitness.get("quality") or 0) >= 0.0
        try:
            return ok and float(fitness.get("quality") or 0) >= float(actual)
        except (TypeError, ValueError):
            return False
    return ok


def run_behavior_validate_case(
    case: Dict[str, Any],
    *,
    evaluate_fn: Optional[EvaluateFn] = None,
    partition: str = "validate",
) -> Dict[str, Any]:
    """跑单条对照验证个案（control vs treatment）。

    Args:
        case: 对齐 ``behavior-validate-template.md`` 的字典。
        evaluate_fn: EvaluatePort.evaluate 兼容可调用；默认 stub。
        partition: 评估分区（禁止 holdout 作搜索臂）。

    Returns:
        含 ``outcome``（success|fail）、两端结果与诚实锁；不写生产、不改 SKILL.md。
    """
    if not isinstance(case, dict):
        return {
            "ok": False,
            "error": "invalid_case",
            "outcome": "fail",
            "e5_claimed": False,
            "certified": False,
            "skill_md_auto_write": False,
        }
    lesson_id = str(case.get("behavior_lesson_id") or case.get("rule_id") or "").strip()
    case_id = str(case.get("case_id") or "").strip()
    if not lesson_id or not case_id:
        return {
            "ok": False,
            "error": "missing_behavior_lesson_id_or_case_id",
            "outcome": "fail",
            "behavior_lesson_id": lesson_id,
            "case_id": case_id,
            "e5_claimed": False,
            "certified": False,
            "skill_md_auto_write": False,
        }
    control = case.get("control") if isinstance(case.get("control"), dict) else {}
    treatment = case.get("treatment") if isinstance(case.get("treatment"), dict) else {}
    if not control or not treatment:
        return {
            "ok": False,
            "error": "missing_control_or_treatment",
            "outcome": "fail",
            "behavior_lesson_id": lesson_id,
            "case_id": case_id,
            "e5_claimed": False,
            "certified": False,
            "skill_md_auto_write": False,
        }

    ev = evaluate_fn or _default_evaluate
    ctrl_cand = _as_candidate(control, case_id=case_id, arm_name="control")
    treat_cand = _as_candidate(treatment, case_id=case_id, arm_name="treatment")
    try:
        ctrl_res = ev(candidate=ctrl_cand, partition=partition)
    except Exception as e:
        logger.debug("control evaluate failed", exc_info=True)
        ctrl_res = {"ok": False, "error": str(e)[:160]}
    try:
        treat_res = ev(candidate=treat_cand, partition=partition)
    except Exception as e:
        logger.debug("treatment evaluate failed", exc_info=True)
        treat_res = {"ok": False, "error": str(e)[:160]}

    ctrl_ok = _arm_pass(control, ctrl_res if isinstance(ctrl_res, dict) else {})
    treat_ok = _arm_pass(treatment, treat_res if isinstance(treat_res, dict) else {})
    # 对照成功：基线符合 expect，且处理臂符合 expect（排除单臂碰巧）
    success = bool(ctrl_ok and treat_ok)
    outcome = "success" if success else "fail"
    return {
        "ok": True,
        "behavior_lesson_id": lesson_id,
        "case_id": case_id,
        "hypothesis": str(case.get("hypothesis") or "")[:240],
        "outcome": outcome,
        "control": {
            "passed": ctrl_ok,
            "expect": control.get("expect"),
            "result": ctrl_res,
        },
        "treatment": {
            "passed": treat_ok,
            "expect": treatment.get("expect"),
            "result": treat_res,
        },
        "confounders_ruled_out": list(case.get("confounders_ruled_out") or []),
        "limitations": list(case.get("limitations") or []),
        "next_check": str(case.get("next_check") or ""),
        "record_verification": {
            "rule_id": lesson_id,
            "case_id": case_id,
            "outcome": outcome,
        },
        "skill_md_auto_write": False,
        "production_write": False,
        "e5_claimed": False,
        "certified": False,
        "ev20": True,
        "note": "fixture EvaluatePort rerun; feed record_verification; not certified",
    }


def load_behavior_validate_case(path: str | Path) -> Dict[str, Any]:
    """从 YAML/JSON 文件加载对照个案。

    Args:
        path: 个案文件路径。

    Returns:
        个案字典；失败时带 ``error``。
    """
    p = Path(path)
    if not p.is_file():
        return {"error": "file_not_found", "path": str(p)}
    text = p.read_text(encoding="utf-8")
    suffix = p.suffix.lower()
    try:
        if suffix in (".yaml", ".yml"):
            try:
                import yaml  # type: ignore
            except ImportError:
                # 无 PyYAML 时：仅支持极简 JSON 兼容子集失败则报错
                return {"error": "yaml_unavailable", "path": str(p)}
            data = yaml.safe_load(text)
        else:
            import json

            data = json.loads(text)
    except Exception as e:
        return {"error": str(e)[:160], "path": str(p)}
    if not isinstance(data, dict):
        return {"error": "case_not_mapping", "path": str(p)}
    return data


def run_behavior_validate_file(
    path: str | Path,
    *,
    evaluate_fn: Optional[EvaluateFn] = None,
    partition: str = "validate",
) -> Dict[str, Any]:
    """加载文件并跑对照验证。

    Args:
        path: YAML/JSON 个案路径。
        evaluate_fn: 可选 EvaluatePort。
        partition: 评估分区。

    Returns:
        ``run_behavior_validate_case`` 结果；加载失败时 outcome=fail。
    """
    case = load_behavior_validate_case(path)
    if case.get("error"):
        return {
            "ok": False,
            "error": case.get("error"),
            "path": str(path),
            "outcome": "fail",
            "e5_claimed": False,
            "certified": False,
            "skill_md_auto_write": False,
        }
    out = run_behavior_validate_case(case, evaluate_fn=evaluate_fn, partition=partition)
    out["path"] = str(path)
    return out
