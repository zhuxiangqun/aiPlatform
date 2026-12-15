"""合规预设 SSOT：core skill JSON 与 frontend 镜像须一致。"""
from __future__ import annotations

import json
from pathlib import Path

from core.engine.skills.srs_delivery_review.bootstrap import load_compliance_presets


def _repo_root() -> Path:
    # .../aiPlat-core/core/tests/unit/test_harness/test_fde/this.py
    # parents[6] = workspace root
    return Path(__file__).resolve().parents[6]


def test_load_compliance_presets_from_ssot():
    presets = load_compliance_presets()
    assert "数据不出境" in presets
    assert "GDPR" in presets
    assert len(presets) >= 3


def test_frontend_mirror_matches_core_ssot():
    root = _repo_root()
    core = (
        root
        / "aiPlat-core/core/engine/skills/srs_delivery_review/compliance_presets.json"
    )
    fe = (
        root
        / "aiPlat-management/frontend/src/pages/Diagnostics/compliancePresets.json"
    )
    assert core.is_file(), f"missing {core}"
    assert fe.is_file(), f"missing {fe}"
    a = json.loads(core.read_text(encoding="utf-8"))
    b = json.loads(fe.read_text(encoding="utf-8"))
    assert a.get("presets") == b.get("presets")
    assert a.get("canonical_hints") == b.get("canonical_hints")
