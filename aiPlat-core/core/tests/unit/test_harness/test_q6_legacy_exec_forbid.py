"""Q6-legacy-exec-forbid：FORBID 时不得静默退回 ExecDriver。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_forbid_legacy_exec_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.apps.tools.code import CodeExecutionTool

    reset_exec_manager_for_tests()

    def _boom(*_a, **_k):
        raise RuntimeError("infra down")

    monkeypatch.setattr(
        "core.harness.execution.exec_adapter.ensure_exec_handle",
        _boom,
    )
    tool = CodeExecutionTool()
    res = await tool.execute({"code": "print(1)", "language": "python", "timeout": 1000})
    assert res.success is False
    meta = res.metadata or {}
    assert meta.get("legacy_forbidden") is True or meta.get("legacy_removed") is True
    err = str(res.error or "").lower()
    assert "forbidden" in err or "legacy" in err or "infra exec required" in err


@pytest.mark.asyncio
async def test_forbid_legacy_exec_infra_ok(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_FORBID_LEGACY_EXEC", "1")
    monkeypatch.setenv("AIPLAT_EXEC_BACKEND", "remote_stub")
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from infra.exec import reset_exec_manager_for_tests
    from core.apps.tools.code import CodeExecutionTool

    reset_exec_manager_for_tests()
    tool = CodeExecutionTool()
    res = await tool.execute(
        {
            "code": "print('ok')",
            "language": "python",
            "timeout": 5000,
            "_session_id": "sess_forbid_ok",
        }
    )
    assert (res.metadata or {}).get("via") == "infra.exec"
