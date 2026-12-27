"""BOM 开单硬闸：默认 1 个 agent create；team 不豁免；显式 waiver 可放行。"""
from __future__ import annotations

import json

from core.harness.execution.factory_artifact_sanitize import sanitize_architecture_artifact
from core.harness.maintenance.asset_admit import (
    FAIL_BOM_MULTI_AGENT,
    validate_bom_agent_cardinality,
    validate_capability_bom,
)
from core.harness.maintenance.asset_boundary import load_asset_boundary_rules


def test_boundary_rules_expose_cardinality():
    data = load_asset_boundary_rules()
    card = data.get("cardinality") or {}
    assert int(card.get("max_agent_create") or 0) == 1
    assert card.get("fail_code") == FAIL_BOM_MULTI_AGENT


def test_single_agent_create_ok():
    bom = [
        {"kind": "agent", "name": "main", "bind_or_create": "create"},
        {"kind": "skill", "name": "do_work", "bind_or_create": "create"},
    ]
    r = validate_bom_agent_cardinality(bom)
    assert r["ok"] is True
    assert r["agent_create_count"] == 1
    assert r["team_create_count"] == 0


def test_multi_agent_without_team_fails():
    bom = [
        {"kind": "agent", "name": "a1", "bind_or_create": "create"},
        {"kind": "agent", "name": "a2", "bind_or_create": "create"},
        {"kind": "skill", "name": "s1", "bind_or_create": "create"},
    ]
    r = validate_bom_agent_cardinality(bom)
    assert r["ok"] is False
    assert r["agent_create_count"] == 2
    assert any(m.get("fail_code") == FAIL_BOM_MULTI_AGENT for m in r["mismatches"])


def test_multi_agent_with_team_still_fails():
    """team create 不豁免开单上限（防挂假 team 开舰队）。"""
    bom = [
        {"kind": "agent", "name": "orch", "bind_or_create": "create"},
        {"kind": "agent", "name": "worker", "bind_or_create": "create"},
        {"kind": "team", "name": "pipe", "bind_or_create": "create"},
    ]
    r = validate_bom_agent_cardinality(bom)
    assert r["ok"] is False
    assert r["team_create_count"] == 1
    assert any(m.get("fail_code") == FAIL_BOM_MULTI_AGENT for m in r["mismatches"])


def test_multi_agent_waiver_ok():
    bom = [
        {"kind": "agent", "name": "orch", "bind_or_create": "create"},
        {"kind": "agent", "name": "worker", "bind_or_create": "create"},
        {"kind": "team", "name": "pipe", "bind_or_create": "create"},
    ]
    arch = {
        "bom_multi_agent_waiver": True,
        "multi_agent_rationale": "正交子任务可并行隔离，单 Agent 上下文溢出",
    }
    r = validate_bom_agent_cardinality(bom, architecture=arch)
    assert r["ok"] is True
    assert r["waived"] is True


def test_bind_agents_do_not_count():
    bom = [
        {"kind": "agent", "name": "platform_a", "bind_or_create": "bind", "bind_target": "x"},
        {"kind": "agent", "name": "platform_b", "bind_or_create": "bind", "bind_target": "y"},
        {"kind": "agent", "name": "app_main", "bind_or_create": "create"},
    ]
    r = validate_bom_agent_cardinality(bom)
    assert r["ok"] is True
    assert r["agent_create_count"] == 1


def test_validate_capability_bom_includes_cardinality():
    bom = [
        {"kind": "agent", "name": "a1", "bind_or_create": "create"},
        {"kind": "agent", "name": "a2", "bind_or_create": "create"},
    ]
    # 无产物 → 也会有 product mismatch；但必须含 cardinality fail
    report = validate_capability_bom(bom, assets=[])
    assert report["bom_ok"] is False
    codes = {m.get("fail_code") for m in report["mismatches"]}
    assert FAIL_BOM_MULTI_AGENT in codes


def test_sanitize_architecture_remaps_bom_skills_and_blocks_fake_binds():
    """媒体 invent 名归一到 Path0；假 bind 从 BOM 剔除（不整管 hard-fail）。"""
    arch = {
        "title": "videosense",
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "agents": [
            {
                "name": "videosense_agent",
                "role": "worker",
                "responsibility": "x" * 80,
                "skills": ["video_download", "visual_analysis", "report_qa"],
            }
        ],
        "skill_routing": {
            "video_download": "videosense_agent",
            "visual_analysis": "videosense_agent",
            "report_qa": "videosense_agent",
        },
        "capability_bom": [
            {
                "kind": "agent",
                "name": "videosense_orchestrator",
                "reason": "责任单元",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "video_download",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "visual_analysis",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "report_qa",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
            {
                "kind": "mcp",
                "name": "asr_engine_mcp",
                "reason": "外接进程",
                "bind_or_create": "bind",
                "bind_target": "平台 ASR MCP",
            },
        ],
    }
    out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    obj = json.loads(out)
    bom_names = {
        (b.get("kind"), b.get("name"))
        for b in (obj.get("capability_bom") or [])
        if isinstance(b, dict)
    }
    assert ("skill", "video_downloader") in bom_names
    assert ("skill", "frame_analyzer") in bom_names
    assert ("skill", "video_qa") in bom_names
    assert ("agent", "videosense_agent") in bom_names
    assert ("skill", "video_download") not in bom_names
    remap = meta.get("capability_bom_skill_remapped") or {}
    assert remap.get("video_download") == "video_downloader"
    assert remap.get("videosense_orchestrator") == "videosense_agent"
    # 假 bind 从 BOM 剔除（不整管 hard-fail）
    assert not any(
        isinstance(b, dict)
        and b.get("bind_or_create") == "bind"
        and b.get("name") == "asr_engine_mcp"
        for b in (obj.get("capability_bom") or [])
    )
    dropped = meta.get("capability_bom_binds_dropped") or []
    assert any(d.get("bind_target") == "平台 ASR MCP" for d in dropped)
    assert meta.get("ok") is not False or not meta.get("contract_blocking")


def test_sanitize_architecture_blocks_multi_agent_bom():
    arch = {
        "title": "demo",
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "agents": [
            {
                "name": "a1",
                "role": "worker",
                "responsibility": "x" * 80,
                "skills": ["s1"],
            },
            {
                "name": "a2",
                "role": "worker",
                "responsibility": "y" * 80,
                "skills": ["s2"],
            },
        ],
        "skill_routing": {"s1": "a1", "s2": "a2"},
        "capability_bom": [
            {"kind": "agent", "name": "a1", "reason": "责任单元", "bind_or_create": "create"},
            {"kind": "agent", "name": "a2", "reason": "责任单元", "bind_or_create": "create"},
            {"kind": "skill", "name": "s1", "reason": "多步 SOP", "bind_or_create": "create"},
            {"kind": "skill", "name": "s2", "reason": "多步 SOP", "bind_or_create": "create"},
        ],
    }
    out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    assert meta.get("ok") is False
    assert FAIL_BOM_MULTI_AGENT in (meta.get("contract_blocking") or [])
    card = meta.get("bom_agent_cardinality") or {}
    assert card.get("ok") is False
    # 产物仍写出（供人修），但已标记 blocking
    obj = json.loads(out)
    assert isinstance(obj.get("capability_bom"), list)


def test_normalize_agent_app_layout_and_sanitize_pipeline_admit_ok():
    """done/answer 外壳 + 扁平 AGENT.md + 错名 → sanitize 后 admit bom_ok。"""
    from types import SimpleNamespace

    from core.harness.execution.factory_artifact_sanitize import (
        apply_stage_output_sanitizers,
        normalize_agent_app_layout,
    )
    from core.harness.maintenance.asset_admit import admit_agent_app_artifact

    arch = {
        "capability_bom": [
            {"kind": "agent", "name": "videosense_agent", "bind_or_create": "create"},
            {"kind": "skill", "name": "video_downloader", "bind_or_create": "create"},
            {"kind": "skill", "name": "frame_analyzer", "bind_or_create": "create"},
            {"kind": "skill", "name": "video_qa", "bind_or_create": "create"},
        ],
        "agents": [
            {
                "name": "videosense_agent",
                "skills": ["video_downloader", "frame_analyzer", "video_qa"],
            }
        ],
        "skill_routing": {
            "video_downloader": "videosense_agent",
            "frame_analyzer": "videosense_agent",
            "video_qa": "videosense_agent",
        },
    }
    # 模拟 llm oneshot：外壳 + 扁平路径 + orchestrator 名 + 只交 1 个 skill
    inner = (
        "## FILE: ~/.aiplat/apps/videosense/agent_manifest.json\n"
        "{\n"
        '  "app_name": "videosense",\n'
        '  "mode": "single",\n'
        '  "agents": [{"name": "videosense_orchestrator", "skills": '
        '["video_downloader", "frame_analyzer", "video_qa"]}],\n'
        '  "skill_routing": {'
        '"video_downloader": "videosense_orchestrator", '
        '"frame_analyzer": "videosense_orchestrator", '
        '"video_qa": "videosense_orchestrator"}\n'
        "}\n"
        "## FILE: ~/.aiplat/apps/videosense/AGENT.md\n"
        "---\nname: videosense_orchestrator\ndisplay_name: VS\n"
        "required_skills:\n  - video_downloader\n  - frame_analyzer\n  - video_qa\n---\n"
        "## SOP\n1. run\n## 反模式\n- no\n"
        "## FILE: ~/.aiplat/apps/videosense/skills/video_downloader/SKILL.md\n"
        "---\nname: video_downloader\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
    )
    # 字面量 \\n 粘连（破损 JSON answer）
    raw = '{"type":"done","answer":"' + inner.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"}'

    fixed, lmeta = normalize_agent_app_layout(raw, architecture=arch)
    assert lmeta.get("agent_renamed_to_bom", {}).get("to") == "videosense_agent"
    assert any(
        "agents/videosense_agent/AGENT.md" in (x.get("to") or "")
        for x in (lmeta.get("flat_agent_paths_fixed") or [])
    )
    assert "## FILE: ~/.aiplat/apps/videosense/agents/videosense_agent/AGENT.md" in fixed

    stage = SimpleNamespace(
        quality_gate={
            "admit_agent_app_receipt": True,
            "fail_on_admit_receipt": True,
            "fail_on_agent_app_contract": True,
            "architecture_artifact": "architecture",
        },
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=["architecture"],
        output_artifact="agent_app",
    )
    state = {
        "architecture": {"raw_output": json.dumps(arch, ensure_ascii=False)},
        "app_name": "videosense",
    }
    out, art, meta = apply_stage_output_sanitizers(
        stage=stage, state=state, result=raw, elapsed_sec=1.0
    )
    assert meta.get("normalize_agent_app_layout")
    batch = admit_agent_app_artifact(
        out, app_name="videosense", architecture=arch, scope="app"
    )
    assert batch.get("bom_ok") is True, batch.get("bom_mismatches")
    assert not (art.get("admit_receipt") or {}).get("fail_code") or batch.get("bom_ok")
