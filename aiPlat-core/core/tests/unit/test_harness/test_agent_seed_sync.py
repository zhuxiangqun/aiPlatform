"""Workspace Agent 种子导入：缺失安装 + version 升版重导入。"""

from __future__ import annotations

from pathlib import Path


def test_materialize_installs_and_refreshes_on_newer_version(tmp_path, monkeypatch):
    from core.management import agent_seed_sync as sync

    seeds = tmp_path / "seeds" / "agents"
    runtime = tmp_path / "runtime" / "agents"
    seeds.mkdir(parents=True)
    runtime.mkdir(parents=True)

    def _write_agent(root: Path, name: str, version: str, body: str = "x") -> None:
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "AGENT.md").write_text(
            f"---\nname: {name}\nversion: {version}\n---\n{body}\n",
            encoding="utf-8",
        )

    _write_agent(seeds, "architect_agent", "1.2.0", "seed-new")
    _write_agent(runtime, "architect_agent", "1.1.0", "old-runtime")
    _write_agent(seeds, "fresh_agent", "1.0.0", "only-seed")

    monkeypatch.setattr(sync, "agent_seeds_dir", lambda: seeds)
    monkeypatch.setattr(sync, "runtime_agents_dir", lambda: runtime)

    out = sync.materialize_workspace_agent_seeds(refresh_newer=True)
    assert out["ok"] is True
    assert "fresh_agent" in out["installed"]
    assert "architect_agent" in out["refreshed"]
    assert (runtime / "architect_agent" / "AGENT.md").read_text(encoding="utf-8").count(
        "seed-new"
    )
    assert "1.2.0" in (runtime / "architect_agent" / "AGENT.md").read_text(encoding="utf-8")

    out2 = sync.materialize_workspace_agent_seeds(refresh_newer=True)
    assert "architect_agent" in out2["skipped"]
    assert out2["refreshed"] == []


def test_install_force_overwrites(tmp_path, monkeypatch):
    from core.management import agent_seed_sync as sync

    seeds = tmp_path / "seeds" / "agents"
    runtime = tmp_path / "runtime" / "agents"
    seeds.mkdir(parents=True)
    runtime.mkdir(parents=True)
    (seeds / "a1").mkdir()
    (seeds / "a1" / "AGENT.md").write_text("---\nversion: 2.0.0\n---\nSEED\n", encoding="utf-8")
    (runtime / "a1").mkdir()
    (runtime / "a1" / "AGENT.md").write_text("---\nversion: 1.0.0\n---\nOLD\n", encoding="utf-8")
    monkeypatch.setattr(sync, "agent_seeds_dir", lambda: seeds)
    monkeypatch.setattr(sync, "runtime_agents_dir", lambda: runtime)

    blocked = sync.install_workspace_agent_seed("a1", force=False)
    assert blocked["ok"] is False and blocked["status"] == "exists"
    ok = sync.install_workspace_agent_seed("a1", force=True)
    assert ok["ok"] is True and ok["status"] == "reinstalled"
    assert "SEED" in (runtime / "a1" / "AGENT.md").read_text(encoding="utf-8")
