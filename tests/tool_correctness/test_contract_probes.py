"""Self-test for scripts/contract_probes (Phase D / G2)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


@pytest.fixture(scope="module")
def probes():
    """加载 run_all 模块。"""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    from contract_probes import run_all

    return run_all


def test_live_probes_pass_warn_and_strict(probes):
    """仓内现状：默认与 STRICT 均应绿。"""
    assert probes.check(strict=False) == 0
    assert probes.check(strict=True) == 0


def test_run_id_probe_rejects_run_as_session(tmp_path, monkeypatch):
    """信封把 session_id 绑到 run_id → STRICT 失败。"""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    from contract_probes import probe_run_id_semantics as pr

    bad = tmp_path / "inf.py"
    bad.write_text(
        "def _os_envelope_generate_kwargs(state, trace_ctx):\n"
        "    # missing good session get on purpose\n"
        "    return {'session_id': state.context.get('run_id')}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(pr, "ROOT", tmp_path)
    monkeypatch.setattr(
        pr,
        "load_golden",
        lambda: {"run_id_semantics": {"anchor_files": ["inf.py"]}},
    )
    assert pr.check(strict=True) == 1
    assert pr.check(strict=False) == 0  # warn-only still exit 0
