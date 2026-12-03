"""Q6-TTFT-apm-min：mark_session_first_token 写 APM JSONL。"""

from __future__ import annotations

import json
from pathlib import Path


def test_ttft_apm_jsonl_emitted(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    from core.harness.execution import exec_adapter as ea

    ea._clear_session_markers()
    sid = "sess_ttft_apm"
    ea.mark_session_first_token(sid)
    markers = ea.session_ttft_markers(sid)
    assert markers.get("apm") is True
    apm = Path(markers["apm_path"])
    assert apm.is_file()
    lines = [json.loads(x) for x in apm.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert lines
    assert lines[-1].get("kind") == "session_ttft"
    assert lines[-1].get("session_id") == sid
    assert lines[-1].get("first_token_at") is not None
