"""Harness S1：同模架构对照实验（选型输入）。

职责：加载实验 YAML；在同 model 下按「分数差 ≤ 噪声带 → 更简单架构」
选定 ``chosen_architecture``，产出 ``selection`` 供 ``release_input``。
非目标：不跑 live LLM；不实现第二发布执行器；不翻 accuracy_claim。

读序：``docs/architecture/plans/harness-release-input-vs-eval-phase-d.md``。
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("aiplat.architecture_experiment_s1")

# 越低越简单（合同枚举）
ARCHITECTURE_SIMPLICITY: Dict[str, int] = {
    "single_agent_skills": 0,
    "pipeline_heavy": 1,
    "mixed": 2,
    "multi": 3,
}

_ARCH_ALIASES = {
    "single": "single_agent_skills",
    "single_agent": "single_agent_skills",
    "agent": "single_agent_skills",
    "pipeline": "pipeline_heavy",
    "pipeline_heavy_with_skills": "pipeline_heavy",
    "multi_agent": "multi",
}


def default_experiments_dir() -> Path:
    """默认实验目录：``workspace_seeds/harness/experiments``。"""
    return (
        Path(__file__).resolve().parents[3]
        / "workspace_seeds"
        / "harness"
        / "experiments"
    )


def resolve_experiment_path(
    experiment_id: str, *, experiments_dir: Optional[Path] = None
) -> Path:
    """按 id 解析实验文件路径。

    Args:
        experiment_id: 实验 id 或文件路径。
        experiments_dir: 可选目录；可用 ``AIPLAT_S1_EXPERIMENTS_DIR`` 覆盖。
    """
    override = os.getenv("AIPLAT_S1_EXPERIMENTS_DIR", "").strip()
    root = (
        Path(override) if override else (experiments_dir or default_experiments_dir())
    )
    eid = str(experiment_id or "").strip()
    if not eid:
        raise ValueError("experiment_id_required")
    direct = Path(eid)
    if direct.is_file():
        return direct
    stem = eid
    for ext in (".yaml", ".yml", ".json", ""):
        if eid.endswith(ext) and ext:
            stem = eid[: -len(ext)]
            break
    for ext in (".yaml", ".yml", ".json"):
        candidate = root / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"s1_experiment_not_found:{eid}")


def normalize_architecture(raw: Any) -> str:
    """规范化架构枚举；未知 → ``mixed``。

    Args:
        raw: 架构名。
    """
    a = str(raw or "").strip().lower()
    if not a:
        return ""
    a = _ARCH_ALIASES.get(a, a)
    if a in ARCHITECTURE_SIMPLICITY:
        return a
    return "mixed"


def load_architecture_experiment(
    experiment_id: str, *, experiments_dir: Optional[Path] = None
) -> Dict[str, Any]:
    """加载并浅校验 S1 实验。

    Args:
        experiment_id: 实验 id 或路径。
        experiments_dir: 可选目录。

    Returns:
        含 ``experiment_id`` / ``candidates`` / ``noise_band`` 的 dict。
    """
    path = resolve_experiment_path(experiment_id, experiments_dir=experiments_dir)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        import json

        raw = json.loads(text)
    else:
        import yaml

        raw = yaml.safe_load(text) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"s1_experiment_not_object:{path}")
    eid = str(raw.get("experiment_id") or path.stem).strip()
    cands = raw.get("candidates")
    if not isinstance(cands, list) or not cands:
        raise ValueError(f"s1_candidates_required:{eid}")
    try:
        noise = float(raw.get("noise_band", 0.02))
    except (TypeError, ValueError):
        noise = 0.02
    if noise < 0:
        noise = 0.0
    model_id = str(raw.get("model_id") or raw.get("model") or "").strip()
    return {
        "experiment_id": eid,
        "description": str(raw.get("description") or "")[:500],
        "model_id": model_id,
        "noise_band": noise,
        "candidates": cands,
        "path": str(path),
    }


def _parse_candidate(row: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(row, dict):
        return None
    arch = normalize_architecture(row.get("architecture") or row.get("arch"))
    if not arch:
        return None
    try:
        score = float(row.get("score"))
    except (TypeError, ValueError):
        return None
    model = str(row.get("model_id") or row.get("model") or "").strip()
    return {"architecture": arch, "score": score, "model_id": model}


def choose_architecture_within_noise(
    candidates: List[Dict[str, Any]],
    *,
    noise_band: float,
) -> Dict[str, Any]:
    """在噪声带内选更简单架构。

    Args:
        candidates: 已规范化条目（architecture/score）。
        noise_band: 分数差阈值（含）。

    Returns:
        ``{chosen_architecture, simpler_wins_within_noise, top_score, ...}``。
    """
    if not candidates:
        return {
            "chosen_architecture": "",
            "simpler_wins_within_noise": False,
            "ok": False,
            "reason": "no_candidates",
        }
    ranked = sorted(candidates, key=lambda c: float(c["score"]), reverse=True)
    top = ranked[0]
    top_score = float(top["score"])
    band = max(0.0, float(noise_band))
    eligible = [c for c in ranked if float(c["score"]) >= top_score - band]
    # 同分/带内：按简单度升序，再按分数降序稳定
    eligible.sort(
        key=lambda c: (
            ARCHITECTURE_SIMPLICITY.get(c["architecture"], 99),
            -float(c["score"]),
        )
    )
    chosen = eligible[0]
    raw_winner = top["architecture"]
    simpler = chosen["architecture"] != raw_winner and (
        ARCHITECTURE_SIMPLICITY.get(chosen["architecture"], 99)
        < ARCHITECTURE_SIMPLICITY.get(raw_winner, 99)
    )
    # 若带内有多条且选了非最高分，或同最高分但更简单 — 标 simpler_wins
    within_noise = len(eligible) > 1
    simpler_wins = bool(simpler or (within_noise and chosen["architecture"] != raw_winner))
    if within_noise and chosen["architecture"] == raw_winner:
        # 最高分本身就是最简单：仍标 True（规则生效、未被迫选复杂）
        simpler_wins = True
    return {
        "ok": True,
        "chosen_architecture": chosen["architecture"],
        "simpler_wins_within_noise": simpler_wins,
        "top_score": top_score,
        "chosen_score": float(chosen["score"]),
        "noise_band": band,
        "eligible_count": len(eligible),
        "raw_winner_architecture": raw_winner,
    }


def run_architecture_experiment_s1(
    experiment_id: str,
    *,
    experiments_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """执行 S1 同模架构对照（确定性、离线）。

    Args:
        experiment_id: 实验 id 或路径。
        experiments_dir: 可选目录。

    Returns:
        ``{ok, experiment_id, selection fields, accuracy_claim=false}``。
    """
    exp = load_architecture_experiment(
        experiment_id, experiments_dir=experiments_dir
    )
    parsed: List[Dict[str, Any]] = []
    skipped = 0
    models: List[str] = []
    for row in exp["candidates"]:
        c = _parse_candidate(row)
        if c is None:
            skipped += 1
            continue
        if c["model_id"]:
            models.append(c["model_id"])
        parsed.append(c)

    model_id = str(exp.get("model_id") or "").strip()
    if models:
        uniq = sorted(set(models))
        if len(uniq) > 1:
            return {
                "ok": False,
                "experiment_id": exp["experiment_id"],
                "reason": f"model_mismatch:{','.join(uniq)}",
                "accuracy_claim": False,
            }
        if not model_id:
            model_id = uniq[0]
        elif model_id != uniq[0]:
            return {
                "ok": False,
                "experiment_id": exp["experiment_id"],
                "reason": f"model_mismatch:{model_id},{uniq[0]}",
                "accuracy_claim": False,
            }

    decision = choose_architecture_within_noise(
        parsed, noise_band=float(exp["noise_band"])
    )
    out: Dict[str, Any] = {
        "ok": bool(decision.get("ok")),
        "experiment_id": exp["experiment_id"],
        "model_id": model_id,
        "noise_band": float(exp["noise_band"]),
        "candidate_count": len(parsed),
        "skipped_candidates": skipped,
        "chosen_architecture": str(decision.get("chosen_architecture") or ""),
        "simpler_wins_within_noise": bool(
            decision.get("simpler_wins_within_noise")
        ),
        "decision": decision,
        "accuracy_claim": False,
        "experiment_path": exp.get("path"),
    }
    if not out["ok"]:
        out["reason"] = str(decision.get("reason") or "choose_failed")
    return out


def build_release_input_selection_from_s1(
    s1_result: Dict[str, Any],
) -> Dict[str, Any]:
    """把 S1 结果压成 ``release_input.selection`` 块。

    Args:
        s1_result: ``run_architecture_experiment_s1`` 返回值。
    """
    return {
        "experiment_id": str(s1_result.get("experiment_id") or "").strip(),
        "chosen_architecture": str(s1_result.get("chosen_architecture") or "").strip(),
        "simpler_wins_within_noise": bool(
            s1_result.get("simpler_wins_within_noise")
        ),
    }


