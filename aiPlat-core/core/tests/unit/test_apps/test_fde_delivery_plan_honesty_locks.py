"""交付计划诚实锁人工修订（不重跑生成）。"""
from __future__ import annotations

import pytest

from core.apps.fde.service.delivery_plan import (
    load_delivery_plan,
    patch_delivery_plan_honesty_locks,
    save_delivery_plan,
)


def _seed_plan(ns: str) -> None:
    save_delivery_plan(
        {
            "customer_namespace": ns,
            "phases": [
                {
                    "id": "p0",
                    "steps": [{"id": "gate0.scope", "status": "pending", "title": "t"}],
                }
            ],
            "summary": {
                "honesty_locks": ["旧锁A", "旧锁B"],
            },
            "progress": {"done": 0, "total": 1, "pct": 0},
        }
    )


def test_patch_honesty_locks_replaces_and_persists(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _seed_plan("ns_locks")
    out = patch_delivery_plan_honesty_locks(
        "ns_locks",
        ["  新锁1  ", "", "新锁2"],
    )
    locks = (out.get("summary") or {}).get("honesty_locks")
    assert locks == ["新锁1", "新锁2"]
    assert (out.get("summary") or {}).get("honesty_locks_edited_at")
    disk = load_delivery_plan("ns_locks")
    assert disk is not None
    assert (disk.get("summary") or {}).get("honesty_locks") == ["新锁1", "新锁2"]


def test_patch_honesty_locks_empty_clears(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _seed_plan("ns_clear")
    out = patch_delivery_plan_honesty_locks("ns_clear", [])
    assert (out.get("summary") or {}).get("honesty_locks") == []


def test_patch_honesty_locks_missing_plan(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        patch_delivery_plan_honesty_locks("ns_missing", ["x"])


def test_patch_honesty_locks_requires_namespace(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    with pytest.raises(ValueError):
        patch_delivery_plan_honesty_locks("  ", ["x"])
