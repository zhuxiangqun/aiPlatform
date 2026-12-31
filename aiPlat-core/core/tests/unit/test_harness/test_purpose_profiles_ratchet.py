"""NORM-MODEL-002 B0：purpose_profiles ratchet 与代码别名一致。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "aiPlat-core") not in sys.path:
    sys.path.insert(0, str(ROOT / "aiPlat-core"))

from scripts.check_purpose_profiles_ratchet import check, collect_live_keys  # noqa: E402


def test_live_keys_include_canonical_purposes():
    keys = collect_live_keys()
    assert "code_gen" in keys
    assert "chat" in keys


def test_ratchet_warning_mode_exits_zero_on_clean_baseline():
    """基线覆盖现状时 check() 返回 0。"""
    assert check(strict=False) == 0


def test_factory_alias_table_matches_generation_protocol():
    from core.harness.execution.generation_protocol import _PURPOSE_ALIAS

    assert _PURPOSE_ALIAS["factory_codegen"] == "code_gen"
    assert _PURPOSE_ALIAS["factory_digest"] == "clarify"
    assert _PURPOSE_ALIAS["agent_creation"] == "agent"
