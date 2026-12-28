"""Tests for factory_artifact_sanitize helpers."""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

from core.harness.execution.factory_artifact_sanitize import (
    apply_stage_output_sanitizers,
    ensure_agent_app_cross_artifact_consistency,
    ensure_dual_ingest_stages,
    ensure_manifest_dual_ui_bindings,
    ensure_manifest_ui_binding_pair,
    ensure_platform_media_skill_contracts,
    ensure_result_dashboard_skill,
    ensure_wizard_stage_io,
    extract_real_http_routes,
    ensure_agent_app_skill_consistency,
    normalize_media_skill_names,
    repair_frontend_pages_with_prd,
    sanitize_architecture_artifact,
    sanitize_test_cases_artifact,
    strip_reasoning_preamble,
    sync_architecture_from_agent_app,
)


def test_strip_reasoning_preamble_to_file():
    raw = (
        "### 步骤1：分析\n方案 A\n\n"
        "## FILE: ~/.aiplat/apps/x/agent_manifest.json\n"
        '{"app_name":"x"}\n'
    )
    out = strip_reasoning_preamble(raw)
    assert out.lstrip().startswith("## FILE:")
    assert "步骤1" not in out.split("## FILE:")[0]


def test_strip_reasoning_preamble_to_json():
    raw = "步骤1：分析关键约束\n方案比较\n\n{\"title\": \"ok\"}"
    out = strip_reasoning_preamble(raw)
    assert out.lstrip().startswith("{")


def test_ensure_dual_ingest_adds_data_form_from_ui_bindings_only():
    page = {
        "app_name": "demo",
        "stages": [
            {
                "id": "ingest",
                "component": "file_upload",
                "skill": "video_ingest",
                "next": "progress",
            },
            {"id": "progress", "component": "progress_poller", "skill": "check_progress"},
        ],
    }
    # No PRD sniffing — dual only when ui_bindings already declares both components
    out, meta = ensure_dual_ingest_stages(
        page,
        prd_src={"description": "ignored domain text"},
        ui_bindings={"file_upload": "video_ingest", "data_form": "video_ingest"},
    )
    assert meta.get("added_data_form") is True
    comps = [s.get("component") for s in out["stages"]]
    assert "data_form" in comps
    assert comps.count("file_upload") == 1


def test_ensure_dual_ingest_skips_without_both_bindings():
    page = {
        "stages": [
            {"id": "ingest", "component": "file_upload", "skill": "x", "next": "done"},
        ]
    }
    out, meta = ensure_dual_ingest_stages(
        page,
        ui_bindings={"file_upload": "x"},
    )
    assert meta.get("added_data_form") is not True
    assert len(out["stages"]) == 1


def test_ensure_wizard_stage_io_wires_progress_and_show_when():
    """Broken factory output: progress reuses ingest skill; missing video_path/show_when."""
    page = {
        "app_name": "demo",
        "mode": "wizard",
        "stages": [
            {
                "id": "source",
                "component": "data_form",
                "skill": "video_downloader",
                "config": {
                    "fields": [
                        {
                            "name": "source_type",
                            "type": "select",
                            "options": [
                                {"value": "url", "label": "URL"},
                                {"value": "upload", "label": "Upload"},
                            ],
                        },
                        {"name": "video_url", "type": "url"},
                    ]
                },
                "next": "upload",
            },
            {
                "id": "upload",
                "component": "file_upload",
                "skill": "video_downloader",
                "next": "progress",
            },
            {
                "id": "progress",
                "component": "progress_poller",
                "skill": "video_downloader",
                "config": {"input": {"task_id": "{{upload.task_id}}"}},
                "next": "results",
            },
            {
                "id": "results",
                "component": "result_dashboard",
                "skill": "video_downloader",
                "config": {},
            },
        ],
    }
    bindings = {
        "file_upload": "video_downloader",
        "data_form": "video_downloader",
        "progress_poller": "video_downloader",
        "result_dashboard": "report_json_export",
    }
    out, meta = ensure_wizard_stage_io(page, ui_bindings=bindings)
    assert meta.get("show_when", 0) >= 1
    assert meta.get("progress_skill_remap") is True
    assert meta.get("progress_input") is True
    assert meta.get("results_input") is True

    by_id = {s["id"]: s for s in out["stages"]}
    url_field = next(f for f in by_id["source"]["config"]["fields"] if f["name"] == "video_url")
    assert url_field.get("show_when") == {"source_type": "url"}
    # 完整结构：upload 阶段条件 + source next_when（非最小字段-only）
    assert by_id["upload"].get("show_when") == {"source_type": "upload"}
    assert meta.get("stage_show_when", 0) >= 1
    assert isinstance(by_id["source"].get("next_when"), list)
    assert meta.get("next_when", 0) >= 1
    assert by_id["progress"]["skill"] == "report_json_export"
    assert "{{upload.video_path}}" in str(by_id["progress"]["config"]["input"])
    assert by_id["results"]["skill"] == "report_json_export"
    assert by_id["results"]["config"]["input"]["task_id"] == "{{progress.task_id}}"
    assert "{{progress." in str(by_id["results"]["config"]["input"])


def test_canonicalize_app_page_media_skills_rewrites_aliases():
    from core.harness.execution.factory_artifact_sanitize import (
        canonicalize_app_page_media_skills,
        repair_frontend_pages_with_prd,
    )
    from core.harness.execution.true_test_runtime import check_wizard_stage_io

    page = {
        "stages": [
            {
                "id": "progress",
                "component": "progress_poller",
                "skill": "report_assembly",
                "config": {
                    "input": {
                        "task_id": "{{upload.task_id}}",
                        "video_path": "{{upload.video_path}}",
                    }
                },
            },
            {
                "id": "results",
                "component": "result_dashboard",
                "skill": "report_assembly",
                "config": {
                    "input": {
                        "task_id": "{{progress.task_id}}",
                        "video_path": "{{progress.video_path}}",
                    },
                    "sections": [
                        {"key": "summary", "label": "摘要", "type": "markdown"}
                    ],
                },
            },
        ]
    }
    ok, fails, _ = check_wizard_stage_io(page)
    assert any("skill_alias_not_canonical:report_assembly" in f for f in fails)

    out, meta = canonicalize_app_page_media_skills(page)
    assert meta["remapped"].get("report_assembly") == "report_json_export"
    assert out["stages"][0]["skill"] == "report_json_export"
    assert out["stages"][1]["skill"] == "report_json_export"

    # Full repair_app_page path also canonicalizes
    raw = json.dumps(
        {
            "app_name": "demo",
            "stages": [
                {
                    "id": "results",
                    "component": "result_dashboard",
                    "skill": "report_assembly",
                    "config": {
                        "sections": [
                            {"key": "summary", "label": "摘要", "type": "markdown"}
                        ]
                    },
                }
            ],
        },
        ensure_ascii=False,
    )
    fixed, rmeta = repair_frontend_pages_with_prd(
        raw,
        {
            "skill_routing": {
                "report_assembly": "orch",
                "report_json_export": "orch",
            },
            "ui_bindings": {"result_dashboard": "report_assembly"},
        },
    )
    page2 = json.loads(fixed)
    assert page2["stages"][0]["skill"] == "report_json_export"
    # wizard_io may already promote aliases before media_skill_canonical runs;
    # normalize_media_skill_names must still rewrite agent_app aliases.
    aa_raw = (
        "## FILE: ~/.aiplat/apps/demo/agent_manifest.json\n"
        + json.dumps(
            {
                "app_name": "demo",
                "skill_routing": {"report_assembly": "orch"},
                "ui_bindings": {"result_dashboard": "report_assembly"},
                "agents": [{"name": "orch", "skills": ["report_assembly"]}],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    aa_fixed, aa_meta = normalize_media_skill_names(aa_raw)
    assert aa_meta.get("remapped", {}).get("report_assembly") == "report_json_export"
    man_m = re.search(r"\{[\s\S]*\}", aa_fixed)
    assert man_m
    man = json.loads(man_m.group(0))
    assert "report_json_export" in (man.get("skill_routing") or {})
    assert "report_assembly" not in (man.get("skill_routing") or {})
    assert (man.get("ui_bindings") or {}).get("result_dashboard") == "report_json_export"
    assert "report_json_export" in ((man.get("agents") or [{}])[0].get("skills") or [])

    from core.harness.execution.factory_artifact_sanitize import (
        ensure_result_dashboard_sections,
    )

    page = {
        "stages": [
            {
                "id": "results",
                "component": "result_dashboard",
                "config": {
                    "sections": [
                        {"key": "keyframes", "label": "帧", "type": "gallery"},
                        {"key": "speech", "label": "语音", "type": "json"},
                        {"key": "summary", "label": "摘要", "type": "md"},
                    ]
                },
            }
        ]
    }
    out, meta = ensure_result_dashboard_sections(page)
    assert meta.get("remapped", 0) >= 3
    secs = out["stages"][0]["config"]["sections"]
    by_key = {s["key"]: s["type"] for s in secs}
    assert by_key["keyframes"] == "image_timeline"
    assert by_key["speech"] == "key_value"
    assert by_key["summary"] == "markdown"

    empty = {
        "stages": [{"id": "results", "component": "result_dashboard", "config": {}}]
    }
    out2, meta2 = ensure_result_dashboard_sections(empty)
    assert meta2.get("filled_defaults", 0) >= 1
    assert len(out2["stages"][0]["config"]["sections"]) >= 2

    asr_page = {
        "stages": [
            {
                "id": "results",
                "component": "result_dashboard",
                "config": {
                    "sections": [
                        {"key": "speech", "label": "语音声学特征", "type": "key_value"},
                        {"key": "vad", "label": "VAD", "type": "timeline"},
                    ]
                },
            }
        ]
    }
    asr_out, asr_meta = ensure_result_dashboard_sections(asr_page, speech_pipeline="asr")
    assert asr_meta.get("added_transcript") is True
    assert any(s.get("key") == "transcript" for s in asr_out["stages"][0]["config"]["sections"])

    feats = {
        "stages": [
            {
                "id": "results",
                "component": "result_dashboard",
                "config": {
                    "sections": [
                        {"key": "speech", "label": "语音声学特征", "type": "key_value"},
                        {"key": "transcript", "label": "语音转写", "type": "subtitle_timeline"},
                    ]
                },
            }
        ]
    }
    feats_out, feats_meta = ensure_result_dashboard_sections(
        feats, speech_pipeline="audio_features_only"
    )
    assert feats_meta.get("removed_transcript") is True
    assert all(
        s.get("key") != "transcript" for s in feats_out["stages"][0]["config"]["sections"]
    )


def test_repair_frontend_pages_with_prd_runs_wizard_io():
    raw = json.dumps(
        {
            "app_name": "demo",
            "stages": [
                {"id": "upload", "component": "file_upload", "skill": "", "next": "progress"},
                {
                    "id": "progress",
                    "component": "progress_poller",
                    "skill": "video_downloader",
                    "config": {},
                    "next": "results",
                },
                {"id": "results", "component": "result_dashboard", "skill": "", "config": {}},
            ],
        },
        ensure_ascii=False,
    )
    agent_app = {
        "skill_routing": {
            "video_downloader": "orch",
            "report_json_export": "orch",
        },
        "ui_bindings": {
            "file_upload": "video_downloader",
            "data_form": "video_downloader",
            "progress_poller": "video_downloader",
            "result_dashboard": "report_json_export",
        },
    }
    fixed, meta = repair_frontend_pages_with_prd(raw, agent_app)
    page = json.loads(fixed)
    wiz = meta.get("wizard_io") or {}
    assert wiz.get("progress_skill_remap") is True
    progress = next(s for s in page["stages"] if s["id"] == "progress")
    assert progress["skill"] == "report_json_export"
    assert "video_path" in (progress.get("config") or {}).get("input", {})
    # repair_app_page path must also close result_dashboard section types
    sec = meta.get("result_sections") or {}
    assert sec.get("filled_defaults", 0) >= 1 or sec.get("remapped", 0) >= 0
    results = next(s for s in page["stages"] if s["id"] == "results")
    sections = (results.get("config") or {}).get("sections") or []
    assert sections, "repair must fill result_dashboard.sections"
    from core.harness.execution.true_test_runtime import (
        result_dashboard_section_types,
    )

    allowed = result_dashboard_section_types()
    for s in sections:
        assert s.get("type") in allowed


def test_repair_remaps_invented_section_types_end_to_end():
    """Factory gate: invented section types must not survive repair_app_page."""
    raw = json.dumps(
        {
            "app_name": "demo",
            "stages": [
                {
                    "id": "results",
                    "component": "result_dashboard",
                    "skill": "report_json_export",
                    "config": {
                        "sections": [
                            {"key": "keyframes", "label": "帧", "type": "fancy_card"},
                            {"key": "summary", "label": "摘要", "type": "md"},
                        ]
                    },
                }
            ],
        },
        ensure_ascii=False,
    )
    agent_app = {
        "skill_routing": {"report_json_export": "orch"},
        "ui_bindings": {"result_dashboard": "report_json_export"},
    }
    fixed, meta = repair_frontend_pages_with_prd(raw, agent_app)
    page = json.loads(fixed)
    assert (meta.get("result_sections") or {}).get("remapped", 0) >= 1
    types = {s["type"] for s in page["stages"][0]["config"]["sections"]}
    assert "fancy_card" not in types
    assert "image_timeline" in types or "key_value" in types
    assert "markdown" in types


def test_sanitize_architecture_rejects_code_mode_under_agent():
    raw = json.dumps(
        {
            "title": "demo",
            "overview": "web tool",
            "components": [{"name": "api"}],
            "api_design": [{"method": "POST", "path": "/api/upload"}],
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_architecture_artifact(raw, architecture_mode="agent")
    obj = json.loads(out)
    assert meta.get("rejected_code_architecture") is True
    assert obj.get("agents") == []
    assert "components" not in obj
    assert obj.get("architecture_mode") == "agent"


def test_sanitize_test_cases_rewrites_agent_as_skill_targets():
    """出生门禁：target_skill/invoke.skill 禁止写 Agent 名。"""
    man = {
        "app_name": "videosense",
        "agents": [
            {
                "name": "videosense_orchestrator",
                "role": "orchestrator",
                "skills": ["video_downloader", "frame_analyzer"],
            }
        ],
        "skill_routing": {
            "video_downloader": "videosense_orchestrator",
            "frame_analyzer": "videosense_orchestrator",
        },
        "ui_bindings": {"file_upload": "video_downloader"},
    }
    raw = json.dumps(
        {
            "mode": "agent_true_test",
            "test_questions": [
                {
                    "id": "TQ-001",
                    "execution": "skill_invoke",
                    "target_skill": "videosense_orchestrator",
                    "invoke": {
                        "skill": "videosense_orchestrator",
                        "params": {"source_url": "https://example.com/a.mp4"},
                    },
                    "asserts": [{"type": "result.status_in", "field": "status", "values": ["queued"]}],
                }
            ],
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_test_cases_artifact(
        raw,
        architecture_mode="agent",
        test_execution_mode="agent_true_test",
        agent_app_src=man,
        routing_src=man,
    )
    obj = json.loads(out)
    q = obj["test_questions"][0]
    assert q["target_skill"] == "video_downloader"
    assert q["invoke"]["skill"] == "video_downloader"
    assert (meta.get("agent_as_skill") or {}).get("rewritten", 0) >= 1


def test_sanitize_test_cases_rewrites_frame_labels_asserts():
    """测例 asserts 的 PRD 叙事名须收成 Skill schema（与 AGENT 别名同表）。"""
    raw = json.dumps(
        {
            "mode": "agent_true_test",
            "test_questions": [
                {
                    "id": "TQ-009",
                    "execution": "skill_invoke",
                    "target_skill": "frame_analyzer",
                    "invoke": {"skill": "frame_analyzer", "params": {"task_id": "t1"}},
                    "min_expectation": "含 frame_labels 与 speech_analysis",
                    "asserts": [
                        {"type": "result.contains", "text": "frame_labels"},
                        {"type": "result.contains", "text": "speech_analysis"},
                    ],
                }
            ],
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_test_cases_artifact(
        raw,
        architecture_mode="agent",
        test_execution_mode="agent_true_test",
    )
    obj = json.loads(out)
    asserts = obj["test_questions"][0]["asserts"]
    texts = [a.get("text") for a in asserts]
    assert "keyframes" in texts
    assert "acoustic_labels" in texts
    assert "frame_labels" not in texts
    assert "speech_analysis" not in texts
    assert (meta.get("field_aliases") or {}).get("rewritten", 0) >= 1
    # 改写后硬闸不应再把 frame_labels 记为 blocking
    assert not (meta.get("contract_blocking") or [])


def test_enforce_true_test_assert_schema_rewrites_residual_prd_alias():
    """残留 PRD 叙事名在出生门禁中改写为规范名（warn，不 blocking）。"""
    from core.harness.execution.factory_artifact_sanitize import (
        enforce_true_test_assert_schema,
    )

    qs = [
        {
            "id": "TQ-009",
            "target_skill": "frame_analyzer",
            "asserts": [{"type": "result.contains", "text": "frame_labels"}],
        }
    ]
    out, meta = enforce_true_test_assert_schema(qs)
    assert meta.get("ok") is True
    assert not (meta.get("blocking") or [])
    assert any(
        "frame_labels" in w and "keyframes" in w
        for w in (meta.get("warnings") or [])
    )
    assert out[0]["asserts"][0]["text"] == "keyframes"


def test_sanitize_test_cases_coerces_pytest_under_agent():
    raw = """## FILE: tests/test_ingest.py
```python
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
def test_upload():
    assert client.post("/api/video/upload").status_code == 200
```
"""
    prd = {
        "functional_requirements": [
            {
                "id": "FR-001",
                "name": "source_ingest",
                "acceptance_criteria": ["upload returns task_id", "reject private IP"],
            }
        ]
    }
    out, meta = sanitize_test_cases_artifact(
        raw,
        architecture_mode="agent",
        prd_src=prd,
        agent_app_src={"skill_routing": {"video_ingest": "orchestrator_agent"}},
        code_blobs=[],
    )
    obj = json.loads(out)
    assert meta.get("coerced_from_pytest") is True
    assert obj["mode"] == "agent_true_test"
    assert len(obj["test_questions"]) >= 1
    assert obj["test_questions"][0]["ac_ref"] == "FR-001"


def test_extract_real_http_routes_ignores_agent_md():
    blob = """## FILE: ~/.aiplat/apps/x/agents/a/AGENT.md
---
name: a
---
# hello
## FILE: app/main.py
@app.post("/api/upload")
def upload(): ...
"""
    routes = extract_real_http_routes(blob)
    assert "/api/upload" in routes


def test_ensure_manifest_ui_binding_pair_completes_missing_side():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "skill_routing": {"video_ingest": "orchestrator_agent"},
  "ui_bindings": {"file_upload": "video_ingest"}
}
"""
    out, meta = ensure_manifest_ui_binding_pair(
        raw, pair=("file_upload", "data_form")
    )
    assert meta.get("patched_ui_bindings") is True
    assert '"data_form": "video_ingest"' in out or '"data_form":"video_ingest"' in out.replace(
        " ", ""
    )


def test_ensure_manifest_dual_ui_bindings_legacy_no_prd_sniff():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "ui_bindings": {"file_upload": "video_ingest"}
}
"""
    # Legacy API still works; PRD text is ignored
    out, meta = ensure_manifest_dual_ui_bindings(
        raw, prd_src={"description": "视频链接或本地上传"}
    )
    assert meta.get("patched_ui_bindings") is True
    assert "data_form" in out


def test_ensure_result_dashboard_skill_adds_report_skill():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [{"name": "orch", "role": "orchestrator", "skills": ["ingest"]}],
  "skill_routing": {"ingest": "orch"},
  "ui_bindings": {
    "file_upload": "ingest",
    "result_dashboard": "orch"
  }
}
## FILE: ~/.aiplat/apps/demo/skills/ingest/SKILL.md
---
name: ingest
---
# ingest
"""
    out, meta = ensure_result_dashboard_skill(raw)
    assert meta.get("added_skill") is True
    assert meta.get("bound") is True
    assert "report_json_export" in out
    assert '"result_dashboard": "report_json_export"' in out.replace(" ", "") or (
        '"result_dashboard":"report_json_export"' in out.replace(" ", "")
    )
    assert "skills/report_json_export/SKILL.md" in out


def test_apply_ensure_result_dashboard_via_quality_gate():
    stage = SimpleNamespace(
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=[],
        quality_gate={"ensure_result_dashboard_skill": True},
    )
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","role":"orchestrator","skills":["a"]}],"skill_routing":{"a":"o"},"ui_bindings":{"file_upload":"a"}}
"""
    out, art, meta = apply_stage_output_sanitizers(
        stage=stage, state={}, result=raw, elapsed_sec=0.5
    )
    assert "result_dashboard_skill" in meta
    assert "report_json_export" in out


def test_normalize_media_skill_names_remaps_invented():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [{"name": "o", "role": "orchestrator", "skills": ["video_fetch", "auth_login"]}],
  "skill_routing": {"video_fetch": "o", "auth_login": "o"},
  "ui_bindings": {"file_upload": "video_fetch", "data_form": "video_fetch"}
}
## FILE: ~/.aiplat/apps/demo/skills/video_fetch/SKILL.md
---
name: video_fetch
---
# video_fetch
"""
    out, meta = normalize_media_skill_names(raw)
    assert meta.get("remapped", {}).get("video_fetch") == "video_downloader"
    assert "video_downloader" in out
    assert "skills/video_downloader/SKILL.md" in out
    assert "auth_login" in out  # unrelated skill untouched
    assert "name: video_downloader" in out


def test_normalize_promotes_catalog_alias():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","skills":["keyframe_extract"]}],"skill_routing":{"keyframe_extract":"o"},"ui_bindings":{"file_upload":"keyframe_extract"}}
## FILE: ~/.aiplat/apps/demo/skills/keyframe_extract/SKILL.md
---
name: keyframe_extract
---
"""
    out, meta = normalize_media_skill_names(raw)
    assert meta.get("remapped", {}).get("keyframe_extract") == "frame_analyzer"
    assert "frame_analyzer" in out
    assert "skills/frame_analyzer/SKILL.md" in out


def test_normalize_video_vision_invent_alias():
    """LLM invent video_vision → Path0 frame_analyzer（工厂通用，非单应用）。"""
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"v","skills":["video_vision"]}],"skill_routing":{"video_vision":"v"},"ui_bindings":{"vision_panel":"video_vision"}}
## FILE: ~/.aiplat/apps/demo/skills/video_vision/SKILL.md
---
name: video_vision
---
# invent vision
"""
    out, meta = normalize_media_skill_names(raw)
    assert meta.get("remapped", {}).get("video_vision") == "frame_analyzer"
    assert "frame_analyzer" in out
    assert "skills/frame_analyzer/SKILL.md" in out
    assert "name: frame_analyzer" in out
    assert '"video_vision"' not in out.split("agent_manifest.json", 1)[-1].split("## FILE:", 1)[0]


def test_normalize_invent_media_qa_to_role_qa():
    """Invent media QA routing key（无 FILE）→ role=qa Path0；非硬编码产品名。"""
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","role":"orchestrator","skills":["video_report_qa"]}],"skill_routing":{"video_report_qa":"o"},"ui_bindings":{"chat_panel":"video_report_qa"}}
## FILE: ~/.aiplat/apps/demo/skills/video_qa/SKILL.md
---
name: video_qa
execution_type: handler
---
# qa
"""
    out, meta = normalize_media_skill_names(raw)
    assert meta.get("remapped", {}).get("video_report_qa") == "video_qa"
    man = out.split("agent_manifest.json", 1)[-1].split("## FILE:", 1)[0]
    assert "video_report_qa" not in man
    assert '"video_qa"' in man
    assert '"chat_panel": "video_qa"' in man or '"chat_panel":"video_qa"' in man.replace(" ", "")


def test_apply_normalize_media_via_quality_gate():
    stage = SimpleNamespace(
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=[],
        quality_gate={"normalize_media_skill_names": True},
    )
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","skills":["frame_pick"]}],"skill_routing":{"frame_pick":"o"},"ui_bindings":{"file_upload":"frame_pick"}}
"""
    out, art, meta = apply_stage_output_sanitizers(
        stage=stage, state={}, result=raw, elapsed_sec=0.1
    )
    assert "normalize_media_skill_names" in meta
    assert "frame_analyzer" in out


def test_apply_stage_output_sanitizers_respects_quality_gate():
    stage = SimpleNamespace(
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=["prd"],
        quality_gate={"sanitize_architecture": True},
    )
    raw = json.dumps({"title": "t", "components": [{"name": "api"}]})
    out, art, meta = apply_stage_output_sanitizers(
        stage=stage, state={}, result=raw, elapsed_sec=1.0
    )
    assert "architecture" in meta
    assert json.loads(out).get("architecture_mode") == "agent"


def test_apply_stage_output_sanitizers_noop_without_gate():
    stage = SimpleNamespace(
        architecture_mode="",
        test_execution_mode="",
        input_artifacts=[],
        quality_gate={"min_output_length": 100},
    )
    raw = '{"title": "plain"}'
    out, art, meta = apply_stage_output_sanitizers(
        stage=stage, state={}, result=raw, elapsed_sec=1.0
    )
    assert meta == {}
    assert art["raw_output"] == raw


def test_enrich_media_true_test_adds_invoke_to_fr_stubs():
    from core.harness.execution.factory_artifact_sanitize import (
        enrich_media_true_test_questions,
        sanitize_test_cases_artifact,
    )

    qs = [
        {
            "id": "FR-001-AC1",
            "question": "Verify: accept HTTP/HTTPS media URL and download/ingest successfully",
            "min_expectation": "download ok + task_id",
            "target_skill": "",
        },
        {
            "id": "FR-001-AC3",
            "question": "Verify: reject private IP and file:// scheme (ssrf)",
            "min_expectation": "ssrf blocked",
            "target_skill": "",
        },
        {
            "id": "FR-002-AC1",
            "question": "Verify: extract keyframes (at least 1 frame per 10 seconds, density ok)",
            "min_expectation": "keyframe density",
            "target_skill": "",
        },
    ]
    routing = {"skill_routing": {"video_ingest": "o", "frame_analyzer": "v"}}
    out, meta = enrich_media_true_test_questions(qs, routing_src=routing)
    assert meta.get("enriched") >= 3
    assert out[0]["execution"] == "skill_invoke"
    assert out[0]["invoke"]["skill"] == "video_ingest"
    assert out[1]["execution"] == "platform_check"
    assert out[2]["invoke"]["skill"] == "frame_analyzer"
    assert any(
        a.get("field") == "keyframe_density_ok" for a in out[2].get("asserts") or []
    )

    raw = json.dumps({"mode": "agent_true_test", "test_questions": qs}, ensure_ascii=False)
    fixed, smeta = sanitize_test_cases_artifact(
        raw,
        architecture_mode="agent",
        test_execution_mode="agent_true_test",
        routing_src=routing,
    )
    obj = json.loads(fixed)
    assert smeta.get("media_invoke_enrich", {}).get("enriched") >= 3
    assert obj["test_questions"][0].get("invoke")


def test_ensure_true_test_suite_quality_caps_ssrf_and_injects_asr():
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_true_test_suite_quality,
        sanitize_test_cases_artifact,
    )

    qs = [
        {
            "id": "TQ-001",
            "category": "异常流程",
            "execution": "platform_check",
            "asserts": [{"type": "platform.ssrf_block", "url": "http://192.168.1.10/a.mp4"}],
        },
        {
            "id": "TQ-002",
            "category": "exception",
            "execution": "platform_check",
            "asserts": [{"type": "platform.ssrf_block", "url": "file:///tmp/x"}],
        },
        {
            "id": "TQ-003",
            "category": "异常流程",
            "execution": "platform_check",
            "asserts": [{"type": "platform.ssrf_block", "url": "http://10.0.0.1/a.mp4"}],
        },
        {
            "id": "TQ-004",
            "category": "正常流程",
            "execution": "skill_invoke",
            "question": "上传本地视频",
            "target_skill": "video_downloader",
            "invoke": {"skill": "video_downloader", "params": {}},
            "asserts": [{"type": "result.contains", "text": "task_id"}],
        },
    ]
    out, meta = ensure_true_test_suite_quality(
        qs,
        speech_pipeline="asr",
        routing_src={
            "skill_routing": {
                "speech_analyzer": "s",
                "report_json_export": "r",
                "video_downloader": "d",
            }
        },
    )
    assert meta.get("trimmed_ssrf") == 1
    assert meta.get("normalized_category") >= 1
    assert sum(1 for q in out if q.get("category") == "exception") == 2
    assert any(q.get("category") == "happy_path" for q in out)
    assert "asr_speech_transcript" in (meta.get("injected") or [])
    assert "asr_report_transcript" in (meta.get("injected") or [])
    assert any(
        "transcript" in json.dumps(q.get("asserts"), ensure_ascii=False)
        for q in out
        if q.get("target_skill") == "speech_analyzer"
    )

    raw = json.dumps({"mode": "agent_true_test", "test_questions": qs}, ensure_ascii=False)
    fixed, smeta = sanitize_test_cases_artifact(
        raw,
        architecture_mode="agent",
        test_execution_mode="agent_true_test",
        prd_src={"decisions": {"speech_pipeline": "asr"}},
        routing_src={"skill_routing": {"speech_analyzer": "s", "report_json_export": "r"}},
    )
    obj = json.loads(fixed)
    assert smeta.get("suite_quality", {}).get("trimmed_ssrf") == 1
    txs = [
        q
        for q in obj["test_questions"]
        if "transcript" in json.dumps(q.get("asserts") or [], ensure_ascii=False)
    ]
    assert len(txs) >= 2


def test_ensure_true_test_suite_quality_features_only_no_transcript_inject():
    from core.harness.execution.factory_artifact_sanitize import ensure_true_test_suite_quality

    qs = [
        {
            "id": "TQ-001",
            "category": "happy_path",
            "execution": "skill_invoke",
            "target_skill": "speech_analyzer",
            "invoke": {"skill": "speech_analyzer", "params": {}},
            "asserts": [{"type": "result.contains", "text": "language"}],
        }
    ]
    out, meta = ensure_true_test_suite_quality(
        qs, speech_pipeline="audio_features_only", routing_src={}
    )
    assert not meta.get("injected")
    assert all(
        "transcript" not in json.dumps(q.get("asserts") or [], ensure_ascii=False)
        for q in out
    )


def test_ensure_agent_app_skill_consistency_renames_qa_and_dedupes():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [{"name": "o", "role": "orchestrator", "skills": ["video_downloader", "speech_analyzer"]}],
  "skill_routing": {"video_downloader": "o", "speech_analyzer": "o"},
  "ui_bindings": {"file_upload": "video_downloader"}
}
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
# 多模态问答
根据用户问题返回带 citation 的答案，并 引用时间戳。
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
short
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
longer speech analyzer body with acoustic labels and asr transcript fields
"""
    out, meta = ensure_agent_app_skill_consistency(raw)
    assert meta.get("renamed", {}).get("video_downloader→video_qa") is True
    assert "skills/video_qa/SKILL.md" in out
    assert "name: video_qa" in out
    assert out.count("skills/speech_analyzer/SKILL.md") == 1
    assert "longer speech analyzer" in out
    assert "video_qa" in out


def test_consistency_keeps_real_downloader_and_merges_speech():
    """QA misfile + real ingest coexist; ASR+acoustic speech_analyzer merge."""
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [{"name": "o", "skills": ["video_downloader", "speech_analyzer"]}],
  "skill_routing": {"video_downloader": "o", "speech_analyzer": "o"},
  "ui_bindings": {"file_upload": "video_downloader"}
}
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: 下载与 upload_file / SSRF 校验，仅支持 HTTP video_url
---
ingest
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
# 多模态问答
根据用户问题返回带 citation 的答案，并 引用时间戳。
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
description: 视频语音转写技能 ASR transcript
---
asr body
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
description: 视频语音声学分析技能 语种与说话人
---
acoustic body
"""
    out, meta = ensure_agent_app_skill_consistency(raw)
    assert meta.get("renamed", {}).get("video_downloader→video_qa") is True
    assert out.count("skills/video_downloader/SKILL.md") == 1
    assert out.count("skills/video_qa/SKILL.md") == 1
    assert out.count("skills/speech_analyzer/SKILL.md") == 1
    assert "video_qa" in out
    assert '"video_downloader"' in out  # real ingest kept in routing
    assert meta.get("merged_speech") or "语种" in out or "声学" in out
    # glued trailing after JSON must not block manifest parse
    assert "skill_routing" in out


def test_normalize_parses_manifest_with_glued_file_header():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [{"name": "o", "skills": ["video_ingest"]}],
  "skill_routing": {"video_ingest": "o", "video_qa": "o"},
  "ui_bindings": {"file_upload": "video_ingest"}
}
---## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
body
"""
    out, meta = normalize_media_skill_names(raw)
    assert meta.get("remapped", {}).get("video_ingest") == "video_downloader"
    assert '"video_downloader"' in out
    assert "video_ingest" not in out or "skills/video_ingest" not in out


def test_normalize_folds_analyze_frames_and_build_timeline():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [
    {"name": "vision_analysis_agent", "skills": ["analyze_frames", "extract_highlights"]},
    {"name": "transcription_agent", "skills": ["speech_analyzer"]},
    {"name": "speech_analysis_agent", "skills": ["speech_analyzer"]},
    {"name": "report_agent", "skills": ["report_json_export", "build_timeline", "video_qa"]}
  ],
  "skill_routing": {
    "analyze_frames": "vision_analysis_agent",
    "extract_highlights": "vision_analysis_agent",
    "speech_analyzer": "speech_analysis_agent",
    "build_timeline": "report_agent",
    "report_json_export": "report_agent",
    "video_qa": "report_agent"
  },
  "ui_bindings": {"result_dashboard": "report_json_export"}
}
## FILE: ~/.aiplat/apps/demo/skills/analyze_frames/SKILL.md
---
name: analyze_frames
---
frames
## FILE: ~/.aiplat/apps/demo/skills/extract_highlights/SKILL.md
---
name: extract_highlights
---
highlights
## FILE: ~/.aiplat/apps/demo/skills/build_timeline/SKILL.md
---
name: build_timeline
---
timeline
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
asr
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
---
report
"""
    out, nmeta = normalize_media_skill_names(raw)
    assert nmeta.get("remapped", {}).get("analyze_frames") == "frame_analyzer"
    assert nmeta.get("remapped", {}).get("extract_highlights") == "frame_analyzer"
    assert nmeta.get("remapped", {}).get("build_timeline") == "report_json_export"
    out2, cmeta = ensure_agent_app_skill_consistency(out)
    assert "analyze_frames" not in out2 or "skills/analyze_frames" not in out2
    assert out2.count("skills/frame_analyzer/SKILL.md") == 1
    assert out2.count("skills/report_json_export/SKILL.md") == 1
    man = re.search(
        r"(?ms)agent_manifest\.json\s*\n(\{.*?\n\})", out2
    )
    assert man
    obj = json.loads(man.group(1))
    assert "analyze_frames" not in obj["skill_routing"]
    assert obj["skill_routing"].get("frame_analyzer") == "vision_analysis_agent"
    assert obj["skill_routing"].get("speech_analyzer") == "speech_analysis_agent"
    # ownership: transcription_agent should not keep speech_analyzer
    by_name = {a["name"]: a.get("skills") for a in obj["agents"]}
    assert "speech_analyzer" not in (by_name.get("transcription_agent") or [])
    assert "speech_analyzer" in (by_name.get("speech_analysis_agent") or [])


def test_normalize_video_import_and_agent_md_invent_names():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [
    {"name": "orch", "role": "orchestrator", "skills": ["video_import", "report_json_export", "timeline_query"]},
    {"name": "mm", "role": "worker", "skills": ["speech_analyzer", "frame_analyzer"]}
  ],
  "skill_routing": {
    "video_import": "orch",
    "speech_analyzer": "mm",
    "frame_analyzer": "mm",
    "report_json_export": "orch",
    "timeline_query": "orch"
  },
  "ui_bindings": {
    "file_upload": "video_import",
    "progress_poller": "video_downloader",
    "result_dashboard": "report_json_export"
  }
}
## FILE: ~/.aiplat/apps/demo/agents/mm/AGENT.md
---
name: mm
required_skills:
  - video_transcription
  - frame_analyzer
  - speech_analyzer
---
调用 `video_transcription` 与 `speech_analyzer`。
## FILE: ~/.aiplat/apps/demo/skills/video_import/SKILL.md
---
name: video_import
---
ssrf
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
download
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
asr+acoustic
## FILE: ~/.aiplat/apps/demo/skills/frame_analyzer/SKILL.md
---
name: frame_analyzer
---
frames
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
---
report
"""
    out, nmeta = normalize_media_skill_names(raw)
    assert nmeta.get("remapped", {}).get("video_import") == "video_downloader"
    assert nmeta.get("remapped", {}).get("timeline_query") == "report_json_export"
    assert nmeta.get("remapped", {}).get("video_transcription") == "speech_analyzer"
    assert "video_transcription" not in out or "`speech_analyzer`" in out
    out2, cmeta = ensure_agent_app_skill_consistency(out)
    man = re.search(r"(?ms)agent_manifest\.json\s*\n(\{.*?\n\})", out2)
    assert man
    obj = json.loads(man.group(1))
    assert "video_import" not in obj["skill_routing"]
    assert obj["skill_routing"].get("video_downloader") == "orch"
    assert obj["ui_bindings"].get("file_upload") == "video_downloader"
    assert obj["ui_bindings"].get("progress_poller") == "report_json_export"
    assert "skills/video_import/" not in out2


def test_ensure_platform_media_skill_contracts_path0_ssot_by_default():
    """Path0 bind 技能契约归平台：不过则套 SSOT（非逼停流水线）。"""
    import os

    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","skills":["video_downloader"]}],"skill_routing":{"video_downloader":"o"},"ui_bindings":{}}
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: 校验合法性并创建分析任务，返回 task_id 与 PENDING 状态。写入审计日志。
---
# 视频导入
核心处理：生成 task_id，status=PENDING，不创建任务以外的下载。
output_schema:
  task_id:
    type: string
  status:
    type: string
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
description: 按 task_id 查询视频理解任务的当前阶段。当用户询问任务进度或处理到哪一步时触发。
---
output_schema:
  task_id:
    type: string
  current_stage:
    type: string
  block_status:
    type: object
"""
    os.environ.pop("AIPLAT_FACTORY_CANONICAL_REWRITE", None)
    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    out, meta = ensure_platform_media_skill_contracts(raw)
    assert meta.get("ok") is True
    assert meta.get("rewrite_mode") == "path0_bind_ssot"
    assert "video_downloader" in (meta.get("rewritten") or [])
    assert "report_json_export" in (meta.get("rewritten") or [])
    assert not (meta.get("contract_blocking") or [])
    assert "media_ref" in out or "download_status" in out
    assert "timeline" in out or "completed_with_skips" in out


def test_ensure_platform_media_skill_contracts_skipped_when_pack_off(monkeypatch):
    """D4：AIPLAT_MEDIA_PACK=0 时不套 Path0 种子、不改写正文。"""
    from core.harness.execution.factory_artifact_sanitize import (
        _pack_skill_contract_md,
        ensure_platform_media_skill_contracts,
    )

    monkeypatch.setenv("AIPLAT_MEDIA_PACK", "0")
    raw = """## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: bare
---
# x
"""
    out, meta = ensure_platform_media_skill_contracts(raw)
    assert out == raw
    assert meta.get("skipped") is True
    assert meta.get("reason") == "media_pack_disabled"
    assert _pack_skill_contract_md("vision", "demo") == ""


def test_ensure_platform_media_skill_contracts_block_only_debug():
    """AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK=1 时才只拦不套 SSOT。"""
    import os

    raw = """## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: 仅创建 task_id PENDING
---
output_schema:
  task_id:
    type: string
"""
    prev = os.environ.get("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK")
    os.environ["AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK"] = "1"
    try:
        _out, meta = ensure_platform_media_skill_contracts(raw)
        assert meta.get("ok") is False
        assert meta.get("rewrite_mode") == "block"
        assert "video_downloader" in (meta.get("blocked") or [])
    finally:
        if prev is None:
            os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
        else:
            os.environ["AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK"] = prev


def test_ensure_platform_media_skill_contracts_opt_in_rewrite():
    """AIPLAT_FACTORY_CANONICAL_REWRITE=1 时恢复整文件替写（调试用）。"""
    import os

    raw = """## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: 仅创建 task_id PENDING
---
output_schema:
  task_id:
    type: string
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
description: 仅进度查询 current_stage
---
output_schema:
  current_stage:
    type: string
"""
    prev = os.environ.get("AIPLAT_FACTORY_CANONICAL_REWRITE")
    os.environ["AIPLAT_FACTORY_CANONICAL_REWRITE"] = "1"
    try:
        out, meta = ensure_platform_media_skill_contracts(raw)
        assert "video_downloader" in (meta.get("rewritten") or [])
        assert "report_json_export" in (meta.get("rewritten") or [])
        assert "media_ref" in out
        assert "timeline" in out
    finally:
        if prev is None:
            os.environ.pop("AIPLAT_FACTORY_CANONICAL_REWRITE", None)
        else:
            os.environ["AIPLAT_FACTORY_CANONICAL_REWRITE"] = prev


def test_apply_consistency_runs_with_normalize_gate():
    stage = SimpleNamespace(
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=[],
        quality_gate={"normalize_media_skill_names": True},
    )
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","skills":["video_downloader"]}],"skill_routing":{"video_downloader":"o"},"ui_bindings":{"file_upload":"video_downloader"}}
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: wrong_name
---
# 多模态问答
citation + 引用时间戳 回答
"""
    out, art, meta = apply_stage_output_sanitizers(
        stage=stage, state={}, result=raw, elapsed_sec=0.1
    )
    assert "ensure_agent_app_skill_consistency" in meta
    assert "video_qa" in out
    assert "name: video_qa" in out


def test_drop_task_lifecycle_and_rewrite_required_task_id_contracts():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [
    {"name": "orch", "role": "orchestrator", "skills": ["task_lifecycle"]},
    {"name": "dl", "role": "worker", "skills": ["video_downloader"]},
    {"name": "sp", "role": "worker", "skills": ["speech_analyzer"]},
    {"name": "rep", "role": "worker", "skills": ["report_json_export"]}
  ],
  "skill_routing": {
    "task_lifecycle": "orch",
    "video_downloader": "dl",
    "speech_analyzer": "sp",
    "report_json_export": "rep"
  },
  "ui_bindings": {
    "file_upload": "video_downloader",
    "progress_poller": "task_lifecycle",
    "result_dashboard": "report_json_export"
  }
}
## FILE: ~/.aiplat/apps/demo/skills/task_lifecycle/SKILL.md
---
name: task_lifecycle
---
create/query tasks
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
input_schema:
  task_id:
    type: string
    required: true
  source_type:
    type: string
    required: true
output_schema:
  media_ref:
    type: string
  duration_seconds:
    type: number
  segments:
    type: array
  download_status:
    type: string
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
input_schema:
  task_id:
    type: string
    required: true
  duration_seconds:
    type: number
    required: true
  tenant_id:
    type: string
    required: true
  media_ref:
    type: string
    required: true
output_schema:
  transcript:
    type: string
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
---
input_schema:
  task_id:
    type: string
    required: true
  tenant_id:
    type: string
    required: true
output_schema:
  report:
    type: object
  timeline:
    type: array
  report_path:
    type: string
"""
    import os

    out, cmeta = ensure_agent_app_skill_consistency(raw)
    assert "task_lifecycle" in (cmeta.get("dropped_lifecycle_skills") or [])
    assert "skills/task_lifecycle/" not in out
    os.environ.pop("AIPLAT_FACTORY_CANONICAL_REWRITE", None)
    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    out2, pmeta = ensure_platform_media_skill_contracts(out)
    assert "video_downloader" in (pmeta.get("rewritten") or [])
    assert "speech_analyzer" in (pmeta.get("rewritten") or [])
    assert "report_json_export" in (pmeta.get("rewritten") or [])
    assert re.search(
        r"(?ms)name: video_downloader.*?input_schema:.*?task_id:.*?required:\s*false",
        out2,
    )
    assert re.search(
        r"(?ms)name: speech_analyzer.*?input_schema:.*?duration_seconds:.*?required:\s*false",
        out2,
    )
    man = re.search(r"(?ms)agent_manifest\.json\s*\n(\{.*?\n\})", out2)
    assert man
    obj = json.loads(man.group(1))
    assert "task_lifecycle" not in (obj.get("skill_routing") or {})
    assert obj.get("ui_bindings", {}).get("progress_poller") == "report_json_export"


def test_platform_contracts_require_probe_and_vision_acoustic_fields():
    import os

    raw = """## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
output_schema:
  media_ref:
    type: string
  duration_seconds:
    type: number
  segments:
    type: array
  download_status:
    type: string
## FILE: ~/.aiplat/apps/demo/skills/frame_analyzer/SKILL.md
---
name: frame_analyzer
---
output_schema:
  keyframes:
    type: array
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
output_schema:
  transcript:
    type: string
"""
    os.environ.pop("AIPLAT_FACTORY_CANONICAL_REWRITE", None)
    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    out, meta = ensure_platform_media_skill_contracts(raw)
    assert set(meta.get("rewritten") or []) >= {
        "video_downloader",
        "frame_analyzer",
        "speech_analyzer",
    }
    assert "has_audio" in out
    assert "has_soft_subtitle" in out
    assert "scene_tags" in out
    assert "segment_tags" in out
    assert "highlights" in out
    assert "start:" in out or "start\n" in out or "  start:" in out
    assert "acoustic_labels" in out
    assert "transcript_status" in out
    assert "speech_status" in out


def test_sanitize_architecture_remaps_platform_skill_aliases():
    arch = {
        "title": "t",
        "architecture_mode": "agent",
        "agents": [
            {
                "name": "download_agent",
                "skills": ["platform_video_download", "media_probe"],
            },
            {"name": "audio_analysis_agent", "skills": ["acoustic_tagging"]},
        ],
        "skill_routing": {
            "platform_video_download": "download_agent",
            "media_probe": "download_agent",
            "acoustic_tagging": "audio_analysis_agent",
        },
    }
    out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    obj = json.loads(out)
    assert "video_downloader" in (obj.get("skill_routing") or {})
    assert "speech_analyzer" in (obj.get("skill_routing") or {})
    assert "platform_video_download" not in (obj.get("skill_routing") or {})
    assert "acoustic_tagging" not in (obj.get("skill_routing") or {})
    assert meta.get("skill_names_remapped")


def test_agent_required_skills_stops_at_next_yaml_key():
    from core.harness.execution.factory_artifact_sanitize import _agent_required_skills

    body = """---
name: orchestrator_agent
required_skills:
  - task_state_machine
  - skill_routing
required_tools:
  - file_operations
  - knowledge_retrieve
scoring_dimensions:
  - name: accuracy
    weight: 0.4
---
# body
"""
    assert _agent_required_skills(body) == ["task_state_machine", "skill_routing"]


def test_ensure_agent_app_cross_artifact_folds_orphan_and_fixes_completed():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [
    {"name": "orchestrator_agent", "role": "orchestrator", "skills": ["skill_routing"]},
    {"name": "transcribe_agent", "role": "worker", "skills": ["speech_analyzer"]},
    {"name": "report_agent", "role": "worker", "skills": ["report_json_export"]}
  ],
  "skill_routing": {
    "skill_routing": "orchestrator_agent",
    "speech_analyzer": "transcribe_agent",
    "report_json_export": "report_agent"
  },
  "ui_bindings": {}
}
## FILE: ~/.aiplat/apps/demo/AGENT.md
---
name: orchestrator_agent
role: orchestrator
required_skills:
  - skill_routing
---
# orch
## SOP
8. 收到 `report_agent` 的 RESULT 后，将任务状态置 `completed`（**唯一终态写入点**）。
## FILE: ~/.aiplat/apps/demo/AGENT.md
---
name: audio_analysis_agent
role: worker
required_skills:
  - speech_analyzer
---
# audio
## SOP
2. 调用 `speech_analyzer` 产出 `acoustic_tags`。
## FILE: ~/.aiplat/apps/demo/AGENT.md
---
name: transcribe_agent
role: worker
required_skills:
  - speech_analyzer
---
# asr
## FILE: ~/.aiplat/apps/demo/skills/speech_analyzer/SKILL.md
---
name: speech_analyzer
---
output_schema:
  transcript:
    type: string
  acoustic_labels:
    type: object
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
---
output_schema:
  report:
    type: object
  timeline:
    type: array
  report_path:
    type: string
  task_status:
    type: string
"""
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    assert any(x.get("dropped") == "audio_analysis_agent" for x in (meta.get("folded_agents") or []))
    assert meta.get("completed_writer_fixed") is True
    assert "唯一终态写入点" not in out
    assert "name: audio_analysis_agent" not in out
    assert any(a.get("from") == "acoustic_tags" for a in (meta.get("field_aliases") or []))


def test_agent_sop_blocks_when_schema_missing_contract_field():
    """完整结构：SOP 契约字段必须落在 owner Skill output_schema，不可仅过注册。"""
    raw = """## FILE: apps/demo/agent_manifest.json
{"agents":[{"name":"orch","skills":["frame_analyzer"]}],"skill_routing":{"frame_analyzer":"orch"}}

## FILE: apps/demo/agents/orch/AGENT.md
---
name: orch
role: orchestrator
required_skills:
  - frame_analyzer
---
# SOP
1. 调用 `frame_analyzer` 产出 `keyframes`。

## FILE: apps/demo/skills/frame_analyzer/SKILL.md
---
name: frame_analyzer
execution_type: prompt
version: 1.0.0
status: enabled
description: frames
completion_criterion: ok
input_schema:
  media_ref:
    type: string
    required: false
output_schema:
  scene_tags:
    type: array
    required: true
---
# body
"""
    _out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    assert meta.get("ok") is False
    assert any(
        "keyframes" in b and "output_schema" in b for b in (meta.get("blocking") or [])
    )


def test_agent_sop_aliases_visual_analysis_and_skip_reason():
    """PRD 叙事字段须收成 Skill schema 名（完整结构，非最小放过）。"""
    raw = """## FILE: apps/demo/agent_manifest.json
{"agents":[{"name":"orch","skills":["frame_analyzer","subtitle_extractor"]}],"skill_routing":{"frame_analyzer":"orch","subtitle_extractor":"orch"}}

## FILE: apps/demo/agents/orch/AGENT.md
---
name: orch
role: orchestrator
required_skills:
  - frame_analyzer
  - subtitle_extractor
---
# SOP
1. 调用 `frame_analyzer` 产出 `visual_analysis`。
2. 无字幕时 `skipped_reason=NO_SOFT_SUBTITLE_TRACK`；`speech_status=none`。

## FILE: apps/demo/skills/frame_analyzer/SKILL.md
---
name: frame_analyzer
execution_type: prompt
version: 1.0.0
status: enabled
description: frames
completion_criterion: ok
input_schema:
  media_ref:
    type: string
    required: false
output_schema:
  keyframes:
    type: array
    required: true
---
# body

## FILE: apps/demo/skills/subtitle_extractor/SKILL.md
---
name: subtitle_extractor
execution_type: prompt
version: 1.0.0
status: enabled
description: subs
completion_criterion: ok
input_schema:
  media_ref:
    type: string
    required: false
output_schema:
  skip_reason:
    type: string
    required: false
  subtitles:
    type: array
    required: true
---
# body
"""
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    aliases = meta.get("field_aliases") or []
    assert any(a.get("from") == "visual_analysis" and a.get("to") == "keyframes" for a in aliases)
    assert any(a.get("from") == "skipped_reason" for a in aliases)
    assert "visual_analysis" not in out or "keyframes" in out
    # 主码 NO_SOFT；旧码 NO_SUBTITLE_TRACK 会改写到主码
    assert "NO_SOFT_SUBTITLE_TRACK" in out
    assert "speech_status=skipped" in out


def test_apply_sanitizers_path0_ssot_clears_probe_field_gaps():
    """Path0 SSOT 套用后，AGENT 引用的 has_audio 等探针字段应对齐，不因 media_skill_contract 停。"""
    import os

    os.environ.pop("AIPLAT_FACTORY_CANONICAL_REWRITE", None)
    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    stage = SimpleNamespace(
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=[],
        quality_gate={
            "normalize_media_skill_names": True,
            "ensure_agent_app_skill_consistency": True,
            "ensure_platform_media_skill_contracts": True,
            "ensure_agent_app_cross_artifact_consistency": True,
            "fail_on_agent_app_contract": True,
        },
    )
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"o","skills":["video_downloader"]}],"skill_routing":{"video_downloader":"o"},"ui_bindings":{"file_upload":"video_downloader"}}
## FILE: ~/.aiplat/apps/demo/AGENT.md
---
name: o
required_skills:
  - video_downloader
---
## SOP
等待 RESULT 含 `has_audio` 与 `has_soft_subtitle`。
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: 仅创建任务 PENDING
---
output_schema:
  task_id:
    type: string
  status:
    type: string
"""
    out, _art, meta = apply_stage_output_sanitizers(
        stage=stage, state={}, result=raw, elapsed_sec=0.1
    )
    assert "ensure_platform_media_skill_contracts" in meta
    pmeta = meta.get("ensure_platform_media_skill_contracts") or {}
    assert "video_downloader" in (pmeta.get("rewritten") or [])
    assert "has_audio" in out
    # Path0 SSOT 后不应再因 media_skill_contract 硬拦
    blocking = meta.get("contract_blocking") or []
    assert not any("media_skill_contract:" in str(x) for x in blocking)


def test_sanitize_architecture_renames_report_skill_as_agent():
    raw = json.dumps(
        {
            "title": "demo",
            "architecture_mode": "agent",
            "agents": [
                {
                    "name": "report_json_export",
                    "role": "worker",
                    "skills": ["report_json_export"],
                },
                {
                    "name": "video_downloader",
                    "role": "worker",
                    "skills": ["video_downloader"],
                },
            ],
            "skill_routing": {
                "report_json_export": "report_json_export",
                "video_downloader": "video_downloader",
            },
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_architecture_artifact(raw, architecture_mode="agent")
    obj = json.loads(out)
    names = [a.get("name") for a in obj["agents"]]
    # Path0 role→`{role}_agent`（YAML skill_as_agent_role_preferred），非写死 report_aggregator
    assert "aggregator_agent" in names
    assert "ingress_agent" in names
    assert "report_json_export" not in names
    assert "video_downloader" not in names
    assert obj["skill_routing"]["report_json_export"] == "aggregator_agent"
    assert meta.get("agent_identity_remapped", {}).get("report_json_export") == (
        "aggregator_agent"
    )


def test_cross_fills_manifest_skills_catalog():
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "mode": "multi_agent",
  "agents": [{"name": "video_downloader", "role": "worker", "skills": ["video_downloader"]}],
  "skill_routing": {"video_downloader": "video_downloader"},
  "ui_bindings": {"file_upload": "video_downloader", "data_form": "video_downloader"}
}
## FILE: ~/.aiplat/apps/demo/agents/video_downloader/AGENT.md
---
name: video_downloader
role: worker
required_skills:
  - video_downloader
---
## SOP
download
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
description: download media
execution_type: prompt
---
output_schema:
  media_ref:
    type: string
"""
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    assert meta.get("skills_catalog_filled") is True
    man = json.loads(
        out.split("agent_manifest.json\n", 1)[1].split("## FILE:", 1)[0]
    )
    assert isinstance(man.get("skills"), dict)
    assert "video_downloader" in man["skills"]
    assert man["skills"]["video_downloader"]["name"] == "video_downloader"


def test_cross_blocks_routing_without_skill_md_file():
    """skill_routing 有键但无 SKILL.md FILE → blocking（禁止空 catalog 占位）。"""
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "mode": "multi_agent",
  "agents": [
    {"name": "video_qa_agent", "role": "worker", "skills": ["video_qa", "ghost_skill"]}
  ],
  "skill_routing": {
    "video_qa": "video_qa_agent",
    "ghost_skill": "video_qa_agent"
  },
  "ui_bindings": {"file_upload": "video_qa", "data_form": "video_qa"}
}
## FILE: ~/.aiplat/apps/demo/agents/video_qa_agent/AGENT.md
---
name: video_qa_agent
role: worker
required_skills:
  - video_qa
  - ghost_skill
---
## SOP
answer
## FILE: ~/.aiplat/apps/demo/skills/video_qa/SKILL.md
---
name: video_qa
description: qa
execution_type: prompt
---
output_schema:
  answer:
    type: string
"""
    _out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    blocking = meta.get("blocking") or []
    assert any("ghost_skill" in b and "missing SKILL.md FILE" in b for b in blocking), blocking
    # 有 FILE 的 routing 键不应被误报
    assert not any(
        "video_qa" in b and "missing SKILL.md FILE" in b and "ghost" not in b
        for b in blocking
    )


def test_cross_injects_factory_sanitize_skill_md_for_media_routing():
    """videosense 类：routing 缺 SKILL.md 时从 factory_sanitize 种子注入，不阻断。"""
    raw = """## FILE: ~/.aiplat/apps/videosense/agent_manifest.json
{
  "app_name": "videosense",
  "mode": "multi_agent",
  "agents": [
    {
      "name": "videosense_agent",
      "role": "worker",
      "skills": ["subtitle_extractor", "speech_analyzer", "report_json_export"]
    }
  ],
  "skill_routing": {
    "subtitle_extractor": "videosense_agent",
    "speech_analyzer": "videosense_agent",
    "report_json_export": "videosense_agent"
  }
}
## FILE: ~/.aiplat/apps/videosense/agents/videosense_agent/AGENT.md
---
name: videosense_agent
role: worker
required_skills:
  - subtitle_extractor
  - speech_analyzer
  - report_json_export
---
## SOP
run media pipeline
"""
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    injected = meta.get("skills_injected_from_sanitize") or []
    assert set(injected) >= {
        "subtitle_extractor",
        "speech_analyzer",
        "report_json_export",
    }
    assert not meta.get("blocking"), meta.get("blocking")
    assert meta.get("ok") is True
    assert "skills/subtitle_extractor/SKILL.md" in out
    assert "skills/speech_analyzer/SKILL.md" in out
    assert "skills/report_json_export/SKILL.md" in out
    assert "execution_type: prompt" in out


def test_cross_blocks_required_skill_without_file_even_if_routed():
    """required_skills 仅有 routing、无 SKILL.md → blocking。"""
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [{"name": "worker_a", "role": "worker", "skills": ["only_routed"]}],
  "skill_routing": {"only_routed": "worker_a"}
}
## FILE: ~/.aiplat/apps/demo/agents/worker_a/AGENT.md
---
name: worker_a
role: worker
required_skills:
  - only_routed
---
## SOP
do work
"""
    _out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    blocking = " ".join(meta.get("blocking") or [])
    assert "only_routed" in blocking
    assert "missing SKILL.md FILE" in blocking


def test_sync_architecture_from_agent_app_aligns_agents_and_routing():
    arch = json.dumps(
        {
            "title": "demo",
            "architecture_mode": "agent",
            "agents": [
                {"name": "report_json_export", "role": "worker", "skills": ["report_json_export"]}
            ],
            "skill_routing": {"report_json_export": "report_json_export"},
        },
        ensure_ascii=False,
    )
    aa = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "mode": "multi_agent",
  "agents": [
    {"name": "report_aggregator", "role": "aggregator", "skills": ["report_json_export"]},
    {"name": "video_qa_agent", "role": "worker", "skills": ["video_qa"]}
  ],
  "skill_routing": {
    "report_json_export": "report_aggregator",
    "video_qa": "video_qa_agent"
  }
}
"""
    out, meta = sync_architecture_from_agent_app(arch, aa)
    obj = json.loads(out)
    assert meta.get("agents_replaced") is True
    names = [a["name"] for a in obj["agents"]]
    assert names == ["report_aggregator", "video_qa_agent"]
    assert obj["skill_routing"]["video_qa"] == "video_qa_agent"
    assert obj["skill_routing"]["report_json_export"] == "report_aggregator"


def test_apply_sanitizers_syncs_architecture_in_state():
    stage = SimpleNamespace(
        quality_gate={
            "ensure_agent_app_cross_artifact_consistency": True,
            "sync_architecture_from_agent_app": True,
            "fail_on_agent_app_contract": True,
            "architecture_artifact": "architecture",
        },
        architecture_mode="agent",
        test_execution_mode="",
        input_artifacts=["prd", "architecture"],
    )
    state = {
        "architecture": {
            "raw_output": json.dumps(
                {
                    "title": "demo",
                    "agents": [
                        {
                            "name": "report_json_export",
                            "skills": ["report_json_export"],
                        }
                    ],
                    "skill_routing": {"report_json_export": "report_json_export"},
                },
                ensure_ascii=False,
            ),
            "elapsed_sec": 1.0,
        }
    }
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "agents": [
    {"name": "report_aggregator", "role": "aggregator", "skills": ["report_json_export"]}
  ],
  "skill_routing": {"report_json_export": "report_aggregator"},
  "ui_bindings": {"result_dashboard": "report_json_export"}
}
## FILE: ~/.aiplat/apps/demo/agents/report_aggregator/AGENT.md
---
name: report_aggregator
role: aggregator
required_skills:
  - report_json_export
---
## SOP
export
## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
description: export report
execution_type: prompt
---
output_schema:
  report:
    type: object
"""
    _out, _art, meta = apply_stage_output_sanitizers(
        stage=stage, state=state, result=raw, elapsed_sec=0.2
    )
    assert "sync_architecture_from_agent_app" in meta
    arch = json.loads(state["architecture"]["raw_output"])
    assert arch["agents"][0]["name"] == "report_aggregator"


def test_ensure_subtitle_contract_requires_media_ref_not_media_path_only():
    """仅 media_path、无 media_ref/video_path 的 subtitle Skill → Path0 SSOT 重写。"""
    import os

    raw = """## FILE: ~/.aiplat/apps/demo/skills/subtitle_extractor/SKILL.md
---
name: subtitle_extractor
---
input_schema:
  media_path:
    type: string
    required: true
output_schema:
  subtitles:
    type: array
"""
    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    out, meta = ensure_platform_media_skill_contracts(raw)
    assert "subtitle_extractor" in (meta.get("rewritten") or [])
    assert "media_ref" in out or "video_path" in out


def test_ensure_report_contract_ssot_when_timeline_not_required():
    """report timeline 未 required → Path0 SSOT 套用（默认不 blocking）。"""
    import os

    raw = """## FILE: ~/.aiplat/apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
description: 汇聚报告
---
output_schema:
  report:
    type: object
    required: true
  timeline:
    type: array
  report_path:
    type: string
    required: true
"""
    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    out, meta = ensure_platform_media_skill_contracts(raw)
    assert "report_json_export" in (meta.get("rewritten") or [])
    assert meta.get("ok") is True
    assert "completed_with_skips" in out or "timeline" in out


def test_prune_invent_alias_skill_dirs_keeps_custom():
    """落盘后：invent 别名目录在 canonical sibling 存在时剪掉；未知自定义保留。"""
    import tempfile
    from pathlib import Path

    from core.apps.multimodal.media_skill_handlers import prune_invent_alias_skill_dirs

    td = tempfile.mkdtemp()
    skills = Path(td) / "skills"
    for name in ("frame_analyzer", "video_vision", "custom_skill"):
        d = skills / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
    removed = prune_invent_alias_skill_dirs(td)
    assert "video_vision" in removed
    left = {p.name for p in skills.iterdir() if p.is_dir()}
    assert left == {"frame_analyzer", "custom_skill"}


def test_prune_deployed_app_to_manifest_generic():
    """任意 app：按本轮 manifest 剪孤儿 Agent/Skill + 根扁平 AGENT.md。"""
    import json
    import tempfile
    from pathlib import Path

    from core.harness.execution.factory_artifact_sanitize import (
        prune_deployed_app_to_manifest,
    )

    td = Path(tempfile.mkdtemp())
    (td / "agents" / "keep_agent").mkdir(parents=True)
    (td / "agents" / "orphan_agent").mkdir(parents=True)
    (td / "skills" / "keep_skill").mkdir(parents=True)
    (td / "skills" / "orphan_skill").mkdir(parents=True)
    (td / "AGENT.md").write_text("---\nname: keep_agent\n---\n", encoding="utf-8")
    (td / "agents" / "keep_agent" / "AGENT.md").write_text(
        "---\nname: keep_agent\n---\n", encoding="utf-8"
    )
    man = {
        "app_name": "demo_app",
        "agents": [{"name": "keep_agent", "skills": ["keep_skill"]}],
        "skill_routing": {"keep_skill": "keep_agent"},
    }
    (td / "agent_manifest.json").write_text(
        json.dumps(man, ensure_ascii=False), encoding="utf-8"
    )
    meta = prune_deployed_app_to_manifest(str(td))
    assert meta.get("ok") is True
    assert "orphan_agent" in (meta.get("removed_agents") or [])
    assert "orphan_skill" in (meta.get("removed_skills") or [])
    assert meta.get("removed_root_agent_md") is True
    assert (td / "agents" / "keep_agent").is_dir()
    assert (td / "skills" / "keep_skill").is_dir()
    assert not (td / "agents" / "orphan_agent").exists()
    assert not (td / "skills" / "orphan_skill").exists()
    assert not (td / "AGENT.md").exists()


def test_architecture_aligns_agents_skills_and_drops_invent_guards():
    """构建期：agents[].skills ← routing；未进目录的 *_guard tool create 剔除。"""
    import json

    from core.harness.execution.factory_artifact_sanitize import (
        sanitize_architecture_artifact,
    )

    arch = {
        "title": "demo_app — 架构",
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "agents": [
            {
                "name": "demo_agent",
                "role": "worker",
                "responsibility": "x" * 80,
                "skills": ["video_downloader"],  # 故意漏写
            }
        ],
        "skill_routing": {
            "video_downloader": "demo_agent",
            "frame_analyzer": "demo_agent",
            "report_json_export": "demo_agent",
        },
        "capability_bom": [
            {
                "kind": "agent",
                "name": "demo_agent",
                "reason": "责任单元",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "video_downloader",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "frame_analyzer",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "report_json_export",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
            {
                "kind": "tool",
                "name": "url_ssrf_guard",
                "reason": "SSRF",
                "bind_or_create": "create",
            },
            {
                "kind": "tool",
                "name": "upload_file_guard",
                "reason": "上传白名单",
                "bind_or_create": "create",
            },
            {
                "kind": "tool",
                "name": "timeline_aligner",
                "reason": "时间轴对齐",
                "bind_or_create": "create",
            },
        ],
        "security": "SSRF 与上传由 Path0 媒体 Skill 覆盖，不 invent guard Tool。",
    }
    out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    obj = json.loads(out)
    skills = (obj.get("agents") or [{}])[0].get("skills") or []
    assert set(skills) >= {
        "video_downloader",
        "frame_analyzer",
        "report_json_export",
    }
    assert meta.get("skill_routing_derived_from_bom") is True
    routing = obj.get("skill_routing") or {}
    assert set(routing.keys()) >= {
        "video_downloader",
        "frame_analyzer",
        "report_json_export",
    }
    bom_tools = {
        b.get("name")
        for b in (obj.get("capability_bom") or [])
        if isinstance(b, dict) and b.get("kind") == "tool"
    }
    assert "url_ssrf_guard" not in bom_tools
    assert "upload_file_guard" not in bom_tools
    # Path0 内部 helper（与 media_probe 同类）禁止 BOM create 成 draft
    assert "timeline_aligner" not in bom_tools
    dropped = meta.get("capability_bom_security_tools_dropped") or []
    assert any(d.get("name") == "url_ssrf_guard" for d in dropped)
    assert any(d.get("name") == "timeline_aligner" for d in dropped)


def test_architecture_derives_skill_routing_from_bom_ssot():
    """BOM 单一真源：手写冲突 routing 被覆盖；BOM skill 进入派生 routing。"""
    import json

    from core.harness.execution.factory_artifact_sanitize import (
        sanitize_architecture_artifact,
    )

    arch = {
        "title": "demo",
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "agents": [{"name": "orch", "skills": ["only_wrong"]}],
        "skill_routing": {
            "stale_only": "orch",
        },
        "capability_bom": [
            {"kind": "agent", "name": "orch", "bind_or_create": "create"},
            {"kind": "skill", "name": "video_downloader", "bind_or_create": "create"},
            {"kind": "skill", "name": "report_json_export", "bind_or_create": "create"},
            # invent lifecycle：有 report 聚合时剔除，不得进入派生 routing
            {"kind": "skill", "name": "task_status_aggregation", "bind_or_create": "create"},
        ],
    }
    out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    obj = json.loads(out)
    routing = obj.get("skill_routing") or {}
    assert set(routing.keys()) == {
        "video_downloader",
        "report_json_export",
    }
    assert "task_status_aggregation" not in routing
    bom_skills = {
        str(b.get("name"))
        for b in (obj.get("capability_bom") or [])
        if isinstance(b, dict) and b.get("kind") == "skill"
    }
    assert "task_status_aggregation" not in bom_skills
    assert any(
        d.get("name") == "task_status_aggregation"
        for d in (meta.get("capability_bom_lifecycle_skills_dropped") or [])
    )
    assert routing["video_downloader"] == "orch"
    assert "stale_only" not in routing
    assert set((obj.get("agents") or [{}])[0].get("skills") or []) == set(routing.keys())
    assert meta.get("skill_routing_derived_from_bom") is True
    assert meta.get("skill_routing_overwritten")
    blocking = meta.get("contract_blocking") or []
    assert not any(str(x).startswith("bom_orphan_skill:") for x in blocking)


def test_sync_architecture_drops_invent_lifecycle_bom_orphan():
    """AE 回写：BOM 残留 task_status_aggregation 且 manifest 无此 skill → 剔除。"""
    import json

    from core.harness.execution.factory_artifact_sanitize import (
        sync_architecture_from_agent_app,
    )

    arch = {
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "agents": [{"name": "orch", "skills": ["report_json_export"]}],
        "skill_routing": {"report_json_export": "orch", "task_status_aggregation": "orch"},
        "capability_bom": [
            {"kind": "agent", "name": "orch", "bind_or_create": "create"},
            {"kind": "skill", "name": "report_json_export", "bind_or_create": "create"},
            {"kind": "skill", "name": "task_status_aggregation", "bind_or_create": "create"},
        ],
    }
    agent_app = """## FILE: apps/demo/agent_manifest.json
{"agents":[{"name":"orch","skills":["report_json_export"]}],"skill_routing":{"report_json_export":"orch"}}

## FILE: apps/demo/skills/report_json_export/SKILL.md
---
name: report_json_export
---
body
"""
    out, meta = sync_architecture_from_agent_app(
        json.dumps(arch, ensure_ascii=False), agent_app
    )
    obj = json.loads(out)
    bom_skills = {
        str(b.get("name"))
        for b in (obj.get("capability_bom") or [])
        if isinstance(b, dict) and b.get("kind") == "skill"
    }
    assert "task_status_aggregation" not in bom_skills
    assert "report_json_export" in bom_skills
    assert "task_status_aggregation" not in (obj.get("skill_routing") or {})
    dropped = meta.get("capability_bom_lifecycle_skills_dropped") or []
    orphans = meta.get("bom_product_orphans_dropped") or []
    assert dropped or orphans


def test_architecture_blocks_bom_skill_missing_owner_multi_agent():
    """多 Agent 且 skill 无 owner → bom_skill_owner_missing blocking。"""
    import json

    from core.harness.execution.factory_artifact_sanitize import (
        sanitize_architecture_artifact,
    )

    arch = {
        "title": "demo",
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "bom_multi_agent_waiver": True,
        "multi_agent_rationale": "two orthogonal agents for parallel isolation testing",
        "agents": [
            {"name": "orch_a", "skills": []},
            {"name": "orch_b", "skills": []},
        ],
        "capability_bom": [
            {"kind": "agent", "name": "orch_a", "bind_or_create": "create"},
            {"kind": "agent", "name": "orch_b", "bind_or_create": "create"},
            {"kind": "skill", "name": "alpha_skill", "bind_or_create": "create"},
        ],
    }
    _out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    blocking = meta.get("contract_blocking") or []
    assert any("bom_skill_owner_missing:alpha_skill" == x for x in blocking)


def test_architecture_flags_short_responsibility():
    """构建期：responsibility <80 记入 meta，不编造补字。"""
    import json

    from core.harness.execution.factory_artifact_sanitize import (
        sanitize_architecture_artifact,
    )

    arch = {
        "title": "demo",
        "architecture_mode": "agent",
        "document_type": "architecture_design",
        "agents": [
            {
                "name": "demo_agent",
                "role": "worker",
                "responsibility": "太短",
                "skills": ["alpha"],
            }
        ],
        "skill_routing": {"alpha": "demo_agent"},
        "capability_bom": [
            {
                "kind": "agent",
                "name": "demo_agent",
                "reason": "责任单元",
                "bind_or_create": "create",
            },
            {
                "kind": "skill",
                "name": "alpha",
                "reason": "多步 SOP",
                "bind_or_create": "create",
            },
        ],
    }
    _out, meta = sanitize_architecture_artifact(
        json.dumps(arch, ensure_ascii=False), architecture_mode="agent"
    )
    short = meta.get("agents_responsibility_short") or []
    assert any(s.get("name") == "demo_agent" for s in short)


def test_ensure_side_chat_from_ui_bindings():
    """构建期：有 chat_panel / *_qa 时开启 side_chat，不强制独立 stage。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_side_chat_from_ui_bindings,
    )

    page = {
        "stages": [{"id": "upload", "component": "file_upload"}],
        "ui_bindings": {"chat_panel": "demo_qa"},
        "skill_routing": {"demo_qa": "demo_agent"},
    }
    out, meta = ensure_side_chat_from_ui_bindings(page)
    assert meta.get("side_chat_enabled") is True
    assert out["side_chat"]["enabled"] is True
    assert out["side_chat"]["skill"] == "demo_qa"


def test_agent_app_aligns_manifest_and_required_skills_from_routing():
    """构建期：manifest.agents[].skills 与 AGENT required_skills 跟 routing 对齐。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_agent_app_cross_artifact_consistency,
    )

    raw = (
        "## FILE: ~/.aiplat/apps/demo_app/agent_manifest.json\n"
        "{\n"
        '  "app_name": "demo_app",\n'
        '  "mode": "single",\n'
        '  "agents": [{"name": "demo_agent", "skills": ["alpha"]}],\n'
        '  "skill_routing": {"alpha": "demo_agent", "beta": "demo_agent"}\n'
        "}\n"
        "## FILE: ~/.aiplat/apps/demo_app/agents/demo_agent/AGENT.md\n"
        "---\nname: demo_agent\ndisplay_name: Demo\n"
        "required_skills:\n  - alpha\n---\n"
        "## SOP\n1. run\n## 反模式\n- no\n"
        "## FILE: ~/.aiplat/apps/demo_app/skills/alpha/SKILL.md\n"
        "---\nname: alpha\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/demo_app/skills/beta/SKILL.md\n"
        "---\nname: beta\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
    )
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    assert meta.get("manifest_agents_skills_aligned") is True
    assert meta.get("agent_required_skills_aligned") is True
    assert '"beta"' in out or "beta" in out
    # required_skills 应含 beta
    assert re.search(
        r"(?ms)^required_skills:\s*\n(?:[ \t]+-[ \t]+.+\n)*?[ \t]+-[ \t]+beta\b",
        out,
    )



def test_pack_skill_contract_frame_default_interval_5s():
    """媒体契约种子默认 interval_sec=5（factory_sanitize SSOT）。"""
    from core.harness.execution.factory_artifact_sanitize import (
        _frame_contract_ok,
        _pack_skill_contract_md,
    )

    body = _pack_skill_contract_md("vision", "demo")
    assert "默认 5s" in body or "default 5" in body.lower()
    assert "interval_sec" in body
    assert "apps/demo/" in body
    assert _frame_contract_ok(body)


def test_pack_skill_contract_subtitle_primary_no_soft():
    """字幕跳过主码为 NO_SOFT_SUBTITLE_TRACK。"""
    from core.harness.execution.factory_artifact_sanitize import (
        _pack_skill_contract_md,
        _subtitle_contract_ok,
    )

    body = _pack_skill_contract_md("subtitle", "demo")
    assert "NO_SOFT_SUBTITLE_TRACK" in body
    assert _subtitle_contract_ok(body)
    # 缺主码应失败
    bad = body.replace("NO_SOFT_SUBTITLE_TRACK", "NO_SUBTITLE_TRACK")
    assert not _subtitle_contract_ok(bad)


def test_pack_skill_contract_report_completed_with_skips():
    """报告契约声明 completed_with_skips。"""
    from core.harness.execution.factory_artifact_sanitize import (
        _pack_skill_contract_md,
        _report_contract_ok,
    )

    body = _pack_skill_contract_md("aggregator", "demo")
    assert "completed_with_skips" in body
    assert _report_contract_ok(body)


def test_fixture_bad_progress_poller_and_status_rewritten():
    """故意错误产物：progress_poller=video_downloader + pending 状态 → rewrite。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_agent_app_cross_artifact_consistency,
        ensure_agent_app_skill_consistency,
        ensure_platform_media_skill_contracts,
    )

    raw = (
        "## FILE: ~/.aiplat/apps/guard_demo/agent_manifest.json\n"
        "{\n"
        '  "app_name": "guard_demo",\n'
        '  "mode": "single",\n'
        '  "agents": [{"name": "orch", "role": "orchestrator",'
        ' "skills": ["video_downloader", "frame_analyzer", "report_json_export"]}],\n'
        '  "skill_routing": {\n'
        '    "video_downloader": "orch",\n'
        '    "frame_analyzer": "orch",\n'
        '    "report_json_export": "orch"\n'
        "  },\n"
        '  "ui_bindings": {\n'
        '    "file_upload": "video_downloader",\n'
        '    "progress_poller": "video_downloader",\n'
        '    "result_dashboard": "report_json_export"\n'
        "  }\n"
        "}\n"
        "## FILE: ~/.aiplat/apps/guard_demo/agents/orch/AGENT.md\n"
        "---\nname: orch\ndisplay_name: Orch\n"
        "required_skills:\n  - video_downloader\n  - frame_analyzer\n"
        "  - report_json_export\n---\n"
        "## 异步任务状态机\n"
        "- ingress 成功 → status=`pending`\n"
        "- processor → status=`processing`\n"
        "- aggregator → status=`completed`\n"
        "## SOP\n1. 分发 `file_path` 给 video_downloader\n"
        "## 反模式\n- no\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/video_downloader/SKILL.md\n"
        "---\nname: video_downloader\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n"
        "input_schema:\n  file_path:\n    type: string\n    required: false\n"
        "  source_url:\n    type: string\n    required: false\n"
        "output_schema:\n  media_ref:\n    type: string\n    required: true\n"
        "  duration_seconds:\n    type: number\n    required: true\n"
        "  segments:\n    type: array\n    required: true\n"
        "  download_status:\n    type: string\n    required: true\n"
        "  has_audio:\n    type: boolean\n    required: true\n"
        "  has_soft_subtitle:\n    type: boolean\n    required: true\n"
        "  status:\n    type: string\n    required: true\n"
        "---\n## 输入校验\n- x\n## 核心处理\n1. x\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/frame_analyzer/SKILL.md\n"
        "---\nname: frame_analyzer\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n"
        "input_schema:\n  media_ref:\n    type: string\n    required: false\n"
        "  interval_sec:\n    type: number\n    required: false\n"
        "output_schema:\n  keyframes:\n    type: array\n    required: true\n"
        "  keyframe_count:\n    type: number\n    required: true\n"
        "  scene_tags:\n    type: array\n    required: true\n"
        "  segment_tags:\n    type: array\n    required: true\n"
        "  highlights:\n    type: array\n    required: true\n"
        "  highlight:\n    type: string\n    required: true\n"
        "  start:\n    type: number\n    required: true\n"
        "  segment_boundaries:\n    type: array\n    required: true\n"
        "  status:\n    type: string\n    required: true\n"
        "---\n## 输入校验\n- x\n## 核心处理\n1. interval 10s\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/report_json_export/SKILL.md\n"
        "---\nname: report_json_export\nexecution_type: prompt\n"
        "completion_criterion: |\n  - task_status=completed\n"
        "input_schema:\n  task_id:\n    type: string\n    required: false\n"
        "  media_ref:\n    type: string\n    required: false\n"
        "output_schema:\n  report:\n    type: object\n    required: true\n"
        "  timeline:\n    type: array\n    required: true\n"
        "  report_path:\n    type: string\n    required: true\n"
        "  task_status:\n    type: string\n    required: true\n"
        "  status:\n    type: string\n    required: true\n"
        "---\n## 输入校验\n- x\n## 核心处理\n1. x\n## 错误处理\n- x\n"
    )
    import os

    os.environ.pop("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK", None)
    out1, m1 = ensure_platform_media_skill_contracts(raw)
    assert (
        "report_json_export" in (m1.get("rewritten") or [])
        or "completed_with_skips" in out1
        or m1.get("unchanged")
    )
    out2, m2 = ensure_agent_app_skill_consistency(out1)
    man = None
    for part in out2.split("## FILE:"):
        if "agent_manifest.json" in part:
            blob = part.split("\n", 1)[1]
            man = json.loads(blob.strip().removeprefix("```json").removesuffix("```").strip())
            break
    assert man is not None
    assert man["ui_bindings"]["progress_poller"] == "report_json_export"
    out3, m3 = ensure_agent_app_cross_artifact_consistency(out2)
    assert "`queued`" in out3 or "queued" in out3
    assert "`pending`" not in out3 or m3.get("status_vocab_rewrites")
    # progress aligned meta or binding fixed
    assert man["ui_bindings"]["progress_poller"] == "report_json_export"


def test_strengthen_skip_and_frame_asserts():
    """跳过题仅 contains:skipped → 强化；抽帧仅 segments → 补 keyframes（非 interval_sec）。"""
    from core.harness.execution.factory_artifact_sanitize import (
        strengthen_true_test_guardrail_asserts,
    )

    qs = [
        {
            "id": "TQ-SKIP",
            "question": "no_audio video should skip speech analysis",
            "target_skill": "speech_analyzer",
            "asserts": [{"type": "result.contains", "text": "skipped"}],
        },
        {
            "id": "TQ-FRAME",
            "question": "frame analysis at default 5s interval",
            "target_skill": "frame_analyzer",
            "asserts": [{"type": "result.contains", "text": "segments"}],
        },
        {
            "id": "TQ-FRAME-BAD",
            "question": "vision frame analysis",
            "target_skill": "frame_analyzer",
            "asserts": [
                {"type": "result.contains", "text": "keyframes"},
                {"type": "result.contains", "text": "interval_sec"},
            ],
        },
        {
            "id": "TQ-INGEST",
            "question": "upload ingest queued",
            "target_skill": "video_downloader",
            "asserts": [
                {
                    "type": "result.status_in",
                    "field": "status",
                    "values": ["pending"],
                }
            ],
        },
    ]
    out, meta = strengthen_true_test_guardrail_asserts(qs)
    assert meta.get("strengthened")
    skip_a = out[0]["asserts"]
    assert any(
        str(a.get("text") or "") in ("skipped_reason", "skip_reason", "NO_AUDIO_TRACK")
        for a in skip_a
        if isinstance(a, dict)
    )
    frame_needles = {
        str(a.get("text") or "") for a in out[1]["asserts"] if isinstance(a, dict)
    }
    assert "keyframes" in frame_needles
    assert "interval_sec" not in frame_needles
    # 默认 5s → invoke.params，非 result.contains
    inv = out[1].get("invoke") if isinstance(out[1].get("invoke"), dict) else {}
    params = inv.get("params") if isinstance(inv.get("params"), dict) else {}
    assert params.get("interval_sec") == 5 or params.get("interval_seconds") == 5
    # 误写出参 interval_sec 应被剥掉
    bad_needles = {
        str(a.get("text") or "") for a in out[2]["asserts"] if isinstance(a, dict)
    }
    assert "interval_sec" not in bad_needles
    assert "keyframes" in bad_needles
    ingest_vals = out[3]["asserts"][0].get("values") or []
    assert "queued" in [str(v) for v in ingest_vals]


def test_cross_artifact_rewrites_local_path_dispatch_and_injects_ingress_keys():
    """Orchestrator `local_path` → file_path；downloader 缺入库键时轻量补齐。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_agent_app_cross_artifact_consistency,
    )

    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{"app_name":"demo","agents":[{"name":"orch","skills":["video_downloader"]}],"skill_routing":{"video_downloader":"orch"},"ui_bindings":{}}
## FILE: ~/.aiplat/apps/demo/agents/orch/AGENT.md
---
name: orch
role: orchestrator
required_skills:
  - video_downloader
---
## SOP
1. 调用 video_downloader，传入 `local_path`。
## 异步任务状态机
- ingress → status=`queued`
## FILE: ~/.aiplat/apps/demo/skills/video_downloader/SKILL.md
---
name: video_downloader
---
input_schema:
  task_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
  media_ref:
    type: string
  duration_seconds:
    type: number
  segments:
    type: array
  download_status:
    type: string
  has_audio:
    type: boolean
  has_soft_subtitle:
    type: boolean
  status:
    type: string
"""
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    assert not any(
        "dispatch key" in str(b) and "local_path" in str(b)
        for b in (meta.get("blocking") or [])
    )
    assert any(
        a.get("from") == "local_path" and a.get("to") == "file_path"
        for a in (meta.get("field_aliases") or [])
        if isinstance(a, dict)
    )
    assert meta.get("ingress_keys_injected")
    assert "`local_path`" not in out
    assert "file_path:" in out


def test_strengthen_drops_unknown_platform_result_contains():
    """禁止的 platform.result.contains 等未知类型须剥离。"""
    from core.harness.execution.factory_artifact_sanitize import (
        strengthen_true_test_guardrail_asserts,
    )

    qs = [
        {
            "id": "TQ-BAD-ASSERT",
            "question": "非法来源应拒绝",
            "target_skill": "video_downloader",
            "asserts": [
                {"type": "platform.result.contains", "text": "INVALID_SOURCE"},
                {"type": "result.contains", "text": "error_code"},
            ],
        }
    ]
    out, meta = strengthen_true_test_guardrail_asserts(qs)
    types = {
        str(a.get("type") or "").lower()
        for a in (out[0].get("asserts") or [])
        if isinstance(a, dict)
    }
    assert "platform.result.contains" not in types
    assert "result.contains" in types
    assert any("drop_unknown_assert:platform.result.contains" in s for s in (meta.get("strengthened") or []))


def test_team_single_stage_multi_copy_rewritten():
    """Team 单 stage 却写多阶段 → description 改写。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_agent_app_cross_artifact_consistency,
    )

    raw = (
        "## FILE: ~/.aiplat/apps/guard_demo/agent_manifest.json\n"
        "{\n"
        '  "app_name": "guard_demo",\n'
        '  "mode": "single",\n'
        '  "agents": [{"name": "orch", "skills": ["alpha"]}],\n'
        '  "skill_routing": {"alpha": "orch"}\n'
        "}\n"
        "## FILE: ~/.aiplat/apps/guard_demo/agents/orch/AGENT.md\n"
        "---\nname: orch\nrequired_skills:\n  - alpha\n---\n"
        "## SOP\n1. run\n## 反模式\n- no\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/alpha/SKILL.md\n"
        "---\nname: alpha\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/guard_demo/teams/guard_demo/team.yaml\n"
        "name: guard_demo\n"
        "description: 多阶段并行流水线处理视频\n"
        "stages:\n"
        "  - id: orch\n"
        "    agent: orch\n"
    )
    out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    assert meta.get("team_description_rewritten") is True
    assert "Orchestrator 内" in out or "单 stage" in out


def test_frame_handler_default_interval_5():
    """Path0 frame handler 默认间隔 5s。"""
    import inspect
    from core.apps.multimodal import media_skill_handlers as h

    src = inspect.getsource(h.handle_frame_analyzer)
    assert "interval_sec" in src or "interval" in src
    assert "or 5" in src or "= 5.0" in src or "=5" in src


def test_orchestrator_ingress_keys_not_flagged_on_processor_skills():
    """Orchestrator SOP 含 file_path/source_url 时，不得对 frame/subtitle 误拦。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_agent_app_cross_artifact_consistency,
    )

    raw = (
        "## FILE: ~/.aiplat/apps/guard_demo/agent_manifest.json\n"
        "{\n"
        '  "app_name": "guard_demo",\n'
        '  "mode": "single",\n'
        '  "agents": [{"name": "orch", "role": "orchestrator",'
        ' "skills": ["video_downloader", "frame_analyzer", "subtitle_extractor"]}],\n'
        '  "skill_routing": {\n'
        '    "video_downloader": "orch",\n'
        '    "frame_analyzer": "orch",\n'
        '    "subtitle_extractor": "orch"\n'
        "  }\n"
        "}\n"
        "## FILE: ~/.aiplat/apps/guard_demo/agents/orch/AGENT.md\n"
        "---\nname: orch\nrole: orchestrator\n"
        "required_skills:\n  - video_downloader\n  - frame_analyzer\n"
        "  - subtitle_extractor\n---\n"
        "## SOP\n"
        "1. 分发 `file_path` / `file_ref` / `upload_file_path` / "
        "`source_type` / `source_url` 给 video_downloader\n"
        "2. 分发 `media_ref` / `video_path` 给 frame_analyzer 与 subtitle_extractor\n"
        "## 反模式\n- no\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/video_downloader/SKILL.md\n"
        "---\nname: video_downloader\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n"
        "input_schema:\n  file_path:\n    type: string\n    required: false\n"
        "  upload_file_path:\n    type: string\n    required: false\n"
        "  source_url:\n    type: string\n    required: false\n"
        "  source_type:\n    type: string\n    required: false\n"
        "output_schema:\n  media_ref:\n    type: string\n    required: true\n"
        "  status:\n    type: string\n    required: true\n"
        "---\n## 输入校验\n- x\n## 核心处理\n1. x\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/frame_analyzer/SKILL.md\n"
        "---\nname: frame_analyzer\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n"
        "input_schema:\n  media_ref:\n    type: string\n    required: false\n"
        "  video_path:\n    type: string\n    required: false\n"
        "output_schema:\n  keyframes:\n    type: array\n    required: true\n"
        "  status:\n    type: string\n    required: true\n"
        "---\n## 输入校验\n- x\n## 核心处理\n1. x\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/subtitle_extractor/SKILL.md\n"
        "---\nname: subtitle_extractor\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n"
        "input_schema:\n  media_ref:\n    type: string\n    required: false\n"
        "  video_path:\n    type: string\n    required: false\n"
        "output_schema:\n  subtitles:\n    type: array\n    required: true\n"
        "  skip_reason:\n    type: string\n    required: false\n"
        "  status:\n    type: string\n    required: true\n"
        "---\n## 输入校验\n- x\n## 核心处理\n1. x\n## 错误处理\n- x\n"
    )
    _out, meta = ensure_agent_app_cross_artifact_consistency(raw)
    blocking = " ".join(meta.get("blocking") or [])
    assert "frame_analyzer" not in blocking or "file_path" not in blocking
    assert "subtitle_extractor" not in blocking or "file_path" not in blocking
    assert not any(
        "file_path" in b and "frame_analyzer" in b
        for b in (meta.get("blocking") or [])
    )
    assert not any(
        "source_url" in b and "frame_analyzer" in b
        for b in (meta.get("blocking") or [])
    )


def test_ensure_qa_chat_panel_remaps_report_binding_and_injects_qa_skill():
    """chat_panel→report + 架构问答承诺 → 注入 video_qa 并改绑。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_qa_chat_panel_consistency,
    )

    raw = (
        "## FILE: ~/.aiplat/apps/guard_demo/agent_manifest.json\n"
        "{\n"
        '  "app_name": "guard_demo",\n'
        '  "mode": "single",\n'
        '  "agents": [{"name": "orch", "role": "orchestrator",'
        ' "skills": ["video_downloader", "report_json_export"]}],\n'
        '  "skill_routing": {\n'
        '    "video_downloader": "orch",\n'
        '    "report_json_export": "orch"\n'
        "  },\n"
        '  "ui_bindings": {\n'
        '    "progress_poller": "report_json_export",\n'
        '    "result_dashboard": "report_json_export",\n'
        '    "chat_panel": "report_json_export"\n'
        "  }\n"
        "}\n"
        "## FILE: ~/.aiplat/apps/guard_demo/agents/orch/AGENT.md\n"
        "---\nname: orch\nrole: orchestrator\n"
        "required_skills:\n  - video_downloader\n  - report_json_export\n---\n"
        "## SOP\n1. run\n## 反模式\n- no\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/video_downloader/SKILL.md\n"
        "---\nname: video_downloader\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/report_json_export/SKILL.md\n"
        "---\nname: report_json_export\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
    )
    arch = {
        "design_decisions": [
            {"id": "AD-004", "decision": "交互式问答走独立的 video_qa Skill"}
        ],
        "skill_routing": {"video_qa": "orch"},
    }
    out, meta = ensure_qa_chat_panel_consistency(raw, architecture_src=arch)
    assert meta.get("qa_skill_injected") or "video_qa" in out
    assert meta.get("chat_panel_fixed") or meta.get("chat_panel_removed")
    # manifest chat_panel should not stay on report
    import json, re
    m = re.search(r"agent_manifest\.json\n(\{.*?\n\})", out, re.S)
    assert m
    man = json.loads(m.group(1))
    chat = (man.get("ui_bindings") or {}).get("chat_panel")
    assert chat != "report_json_export"
    if chat:
        assert "qa" in chat or chat == "video_qa"


def test_ensure_qa_chat_panel_removes_when_no_claim():
    """无问答承诺且 chat 绑报告 → 删除 chat_panel。"""
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_qa_chat_panel_consistency,
    )
    import json, re

    raw = (
        "## FILE: ~/.aiplat/apps/guard_demo/agent_manifest.json\n"
        "{\n"
        '  "app_name": "guard_demo",\n'
        '  "agents": [{"name": "orch", "skills": ["report_json_export"]}],\n'
        '  "skill_routing": {"report_json_export": "orch"},\n'
        '  "ui_bindings": {"chat_panel": "report_json_export",'
        ' "result_dashboard": "report_json_export"}\n'
        "}\n"
        "## FILE: ~/.aiplat/apps/guard_demo/skills/report_json_export/SKILL.md\n"
        "---\nname: report_json_export\nexecution_type: prompt\n"
        "completion_criterion: |\n  - ok\n---\n## 输入校验\n- x\n"
        "## 核心处理\n1. x\n## 错误处理\n- x\n"
    )
    out, meta = ensure_qa_chat_panel_consistency(raw, architecture_src={}, prd_src={})
    assert meta.get("chat_panel_removed") is True
    m = re.search(r"agent_manifest\.json\n(\{.*?\n\})", out, re.S)
    man = json.loads(m.group(1))
    assert "chat_panel" not in (man.get("ui_bindings") or {})


def test_sync_architecture_drops_orphan_video_qa_routing():
    """manifest 无 video_qa 时，architecture.skill_routing 孤儿被删。"""
    from core.harness.execution.factory_artifact_sanitize import (
        sync_architecture_from_agent_app,
    )
    import json

    arch = json.dumps(
        {
            "agents": [{"name": "orch", "skills": ["video_qa", "report_json_export"]}],
            "skill_routing": {
                "video_qa": "orch",
                "report_json_export": "orch",
            },
            "design_decisions": [
                {"id": "AD-004", "decision": "交互式问答走 video_qa", "rationale": "x"}
            ],
            "capability_bom": [
                {"kind": "skill", "name": "video_qa", "bind_or_create": "create"},
                {"kind": "skill", "name": "report_json_export", "bind_or_create": "create"},
            ],
        },
        ensure_ascii=False,
    )
    agent = (
        "## FILE: ~/.aiplat/apps/x/agent_manifest.json\n"
        "{\n"
        '  "agents": [{"name": "orch", "skills": ["report_json_export"]}],\n'
        '  "skill_routing": {"report_json_export": "orch"}\n'
        "}\n"
    )
    out, meta = sync_architecture_from_agent_app(arch, agent)
    assert "video_qa" in (meta.get("routing_orphans_dropped") or [])
    obj = json.loads(out)
    assert "video_qa" not in (obj.get("skill_routing") or {})


def test_architecture_bom_drops_path0_internal_tools():
    """有媒体 Skill 时 BOM 中 media_probe/frame_extractor create 被剔除。"""
    from core.harness.execution.factory_artifact_sanitize import (
        sanitize_architecture_artifact,
    )
    import json

    raw = json.dumps(
        {
            "architecture_mode": "agent",
            "agents": [
                {
                    "name": "orch",
                    "role": "orchestrator",
                    "skills": ["video_downloader", "frame_analyzer"],
                }
            ],
            "skill_routing": {
                "video_downloader": "orch",
                "frame_analyzer": "orch",
            },
            "capability_bom": [
                {"kind": "agent", "name": "orch", "bind_or_create": "create", "reason": "orch"},
                {
                    "kind": "skill",
                    "name": "video_downloader",
                    "bind_or_create": "create",
                    "reason": "download",
                },
                {
                    "kind": "tool",
                    "name": "media_probe",
                    "bind_or_create": "create",
                    "reason": "probe media",
                },
                {
                    "kind": "tool",
                    "name": "frame_extractor",
                    "bind_or_create": "create",
                    "reason": "extract frames",
                },
            ],
        },
        ensure_ascii=False,
    )
    out, meta = sanitize_architecture_artifact(raw, architecture_mode="agent")
    obj = json.loads(out)
    names = {
        str(b.get("name"))
        for b in (obj.get("capability_bom") or [])
        if isinstance(b, dict)
    }
    assert "media_probe" not in names
    assert "frame_extractor" not in names
    assert meta.get("capability_bom_security_tools_dropped") or "media_probe" not in names


def test_frame_contract_rejects_default_10s():
    """默认 10s 文案触发 contract 失败（应 rewrite 为 5s canonical）。"""
    from core.harness.execution.factory_artifact_sanitize import (
        _frame_contract_ok,
        _pack_skill_contract_md,
    )

    good = _pack_skill_contract_md("vision", "demo")
    assert _frame_contract_ok(good)
    bad = good.replace("默认 5s", "默认 10s").replace("default 5", "default 10")
    # also poison description if needed
    if "默认 5" in bad:
        bad = bad.replace("默认 5", "默认 10")
    assert not _frame_contract_ok(bad) or "默认 10" not in bad


def test_strengthen_injects_error_code_on_ssrf_platform_case():
    """平台 SSRF 题并列注入 error_code / INVALID_SOURCE。"""
    from core.harness.execution.factory_artifact_sanitize import (
        strengthen_true_test_guardrail_asserts,
    )

    qs = [
        {
            "id": "TQ-SSRF",
            "question": "file:// and private_ip SSRF must be rejected",
            "execution": "platform_check",
            "target_skill": "video_downloader",
            "asserts": [
                {
                    "type": "platform.ssrf_block",
                    "url": "http://192.168.1.1/a.mp4",
                    "expect_blocked": True,
                }
            ],
        }
    ]
    out, meta = strengthen_true_test_guardrail_asserts(qs)
    texts = {
        str(a.get("text") or "")
        for a in out[0]["asserts"]
        if isinstance(a, dict)
    }
    assert "error_code" in texts
    assert "INVALID_SOURCE" in texts


def test_enrich_gates_yaml_has_contract_tables():
    """true_test_enrich_gates 必须含 skip/interval/ac_ref/rewrites（harness 只读）。"""
    from core.harness.maintenance.asset_boundary import (
        get_true_test_enrich_gates,
        load_asset_boundary_rules,
    )

    load_asset_boundary_rules.cache_clear()
    gates = get_true_test_enrich_gates()
    assert gates.get("skip_tokens")
    assert gates.get("interval_tokens")
    assert gates.get("security_sla_tokens")
    assert gates.get("ac_ref_by_role", {}).get("speech") == "FR-SPEECH"
    assert gates.get("ac_ref_by_role", {}).get("vision") == "FR-VISION"
    rew = gates.get("assert_text_rewrites") or {}
    assert rew.get("无可用音轨") == "未检测到语音轨道"
    assert rew.get("无字幕轨") == "未检测到字幕轨道"
    assert gates.get("default_interval_sec") == 5
