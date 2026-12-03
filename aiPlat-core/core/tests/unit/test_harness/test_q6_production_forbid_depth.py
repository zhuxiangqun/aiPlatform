"""Q6：生产 depth 须 FORBID_LEGACY；legacy drivers 已删除。"""

from __future__ import annotations

import importlib.util


def test_production_depth_requires_forbid_legacy(monkeypatch):
    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_VIA_INFRA", raising=False)

    from core.harness.observability.production_depth import build_production_depth_report

    report = build_production_depth_report()
    row = next(c for c in report["checks"] if c.get("id") == "exec_via_infra")
    assert row["status"] in {"warn", "fail"}

    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    report2 = build_production_depth_report()
    row2 = next(c for c in report2["checks"] if c.get("id") == "exec_via_infra")
    assert row2["status"] == "pass"


def test_legacy_exec_drivers_module_absent():
    try:
        assert importlib.util.find_spec("core.apps.exec_drivers.registry") is None
    except ModuleNotFoundError:
        pass
