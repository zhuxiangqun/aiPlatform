"""P3: Team（Workflow 画布）按 BOM；验收 #6。"""
from __future__ import annotations

from pathlib import Path

from core.harness.maintenance.asset_admit import (
    ASSET_KINDS,
    FAIL_TEAM_AGENT,
    admit_agent_app_artifact,
    admit_team_asset,
    emit_bom_capability_drafts,
    normalize_asset_kind,
    products_from_agent_app_text,
    render_team_draft_file_block,
    validate_capability_bom,
)


def test_normalize_workflow_to_team_asset_kind():
    assert normalize_asset_kind("workflow") == "team"
    assert normalize_asset_kind("team") == "team"
    assert "team" in ASSET_KINDS


def test_render_team_uses_teams_not_workflows():
    block = render_team_draft_file_block(
        "demo", "pipe", reason="多 Agent 阶段串", agent_ids=["orch", "worker"],
    )
    assert "## FILE: apps/demo/teams/pipe.yaml" in block
    assert "/workflows/" not in block
    assert "agent_id: orch" in block
    assert "agent_id: worker" in block
    assert "asset_kind: team" in block


def test_emit_bom_team_binds_app_agents():
    raw = (
        "## FILE: apps/demo/agents/orch/AGENT.md\n---\nname: orch\ndisplay_name: O\nagent_type: react\n---\n## SOP\nx\n## 反模式\n- no\n"
        "## FILE: apps/demo/agents/worker/AGENT.md\n---\nname: worker\ndisplay_name: W\nagent_type: react\n---\n## SOP\nx\n## 反模式\n- no\n"
    )
    arch = {
        "capability_bom": [
            {"kind": "workflow", "name": "main_pipe", "reason": "多 Agent 流水线", "bind_or_create": "create"},
        ]
    }
    new_raw, meta = emit_bom_capability_drafts(raw, architecture=arch, app_name="demo")
    assert "team:main_pipe" in meta["emitted"]
    assert "apps/demo/teams/main_pipe.yaml" in new_raw
    assert "/workflows/" not in new_raw
    products = products_from_agent_app_text(new_raw)
    assert any(p["kind"] == "team" and p["name"] == "main_pipe" for p in products)


def test_acceptance_6_bom_team_matches_asset_kind():
    """BOM team 与 UI AssetKind 一致；无 workflows 新根。"""
    bom = [{"kind": "workflow", "name": "t1", "bind_or_create": "create"}]
    # extract/normalize via validate with products
    products = [{"kind": "team", "name": "t1", "agent_ids": ["a1"]}]
    # missing agent a1 in products → unbound if we had agent_ids on receipt
    report = validate_capability_bom(
        [{"kind": "team", "name": "t1", "bind_or_create": "create"}],
        [{"kind": "team", "name": "t1", "agent_ids": ["ghost"]}, {"kind": "agent", "name": "real"}],
    )
    assert report["bom_ok"] is False
    assert any(m.get("fail_code") == FAIL_TEAM_AGENT for m in report["mismatches"])

    # workflow alias accepted as team in product key check after emit path
    from core.harness.maintenance.asset_admit import extract_capability_bom

    items = extract_capability_bom({"capability_bom": bom})
    assert items[0]["kind"] == "team"


def test_admit_team_rejects_workflows_path(tmp_path: Path):
    wf = tmp_path / "workflows" / "bad.yaml"
    wf.parent.mkdir(parents=True)
    wf.write_text("team_name: bad\nstages: []\n", encoding="utf-8")
    rcpt = admit_team_asset("bad", path=wf, scope="app", app_name="demo")
    assert rcpt["fail_code"] == "schema_fail"
    assert "workflows" in str(rcpt["issues"][0]["message"])


def test_admit_team_binds_known_agents(tmp_path: Path):
    team = tmp_path / "teams" / "ok.yaml"
    team.parent.mkdir(parents=True)
    team.write_text(
        "team_name: ok\nstages:\n  - agent_id: orch\n    order: 0\n",
        encoding="utf-8",
    )
    rcpt = admit_team_asset(
        "ok", path=team, known_agent_ids=["orch", "worker"],
    )
    assert rcpt["fail_code"] is None
    assert rcpt["agent_ids"] == ["orch"]
    assert rcpt["asset_kind"] == "team"
    assert rcpt["product_label"] == "Workflow"


def test_admit_batch_team_from_artifact():
    raw = (
        "## FILE: apps/demo/agents/orch/AGENT.md\n---\nname: orch\n---\n## SOP\n## 反模式\n"
        "## FILE: apps/demo/teams/pipe.yaml\n"
        "team_name: pipe\n"
        "stages:\n"
        "  - agent_id: orch\n"
        "    order: 0\n"
        "  - agent_id: missing_agent\n"
        "    order: 1\n"
    )
    batch = admit_agent_app_artifact(
        raw,
        app_name="demo",
        architecture={
            "capability_bom": [
                {"kind": "team", "name": "pipe", "bind_or_create": "create"},
                {"kind": "agent", "name": "orch", "bind_or_create": "create"},
            ]
        },
    )
    team_rcpt = next(a for a in batch["assets"] if a.get("kind") == "team")
    assert team_rcpt.get("fail_code") == FAIL_TEAM_AGENT
