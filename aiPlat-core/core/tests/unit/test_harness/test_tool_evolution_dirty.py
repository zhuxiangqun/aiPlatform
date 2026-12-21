"""tool_evolution 脏数据门单测（本地临时 SQLite 夹具）。"""

from __future__ import annotations

import sqlite3

import pytest

from core.harness.optimization.tool_evolution_dirty import (
    assert_tool_evolution_write_clean,
    audit_tool_evolution_dirtiness,
)

# 为什么：物理合并 testability 门把显式 sqlite3 标为 impure；本文件只测脏门夹具。
pytestmark = pytest.mark.integration


def test_missing_db_is_clean(tmp_path):
    report = audit_tool_evolution_dirtiness(str(tmp_path / "missing.db"))
    assert report.clean is True
    assert report.findings == []


def test_legacy_metric_without_events_is_dirty(tmp_path, monkeypatch):
    monkeypatch.delenv("AIPLAT_TOOL_EVOLUTION_DIRTY_ACK", raising=False)
    db = tmp_path / "tool_metrics.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(
        """
        CREATE TABLE tool_metrics (
            tool_name TEXT PRIMARY KEY,
            total_calls INTEGER DEFAULT 0,
            success_calls INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active'
        );
        CREATE TABLE call_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tool_name TEXT NOT NULL,
            ts TEXT NOT NULL,
            transport_success INTEGER
        );
        INSERT INTO tool_metrics(tool_name, total_calls, success_calls)
        VALUES ('legacy_tool', 10, 9);
        """
    )
    conn.commit()
    conn.close()
    report = audit_tool_evolution_dirtiness(str(db), honor_ack=True)
    assert report.clean is False
    assert report.legacy_metrics_without_events == 1
    with pytest.raises(RuntimeError, match="tool_evolution_dirty_gate"):
        assert_tool_evolution_write_clean(str(db))


def test_ack_allows_dirty_write(tmp_path, monkeypatch):
    monkeypatch.setenv("AIPLAT_TOOL_EVOLUTION_DIRTY_ACK", "1")
    db = tmp_path / "tool_metrics.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(
        """
        CREATE TABLE tool_metrics (
            tool_name TEXT PRIMARY KEY,
            total_calls INTEGER DEFAULT 0,
            success_calls INTEGER DEFAULT 0
        );
        CREATE TABLE call_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tool_name TEXT NOT NULL,
            ts TEXT NOT NULL,
            transport_success INTEGER
        );
        INSERT INTO tool_metrics(tool_name, total_calls, success_calls)
        VALUES ('legacy_tool', 5, 5);
        """
    )
    conn.commit()
    conn.close()
    report = assert_tool_evolution_write_clean(str(db))
    assert report.clean is True
    assert report.ack is True
    assert report.findings
