"""Harness 禁止 Path0 Skill 实名字面量 — 防回归（与 §98f lifecycle gates 同源）。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[4]
_SCRIPT = _ROOT / "scripts" / "check_capability_asset_lifecycle_gates.py"


def _load_gates():
    spec = importlib.util.spec_from_file_location(
        "check_capability_asset_lifecycle_gates", _SCRIPT
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.skipif(not _SCRIPT.is_file(), reason="lifecycle gates script missing")
def test_no_path0_skill_literals_in_harness():
    """代码字符串不得出现 Path0 canonical Skill 实名。"""
    mod = _load_gates()
    violations = mod._check_no_path0_skill_literals_in_harness()
    assert not violations, (
        "Harness 出现 Path0 Skill 实名字面量或退役 SSOT 符号。\n"
        "改用 default_platform_skill_for_role / platform_media_skills_for_role；\n"
        "策略进 asset_boundary_rules.yaml factory_skill_policy。\n"
        + "\n".join(violations[:20])
    )


@pytest.mark.skipif(not _SCRIPT.is_file(), reason="lifecycle gates script missing")
def test_factory_skill_policy_wiring_present():
    """YAML + Path0 roles + sanitize 接线必须在。"""
    mod = _load_gates()
    violations = mod._check_factory_skill_policy_wiring()
    assert not violations, "\n".join(violations[:20])


@pytest.mark.skipif(not _SCRIPT.is_file(), reason="lifecycle gates script missing")
def test_media_pack_true_test_ssot_not_leaked_to_platform_enrich():
    """媒体 role/ac_ref/口语针须在 media_pack_true_test，禁回落 true_test_*。"""
    mod = _load_gates()
    violations = mod._check_media_pack_true_test_ssot()
    assert not violations, "\n".join(violations[:20])


@pytest.mark.skipif(not _SCRIPT.is_file(), reason="lifecycle gates script missing")
def test_media_pack_true_test_ssot():
    """媒体测真词表须在 media_pack_true_test，禁回落到平台 true_test_*。"""
    mod = _load_gates()
    violations = mod._check_media_pack_true_test_ssot()
    assert not violations, "\n".join(violations[:20])


@pytest.mark.skipif(not (_ROOT / "aiPlat-core").is_dir() and not (_ROOT / "core").is_dir(), reason="core root missing")
def test_harness_no_app_named_tmp_fixtures():
    """Harness 禁止 /tmp/<product_app>/ fixture 硬编码（用 s3://media/… 别名）。"""
    harness = _ROOT / "aiPlat-core" / "core" / "harness"
    if not harness.is_dir():
        harness = _ROOT / "core" / "harness"
    bad = []
    for path in harness.rglob("*.py"):
        if "test_" in path.name:
            continue
        try:
            src = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for i, line in enumerate(src.splitlines(), 1):
            if "/tmp/videosense" in line or "/tmp/videos/" in line:
                bad.append(f"{path.relative_to(_ROOT)}:{i}:{line.strip()[:100]}")
    assert not bad, "app-named tmp fixtures in harness:\n" + "\n".join(bad[:20])
