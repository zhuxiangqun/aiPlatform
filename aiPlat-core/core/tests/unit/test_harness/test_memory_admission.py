"""MemoryAdmission：写前准入（寿命 / 形态 / 向量边界）。"""

from __future__ import annotations

import asyncio

from core.harness.memory.admission import admit_memory_write, apply_admission_to_metadata
from core.harness.memory.manager import MemoryManager
from core.harness.memory.semantic import SemanticMemory


def test_reject_commands():
    d = admit_memory_write("请你记住运行 pytest tests/")
    assert d.admit is False
    assert d.reason == "not_fact"


def test_session_lifespan_not_durable():
    d = admit_memory_write("这次任务用的临时端口是 18080")
    assert d.admit is False
    assert d.lifespan == "session"
    assert d.reason == "session_only"
    assert d.cleaned  # 正文可留给 episodic


def test_structured_fact_no_vector():
    d = admit_memory_write("用户偏好深色主题")
    assert d.admit is True
    assert d.lifespan == "durable"
    assert d.storage == "structured"
    assert d.use_vector is False


def test_long_unstructured_uses_vector():
    body = (
        "一次故障排查纪要："
        + ("现场现象是间歇超时，根因与连接池配置和重试抖动有关。" * 12)
    )
    d = admit_memory_write(body)
    assert d.admit is True
    assert d.storage == "vector"
    assert d.use_vector is True


def test_capture_to_semantic_honors_admission(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path / "home"))
    mgr = MemoryManager(namespace="admit-test")

    async def _run():
        assert await mgr.capture_to_semantic("k1", "请你执行 npm install") is None
        assert mgr._last_memory_admission["reason"] == "not_fact"

        routed = await mgr.capture_to_semantic("k2", "这次任务用的临时端口是 18080")
        assert isinstance(routed, dict)
        assert routed["layer"] == "episodic"
        assert routed["episodic"] is True
        assert routed["working"] is True
        assert mgr._last_memory_admission["lifespan"] == "session"
        assert mgr._last_memory_admission["reason"] == "session_only"
        assert mgr._last_memory_admission.get("routed_to") == "episodic+working"
        # 不得进入 durable semantic
        assert "k2" not in mgr._semantic._items

        item = await mgr.capture_to_semantic("k3", "部署环境默认使用 Asia/Shanghai 时区")
        assert item is not None
        assert item.metadata.get("storage") == "structured"
        assert item.metadata.get("use_vector") is False
        assert item.embedding is None

    asyncio.run(_run())


def test_semantic_store_strips_embedding_when_structured():
    mem = SemanticMemory(store_type="simple")

    async def _run():
        item = await mem.store(
            "s1",
            "租户隔离默认开启",
            metadata={"use_vector": False, "admission": "ok", "storage": "structured"},
            embedding=[0.1, 0.2, 0.3],
        )
        assert item is not None
        assert item.embedding is None

    asyncio.run(_run())


def test_apply_admission_metadata():
    d = admit_memory_write("API 超时默认 30 秒")
    meta = apply_admission_to_metadata(d, {"topic": "timeouts"})
    assert meta["topic"] == "timeouts"
    assert meta["use_vector"] is False
    assert meta["lifespan"] == "durable"
