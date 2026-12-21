"""P2：traceable_compact / CacheAligner / task_skill_crystal。"""

import asyncio
from types import SimpleNamespace

from core.harness.assembly.cache_aligner import (
    align_system_prefix,
    cache_align_messages,
)
from core.harness.execution.task_skill_crystal import (
    collect_worksurface_crystal,
    crystallize_enabled,
    merge_crystal_into_artifact_keys,
)
from core.harness.execution.traceable_compact import (
    align_cut_to_tool_boundary,
    compact_fit_check,
    externalize_oversized_content,
    make_compact_anchor,
    retrieve_compacted,
    traceable_compact_messages,
)


def test_traceable_externalize_and_retrieve(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    # get_aiplat_data_dir may use AIPLAT_DATA_DIR
    monkeypatch.setenv("AIPLAT_DATA_DIR", str(tmp_path / "aiplat_data"))
    big = "x" * 3000
    anchor, rid = externalize_oversized_content(big, threshold=100, session_id="s1")
    assert rid
    assert "compacted:" in anchor
    restored = retrieve_compacted(rid)
    assert restored == big


def test_traceable_compact_messages_protects_system_and_tail():
    msgs = [
        {"role": "system", "content": "RULES " + ("A" * 3000)},
        {"role": "tool", "content": "TOOL " + ("B" * 3000)},
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "short"},
    ]
    out, stats = traceable_compact_messages(
        msgs, threshold=100, protect_last_n=2, session_id="t"
    )
    assert out[0]["content"].startswith("RULES ")  # system untouched
    assert "compacted:" in out[1]["content"]
    assert "tool=retrieve_compacted" in out[1]["content"]
    assert out[-1]["content"] == "short"
    assert stats["externalized"] >= 1


def test_align_cut_to_tool_boundary_moves_left():
    msgs = [
        {"role": "user", "content": "u"},
        {"role": "assistant", "content": "call", "tool_calls": [{"id": "1"}]},
        {"role": "tool", "content": "result"},
        {"role": "user", "content": "next"},
    ]
    # cut=2 会劈开 tool 对 → 应收到 1
    assert align_cut_to_tool_boundary(msgs, 2) == 1
    assert align_cut_to_tool_boundary(msgs, 3) == 3


def test_compact_fit_check_and_retry():
    big = "z" * 8000
    msgs = [
        {"role": "system", "content": "sys"},
        {"role": "tool", "content": big},
        {"role": "tool", "content": big},
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "a"},
    ]
    out, stats = traceable_compact_messages(
        msgs,
        threshold=2000,
        protect_last_n=2,
        session_id="fit",
        max_tokens=500,
        fit_target_ratio=0.5,
    )
    assert "fit" in stats
    assert isinstance(stats["fit"], dict)
    # 外置后应显著变短
    assert stats["externalized"] >= 1
    fit2 = compact_fit_check(out, max_tokens=100_000, target_ratio=0.9)
    assert fit2["fits"] is True


def test_retrieve_compacted_tool_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_DATA_DIR", str(tmp_path / "aiplat_data"))
    from core.apps.tools.compact_retrieve import RetrieveCompactedTool

    big = "payload-" + ("y" * 2500)
    anchor, rid = externalize_oversized_content(big, threshold=100, session_id="tool")
    assert rid
    tool = RetrieveCompactedTool()
    result = asyncio.run(tool.execute({"ref_id": rid}))
    assert result.success
    assert result.output["content"] == big
    # 也可用锚点串
    result2 = asyncio.run(
        tool.execute({"ref_id": make_compact_anchor(rid, chars=len(big))})
    )
    assert result2.success


def test_cache_align_moves_volatile_to_overlay():
    sid = "sess-abc-12345678"
    msgs = [
        {"role": "system", "content": f"You are agent. session={sid} date=2026-12-19"},
        {"role": "user", "content": "hello"},
    ]
    aligned, stats = cache_align_messages(msgs, session_id=sid, run_id="run-1")
    assert stats["aligned"] >= 1
    assert "{{SESSION_ID}}" in aligned[0]["content"]
    assert "{{DATE}}" in aligned[0]["content"]
    assert "OS Envelope · CacheAlign bindings" in aligned[-1]["content"]
    assert sid in aligned[-1]["content"]


def test_align_system_prefix_idempotent_on_placeholders():
    text, binds = align_system_prefix("stable {{SESSION_ID}}", session_id="x")
    assert "{{SESSION_ID}}" in text
    assert isinstance(binds, dict)


def test_collect_worksurface_crystal_digests():
    stages = [SimpleNamespace(output_artifact="prd", id="s1")]
    state = {
        "description": "video parse agent platform",
        "prd": {
            "_handoff": {"summary": "ok", "next_hint": "arch"},
            "raw_output": "long " * 200,
        },
    }
    crystal = collect_worksurface_crystal(state, stages)
    assert "prd" in crystal["artifacts"]
    assert "prd" in crystal["digests"]
    assert crystallize_enabled(0.9) is True
    assert crystallize_enabled(0.5) is False
    keys = merge_crystal_into_artifact_keys({"prd": {"size_chars": 10}}, crystal)
    assert keys["prd"]["digest_preview"]
    assert "_crystal" in keys
