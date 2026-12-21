"""ContentRouter：json/code/prose 分流压缩 + CCR。"""

from __future__ import annotations

import json

from core.harness.execution.content_router import (
    crush_by_kind,
    detect_content_kind,
    route_and_externalize,
)
from core.harness.execution.traceable_compact import retrieve_compacted


def test_detect_kinds():
    assert detect_content_kind(json.dumps({"a": 1, "b": list(range(20))})) == "json"
    assert detect_content_kind("def foo():\n    return 1\nclass Bar:\n    pass\n") == "code"
    assert detect_content_kind("用户偏好深色主题，默认中文回复。") == "prose"


def test_crush_json_shortens_arrays():
    payload = {"items": [{"id": i, "blob": "x" * 500} for i in range(30)]}
    text = json.dumps(payload)
    crushed, kind = crush_by_kind(text)
    assert kind == "json"
    assert len(crushed) < len(text)
    assert "items" in crushed


def test_route_externalizes_and_retrieves(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_DATA_DIR", str(tmp_path / "data"))
    big = json.dumps({"log": ["line-" + str(i) * 20 for i in range(200)]})
    result = route_and_externalize(big, threshold=500, session_id="r1")
    assert result.kind == "json"
    assert result.externalized is True
    assert result.ref_id
    assert "tool=retrieve_compacted" in result.prompt_text
    assert "kind=json" in result.prompt_text
    assert retrieve_compacted(result.ref_id) == big


def test_inplace_crush_json_below_threshold():
    # 控制在阈值下、但长到足以触发 ≥30% 就地 crush
    payload = {"data": ["pad-" + ("y" * 40) for _ in range(12)]}
    text = json.dumps(payload)
    assert 400 <= len(text) < 2000
    result = route_and_externalize(text, threshold=2000)
    assert result.externalized is False
    assert result.meta.get("inplace") is True
    assert len(result.prompt_text) < len(text)
