"""工厂 HITL 预审 + BOM 回写 / 仅落盘 SSOT（§10 迭代 A）。"""

from __future__ import annotations

import json

import pytest


def test_backfill_capability_bom_adds_disk_only():
    from core.harness.maintenance.asset_admit import backfill_capability_bom

    arch = {
        "capability_bom": [
            {"kind": "skill", "name": "foo", "bind_or_create": "create"},
        ]
    }
    out = backfill_capability_bom(
        arch,
        [{"kind": "skill", "name": "video_qa"}, {"kind": "skill", "name": "foo"}],
    )
    assert out["ok"] is True
    names = {
        b["name"]
        for b in out["architecture"]["capability_bom"]
        if isinstance(b, dict) and b.get("kind") == "skill"
    }
    assert "video_qa" in names and "foo" in names
    assert {"kind": "skill", "name": "video_qa"} in out["added"]
    assert any(s.get("reason") == "already_in_bom" for s in out["skipped"])


def test_inventory_disk_only_blocks_when_hard(tmp_path, monkeypatch):
    from core.harness.maintenance.asset_admit import list_factory_app_asset_inventory

    app = tmp_path / "demo"
    (app / "skills" / "orphan").mkdir(parents=True)
    (app / "skills" / "orphan" / "SKILL.md").write_text("---\nname: orphan\n---\n", encoding="utf-8")
    monkeypatch.setattr(
        "core.harness.maintenance.asset_admit._factory_app_root",
        lambda _n: app,
    )
    monkeypatch.setenv("AIPLAT_FACTORY_ASSET_SSOT", "hard")
    arch = {"capability_bom": [{"kind": "skill", "name": "listed", "bind_or_create": "create"}]}
    out = list_factory_app_asset_inventory("demo", architecture=arch)
    assert out["disk_only_count"] >= 1
    assert out["deploy_blocked"] is True
    assert any(a.get("id") == "backfill_bom" for a in out.get("actions") or [])

    monkeypatch.setenv("AIPLAT_FACTORY_ASSET_SSOT", "soft")
    out2 = list_factory_app_asset_inventory("demo", architecture=arch)
    assert out2["deploy_blocked"] is False

    # 无 BOM：可列出仅落盘，但不因 SSOT 误拦（架构尚未开单）
    monkeypatch.setenv("AIPLAT_FACTORY_ASSET_SSOT", "hard")
    out3 = list_factory_app_asset_inventory("demo", architecture=None)
    assert out3["disk_only_count"] >= 1
    assert out3["deploy_blocked"] is False


def test_sync_architecture_backfills_bom_from_product_skills():
    from core.harness.execution.factory_artifact_sanitize import (
        sync_architecture_from_agent_app,
    )

    arch = json.dumps(
        {
            "agents": [{"name": "orch", "skills": ["foo"]}],
            "skill_routing": {"foo": "orch"},
            "capability_bom": [
                {"kind": "skill", "name": "foo", "bind_or_create": "create"},
            ],
        },
        ensure_ascii=False,
    )
    agent_app = (
        "## FILE: apps/x/agent_manifest.json\n"
        + json.dumps(
            {
                "agents": [{"name": "orch", "skills": ["foo", "video_qa"]}],
                "skill_routing": {"foo": "orch", "video_qa": "orch"},
            },
            ensure_ascii=False,
        )
        + "\n## FILE: apps/x/skills/foo/SKILL.md\n---\nname: foo\n---\nbody\n"
        + "## FILE: apps/x/skills/video_qa/SKILL.md\n---\nname: video_qa\n---\nbody\n"
    )
    out, meta = sync_architecture_from_agent_app(arch, agent_app)
    obj = json.loads(out)
    bom_names = {
        b["name"]
        for b in obj.get("capability_bom") or []
        if isinstance(b, dict) and b.get("kind") == "skill"
    }
    assert "video_qa" in bom_names
    assert "video_qa" in (meta.get("bom_disk_backfilled") or [])


def test_factory_hitl_prereview_l0_empty_tests_and_no_auto_reject(monkeypatch):
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview
    from core.harness.decision_shadow.config import DecisionShadowConfig

    monkeypatch.delenv("AIPLAT_FACTORY_HITL_PREREVIEW_AUTO_REJECT", raising=False)
    # 无 Ollaya endpoint 时 L1 skipped（强制空 endpoint，避免 YAML 基线干扰）
    monkeypatch.setattr(
        "core.harness.decision_shadow.config.load_decision_shadow_config",
        lambda: DecisionShadowConfig(endpoint=""),
    )
    result = factory_hitl_prereview(
        artifact_key="test_cases",
        payload=json.dumps({"test_questions": []}),
        stage_id="qa_agent",
    )
    assert result["ok"] is True
    assert result["auto_reject"] is False
    assert result["adopt_mode"] == "reject_with_feedback"
    assert result["severity"] == "block"
    assert any(f.get("code") == "tests_empty" for f in result["findings"])
    assert "auto prereview" in (result.get("feedback_blob") or "")
    assert (result.get("level1") or {}).get("status") == "skipped"


def test_attach_hitl_prereview_writes_state():
    from core.harness.execution.factory_hitl_prereview import attach_hitl_prereview

    state = {
        "_hitl_output_artifact": "architecture",
        "_hitl_stage_id": "architect_agent",
        "architecture": {
            "raw_output": json.dumps(
                {"capability_bom": [], "agents": []},
                ensure_ascii=False,
            )
        },
    }
    out = attach_hitl_prereview(state)
    assert "_hitl_prereview" in state
    assert state["_hitl_prereview"]["ok"] is True
    assert out["artifact_key"] == "architecture"


def test_videosense_rule_replay_bom_backfill_and_invoke_scope(tmp_path, monkeypatch):
    """A.5 规则回放：video_qa 仅落盘可补 BOM；错绑只计可改绑子集。

    不跑真实 VideoSense 流水线：用最小产物复现方案 S1/S3 规则。
    """
    from core.harness.execution.factory_artifact_sanitize import (
        sync_architecture_from_agent_app,
    )
    from core.harness.execution.factory_fix_plan import plan_fix_from_report
    from core.harness.maintenance.asset_admit import (
        backfill_capability_bom,
        list_factory_app_asset_inventory,
    )

    # --- S1：落盘有 video_qa、BOM 无 → sync 回写；inventory 不再仅落盘 ---
    arch = json.dumps(
        {
            "agents": [{"name": "orch", "skills": ["video_downloader"]}],
            "skill_routing": {"video_downloader": "orch"},
            "capability_bom": [
                {
                    "kind": "skill",
                    "name": "video_downloader",
                    "bind_or_create": "create",
                }
            ],
        },
        ensure_ascii=False,
    )
    agent_app = (
        "## FILE: apps/videosense/agent_manifest.json\n"
        + json.dumps(
            {
                "agents": [
                    {
                        "name": "orch",
                        "skills": ["video_downloader", "video_qa"],
                    }
                ],
                "skill_routing": {
                    "video_downloader": "orch",
                    "video_qa": "orch",
                },
            },
            ensure_ascii=False,
        )
        + "\n## FILE: apps/videosense/skills/video_downloader/SKILL.md\n"
        "---\nname: video_downloader\n---\nx\n"
        "## FILE: apps/videosense/skills/video_qa/SKILL.md\n"
        "---\nname: video_qa\n---\ny\n"
    )
    out, meta = sync_architecture_from_agent_app(arch, agent_app)
    obj = json.loads(out)
    bom_names = {
        b["name"]
        for b in obj.get("capability_bom") or []
        if isinstance(b, dict) and b.get("kind") == "skill"
    }
    assert "video_qa" in bom_names
    assert "video_qa" in (meta.get("bom_disk_backfilled") or [])

    app = tmp_path / "videosense"
    for sk in ("video_downloader", "video_qa"):
        d = app / "skills" / sk
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(f"---\nname: {sk}\n---\n", encoding="utf-8")
    monkeypatch.setattr(
        "core.harness.maintenance.asset_admit._factory_app_root",
        lambda _n: app,
    )
    monkeypatch.setenv("AIPLAT_FACTORY_ASSET_SSOT", "hard")
    # 回放「补开前」：旧 arch 无 video_qa → 仅落盘阻断
    inv_before = list_factory_app_asset_inventory(
        "videosense",
        architecture=json.loads(arch),
    )
    assert any(
        i.get("name") == "video_qa" and i.get("status") == "仅落盘"
        for i in (inv_before.get("items") or [])
    )
    assert inv_before.get("deploy_blocked") is True
    bf = backfill_capability_bom(
        json.loads(arch),
        [{"kind": "skill", "name": "video_qa"}],
    )
    inv_after = list_factory_app_asset_inventory(
        "videosense", architecture=bf["architecture"]
    )
    row = next(
        i
        for i in (inv_after.get("items") or [])
        if i.get("kind") == "skill" and i.get("name") == "video_qa"
    )
    assert row.get("status") == "新建·已落盘"
    assert inv_after.get("deploy_blocked") is False

    # --- S3：TQ-009 错绑可改；TQ-011 假红不计进 fixable ---
    team = [
        {"agent_id": "qa_agent", "agent_name": "测试经理", "order": 4},
        {"agent_id": "test_executor", "agent_name": "测执", "order": 5},
    ]
    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-009",
                "question": "对视频执行画面分析",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["frames"]},
                },
                "asserts": [{"type": "result.contains", "text": "keyframes"}],
            },
            {
                "id": "TQ-011",
                "question": "无音轨时跳过语音",
                "invoke": {
                    "skill": "speech_analyzer",
                    "params": {"modalities": ["transcript"]},
                },
                "asserts": [{"type": "result.contains", "text": "ideal_field_xyz"}],
            },
        ],
    }
    report = {
        "bug_summary": {
            "total_bugs": 2,
            "bugs": [
                {"id": "BUG-009", "test_id": "TQ-009", "failures": ["missing:keyframes"]},
                {
                    "id": "BUG-011",
                    "test_id": "TQ-011",
                    "failures": ["missing:ideal_field_xyz"],
                },
            ],
        },
        "test_results": [
            {"id": "TQ-009", "result": "FAIL"},
            {"id": "TQ-011", "result": "FAIL"},
        ],
    }
    plan = plan_fix_from_report(
        "videosense-replay", report, team, test_cases=tc, invoke_ollaya=False
    )
    if plan.get("mode") != "deterministic_invoke_skill_realign":
        pytest.skip("环境未触发 role realign（Path0 defaults）")
    assert "TQ-009" in (plan.get("fixable_bug_ids") or [])
    assert "TQ-011" not in (plan.get("fixable_bug_ids") or [])
    assert plan.get("total_bugs") == plan.get("fixable_count")
    assert int(plan.get("other_bug_count") or 0) >= 1


def test_finalize_upstream_test_cases_invoke_gate_writes_back():
    """测执入口：错绑 ingress 的画面题应写回 role default。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_artifact_sanitize import (
        finalize_upstream_test_cases_invoke_gate,
    )
    from core.harness.maintenance.asset_boundary import (
        default_platform_skill_for_role,
        load_asset_boundary_rules,
    )

    load_asset_boundary_rules.cache_clear()
    want = default_platform_skill_for_role("vision") or "vision_analyzer"
    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-V",
                "question": "对视频执行画面分析",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["frames"]},
                },
                "asserts": [{"type": "result.contains", "text": "keyframes"}],
            }
        ],
    }
    state = {
        "test_cases": {"raw_output": json.dumps(tc, ensure_ascii=False)},
        "agent_app": {
            "raw_output": json.dumps(
                {"skill_routing": {want: "orch", "video_downloader": "orch"}},
                ensure_ascii=False,
            )
        },
    }
    stage = SimpleNamespace(
        quality_gate={"finalize_upstream_test_cases": True, "routing_artifact": "agent_app"}
    )
    meta = finalize_upstream_test_cases_invoke_gate(state, stage=stage)
    assert meta.get("ok") is True
    raw2 = str((state.get("test_cases") or {}).get("raw_output") or "")
    obj2 = json.loads(raw2)
    skill = (
        (obj2["test_questions"][0].get("invoke") or {}).get("skill")
        or obj2["test_questions"][0].get("target_skill")
    )
    assert skill == want
    assert meta.get("changed") is True
