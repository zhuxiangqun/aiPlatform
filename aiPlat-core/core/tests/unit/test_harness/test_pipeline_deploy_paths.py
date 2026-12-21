"""Phase 2：pipeline_deploy_paths / pipeline_registry / pipeline_event_bus。"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from core.harness.execution.pipeline_deploy_paths import (
    resolve_agent_app_deploy_path,
    safe_join,
)
from core.harness.execution.pipeline_event_bus import (
    PipelineEventHub,
    get_event_bus,
    write_pipeline_event,
)
from core.harness.execution.pipeline_registry import (
    _clear_running_pipelines_for_tests,
    get_running_pipeline,
    register_pipeline,
    unregister_pipeline,
)


def test_safe_join_rejects_traversal():
    base = tempfile.mkdtemp(prefix="deploy_safe_")
    with pytest.raises(ValueError, match="path_traversal"):
        safe_join(base, "../evil.py")
    joined = safe_join(base, "src/ok.py")
    assert joined.startswith(str(Path(base).resolve()))


def test_resolve_agent_app_under_home(monkeypatch, tmp_path):
    home = tmp_path / "aiplat"
    home.mkdir()
    (home / "apps" / "demo").mkdir(parents=True)
    import core.harness.execution.pipeline_deploy_paths as deploy

    monkeypatch.setattr(deploy, "get_aiplat_home", lambda: str(home))
    # 用 apps/{app}/… 相对约定（~/ 会 expanduser 到真实 HOME，不宜在单测里绑死）
    full = resolve_agent_app_deploy_path(str(tmp_path), "apps/demo/main.py")
    assert full == str((home / "apps" / "demo" / "main.py").resolve())


def test_pipeline_registry_roundtrip():
    _clear_running_pipelines_for_tests()
    eng = object()
    register_pipeline("p1", eng)
    assert get_running_pipeline("p1") is eng
    unregister_pipeline("p1")
    assert get_running_pipeline("p1") is None
    _clear_running_pipelines_for_tests()


def test_orchestrate_mixin_binds_register_pipeline():
    """Phase2 回归：run() 用 register_pipeline，不得靠 bind 漏注入。"""
    import core.harness.execution.pipeline_orchestrate as orch

    assert callable(orch.register_pipeline)
    assert callable(orch.unregister_pipeline)
    assert orch.register_pipeline is register_pipeline



def test_event_bus_emit_calls_listener(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_PLATFORM_DB_PATH", str(tmp_path / "missing.sqlite3"))
    # re-bind module path used by write
    import core.harness.execution.pipeline_event_bus as bus

    monkeypatch.setattr(bus, "PLATFORM_DB_PATH", str(tmp_path / "missing.sqlite3"))
    monkeypatch.setattr(bus, "_pipeline_events_table_missing", False)
    seen = []
    b = PipelineEventHub()
    b.on(lambda pid, et, data: seen.append((pid, et)))
    b.emit("run1", "stage_done", {"node_id": "n1", "elapsed": 0.1})
    assert seen == [("run1", "stage_done")]
    assert get_event_bus() is not None
    # missing table should not raise
    write_pipeline_event("r", "t", "n", "{}", 0.0, "")
