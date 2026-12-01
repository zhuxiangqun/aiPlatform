"""Q6：生产 depth 须 FORBID_LEGACY；get_exec_driver 发 DeprecationWarning。"""

from __future__ import annotations

import warnings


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


def test_get_exec_driver_deprecation_warning(monkeypatch):
    import core.apps.exec_drivers.registry as reg

    monkeypatch.setattr(reg, "_LEGACY_WARNED", False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        drv = reg.get_exec_driver("local")
        assert drv is not None
        assert any(issubclass(w.category, DeprecationWarning) for w in caught)
