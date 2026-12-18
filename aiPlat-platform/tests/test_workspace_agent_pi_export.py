"""Workspace Agent → Pi export staging (delivery gap close).

Load pi_bundle_export via importlib (same as test_pi_bundle_export.py) so a prior
test's non-package ``sys.modules['builder']`` stub cannot break collection/import.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_MOD_PATH = _ROOT / "aiPlat-platform" / "builder" / "pi_bundle_export.py"


def _load():
    name = "aiplat_pi_bundle_export_ws_agent_under_test"
    # Drop poisoned stub if present (test_pi_security_disclosure leaves non-package builder)
    stub = sys.modules.get("builder")
    if stub is not None and not getattr(stub, "__path__", None):
        sys.modules.pop("builder", None)
        sys.modules.pop("builder.pi_bundle_export", None)
        sys.modules.pop("builder.artifact_security_manifest", None)
    spec = importlib.util.spec_from_file_location(name, _MOD_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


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
    mod = _load()
    staged = mod.stage_workspace_agent_app_home("demo_ws")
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
    mod = _load()
    staged = mod.stage_workspace_agent_app_home("no_such_agent")
    assert staged.get("ok") is False
    assert "not found" in str(staged.get("error") or "")
