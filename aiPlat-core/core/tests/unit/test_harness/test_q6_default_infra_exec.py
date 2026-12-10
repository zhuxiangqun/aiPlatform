"""Q6/default-path：未设 FORBID/VIA 时 code tool 仍默认走 infra.exec。"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_code_tool_defaults_to_infra_without_forbid(monkeypatch, tmp_path):
    """无 FORBID / VIA / BACKEND 时也必须 via=infra.exec。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_ALLOW_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_VIA_INFRA", raising=False)
    monkeypatch.delenv("AIPLAT_EXEC_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)
    monkeypatch.setenv("AIPLAT_EXEC_FIXTURE", "remote_stub")

    from infra.exec import reset_exec_manager_for_tests
    from core.apps.tools.code import CodeExecutionTool

    reset_exec_manager_for_tests()
    tool = CodeExecutionTool()
    res = await tool.execute(
        {
            "code": "print('default')",
            "language": "python",
            "timeout": 5000,
            "_session_id": "sess_default_infra",
        }
    )
    assert (res.metadata or {}).get("via") == "infra.exec"


@pytest.mark.asyncio
async def test_code_tool_infra_fail_closed_without_allow(monkeypatch, tmp_path):
    """infra 失败且未 ALLOW → 失败关闭，不进 legacy。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.delenv("AIPLAT_FORBID_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_ALLOW_LEGACY_EXEC", raising=False)
    monkeypatch.delenv("AIPLAT_PROFILE", raising=False)

    from core.apps.tools.code import CodeExecutionTool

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
    # legacy exec_drivers 已移除：legacy_removed / legacy_forbidden 均可表示 fail-closed
    assert meta.get("legacy_forbidden") is True or meta.get("legacy_removed") is True
    err = str(res.error or "").lower()
    assert "forbidden" in err or "legacy" in err or "infra exec required" in err
