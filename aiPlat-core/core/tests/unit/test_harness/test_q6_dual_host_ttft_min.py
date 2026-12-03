"""Q6-dual-host-ttft-min：两 host 对同 session 写 APM，可对照。"""

from __future__ import annotations

import json
from pathlib import Path


def test_dual_host_ttft_apm_compare(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setenv("AIPLAT_EXEC_FIXTURE", "remote_stub")
    from infra.exec import reset_exec_manager_for_tests
    from core.api.core_facade import list_ttft_host_apm
    from core.harness.execution import exec_adapter as ea

    ea._clear_session_markers()
    reset_exec_manager_for_tests()
    sid = "sess_ttft_dual"

    monkeypatch.setenv("AIPLAT_HOST_ID", "host-a")
    ea.mark_session_first_token(sid)
    ea.ensure_exec_handle(sid, backend="remote_stub", reason="ttft_a")
    a = ea.session_ttft_markers(sid)
    assert a.get("host_id") == "host-a"
    assert a.get("apm") is True
    assert Path(a["apm_path"]).is_file()

    monkeypatch.setenv("AIPLAT_HOST_ID", "host-b")
    # 新 host：清 marker + reset manager，模拟另一 brain 进程
    ea._session_markers.pop(sid, None)
    reset_exec_manager_for_tests()
    ea.mark_session_first_token(sid)
    ea.ensure_exec_handle(sid, backend="remote_stub", reason="ttft_b")
    b = ea.session_ttft_markers(sid)
    assert b.get("host_id") == "host-b"

    rows = list_ttft_host_apm(sid)
    hosts = {r["host_id"] for r in rows}
    assert "host-a" in hosts and "host-b" in hosts
    for r in rows:
        last = r.get("last") or {}
        assert last.get("kind") == "session_ttft" or last.get("first_token_at") is not None
        assert last.get("host_id") in {"host-a", "host-b"}
        # remote_stub 路径应可标 is_remote（若 fixture 支持）
        assert Path(r["apm_path"]).is_file()
        lines = [
            json.loads(x)
            for x in Path(r["apm_path"]).read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        assert lines
