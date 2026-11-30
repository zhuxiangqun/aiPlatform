"""Curated SFT export + feedback marking for 小朱 trajectories."""
import json
from pathlib import Path

import pytest

from core.apps.digital_human.service.trajectory_collector import (
    collect_turn,
    export_curated_sharegpt_dataset,
    infer_feedback_from_user,
    mark_feedback,
)


@pytest.fixture
def traj_dir(tmp_path, monkeypatch):
    d = tmp_path / "trajectories"
    d.mkdir()
    monkeypatch.setattr(
        "core.apps.digital_human.service.trajectory_collector._TRAJ_DIR",
        d,
    )
    return d


def test_infer_feedback():
    assert infer_feedback_from_user("讲得对")["rating"] == "good"
    bad = infer_feedback_from_user("不对，应该是走 /app/factory")
    assert bad["rating"] == "bad"
    assert "factory" in bad["correction"]
    assert infer_feedback_from_user("工作区有哪些 Skill") is None


def test_mark_good_and_export(traj_dir, tmp_path):
    sid = "dh_test_good"
    collect_turn(sid, "user", "选模怎么走？")
    collect_turn(sid, "assistant", "走 purpose → unified_pipeline")
    assert mark_feedback(sid, "good")["ok"] is True
    out = export_curated_sharegpt_dataset(output_dir=str(tmp_path / "train"), session_filter=sid)
    assert out["samples"] == 1
    lines = Path(out["output_path"]).read_text(encoding="utf-8").strip().splitlines()
    sample = json.loads(lines[0])
    assert sample["conversations"][0]["value"] == "选模怎么走？"
    assert "unified_pipeline" in sample["conversations"][1]["value"]
    assert sample["meta"]["quality"] == "good"


def test_mark_bad_with_gold(traj_dir, tmp_path):
    sid = "dh_test_gold"
    collect_turn(sid, "user", "做应用去哪？")
    collect_turn(sid, "assistant", "去 Agents 页")
    r = mark_feedback(sid, "bad", correction="不对，应该是 /app/factory")
    assert r["ok"] and r["has_gold"]
    out = export_curated_sharegpt_dataset(output_dir=str(tmp_path / "train"), session_filter=sid)
    assert out["samples"] == 1
    sample = json.loads(Path(out["output_path"]).read_text(encoding="utf-8").strip())
    assert sample["meta"]["quality"] == "gold"
    assert "/app/factory" in sample["conversations"][1]["value"]


def test_uncurated_not_exported(traj_dir, tmp_path):
    sid = "dh_noise"
    collect_turn(sid, "user", "hi")
    collect_turn(sid, "assistant", "hello")
    out = export_curated_sharegpt_dataset(output_dir=str(tmp_path / "train"), session_filter=sid)
    assert out["samples"] == 0


def test_seed_sharegpt_export(tmp_path):
    from core.apps.digital_human.service.trajectory_collector import export_seed_sharegpt_dataset

    out_dir = tmp_path / "train"
    r1 = export_seed_sharegpt_dataset(output_dir=str(out_dir), force=True)
    assert r1["samples"] >= 4
    path = Path(r1["output_path"])
    assert path.name == "sft_digital_human_seed.jsonl"
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    sample = json.loads(lines[0])
    assert sample["meta"]["quality"] == "seed"
    assert sample["conversations"][0]["from"] == "human"
    assert "unified_pipeline" in path.read_text(encoding="utf-8")
    r2 = export_seed_sharegpt_dataset(output_dir=str(out_dir), force=False)
    assert r2["samples"] == r1["samples"]
    assert "exists" in (r2.get("note") or "")


def test_trajectory_tenant_isolation(traj_dir):
    """Same session id under different tenants must not share「本会话刚才」."""
    from core.apps.digital_human.service.trajectory_collector import (
        recent_session_turns,
        session_file_path,
    )

    sid = "dh_shared_sid"
    collect_turn(sid, "user", "tenant-a 问", tenant_id="tenant_a")
    collect_turn(sid, "assistant", "tenant-a 答", tenant_id="tenant_a")
    collect_turn(sid, "user", "tenant-b 问", tenant_id="tenant_b")
    collect_turn(sid, "assistant", "tenant-b 答", tenant_id="tenant_b")

    path_a = session_file_path(sid, "tenant_a")
    path_b = session_file_path(sid, "tenant_b")
    assert path_a != path_b
    assert path_a.is_file() and path_b.is_file()
    assert "tenants/tenant_a" in str(path_a).replace("\\", "/")
    assert "tenants/tenant_b" in str(path_b).replace("\\", "/")

    turns_a = recent_session_turns(sid, tenant_id="tenant_a")
    turns_b = recent_session_turns(sid, tenant_id="tenant_b")
    assert any("tenant-a" in t["content"] for t in turns_a)
    assert all("tenant-b" not in t["content"] for t in turns_a)
    assert any("tenant-b" in t["content"] for t in turns_b)
    assert all("tenant-a" not in t["content"] for t in turns_b)


def test_trajectory_legacy_flat_fallback(traj_dir):
    """Unread scoped path may fall back to pre-isolation flat jsonl."""
    from core.apps.digital_human.service.trajectory_collector import recent_session_turns

    sid = "dh_legacy"
    flat = traj_dir / f"{sid}.jsonl"
    flat.write_text(
        '{"id":"%s","role":"user","content":"旧路径问","timestamp":1}\n'
        '{"id":"%s","role":"assistant","content":"旧路径答","timestamp":2}\n'
        % (sid, sid),
        encoding="utf-8",
    )
    turns = recent_session_turns(sid, tenant_id="default")
    assert any("旧路径" in t["content"] for t in turns)
