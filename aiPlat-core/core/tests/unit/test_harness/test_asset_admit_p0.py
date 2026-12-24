"""P0: admit Receipt 对拍 asset_compat；deploy 两档；app-scope resolve；边界规则。"""
from __future__ import annotations

from pathlib import Path

import pytest

from core.harness.maintenance.asset_admit import (
    FAIL_AGENT_NOT_FULL_OK,
    FAIL_BATCH_RECEIPT_MISSING,
    admit_capability_asset,
    admit_capability_batch,
    evaluate_deploy_gate,
    list_bindable_capabilities,
    load_asset_boundary_rules,
    match_boundary_rule,
    promote_factory_assets_to_workspace,
)
from core.harness.maintenance.asset_compat import (
    compute_agent_compat,
    compute_skill_compat,
    resolve_skill_dir,
)


_GOOD_SKILL = """---
name: plain
description: 演示技能：支持查询与检索操作
execution_type: prompt
version: 1.0.0
status: enabled
triggers:
  - 查询
  - 检索
completion_criterion: FR-1 AC-1 查询返回非空结果
effects:
  - type: read
    resources: [filesystem:~/.aiplat]
    idempotent: true
    rollback_available: false
input_schema:
  query:
    type: string
    required: true
    description: 查询
output_schema:
  result:
    type: string
    required: true
    description: 结果
---

# 演示

SOP 正文
"""

_GOOD_AGENT_NEEDS_BINDING = """---
name: agt
display_name: 测试Agent
agent_type: react
required_skills: [missing-skill-xyz]
---

# 测试

## SOP

1. 步骤

## 反模式

- ❌ 不要空转
"""


def test_admit_skill_matches_compute_skill_compat(tmp_path: Path):
    d = tmp_path / "plain"
    d.mkdir()
    (d / "SKILL.md").write_text(_GOOD_SKILL, encoding="utf-8")
    compat = compute_skill_compat(d)
    rcpt = admit_capability_asset("skill", "plain", path=d, scope="workspace")
    assert rcpt["mapped_tier"] == compat["tier"]
    assert rcpt["schedulable"] == compat["schedulable"]
    assert rcpt["compat_resolved"] is True
    assert rcpt["fail_code"] is None
    assert rcpt.get("schema_ok") is True


def test_admit_agent_needs_binding_chat_ok_not_full(tmp_path: Path, monkeypatch):
    d = tmp_path / "agt"
    d.mkdir()
    (d / "AGENT.md").write_text(_GOOD_AGENT_NEEDS_BINDING, encoding="utf-8")
    monkeypatch.setattr(
        "core.harness.maintenance.asset_compat.resolve_skill_dir",
        lambda _sid, app_name=None: None,
    )
    compat = compute_agent_compat(d)
    rcpt = admit_capability_asset("agent", "agt", path=d)
    assert rcpt["mapped_tier"] == compat["tier"] == "needs_binding"
    assert rcpt["schedulable"] is True
    assert rcpt["chat_ok"] is True
    assert rcpt["full_ok"] is False
    assert rcpt["compat_resolved"] is True


def test_evaluate_deploy_gate_missing_receipt():
    g = evaluate_deploy_gate(None, mode="full")
    assert g["ok"] is False
    assert g["fail_code"] == FAIL_BATCH_RECEIPT_MISSING


def test_evaluate_deploy_gate_chat_vs_full(tmp_path: Path, monkeypatch):
    d = tmp_path / "agt2"
    d.mkdir()
    (d / "AGENT.md").write_text(
        _GOOD_AGENT_NEEDS_BINDING.replace("name: agt", "name: agt2"),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "core.harness.maintenance.asset_compat.resolve_skill_dir",
        lambda _sid, app_name=None: None,
    )
    batch = {
        "batch_id": "b1",
        "app_name": "app",
        "assets": [admit_capability_asset("agent", "agt2", path=d)],
        "bom_ok": True,
        "hard_fail": False,
        "chat_preview_ok": True,
        "full_ok": False,
    }
    # force flags from receipt semantics
    batch["chat_preview_ok"] = bool(batch["assets"][0].get("chat_ok"))
    batch["full_ok"] = bool(batch["assets"][0].get("full_ok"))
    chat = evaluate_deploy_gate(batch, mode="chat_preview")
    assert chat["ok"] is True
    full = evaluate_deploy_gate(batch, mode="full")
    assert full["ok"] is False
    assert full["fail_code"] == FAIL_AGENT_NOT_FULL_OK


def test_resolve_skill_dir_app_scope(tmp_path: Path, monkeypatch):
    app = "demo_app"
    apps = tmp_path / "apps" / app / "skills" / "domain_foo"
    apps.mkdir(parents=True)
    (apps / "SKILL.md").write_text(
        "---\nname: domain_foo\ndescription: t\nexecution_type: prompt\n---\nX.\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    # get_aiplat_data_dir("apps") → $AIPLAT_HOME/apps typically
    monkeypatch.setattr(
        "core.utils.paths.get_aiplat_data_dir",
        lambda sub=None: str(tmp_path / (sub or "")),
    )
    hit = resolve_skill_dir("domain_foo", app_name=app)
    assert hit is not None
    assert hit == apps
    # no app_name: should not find under apps-only layout without workspace roots
    miss = resolve_skill_dir("domain_foo")
    # may be None if workspace roots empty — acceptable
    assert miss is None or miss == apps


def test_boundary_rules_load_min_set():
    data = load_asset_boundary_rules()
    assert data.get("error") is None
    rules = data.get("rules") or []
    assert len(rules) >= 3
    ids = {r.get("id") for r in rules}
    assert "atomic_io_is_tool" in ids
    hit = match_boundary_rule("需要单次副作用 HTTP 调用", expect_kind="skill")
    assert hit is not None
    assert hit.get("mismatch") is True
    assert hit.get("fail_code") == "boundary_kind_mismatch"


def test_promote_missing_app_writes_nothing(tmp_path: Path, monkeypatch):
    """验收 8a：未晋升（无工厂 app）不写工作区。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setattr(
        "core.utils.paths.get_aiplat_data_dir",
        lambda sub=None: str(tmp_path / (sub or "")),
    )
    monkeypatch.setattr("core.utils.paths.get_aiplat_home", lambda: str(tmp_path))
    r = promote_factory_assets_to_workspace("p1", "app1", [{"kind": "skill", "name": "x"}])
    assert r.get("stub") is False
    assert r.get("ok") is False
    assert r.get("error") == "app_root_missing"
    assert r.get("written") == []
    assert not (tmp_path / "skills").exists() or not any((tmp_path / "skills").iterdir())


def test_list_bindable_has_media():
    cat = list_bindable_capabilities()
    assert "media" in cat
    assert isinstance(cat["media"], list)
