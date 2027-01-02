"""DEF-11 / A2 LW-1：docs→Wiki 同步统一 status（bulk 与 watcher 同口径）。"""

from __future__ import annotations

import inspect
from pathlib import Path

from core.apps.evaluation.docs_sync import (
    DOCS_SYNC_WIKI_STATUS,
    docs_sync_wiki_status,
    start_docs_watcher,
    sync_docs_to_wiki,
)


def test_docs_sync_wiki_status_is_draft():
    """新建页状态机只允许 ``'' → draft|curated``；工程导入统一 draft。"""
    assert DOCS_SYNC_WIKI_STATUS == "draft"
    assert docs_sync_wiki_status() == "draft"


def test_bulk_and_watcher_both_call_docs_sync_wiki_status():
    """禁止 bulk/watcher 各自硬编码不同 status 字面量。"""
    bulk_src = inspect.getsource(sync_docs_to_wiki)
    watcher_src = inspect.getsource(start_docs_watcher)
    assert "docs_sync_wiki_status()" in bulk_src
    assert "docs_sync_wiki_status()" in watcher_src
    assert 'status="draft"' not in bulk_src
    assert 'status="published"' not in bulk_src
    assert 'status="draft"' not in watcher_src
    assert 'status="published"' not in watcher_src


def test_docs_sync_module_has_single_status_constant():
    """模块内只保留一处 status 常量定义。"""
    mod_path = Path(__file__).resolve().parents[2] / "apps" / "evaluation" / "docs_sync.py"
    text = mod_path.read_text(encoding="utf-8")
    assert text.count('DOCS_SYNC_WIKI_STATUS = "draft"') == 1
    assert text.count('status="published"') == 0
    assert text.count('status="draft"') == 0
