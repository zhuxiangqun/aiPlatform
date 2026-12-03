"""Q3-f1-unlisted-gate-min：F1 余量 unlisted_hits 必须为 0（非整季退出）。"""

from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_check_f1():
    here = Path(__file__).resolve()
    path = None
    for parent in here.parents:
        candidate = parent / "scripts" / "check_f1_harness_residual.py"
        if candidate.is_file():
            path = candidate
            break
    assert path is not None, "scripts/check_f1_harness_residual.py not found"
    spec = importlib.util.spec_from_file_location("check_f1_harness_residual", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_f1_unlisted_hits_zero():
    mod = _load_check_f1()
    data = mod._load_yaml(mod.YAML_PATH)
    packages = mod._top_level_packages(mod.HARNESS)
    report = mod.measure(data, packages)
    assert report["counts"]["unlisted_hits"] == 0
    assert report["unlisted_hits"] == []
    # 非整季：仅确认计量可跑通
    assert report.get("season_day") is not None
    assert int(report["season_day"]) < int(report.get("season_days") or 90)
