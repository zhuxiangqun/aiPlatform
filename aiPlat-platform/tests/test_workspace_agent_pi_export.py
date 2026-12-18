"""Workspace Agent → Pi export staging (delivery gap close)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("AIPLAT_HOME", str(home))
    agents = home / "agents" / "demo_ws"
    agents.mkdir(parents=True)
    (agents / "AGENT.md").write_text(
        "---\nname: demo_ws\nrequired_skills:\n  - greet\n---\n\n## SOP\nok\n",
        encoding="utf-8",
    )
    skills = home / "skills" / "greet"
    skills.mkdir(parents=True)
    (skills / "SKILL.md").write_text(
        "---\nname: greet\nexecution_type: prompt\n---\n# greet\n",
        encoding="utf-8",
    )
    yield home


def test_stage_workspace_agent_app_home(env):
    from builder.pi_bundle_export import stage_workspace_agent_app_home

    staged = stage_workspace_agent_app_home("demo_ws")
    assert staged.get("ok") is True
    app_home = Path(str(staged["app_home"]))
    assert (app_home / "agent_manifest.json").is_file()
    assert (app_home / "agents" / "demo_ws" / "AGENT.md").is_file()
    assert (app_home / "skills" / "greet" / "SKILL.md").is_file()
    man = json.loads((app_home / "agent_manifest.json").read_text(encoding="utf-8"))
    assert man["source"] == "workspace_agent"
    assert man["agents"][0]["name"] == "demo_ws"
    assert "greet" in man["skill_routing"]


def test_stage_missing_agent(env):
    from builder.pi_bundle_export import stage_workspace_agent_app_home

    staged = stage_workspace_agent_app_home("no_such_agent")
    assert staged.get("ok") is False
    assert "not found" in str(staged.get("error") or "")
