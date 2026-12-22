"""harness_recursion library commit honesty tests."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture()
def library_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate improvement library under tmp AIPLAT data dir.

    Args:
        tmp_path: pytest 临时目录。
        monkeypatch: env 覆盖。
    """
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("AIPLAT_HOME", str(home))
    return home


def test_step_from_state_commit_writes_library(library_home: Path):
    """commit=True 时写入 library，summarize 变为 available。"""
    from core.apps.evaluation import harness_recursion as hr

    step = hr.step_from_state(
        {"_output_empty": True, "_run_id": "r1"},
        commit=True,
        stage_id="s1",
    )
    assert step is not None
    assert step["committed"] is True
    summary = hr.summarize_library()
    assert summary["available"] is True
    assert summary["library_entries"] >= 1
    # 不发明成功率字段
    assert "success_rate" not in summary


def test_run_contrastive_step_commit(library_home: Path):
    """有 probes + commit → committed True 且 components 非空。"""
    from core.apps.evaluation import harness_recursion as hr

    out = hr.run_contrastive_step(
        {
            "task_id": "t1",
            "experience": "retry after empty output",
            "probes": [{"kind": "guardrail", "name": "empty_output"}],
        },
        commit=True,
    )
    assert out["committed"] is True
    assert out["probes"] == 1
    assert out["components"]
    assert hr.summarize_library()["available"] is True


def test_entities_to_text_for_http_ingest():
    """HTTP ingest_seed 合成 text，避免只 POST 被忽略的 entities。"""
    import importlib.util

    repo = Path(__file__).resolve()
    path = None
    for parent in repo.parents:
        cand = parent / "scripts" / "ingest_seed.py"
        if cand.is_file():
            path = cand
            break
    assert path is not None, "scripts/ingest_seed.py not found"
    spec = importlib.util.spec_from_file_location("ingest_seed_script", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    text = mod.entities_to_text(
        "demo",
        {
            "description": "d",
            "entities": [{"name": "A", "type": "Thing", "description": "x"}],
            "relations": [{"source": "A", "target": "B", "type": "rel"}],
        },
    )
    assert "Entity A" in text
    assert "Relation A -[rel]-> B" in text
