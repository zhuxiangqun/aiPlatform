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


def test_factory_hitl_prereview_l0_flags_wrong_invoke_skill():
    """L0 必须标出 frame_analysis 错绑 download / 四类分析错绑 speech。"""
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview
    from core.harness.maintenance.asset_boundary import load_asset_boundary_rules

    load_asset_boundary_rules.cache_clear()
    payload = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-006",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"analysis": ["frame_analysis"]},
                },
                "asserts": [{"type": "result.contains", "field": "frame_analysis"}],
            },
            {
                "id": "TQ-013",
                "invoke": {
                    "skill": "speech_analyzer",
                    "params": {
                        "analysis": [
                            "speech_transcription",
                            "frame_analysis",
                            "subtitle_extraction",
                            "speech_analysis",
                        ]
                    },
                },
                "asserts": [
                    {"type": "result.contains", "field": "transcript"},
                    {"type": "result.contains", "field": "frame_analysis"},
                    {"type": "result.contains", "text": "keyframes"},
                ],
            },
        ],
    }
    result = factory_hitl_prereview(
        artifact_key="test_cases",
        payload=json.dumps(payload, ensure_ascii=False),
        stage_id="qa_agent",
        skip_l1=True,
    )
    codes = [f.get("code") for f in (result.get("findings") or [])]
    assert "wrong_invoke_skill" in codes
    blob = result.get("feedback_blob") or ""
    assert "frame_analyzer" in blob
    assert "report_json_export" in blob


def test_l1_maps_none_concern_to_top_prob_when_reject(monkeypatch):
    """reject + primary_concern=none → 取 concern_probs 最高非 none。"""
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")

    def _fake_decide(**kwargs):
        return {
            "ok": True,
            "shadow_choice": "reject",
            "confidence": 0.4,
            "probs": {"approve": 0.2, "revise": 0.2, "reject": 0.6},
            "primary_concern": "none",
            "concern_probs": {
                "none": 0.41,
                "other": 0.18,
                "weak_ac": 0.14,
                "thin_spec": 0.13,
            },
            "passable_noul": 0.5,
            "risk_score": 1.4,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    result = factory_hitl_prereview(
        artifact_key="prd",
        payload=json.dumps(
            {
                "title": "demo",
                "functional_requirements": [{"id": "FR-1", "title": "t"}],
                "user_stories": [{"id": "US-1"}],
            },
            ensure_ascii=False,
        ),
        stage_id="pm_agent",
    )
    l1 = result.get("level1") or {}
    assert l1.get("choice") == "reject"
    assert l1.get("primary_concern") == "other"
    assert l1.get("concern_fallback") is True
    assert "其他" in str(l1.get("concern_label") or "")


def test_factory_hitl_prereview_l1_surfaces_ollaya_calibration(monkeypatch):
    """L1 须透传 Ollaya choice 把握 / 可过关 noul / 风险分（辅助人审，不自动裁决）。"""
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")

    def _fake_decide(**kwargs):
        assert kwargs.get("kind") == "factory_hitl_prereview"
        state = str(kwargs.get("decision_state") or "")
        assert "test_questions_count=" in state or "invoke.skill" in state
        return {
            "ok": True,
            "shadow_choice": "revise",
            "confidence": 0.71,
            "probs": {"approve": 0.18, "revise": 0.57, "reject": 0.25},
            "primary_concern": "weak_ac",
            "passable_noul": 0.39,
            "risk_score": 0.61,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    payload = {
        "test_questions": [
            {
                "id": "TQ-001",
                "invoke": {"skill": "video_qa"},
                "asserts": [{"type": "result.contains", "field": "answer"}],
            }
        ]
    }
    result = factory_hitl_prereview(
        artifact_key="test_cases",
        payload=json.dumps(payload, ensure_ascii=False),
        stage_id="qa_agent",
    )
    l1 = result.get("level1") or {}
    assert l1.get("status") == "ok"
    assert l1.get("choice") == "revise"
    assert l1.get("confidence") == pytest.approx(0.71)
    assert l1.get("passable_noul") == pytest.approx(0.39)
    assert l1.get("risk_score") == pytest.approx(0.61)
    assert l1.get("primary_concern") == "weak_ac"
    assert "验收" in str(l1.get("concern_label") or "")
    assert (l1.get("probs") or {}).get("revise") == pytest.approx(0.57)
    blob = result.get("feedback_blob") or ""
    assert "confidence=" in blob and "passable=" in blob
    assert "concern=" in blob


def test_factory_hitl_prereview_marks_soft_advisory_when_weak_upstream(
    monkeypatch,
):
    """低把握 upstream_gap + 定性缺口 → soft_advisory，勿当硬拦。"""
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")

    def _fake_decide(**kwargs):
        return {
            "ok": True,
            "shadow_choice": "reject",
            "confidence": 0.25,
            "probs": {"approve": 0.4, "revise": 0.2, "reject": 0.4},
            "primary_concern": "upstream_gap",
            "passable_noul": 0.55,
            "risk_score": 0.4,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    # 有确认基线且产物覆盖 FR → 无硬缺口，仅定性兜底
    state = {
        "prd_data": {
            "title": "T",
            "functional_requirements": [{"id": "FR-1", "title": "登录"}],
        },
        "prd": json.dumps(
            {
                "title": "T",
                "functional_requirements": [{"id": "FR-1", "title": "登录"}],
            },
            ensure_ascii=False,
        ),
    }
    result = factory_hitl_prereview(
        artifact_key="prd",
        payload=state["prd"],
        stage_id="pm_agent",
        state=state,
        input_artifacts=["prd_data"],
    )
    l1 = result.get("level1") or {}
    assert l1.get("status") == "ok"
    assert l1.get("choice") == "reject"
    assert l1.get("soft_advisory") is True
    assert "prefer human approve" in str(l1.get("note") or "")
    assert "no hard gaps" in str(l1.get("concern_label") or "")


def test_hydrate_artifact_prereviews_fills_reconstructed_state(tmp_path):
    """get_full_state 形态（只有 raw_output）读时必须补出 _hitl_prereviews。"""
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )
    from core.harness.maintenance.asset_boundary import load_asset_boundary_rules

    load_asset_boundary_rules.cache_clear()
    state = {
        "output_dir": str(tmp_path),
        "test_cases": {
            "raw_output": json.dumps(
                {
                    "test_questions": [
                        {
                            "id": "TQ-006",
                            "invoke": {
                                "skill": "video_downloader",
                                "params": {"analysis": ["frame_analysis"]},
                            },
                            "asserts": [
                                {"type": "result.contains", "field": "frame_analysis"}
                            ],
                        }
                    ]
                },
                ensure_ascii=False,
            )
        },
    }
    out = hydrate_artifact_prereviews(state, skip_l1=True)
    assert out.get("ok") is True
    assert "test_cases" in (state.get("_hitl_prereviews") or {})
    assert (state["test_cases"].get("prereview") or {}).get("ok") is True
    codes = [
        f.get("code")
        for f in (state["_hitl_prereviews"]["test_cases"].get("findings") or [])
    ]
    assert "wrong_invoke_skill" in codes
    assert (tmp_path / "_hitl_prereviews.json").is_file()


def test_hydrate_fills_skip_l1_stub_with_ollaya(tmp_path, monkeypatch):
    """读路径 skip_l1 占位必须被补成可展示的 Ollaya L1，并写回 sidecar。"""
    from core.harness.execution import factory_hitl_prereview as mod
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )

    monkeypatch.setattr(
        mod,
        "_run_l1",
        lambda *a, **k: {
            "ok": True,
            "status": "ok",
            "choice": "revise",
            "note": "ollaya says revise invoke",
            "reason": "",
            "confidence": 0.66,
            "passable_noul": 0.4,
            "probs": {"approve": 0.2, "revise": 0.6, "reject": 0.2},
            "primary_concern": "other",
            "concern_label": "其他质量问题",
        },
    )
    state = {
        "output_dir": str(tmp_path),
        "frontend_pages": {
            "raw_output": "# page\nhello",
            "prereview": {
                "ok": True,
                "artifact_key": "frontend_pages",
                "level0": {"ok": True, "severity": "info", "findings": []},
                "level1": {
                    "ok": False,
                    "status": "skipped",
                    "reason": "skip_l1",
                    "note": "L0 only",
                },
                "findings": [],
                "severity": "info",
                "recommendation": "approve",
            },
        },
        "_hitl_prereviews": {
            "frontend_pages": {
                "ok": True,
                "artifact_key": "frontend_pages",
                "level0": {"ok": True, "severity": "info", "findings": []},
                "level1": {
                    "ok": False,
                    "status": "skipped",
                    "reason": "skip_l1",
                    "note": "L0 only",
                },
                "findings": [],
                "severity": "info",
                "recommendation": "approve",
            }
        },
    }
    # 先把 skip_l1 占位写入 sidecar（模拟旧读路径污染）
    (tmp_path / "_hitl_prereviews.json").write_text(
        json.dumps(state["_hitl_prereviews"], ensure_ascii=False),
        encoding="utf-8",
    )
    out = hydrate_artifact_prereviews(state, skip_l1=False, fill_missing_l1=True)
    assert out.get("ok") is True
    assert "frontend_pages" in (out.get("l1_filled") or [])
    l1 = (state["_hitl_prereviews"]["frontend_pages"].get("level1") or {})
    assert l1.get("status") == "ok"
    assert l1.get("choice") == "revise"
    disk = json.loads((tmp_path / "_hitl_prereviews.json").read_text(encoding="utf-8"))
    assert (disk["frontend_pages"].get("level1") or {}).get("status") == "ok"


def test_hydrate_preserves_existing_ollaya_l1(tmp_path, monkeypatch):
    """已有带校准量的 L1 时不得被 L0 重算冲掉。"""
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )

    calls = {"n": 0}

    def _boom(*a, **k):
        calls["n"] += 1
        raise AssertionError("should not re-call factory_hitl_prereview for L1-ok")

    monkeypatch.setattr(
        "core.harness.execution.factory_hitl_prereview.factory_hitl_prereview",
        _boom,
    )
    good = {
        "ok": True,
        "artifact_key": "prd",
        "level0": {"ok": True, "severity": "info", "findings": []},
        "level1": {
            "ok": True,
            "status": "ok",
            "choice": "approve",
            "note": "keep me",
            "reason": "",
            "confidence": 0.8,
            "passable_noul": 0.75,
            "probs": {"approve": 0.8, "revise": 0.15, "reject": 0.05},
            "primary_concern": "none",
            "concern_label": "无明显问题",
        },
        "findings": [],
        "severity": "info",
        "recommendation": "approve",
    }
    state = {
        "output_dir": str(tmp_path),
        "prd": {"raw_output": json.dumps({"functional_requirements": [{"id": "FR-1"}]})},
        "_hitl_prereviews": {"prd": good},
    }
    (tmp_path / "_hitl_prereviews.json").write_text(
        json.dumps({"prd": good}, ensure_ascii=False), encoding="utf-8"
    )
    out = hydrate_artifact_prereviews(state, skip_l1=False, fill_missing_l1=True)
    assert out.get("ok") is True
    assert calls["n"] == 0
    assert (state["_hitl_prereviews"]["prd"].get("level1") or {}).get("note") == "keep me"


def test_hydrate_refills_legacy_l1_missing_calibration(tmp_path, monkeypatch):
    """旧版仅 choice、无 confidence/noul 的 L1，读路径应补跑多题 decide。"""
    from core.harness.execution import factory_hitl_prereview as mod
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )

    monkeypatch.setattr(
        mod,
        "_run_l1",
        lambda *a, **k: {
            "ok": True,
            "status": "ok",
            "choice": "revise",
            "note": "calibrated",
            "reason": "",
            "confidence": 0.55,
            "passable_noul": 0.33,
            "probs": {"approve": 0.2, "revise": 0.5, "reject": 0.3},
            "risk_score": 0.5,
            "primary_concern": "thin_spec",
            "concern_label": "规格过薄/像壳子",
        },
    )
    legacy = {
        "ok": True,
        "artifact_key": "test_cases",
        "level0": {"ok": True, "severity": "warn", "findings": []},
        "level1": {
            "ok": True,
            "status": "ok",
            "choice": "approve",
            "note": "legacy choice only",
            "reason": "",
        },
        "findings": [],
        "severity": "warn",
        "recommendation": "revise",
    }
    state = {
        "output_dir": str(tmp_path),
        "test_cases": {
            "raw_output": json.dumps(
                {
                    "test_questions": [
                        {
                            "id": "TQ-1",
                            "invoke": {"skill": "video_qa"},
                            "asserts": [{"type": "result.contains"}],
                        }
                    ]
                }
            )
        },
        "_hitl_prereviews": {"test_cases": legacy},
    }
    (tmp_path / "_hitl_prereviews.json").write_text(
        json.dumps({"test_cases": legacy}, ensure_ascii=False), encoding="utf-8"
    )
    out = hydrate_artifact_prereviews(state, skip_l1=False, fill_missing_l1=True)
    assert "test_cases" in (out.get("l1_filled") or [])
    l1 = state["_hitl_prereviews"]["test_cases"]["level1"]
    assert l1.get("confidence") == pytest.approx(0.55)
    assert l1.get("passable_noul") == pytest.approx(0.33)
    assert l1.get("choice") == "revise"


def test_resolve_stage_input_artifact_keys_prefers_input_then_depends():
    """与生成同一规则：input_artifacts 优先；否则 depends_on→output_artifact。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_hitl_prereview import (
        resolve_stage_input_artifact_keys,
    )

    stage = SimpleNamespace(
        input_artifacts=["prd"],
        depends_on=["pm_agent"],
        agent_id="architect_agent",
    )
    assert resolve_stage_input_artifact_keys(stage) == ["prd"]

    stage2 = SimpleNamespace(
        input_artifacts=[], depends_on=["pm_agent"], agent_id="architect_agent"
    )
    stages = [
        SimpleNamespace(id="pm_agent", agent_id="pm_agent", output_artifact="prd"),
        SimpleNamespace(id="architect_agent", agent_id="architect_agent", output_artifact="architecture"),
    ]
    assert resolve_stage_input_artifact_keys(stage2, stages=stages) == ["prd"]
    assert resolve_stage_input_artifact_keys(
        stage2, stages=stages, stored_keys=["architecture"]
    ) == ["architecture"]


def test_resolve_stage_input_artifact_keys_falls_back_to_agent_contract(monkeypatch):
    """团队 stage 空声明时回退 Agent AGENT.md 契约（如 pm→prd_data）。"""
    from types import SimpleNamespace

    from core.harness.execution import factory_hitl_prereview as mod

    monkeypatch.setattr(
        "core.harness.execution.team_stage_wiring.load_agent_wiring_contract",
        lambda aid: {
            "input_artifacts": ["prd_data"] if aid == "pm_agent" else [],
            "depends_on": [],
            "output_artifact": "prd",
        },
    )
    stage = SimpleNamespace(agent_id="pm_agent", input_artifacts=[], depends_on=[])
    assert mod.resolve_stage_input_artifact_keys(stage) == ["prd_data"]


def test_l1_decision_state_includes_upstream_same_as_generate(monkeypatch):
    """L1 decision_state 须含 UPSTREAM 正文且 input_artifacts 键与生成配置一致。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")
    captured = {}

    def _fake_decide(**kwargs):
        captured["decision_state"] = str(kwargs.get("decision_state") or "")
        captured["extra"] = kwargs.get("extra")
        return {
            "ok": True,
            "shadow_choice": "revise",
            "confidence": 0.66,
            "probs": {"approve": 0.2, "revise": 0.5, "reject": 0.3},
            "primary_concern": "upstream_gap",
            "passable_noul": 0.4,
            "risk_score": 0.7,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    prd_body = (
        '{"title":"VideoSense PRD","functional_requirements":'
        '[{"id":"FR-1","title":"download video"}]}'
    )
    stage = SimpleNamespace(
        id="architect_agent",
        output_artifact="architecture",
        input_artifacts=["prd"],
    )
    state = {
        "prd": {"raw_output": prd_body},
        "architecture": {
            "raw_output": json.dumps(
                {"capability_bom": [], "agents": []},
                ensure_ascii=False,
            )
        },
    }
    result = factory_hitl_prereview(
        artifact_key="architecture",
        payload=state["architecture"],
        stage_id="architect_agent",
        state=state,
        stage=stage,
    )
    assert result.get("input_artifacts") == ["prd"]
    ds = captured.get("decision_state") or ""
    assert "UPSTREAM (same as generate)" in ds
    assert "ARTIFACT UNDER REVIEW" in ds
    assert "VideoSense PRD" in ds or "FR-1" in ds
    assert "download video" in ds or "FR-1" in ds
    assert "input_artifacts=['prd']" in ds or 'input_artifacts=["prd"]' in ds
    l1 = result.get("level1") or {}
    assert l1.get("primary_concern") == "upstream_gap"
    assert "上游" in str(l1.get("concern_label") or "")
    assert (captured.get("extra") or {}).get("has_upstream") is True


def test_l1_empty_input_artifacts_remaps_upstream_concern(monkeypatch):
    """无上游键（stage 空 + Agent 契约空）：题面标 ROOT；upstream_*→thin_spec。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")
    # 为什么：避免 pm_agent 种子契约 fill-empty 成 prd_data，本用例专测真·无上游
    monkeypatch.setattr(
        "core.harness.execution.team_stage_wiring.load_agent_wiring_contract",
        lambda aid: {
            "input_artifacts": [],
            "depends_on": [],
            "output_artifact": "",
        },
    )
    captured = {}

    def _fake_decide(**kwargs):
        captured["decision_state"] = str(kwargs.get("decision_state") or "")
        captured["extra"] = kwargs.get("extra")
        return {
            "ok": True,
            "shadow_choice": "reject",
            "confidence": 0.15,
            "probs": {"approve": 0.29, "revise": 0.28, "reject": 0.44},
            "primary_concern": "upstream_gap",
            "passable_noul": 0.57,
            "risk_score": 1.46,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    stage = SimpleNamespace(
        id="root_agent",
        agent_id="root_agent",
        output_artifact="prd",
        input_artifacts=[],
    )
    state = {
        "prd": {
            "raw_output": json.dumps(
                {
                    "title": "VideoSense",
                    "functional_requirements": [{"id": "FR-1"}],
                },
                ensure_ascii=False,
            )
        }
    }
    result = factory_hitl_prereview(
        artifact_key="prd",
        payload=state["prd"],
        stage_id="root_agent",
        state=state,
        stage=stage,
    )
    assert result.get("input_artifacts") == []
    ds = captured.get("decision_state") or ""
    assert "ROOT STAGE" in ds
    assert "input_artifacts=[]" in ds
    assert (captured.get("extra") or {}).get("has_upstream") is False
    l1 = result.get("level1") or {}
    assert l1.get("choice") == "reject"
    assert l1.get("primary_concern") == "thin_spec"
    assert l1.get("concern_fallback") is True
    assert "no_upstream" in str(l1.get("concern_fallback_from") or "")


def test_l1_pm_prd_data_baseline_is_upstream(monkeypatch):
    """团队声明 input_artifacts:[prd_data]：L1 证据含确认基线，可多键；upstream_gap 合法。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")
    captured = {}

    def _fake_decide(**kwargs):
        captured["decision_state"] = str(kwargs.get("decision_state") or "")
        captured["extra"] = kwargs.get("extra")
        return {
            "ok": True,
            "shadow_choice": "revise",
            "confidence": 0.55,
            "probs": {"approve": 0.3, "revise": 0.5, "reject": 0.2},
            "primary_concern": "upstream_gap",
            "passable_noul": 0.45,
            "risk_score": 1.2,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    stage = SimpleNamespace(
        id="pm_agent",
        output_artifact="prd",
        input_artifacts=["prd_data"],
    )
    state = {
        "prd_data": {
            "title": "VideoSense",
            "functional_requirements": [
                {"id": "FR-1", "title": "download video"},
            ],
        },
        "prd": {
            "raw_output": json.dumps(
                {
                    "title": "VideoSense",
                    "functional_requirements": [
                        {"id": "FR-1", "title": "download video"},
                    ],
                },
                ensure_ascii=False,
            )
        },
    }
    result = factory_hitl_prereview(
        artifact_key="prd",
        payload=state["prd"],
        stage_id="pm_agent",
        state=state,
        stage=stage,
    )
    assert result.get("input_artifacts") == ["prd_data"]
    ds = captured.get("decision_state") or ""
    assert "UPSTREAM (same as generate)" in ds
    assert "### prd_data" in ds or "prd_data" in ds
    assert "FR-1" in ds or "download video" in ds
    assert "ROOT STAGE" not in ds
    assert (captured.get("extra") or {}).get("has_upstream") is True
    l1 = result.get("level1") or {}
    assert l1.get("primary_concern") == "upstream_gap"
    assert not l1.get("concern_fallback")
    assert "confirmed baseline" in str(l1.get("concern_label") or "") or "upstream" in str(l1.get("primary_concern") or "")
    # FR-1 已覆盖：不得再塞同质「定性兜底」冒充可核对缺口（多产物会显示同一句）
    gaps = l1.get("gap_points") or []
    assert not gaps
    assert not any("structured check found no" in str(g) for g in gaps)
    blob = str(result.get("feedback_blob") or "")
    assert "MUST fix on regenerate" not in blob
    # 低把握 + 无硬缺口 → soft_advisory，文案在 note 而非 gap 列表
    assert l1.get("soft_advisory") is not True or "prefer human approve" in str(l1.get("note") or "")


def test_list_upstream_coverage_gaps_lists_missing_fr():
    """上游 FR 未出现在待审产物 → 可核对缺口句。"""
    from core.harness.execution.factory_hitl_prereview import (
        list_upstream_coverage_gaps,
    )

    state = {
        "prd_data": {
            "functional_requirements": [
                {"id": "FR-1", "title": "download video"},
                {"id": "FR-2", "title": "transcribe audio"},
            ],
        },
    }
    art = {
        "functional_requirements": [
            {"id": "FR-1", "title": "download video"},
        ],
    }
    gaps = list_upstream_coverage_gaps(
        state,
        ["prd_data"],
        artifact_text=json.dumps(art, ensure_ascii=False),
        artifact_obj=art,
    )
    assert any("FR-2" in g for g in gaps)
    assert any("confirmed baseline" in g for g in gaps)
    assert not any("FR-1" in g and "not found" in g for g in gaps)


def test_list_upstream_coverage_gaps_fr1_not_covered_by_fr10():
    """``FR-1`` 不得因 ``FR-10`` 子串而算已覆盖。"""
    from core.harness.execution.factory_hitl_prereview import (
        list_upstream_coverage_gaps,
    )

    state = {
        "prd_data": {
            "functional_requirements": [
                {"id": "FR-1", "title": "download video"},
            ],
        },
    }
    art = {
        "functional_requirements": [
            {"id": "FR-10", "title": "export report"},
        ],
    }
    gaps = list_upstream_coverage_gaps(
        state,
        ["prd_data"],
        artifact_text=json.dumps(art, ensure_ascii=False),
        artifact_obj=art,
    )
    assert any("FR-1" in g and "not found" in g for g in gaps)


def test_l1_gap_points_when_upstream_fr_missing(monkeypatch):
    """upstream_gap + 缺 FR → level1.gap_points 含具体 id。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")

    def _fake_decide(**kwargs):
        return {
            "ok": True,
            "shadow_choice": "revise",
            "confidence": 0.7,
            "probs": {"approve": 0.2, "revise": 0.6, "reject": 0.2},
            "primary_concern": "upstream_gap",
            "passable_noul": 0.35,
            "risk_score": 1.5,
        }

    monkeypatch.setattr(
        "core.harness.decision_shadow.independent_decide",
        _fake_decide,
    )
    stage = SimpleNamespace(
        id="pm_agent",
        output_artifact="prd",
        input_artifacts=["prd_data"],
    )
    state = {
        "prd_data": {
            "functional_requirements": [
                {"id": "FR-9", "title": "voice QA"},
                {"id": "FR-10", "title": "export report"},
            ],
        },
        "prd": {
            "raw_output": json.dumps(
                {
                    "title": "thin",
                    "functional_requirements": [
                        {"id": "FR-9", "title": "voice QA"},
                    ],
                },
                ensure_ascii=False,
            )
        },
    }
    result = factory_hitl_prereview(
        artifact_key="prd",
        payload=state["prd"],
        stage_id="pm_agent",
        state=state,
        stage=stage,
    )
    l1 = result.get("level1") or {}
    gaps = l1.get("gap_points") or []
    assert any("FR-10" in g for g in gaps)
    assert "确认基线漏覆盖" in str(l1.get("concern_label") or "")


def test_hydrate_patches_gap_points_on_old_sidecar(tmp_path):
    """旧 L1 无 gap_points 时 hydrate 确定性补点，不重跑 Ollaya。"""
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )

    prd_payload = {
        "title": "thin",
        "functional_requirements": [
            {"id": "FR-9", "title": "voice QA"},
        ],
    }
    state = {
        "output_dir": str(tmp_path),
        "prd_data": {
            "functional_requirements": [
                {"id": "FR-9", "title": "voice QA"},
                {"id": "FR-10", "title": "export report"},
            ],
        },
        "prd": {
            "raw_output": json.dumps(prd_payload, ensure_ascii=False),
        },
        "_hitl_prereviews": {
            "prd": {
                "ok": True,
                "artifact_key": "prd",
                "stage_id": "pm_agent",
                "input_artifacts": ["prd_data"],
                "level0": {"ok": True, "findings": [], "severity": "info"},
                "level1": {
                    "ok": True,
                    "status": "ok",
                    "choice": "revise",
                    "primary_concern": "upstream_gap",
                    "concern_label": "相对确认基线漏覆盖/未兑现",
                    "confidence": 0.6,
                },
                "recommendation": "revise",
                "findings": [],
            }
        },
    }
    out = hydrate_artifact_prereviews(state, skip_l1=True, fill_missing_l1=False)
    assert "prd" in (out.get("hydrated") or [])
    pv = (state.get("_hitl_prereviews") or {}).get("prd") or {}
    gaps = ((pv.get("level1") or {}).get("gap_points")) or []
    assert any("FR-10" in g for g in gaps)
    fb = str(pv.get("feedback_blob") or "")
    assert "FR-10" in fb and "MUST fix" in fb
    # 二次 hydrate：缺口未变则不再改写
    out2 = hydrate_artifact_prereviews(state, skip_l1=True, fill_missing_l1=False)
    assert "prd" not in (out2.get("hydrated") or [])


def test_hydrate_refreshes_stale_missing_baseline_gaps(tmp_path):
    """sidecar 假缺口「基线在 state 缺失」在回填 prd_data 后应换成真实对照点。"""
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )
    from core.harness.execution.prd_quality_gate import seed_confirmed_prd_into_state

    baseline = {
        "title": "VideoSense",
        "functional_requirements": [
            {"id": "FR-001", "title": "接入"},
            {"id": "FR-002", "title": "画面分析"},
        ],
    }
    art = {
        "title": "VideoSense",
        "functional_requirements": [
            {"id": "FR-001", "title": "接入"},
        ],
    }
    state = {
        "output_dir": str(tmp_path),
        "prd": {"raw_output": json.dumps(art, ensure_ascii=False)},
        "_hitl_prereviews": {
            "prd": {
                "ok": True,
                "artifact_key": "prd",
                "input_artifacts": ["prd_data"],
                "level0": {"ok": True, "findings": [], "severity": "info"},
                "level1": {
                    "ok": True,
                    "status": "ok",
                    "choice": "reject",
                    "primary_concern": "upstream_gap",
                    "gap_points": [
                        "confirmed baseline (key prd_data) missing or empty in state",
                    ],
                    "confidence": 0.3,
                },
                "recommendation": "approve",
                "findings": [],
            }
        },
    }
    assert seed_confirmed_prd_into_state(state, baseline) is True
    # 模拟 get_full_state：丢掉内存 prd_data，只留落盘文件
    state.pop("prd_data", None)
    out = hydrate_artifact_prereviews(state, skip_l1=True, fill_missing_l1=False)
    assert "prd" in (out.get("hydrated") or [])
    assert isinstance(state.get("prd_data"), dict)
    gaps = (
        ((state.get("_hitl_prereviews") or {}).get("prd") or {})
        .get("level1", {})
        .get("gap_points")
        or []
    )
    assert gaps
    assert not any("missing or empty in state" in g for g in gaps)
    assert any("FR-002" in g for g in gaps)


def test_hydrate_reruns_stale_upstream_qualitative_only(tmp_path, monkeypatch):
    """基线已在、缺口仅定性兜底但仍挂 upstream_* → hydrate 强制补跑一次 L1。"""
    from core.harness.execution import factory_hitl_prereview as mod
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")
    calls = {"n": 0}

    def _fake_l1(key, text, l0, *, stage_id, obj=None, state=None, input_artifacts=None):
        calls["n"] += 1
        return {
            "ok": True,
            "status": "ok",
            "choice": "approve",
            "confidence": 0.55,
            "passable_noul": 0.7,
            "risk_score": 0.4,
            "primary_concern": "none",
            "concern_label": "",
            "gap_points": [],
            "note": "",
        }

    monkeypatch.setattr(mod, "_run_l1", _fake_l1)
    art = {
        "title": "VideoSense",
        "functional_requirements": [{"id": "FR-001", "title": "接入"}],
    }
    state = {
        "output_dir": str(tmp_path),
        "prd_data": {
            "title": "VideoSense",
            "functional_requirements": [{"id": "FR-001", "title": "接入"}],
        },
        "prd": {"raw_output": json.dumps(art, ensure_ascii=False)},
        "_hitl_prereviews": {
            "prd": {
                "ok": True,
                "artifact_key": "prd",
                "input_artifacts": ["prd_data"],
                "level0": {"ok": True, "findings": [], "severity": "info"},
                "level1": {
                    "ok": True,
                    "status": "ok",
                    "choice": "reject",
                    "confidence": 0.27,
                    "primary_concern": "upstream_gap",
                    "gap_points": [
                        "structured check found no concrete id/title gaps (qualitative; open full text vs upstream)"
                    ],
                },
                "recommendation": "approve",
                "findings": [],
            }
        },
    }
    out = hydrate_artifact_prereviews(state, skip_l1=False, fill_missing_l1=True)
    assert "prd" in (out.get("l1_filled") or [])
    assert calls["n"] == 1
    l1 = ((state.get("_hitl_prereviews") or {}).get("prd") or {}).get("level1") or {}
    assert l1.get("choice") == "approve"
    assert l1.get("rerun_after_baseline_restore") is True
    # 二次 hydrate 不得再打 L1
    out2 = hydrate_artifact_prereviews(state, skip_l1=False, fill_missing_l1=True)
    assert not (out2.get("l1_filled") or [])
    assert calls["n"] == 1


def test_hydrate_reuses_stored_input_artifacts_for_l1(tmp_path, monkeypatch):
    """sidecar 落盘的 input_artifacts 在补跑 L1 时必须复用同一键集。"""
    from core.harness.execution import factory_hitl_prereview as mod
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews,
    )

    monkeypatch.setenv("AIPLAT_FACTORY_PREREVIEW_JUDGE", "ollaya")
    seen = {}

    def _fake_l1(key, text, l0, *, stage_id, obj=None, state=None, input_artifacts=None):
        seen["input_artifacts"] = list(input_artifacts or [])
        seen["has_prd"] = bool(
            state and isinstance(state.get("prd"), dict) and state["prd"].get("raw_output")
        )
        return {
            "ok": True,
            "status": "ok",
            "choice": "revise",
            "confidence": 0.5,
            "passable_noul": 0.4,
            "risk_score": 0.6,
            "primary_concern": "upstream_gap",
            "concern_label": "相对上游漏实现/未兑现",
            "note": "",
        }

    monkeypatch.setattr(mod, "_run_l1", _fake_l1)
    state = {
        "output_dir": str(tmp_path),
        "prd": {
            "raw_output": json.dumps(
                {"title": "upstream-prd", "functional_requirements": [{"id": "FR-9"}]},
                ensure_ascii=False,
            )
        },
        "architecture": {
            "raw_output": json.dumps({"capability_bom": []}, ensure_ascii=False),
        },
        "_hitl_prereviews": {
            "architecture": {
                "ok": True,
                "artifact_key": "architecture",
                "stage_id": "architect_agent",
                "input_artifacts": ["prd"],
                "level0": {"ok": True, "findings": [], "severity": "info"},
                "level1": {
                    "ok": False,
                    "status": "skipped",
                    "reason": "skip_l1",
                    "note": "L0 only",
                },
                "recommendation": "approve",
                "findings": [],
            }
        },
    }
    out = hydrate_artifact_prereviews(state, skip_l1=False, fill_missing_l1=True)
    assert "architecture" in (out.get("l1_filled") or [])
    assert seen.get("input_artifacts") == ["prd"]
    assert seen.get("has_prd") is True
    archived = (state.get("_hitl_prereviews") or {}).get("architecture") or {}
    assert archived.get("input_artifacts") == ["prd"]


def test_attach_hitl_prereview_writes_state():
    from types import SimpleNamespace

    from core.harness.execution.factory_hitl_prereview import attach_hitl_prereview

    state = {
        "_hitl_output_artifact": "architecture",
        "_hitl_stage_id": "architect_agent",
        "prd": {"raw_output": '{"title":"p"}'},
        "architecture": {
            "raw_output": json.dumps(
                {"capability_bom": [], "agents": []},
                ensure_ascii=False,
            )
        },
    }
    stage = SimpleNamespace(
        id="architect_agent",
        output_artifact="architecture",
        input_artifacts=["prd"],
    )
    out = attach_hitl_prereview(state, stage=stage)
    assert "_hitl_prereview" in state
    assert state["_hitl_prereview"]["ok"] is True
    assert out["artifact_key"] == "architecture"
    assert out.get("input_artifacts") == ["prd"]
    # 按产物键归档 + 挂到产物上
    assert "architecture" in (state.get("_hitl_prereviews") or {})
    assert (state["architecture"].get("prereview") or {}).get("ok") is True
    assert (state["architecture"].get("prereview") or {}).get("input_artifacts") == ["prd"]


def test_record_stage_artifact_prereview_archives_without_current():
    """阶段落盘预审：写入归档，不覆盖 HITL 当前指针。"""
    from core.harness.execution.factory_hitl_prereview import (
        record_stage_artifact_prereview,
    )
    from types import SimpleNamespace

    state = {
        "_hitl_prereview": {"ok": True, "artifact_key": "prd", "keep": True},
        "test_cases": {
            "raw_output": json.dumps(
                {"mode": "agent_true_test", "test_questions": [{"id": "TQ-1"}]},
                ensure_ascii=False,
            )
        },
    }
    stage = SimpleNamespace(id="qa_agent", output_artifact="test_cases")
    out = record_stage_artifact_prereview(state, stage=stage)
    assert out.get("ok") is True
    assert out.get("artifact_key") == "test_cases"
    assert state["_hitl_prereview"].get("keep") is True  # 当前指针未覆盖
    assert "test_cases" in (state.get("_hitl_prereviews") or {})
    assert (state["test_cases"].get("prereview") or {}).get("artifact_key") == "test_cases"
    # test_report 跳过
    state["test_report"] = {"raw_output": "{}"}
    skip = record_stage_artifact_prereview(
        state, artifact_key="test_report"
    )
    assert skip.get("ok") is False
    assert skip.get("reason") == "skip_test_report"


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


def test_format_feedback_lists_gaps_as_must_fix():
    """同意预审驳回写入的 feedback_blob 须含可执行缺口清单。"""
    from core.harness.execution.factory_hitl_prereview import _format_feedback

    blob = _format_feedback(
        {"findings": []},
        {
            "status": "ok",
            "choice": "reject",
            "confidence": 0.21,
            "primary_concern": "upstream_gap",
            "concern_label": "相对上游漏覆盖/未兑现",
            "gap_points": [
                'prd FR 「FR-001」: 视频源接入',
                'prd US 「US-001」: 视频源接入',
            ],
        },
        recommendation="approve",
    )
    assert "MUST fix on regenerate" in blob
    assert "do not renumber" in blob
    assert "FR-001" in blob
    assert "US-001" in blob
