"""P4: 一键晋升到工作区；验收 8b 晋升后 draft 可见。"""
from __future__ import annotations

from pathlib import Path

from core.harness.maintenance.asset_admit import (
    list_promotable_factory_assets,
    promote_factory_assets_to_workspace,
)


def _seed_app(tmp: Path, app: str) -> Path:
    root = tmp / "apps" / app / "current"
    agent = root / "agents" / "orch"
    agent.mkdir(parents=True)
    (agent / "AGENT.md").write_text(
        "---\nname: orch\ndisplay_name: Orch\nagent_type: react\n---\n## SOP\nx\n## 反模式\n- no\n",
        encoding="utf-8",
    )
    skill = root / "skills" / "domain_foo"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\nname: domain_foo\ndescription: 领域技能：支持查询\n"
        "execution_type: prompt\nversion: 1.0.0\nstatus: enabled\n"
        "triggers:\n  - 查询\ncompletion_criterion: FR-1\neffects:\n  - type: read\n"
        "    resources: [fs]\n    idempotent: true\n    rollback_available: false\n"
        "input_schema:\n  q:\n    type: string\n    required: true\n    description: q\n"
        "output_schema:\n  r:\n    type: string\n    required: true\n    description: r\n"
        "---\n### 输入校验\nok\n### 核心处理\nok\n### 错误处理\nok\n",
        encoding="utf-8",
    )
    tools = root / "tools"
    tools.mkdir(parents=True)
    (tools / "http_ping.py.draft").write_text(
        'TOOL_DEF={"name":"http_ping"}\ndef execute(p): raise NotImplementedError\n',
        encoding="utf-8",
    )
    teams = root / "teams"
    teams.mkdir(parents=True)
    (teams / "pipe.yaml").write_text(
        "team_name: pipe\nasset_kind: team\nstages:\n  - agent_id: orch\n    order: 0\n",
        encoding="utf-8",
    )
    return root


def test_promote_writes_workspace_draft_visible(tmp_path: Path, monkeypatch):
    """验收 8b：晋升后 draft 落在工作区路径且可见。"""
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setattr(
        "core.utils.paths.get_aiplat_data_dir",
        lambda sub=None: str(tmp_path / (sub or "")),
    )
    monkeypatch.setattr(
        "core.utils.paths.get_aiplat_home",
        lambda: str(tmp_path),
    )
    app = "demo_app"
    _seed_app(tmp_path, app)

    listed = list_promotable_factory_assets(app)
    assert listed["ok"] is True
    assert any(i["kind"] == "agent" and i["name"] == "orch" for i in listed["items"])

    report = promote_factory_assets_to_workspace(
        "proj1",
        app,
        [
            {"kind": "agent", "name": "orch"},
            {"kind": "skill", "name": "domain_foo"},
            {"kind": "tool", "name": "http_ping"},
            {"kind": "team", "name": "pipe"},
        ],
        submit_for_review=False,
        on_conflict="skip",
    )
    assert report["ok"] is True
    assert report.get("stub") is False
    assert report.get("workspace_visible") is True
    assert report.get("lifecycle") == "draft"
    names = {(w["kind"], w["name"]) for w in report["written"]}
    assert ("agent", "orch") in names
    assert ("skill", "domain_foo") in names
    assert ("tool", "http_ping") in names
    assert ("team", "pipe") in names

    # 工作区路径存在 → draft 可见
    assert (tmp_path / "agents" / "orch" / "AGENT.md").is_file()
    assert (tmp_path / "skills" / "domain_foo" / "SKILL.md").is_file()
    assert (tmp_path / "tools" / "http_ping.py.draft").is_file()
    assert (tmp_path / "teams" / "pipe.yaml").is_file()
    # 禁 workflows
    assert not (tmp_path / "workflows").exists() or not any((tmp_path / "workflows").iterdir())
    assert report.get("audit_path")
    assert Path(report["audit_path"]).is_file()


def test_promote_conflict_skip(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setattr(
        "core.utils.paths.get_aiplat_data_dir",
        lambda sub=None: str(tmp_path / (sub or "")),
    )
    monkeypatch.setattr("core.utils.paths.get_aiplat_home", lambda: str(tmp_path))
    app = "demo2"
    _seed_app(tmp_path, app)
    promote_factory_assets_to_workspace(
        "p", app, [{"kind": "agent", "name": "orch"}], on_conflict="skip",
    )
    r2 = promote_factory_assets_to_workspace(
        "p", app, [{"kind": "agent", "name": "orch"}], on_conflict="skip",
    )
    assert any(s.get("reason") == "conflict_skip" for s in r2.get("skipped") or [])


def test_promote_submit_for_review_ready(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    monkeypatch.setattr(
        "core.utils.paths.get_aiplat_data_dir",
        lambda sub=None: str(tmp_path / (sub or "")),
    )
    monkeypatch.setattr("core.utils.paths.get_aiplat_home", lambda: str(tmp_path))
    app = "demo3"
    _seed_app(tmp_path, app)
    r = promote_factory_assets_to_workspace(
        "p", app, [{"kind": "skill", "name": "domain_foo"}],
        submit_for_review=True, on_conflict="bump",
    )
    assert r["lifecycle"] == "ready"
    assert r["written"]
