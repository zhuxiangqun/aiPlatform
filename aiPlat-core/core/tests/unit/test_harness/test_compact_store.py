"""compact_store：TTL / 条数帽 / 字节帽 LRU 淘汰。"""

from __future__ import annotations

import time
from pathlib import Path

from core.harness.execution.compact_store import (
    maybe_evict_compact_store,
    touch_blob_access,
    write_blob_meta,
)
from core.harness.execution.traceable_compact import (
    retrieve_compacted,
    store_compact_blob,
)


def _seed(store: Path, digest: str, body: str, *, last_access: float) -> None:
    (store / f"{digest}.txt").write_text(body, encoding="utf-8")
    meta = store / f"{digest}.meta"
    meta.write_text(
        f"created_at={last_access:.6f}\n"
        f"last_access={last_access:.6f}\n"
        f"size_bytes={len(body)}\n",
        encoding="utf-8",
    )


def test_ttl_eviction(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_COMPACT_TTL_SECONDS", "10")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_MB", "0")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_ENTRIES", "0")
    store = tmp_path / "compact"
    store.mkdir()
    old_ts = time.time() - 100
    _seed(store, "a" * 64, "old-blob", last_access=old_ts)
    _seed(store, "b" * 64, "fresh-blob", last_access=time.time())
    stats = maybe_evict_compact_store(store)
    assert stats["reasons"]["ttl"] >= 1
    assert not (store / f"{'a' * 64}.txt").is_file()
    assert (store / f"{'b' * 64}.txt").is_file()


def test_max_entries_lru(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_COMPACT_TTL_SECONDS", "0")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_MB", "0")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_ENTRIES", "2")
    store = tmp_path / "compact"
    store.mkdir()
    now = time.time()
    _seed(store, "1" * 64, "one", last_access=now - 30)
    _seed(store, "2" * 64, "two", last_access=now - 20)
    _seed(store, "3" * 64, "three", last_access=now - 10)
    stats = maybe_evict_compact_store(store)
    assert stats["kept"] == 2
    assert stats["reasons"]["max_entries"] == 1
    assert not (store / f"{'1' * 64}.txt").is_file()


def test_store_and_retrieve_touch_lru(tmp_path, monkeypatch):
    # get_aiplat_data_dir 走 AIPLAT_HOME，不是 AIPLAT_DATA_DIR
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AIPLAT_COMPACT_TTL_SECONDS", "0")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_ENTRIES", "0")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_MB", "0")
    rid = store_compact_blob("hello-ccr-" + ("x" * 100), session_id="s1")
    assert retrieve_compacted(rid) == "hello-ccr-" + ("x" * 100)
    from core.utils.paths import get_aiplat_data_dir

    meta = Path(get_aiplat_data_dir("compact_store")) / f"{rid}.meta"
    assert meta.is_file(), f"meta sidecar missing at {meta}"
    text = meta.read_text(encoding="utf-8")
    assert "last_access=" in text
    assert "session_id=s1" in text


def test_byte_budget_eviction(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_COMPACT_TTL_SECONDS", "0")
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_ENTRIES", "0")
    # 1 MB cap — seed ~600KB each so third forces eviction
    monkeypatch.setenv("AIPLAT_COMPACT_STORE_MAX_MB", "1")
    store = tmp_path / "compact"
    store.mkdir()
    now = time.time()
    body = "z" * (600 * 1024)
    _seed(store, "c" * 64, body, last_access=now - 3)
    _seed(store, "d" * 64, body, last_access=now - 2)
    _seed(store, "e" * 64, body, last_access=now - 1)
    stats = maybe_evict_compact_store(store)
    assert stats["reasons"]["max_bytes"] >= 1
    assert stats["kept"] <= 2
