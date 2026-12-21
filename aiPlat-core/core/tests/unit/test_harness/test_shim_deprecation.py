"""Phase 2：shim 退役告警与登记表校验。"""

from __future__ import annotations

import subprocess
import sys
import warnings
from pathlib import Path

import pytest

from core.harness.shim_deprecation import (
    emit_shim_deprecation,
    _reset_shim_deprecation_for_tests,
    shim_deprecation_warn_enabled,
)


@pytest.fixture(autouse=True)
def _reset():
    _reset_shim_deprecation_for_tests()
    yield
    _reset_shim_deprecation_for_tests()


def test_warn_once(monkeypatch):
    monkeypatch.setenv("AIPLAT_SHIM_DEPRECATION_WARN", "1")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        emit_shim_deprecation("harness.test_shim", canonical="core.apps.x")
        emit_shim_deprecation("harness.test_shim", canonical="core.apps.x")
    deps = [w for w in caught if issubclass(w.category, DeprecationWarning)]
    assert len(deps) == 1
    assert "core.apps.x" in str(deps[0].message)


def test_warn_can_disable(monkeypatch):
    monkeypatch.setenv("AIPLAT_SHIM_DEPRECATION_WARN", "0")
    assert shim_deprecation_warn_enabled() is False
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        emit_shim_deprecation("harness.test_shim2", canonical="core.apps.y")
    assert not [w for w in caught if issubclass(w.category, DeprecationWarning)]


def test_check_shim_retire_registry_script():
    root = Path(__file__).resolve().parents[5]
    script = root / "scripts" / "check_shim_retire_registry.py"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS" in proc.stdout
