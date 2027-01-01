"""FIX-02：FileWatcher 目录前缀匹配与轮询快照（无 watchdog 路径）。"""

from __future__ import annotations

import time
from pathlib import Path

from infra.management.file_watcher import FileWatcher


def test_directory_prefix_match_notifies_child(tmp_path: Path):
    """注册目录后，子文件变更应触发回调且传入真实文件路径。"""
    root = tmp_path / "src"
    root.mkdir()
    child = root / "a.py"
    child.write_text("x=1\n", encoding="utf-8")

    seen: list[str] = []
    w = FileWatcher()
    w.watch(str(root), lambda p: seen.append(p))
    w.start(poll_interval=0.2)

    try:
        time.sleep(0.3)
        child.write_text("x=2\n", encoding="utf-8")
        deadline = time.time() + 3.0
        while time.time() < deadline and not any(str(child.resolve()) in s for s in seen):
            time.sleep(0.2)
        assert any(Path(s).resolve() == child.resolve() for s in seen), seen
    finally:
        w.stop()


def test_exact_file_match(tmp_path: Path):
    """注册单文件时仅该文件命中。"""
    f = tmp_path / "cfg.yaml"
    f.write_text("a: 1\n", encoding="utf-8")
    other = tmp_path / "other.yaml"
    other.write_text("b: 1\n", encoding="utf-8")

    w = FileWatcher()
    assert w._path_matches(str(f), str(f))
    assert not w._path_matches(str(f), str(other))
