"""Harness V1：Skill 系统验证包执行器（点名 / 隐式 / 负例）。

职责：加载 YAML/JSON pack；对 architecture + skill 文件集做确定性检查；
产出 ``pack_pass`` / ``skill_pack_id`` 与契约门，供 ``release_input`` 消费。
非目标：不跑 live LLM / ``sys_skill_call``；不实现第二发布执行器；不翻 accuracy_claim。

读序：``docs/architecture/plans/harness-release-input-vs-eval-phase-d.md``。
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger("aiplat.skill_pack_v1")

CASE_KINDS = frozenset({"named", "implicit", "negative"})


def default_packs_dir() -> Path:
    """默认 pack 目录：仓内 ``workspace_seeds/harness/skill_packs``。"""
    return (
        Path(__file__).resolve().parents[3]
        / "workspace_seeds"
        / "harness"
        / "skill_packs"
    )


def resolve_pack_path(pack_id: str, *, packs_dir: Optional[Path] = None) -> Path:
    """按 id 解析 pack 文件路径（``.yaml`` / ``.yml`` / ``.json``）。

    Args:
        pack_id: 包 id（可含或不含扩展名）。
        packs_dir: 可选目录；默认 ``default_packs_dir()``，可用
            ``AIPLAT_SKILL_PACKS_DIR`` 覆盖。
    """
    override = os.getenv("AIPLAT_SKILL_PACKS_DIR", "").strip()
    root = Path(override) if override else (packs_dir or default_packs_dir())
    pid = str(pack_id or "").strip()
    if not pid:
        raise ValueError("skill_pack_id_required")
    # 已给绝对/相对文件路径
    direct = Path(pid)
    if direct.is_file():
        return direct
    stem = pid
    for ext in (".yaml", ".yml", ".json", ""):
        if pid.endswith(ext) and ext:
            stem = pid[: -len(ext)]
            break
    for ext in (".yaml", ".yml", ".json"):
        candidate = root / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"skill_pack_not_found:{pid}")


def load_skill_pack(
    pack_id: str, *, packs_dir: Optional[Path] = None
) -> Dict[str, Any]:
    """加载并浅校验 pack。

    Args:
        pack_id: 包 id 或文件路径。
        packs_dir: 可选目录。

    Returns:
        含 ``pack_id`` / ``cases`` 的 dict。
    """
    path = resolve_pack_path(pack_id, packs_dir=packs_dir)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        raw = json.loads(text)
    else:
        import yaml

        raw = yaml.safe_load(text) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"skill_pack_not_object:{path}")
    pid = str(raw.get("pack_id") or path.stem).strip()
    cases = raw.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"skill_pack_cases_required:{pid}")
    return {
        "pack_id": pid,
        "description": str(raw.get("description") or "")[:500],
        "cases": cases,
        "path": str(path),
    }


def extract_skill_files_from_agent_app(raw: str) -> Set[str]:
    """从 agent_app 多 FILE 产物文本提取 ``skills/<name>/SKILL.md`` stem。

    Args:
        raw: 多 FILE 产物文本。
    """
    out: Set[str] = set()
    for m in re.finditer(r"skills/([^/\s]+)/SKILL\.md", str(raw or ""), re.I):
        stem = str(m.group(1) or "").strip()
        if stem:
            out.add(stem)
    return out


def _skill_set_from_context(ctx: Dict[str, Any]) -> Set[str]:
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


def _architecture_from_context(ctx: Dict[str, Any]) -> Dict[str, Any]:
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
            logger.debug("skill_pack_v1: architecture_raw not JSON: %s", e)
    return {}


def _routing_keys(arch: Dict[str, Any]) -> Set[str]:
    routing = arch.get("skill_routing")
    if not isinstance(routing, dict):
        return set()
    return {str(k).strip() for k in routing.keys() if str(k).strip()}


def _run_case(
    case: Dict[str, Any],
    *,
    skill_files: Set[str],
    arch: Dict[str, Any],
) -> Dict[str, Any]:
    cid = str(case.get("id") or case.get("case_id") or "").strip() or "unnamed"
    kind = str(case.get("kind") or "").strip().lower()
    skill = str(case.get("skill") or case.get("skill_name") or "").strip()
    expect = str(case.get("expect") or "").strip().lower()
    detail: Dict[str, Any] = {"id": cid, "kind": kind, "skill": skill, "expect": expect}

    if kind not in CASE_KINDS:
        detail["ok"] = False
        detail["reason"] = f"kind_invalid:{kind or '(empty)'}"
        return detail

    if kind == "named":
        # 点名：指定 skill 必须有 SKILL.md（或显式 expect=absent）
        want_present = expect in ("", "present", "exists", "true", "1")
        present = skill in skill_files if skill else False
        if not skill:
            detail["ok"] = False
            detail["reason"] = "named_skill_required"
        elif want_present:
            detail["ok"] = present
            detail["reason"] = "ok" if present else "skill_file_missing"
        else:
            detail["ok"] = not present
            detail["reason"] = "ok" if not present else "skill_file_unexpected"
        return detail

    if kind == "implicit":
        # 隐式：skill_routing 每个键有文件；或要求 harness_intent 存在
        if expect in ("harness_intent", "harness_intent_present"):
            present = isinstance(arch.get("harness_intent"), dict) and bool(
                arch.get("harness_intent")
            )
            detail["ok"] = present
            detail["reason"] = "ok" if present else "harness_intent_missing"
            return detail
        # 默认：routing_files
        keys = _routing_keys(arch)
        missing = sorted(k for k in keys if k not in skill_files)
        detail["routing_keys"] = sorted(keys)
        detail["missing"] = missing
        detail["ok"] = not missing
        detail["reason"] = "ok" if not missing else "routing_skill_files_missing"
        return detail

    # negative：负例 — skill 不得出现在 files/routing；或 expect=empty_catalog 禁止空 catalog 冒充
    if expect in ("empty_catalog", "no_empty_catalog"):
        catalog = arch.get("skills")
        # 空 list / 空 dict 视为非法占位
        empty = catalog in (None, [], {}, "")
        detail["ok"] = not empty
        detail["reason"] = "ok" if not empty else "empty_skills_catalog"
        return detail
    if not skill:
        detail["ok"] = False
        detail["reason"] = "negative_skill_required"
        return detail
    in_files = skill in skill_files
    in_routing = skill in _routing_keys(arch)
    present = in_files or in_routing
    detail["ok"] = not present
    detail["reason"] = "ok" if not present else "negative_skill_present"
    return detail


def run_skill_verification_pack(
    pack_id: str,
    *,
    context: Optional[Dict[str, Any]] = None,
    packs_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """执行 V1 Skill 验证包（确定性、离线）。

    Args:
        pack_id: 包 id 或路径。
        context: ``architecture`` / ``skill_files`` / ``agent_app_raw`` 等。
        packs_dir: 可选 pack 目录。

    Returns:
        ``{ok, pack_pass, skill_pack_id, cases, contract_gates, accuracy_claim}``。
    """
    ctx = context if isinstance(context, dict) else {}
    pack = load_skill_pack(pack_id, packs_dir=packs_dir)
    skill_files = _skill_set_from_context(ctx)
    arch = _architecture_from_context(ctx)

    case_results: List[Dict[str, Any]] = []
    for row in pack["cases"]:
        if not isinstance(row, dict):
            case_results.append(
                {"id": "invalid", "ok": False, "reason": "case_not_object"}
            )
            continue
        case_results.append(
            _run_case(row, skill_files=skill_files, arch=arch)
        )

    failed = [c for c in case_results if not c.get("ok")]
    pack_pass = len(failed) == 0
    routing_keys = _routing_keys(arch)
    skill_routing_has_files = (
        bool(routing_keys) and all(k in skill_files for k in routing_keys)
        if routing_keys
        else None
    )
    harness_intent_present = (
        True
        if isinstance(arch.get("harness_intent"), dict) and arch.get("harness_intent")
        else (False if arch else None)
    )

    out: Dict[str, Any] = {
        "ok": True,
        "skill_pack_id": pack["pack_id"],
        "pack_pass": pack_pass,
        "cases": case_results,
        "failed_count": len(failed),
        "skill_files": sorted(skill_files),
        "contract_gates": {
            "skill_routing_has_files": skill_routing_has_files,
            "harness_intent_present": harness_intent_present,
        },
        "accuracy_claim": False,
        "pack_path": pack.get("path"),
    }
    if not pack_pass:
        out["ok"] = True  # 执行器本身成功；验证未过
        out["failed_case_ids"] = [str(c.get("id")) for c in failed]
    return out


def build_release_input_from_pack_result(
    pack_result: Dict[str, Any],
    *,
    selection: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """把 V1 pack 结果压成 ``release_input``（再经 ``normalize_release_input``）。

    Args:
        pack_result: ``run_skill_verification_pack`` 返回值。
        selection: 可选选型块（S1）；本切片可不填。

    Returns:
        可直接交给 ``normalize_release_input`` 的 dict。
    """
    gates = (
        pack_result.get("contract_gates")
        if isinstance(pack_result.get("contract_gates"), dict)
        else {}
    )
    out: Dict[str, Any] = {
        "verification": {
            "skill_pack_id": str(pack_result.get("skill_pack_id") or "").strip(),
            "pack_pass": bool(pack_result.get("pack_pass")),
        },
        "contract_gates": {
            "skill_routing_has_files": gates.get("skill_routing_has_files"),
            "harness_intent_present": gates.get("harness_intent_present"),
        },
        "honesty": {"accuracy_claim": False},
    }
    if isinstance(selection, dict) and selection:
        out["selection"] = dict(selection)
    return out


