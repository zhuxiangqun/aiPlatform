"""工厂绿锁：APPROVED 写入 / 默认重建复用 / 强制清锁。"""

from __future__ import annotations

import json
from pathlib import Path

from core.harness.execution.factory_green_lock import (
    clear_factory_lock,
    is_factory_lock_active,
    maybe_write_lock_from_test_report,
    read_factory_lock,
    should_reuse_locked_rebuild,
    write_factory_lock,
)


def test_write_read_clear_factory_lock(tmp_path: Path):
    out = tmp_path / "prj_x"
    out.mkdir()
    (out / "agent_app.json").write_text('{"ok":true}', encoding="utf-8")
    (out / "test_report.json").write_text(
        json.dumps({"recommendation": "APPROVED", "meta": {"pass_rate": 100}}),
        encoding="utf-8",
    )
    lock = write_factory_lock(
        str(out),
        recommendation="APPROVED",
        pass_rate=100,
        project_id="prj_x",
    )
    assert lock.get("ok") is True
    assert is_factory_lock_active(str(out)) is True
    got = read_factory_lock(str(out))
    assert got and got.get("recommendation") == "APPROVED"
    assert "agent_app" in (got.get("artifacts") or {})
    assert should_reuse_locked_rebuild(str(out), force_regenerate=False) is True
    assert should_reuse_locked_rebuild(str(out), force_regenerate=True) is False
    assert clear_factory_lock(str(out)) is True
    assert is_factory_lock_active(str(out)) is False


def test_maybe_write_lock_only_on_approved(tmp_path: Path):
    out = tmp_path / "prj_y"
    out.mkdir()
    assert (
        maybe_write_lock_from_test_report(
            str(out),
            {"recommendation": "REJECTED", "meta": {"pass_rate": 50}},
            project_id="prj_y",
        )
        is None
    )
    lock = maybe_write_lock_from_test_report(
        str(out),
        {"recommendation": "APPROVED", "meta": {"pass_rate": 100}},
        project_id="prj_y",
    )
    assert lock and lock.get("ok") is True
