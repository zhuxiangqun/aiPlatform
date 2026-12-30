"""Self-test for scripts/check_workflow_prompt_fingerprint.py (NORM-CONTENT-003)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_workflow_prompt_fingerprint.py"


@pytest.fixture(scope="module")
def wp():
    """加载 check_workflow_prompt_fingerprint 模块。"""
    spec = importlib.util.spec_from_file_location(
        "check_workflow_prompt_fingerprint", SCRIPT
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fingerprint_stable(wp):
    """空白归一化后指纹稳定。"""
    a = wp.fingerprint("Hello   world\n")
    b = wp.fingerprint("hello world")
    assert a == b
    assert len(a) == 16


def test_is_body_prompt(wp):
    """短单行非 body；多行/长文是 body。"""
    assert not wp.is_body_prompt("ok")
    assert wp.is_body_prompt("line1\nline2\nline3 more text here")
    assert wp.is_body_prompt("x" * 80)


def test_walk_config_prompts(wp):
    """嵌套 data.config.prompt 可收集。"""
    tree = {
        "nodes": [
            {"data": {"config": {"prompt": "A" * 90, "agentId": "x"}}},
        ]
    }
    hits = wp._walk_config_prompts(tree)
    assert len(hits) == 1
    assert hits[0][1] == "A" * 90


def test_dup_and_extra(wp, monkeypatch):
    """撞指纹与未登记默认 WARNING；strict → 1。"""
    fp = wp.fingerprint("duplicate sop body " + "z" * 60)
    monkeypatch.setattr(
        wp,
        "collect_workflow_prompts",
        lambda: [
            {
                "path": "aiPlat-core/core/workspace_seeds/workflow_templates/x/workflow.yaml",
                "locator": "nodes[0].data.config.prompt",
                "fp": fp,
                "preview": "dup",
            }
        ],
    )
    monkeypatch.setattr(
        wp, "collect_corpus_fingerprints", lambda: {fp: "aiPlat-core/core/engine/skills/x/SKILL.md"}
    )
    monkeypatch.setattr(wp, "load_baseline", lambda: {"fingerprints": []})
    assert wp.check() == 0
    assert wp.check(strict=True) == 1

    # extra only
    monkeypatch.setattr(wp, "collect_corpus_fingerprints", lambda: {})
    assert wp.check() == 0
    assert wp.check(strict=True) == 1


def test_live_clean(wp):
    """仓内当前扫描无硬失败。"""
    assert wp.check(strict=True) == 0
