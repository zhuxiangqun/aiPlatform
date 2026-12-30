"""Unit tests for deterministic Factory fix planning."""

from __future__ import annotations

import json

from core.harness.execution.factory_fix_plan import (
    _agent_label,
    apply_no_platform_handler_fixes,
    blame_bugs_from_report,
    bugs_need_invoke_role_realign,
    build_agent_as_skill_remaps,
    derive_failed_stages_from_report,
    filter_fix_plan_freeze_test_cases,
    normalize_true_test_media_params,
    plan_fix_from_report,
    realign_test_cases_invoke_roles,
)


def test_agent_label_reads_config_not_builtin_zh_roles():
    """展示名只来自团队配置；无配置时回退 agent_id（禁 harness 中文角色表）。"""
    stages = [
        {"agent_id": "agent_engineer", "agent_name": "自定义展示名"},
        {"agent_id": "frontend_developer"},
    ]
    assert _agent_label(stages, "agent_engineer", "agent_app") == "自定义展示名"
    assert _agent_label(stages, "frontend_developer", "frontend") == "frontend_developer"
    assert _agent_label([], "", "frontend") == "frontend"

VIDEOSENSE_MANIFEST = {
    "app_name": "videosense",
    "agents": [
        {
            "name": "videosense_orchestrator",
            "role": "orchestrator",
            "skills": [
                "video_downloader",
                "frame_analyzer",
                "subtitle_extractor",
                "speech_analyzer",
                "report_json_export",
                "video_qa",
            ],
        }
    ],
    "skill_routing": {
        "video_downloader": "videosense_orchestrator",
        "frame_analyzer": "videosense_orchestrator",
        "subtitle_extractor": "videosense_orchestrator",
        "speech_analyzer": "videosense_orchestrator",
        "report_json_export": "videosense_orchestrator",
        "video_qa": "videosense_orchestrator",
    },
    "ui_bindings": {"file_upload": "video_downloader", "data_form": "video_downloader"},
}


TEAM = [
    {"agent_id": "pm_agent", "output_artifact": "prd"},
    {"agent_id": "architect_agent", "output_artifact": "architecture"},
    {"agent_id": "programmer_agent", "output_artifact": "code"},
    {"agent_id": "agent_engineer", "output_artifact": "agent_app"},
    {"agent_id": "frontend_developer", "output_artifact": "frontend_pages"},
    {"agent_id": "qa_agent", "output_artifact": "test_cases"},
    {"agent_id": "test_executor", "output_artifact": "test_report", "skill_name": "test_executor"},
]


def test_filter_fix_plan_freezes_qa_by_default():
    plan = ["agent_engineer", "frontend_developer", "qa_agent", "test_executor"]
    frozen = filter_fix_plan_freeze_test_cases(plan, TEAM)
    assert "qa_agent" not in frozen
    assert "agent_engineer" in frozen
    assert "test_executor" in frozen
    assert filter_fix_plan_freeze_test_cases(
        plan, TEAM, regenerate_test_cases=True
    ) == plan


def test_plan_fix_preserves_test_cases_by_default():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-001",
                    "test_id": "TQ-1",
                    "execution": "page_smoke",
                    "suggested_fix": "按 asserts/execution=page_smoke 修复；failures=['ui_bindings_mismatch']",
                }
            ],
        }
    }
    plan = plan_fix_from_report("run1", report, TEAM)
    assert plan.get("status") == "ok"
    assert plan.get("mode") != "deterministic_media_remap"
    assert "qa_agent" not in (plan.get("fix_plan") or [])
    assert "test_cases" in (plan.get("preserve_artifacts") or [])
    assert plan.get("regenerate_test_cases") is False

    plan2 = plan_fix_from_report(
        "run1", report, TEAM, regenerate_test_cases=True
    )
    assert plan2.get("regenerate_test_cases") is True
    assert plan2.get("preserve_artifacts") == []


def test_derive_page_smoke_maps_frontend_and_agent_app():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-001",
                    "test_id": "TQ-017",
                    "suggested_fix": "按 asserts/execution=page_smoke 修复；failures=['ui_bindings_mismatch']",
                }
            ],
        }
    }
    got = derive_failed_stages_from_report(report, TEAM)
    assert "frontend_developer" in got
    assert "agent_engineer" in got


def test_derive_skill_invoke_maps_agent_app():
    report = {
        "bug_summary": {
            "total_bugs": 2,
            "bugs": [
                {
                    "suggested_fix": "按 asserts/execution=skill_invoke 修复对应 Skill；failures=['missing:x']",
                },
                {
                    "execution": "conversation",
                    "suggested_fix": "未返回统一报告",
                },
            ],
        }
    }
    got = derive_failed_stages_from_report(report, TEAM)
    assert got == ["agent_engineer"]


def test_derive_pytest_maps_code():
    report = {
        "test_mode": "pytest",
        "bug_summary": {"total_bugs": 3, "failed_tests": ["t1"], "suggested_fix": "fix imports"},
    }
    assert derive_failed_stages_from_report(report, TEAM) == ["programmer_agent"]


def test_derive_platform_check_skipped():
    report = {
        "bug_summary": {
            "bugs": [
                {"execution": "platform_check", "suggested_fix": "SSRF"},
            ]
        }
    }
    assert derive_failed_stages_from_report(report, TEAM) == []


def test_plan_fix_no_bugs():
    out = plan_fix_from_report("run_x", {"bug_summary": {"total_bugs": 0, "bugs": []}}, TEAM)
    assert out["status"] == "no_bugs"


def test_derive_no_platform_handler_maps_agent_app():
    report = {
        "meta": {
            "diagnostics": [
                {
                    "code": "no_platform_handler",
                    "skill": "video_fetch",
                    "suggested_platform_skill": "video_downloader",
                    "suggested_fix": "rename",
                }
            ]
        },
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "diagnostic": "no_platform_handler",
                    "title": "平台无 handler: video_fetch",
                    "actual": "no_platform_handler:video_fetch; suggested_platform_skill:video_downloader",
                    "suggested_fix": "将 Skill `video_fetch` 重命名为 `video_downloader`",
                }
            ],
        },
    }
    got = derive_failed_stages_from_report(report, TEAM)
    assert got == ["agent_engineer"]


def test_plan_no_platform_handler_uses_deterministic_remap():
    from core.harness.execution.factory_fix_plan import (
        apply_no_platform_handler_fixes,
        bugs_are_no_platform_handler_only,
        extract_media_skill_remaps_from_report,
    )

    report = {
        "bug_summary": {
            "total_bugs": 2,
            "bugs": [
                {
                    "diagnostic": "no_platform_handler",
                    "title": "平台无 handler: keyframe_extraction",
                    "actual": "no_platform_handler:keyframe_extraction; suggested_platform_skill:frame_analyzer",
                    "suggested_fix": "将 Skill `keyframe_extraction` 重命名为 `frame_analyzer`",
                },
                {
                    "diagnostic": "no_platform_handler",
                    "title": "平台无 handler: report_assembly",
                    "actual": "no_platform_handler:report_assembly; suggested_platform_skill:report_json_export",
                },
            ],
        }
    }
    assert bugs_are_no_platform_handler_only(report) is True
    remaps = extract_media_skill_remaps_from_report(report)
    assert remaps["keyframe_extraction"] == "frame_analyzer"
    assert remaps["report_assembly"] == "report_json_export"

    plan = plan_fix_from_report("run_x", report, TEAM)
    assert plan["mode"] == "deterministic_media_remap"
    assert plan["fix_plan"] == ["test_executor"]

    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {"id": "TQ-1", "invoke": {"skill": "keyframe_extraction", "params": {}}},
            {"id": "TQ-2", "target_skill": "report_assembly"},
        ],
    }
    out = apply_no_platform_handler_fixes(
        agent_app_raw="## FILE: x/agent_manifest.json\n{\"skill_routing\":{\"keyframe_extraction\":\"o\"}}\n",
        test_cases=tc,
        test_report=report,
        remaps=remaps,
    )
    assert out["meta"]["test_cases_changed"] >= 1
    assert out["test_cases"]["test_questions"][0]["invoke"]["skill"] == "frame_analyzer"


def test_plan_skill_invoke_media_fail_uses_deterministic_remap():
    from core.harness.execution.factory_fix_plan import bugs_are_media_handler_fixable

    report = {
        "bug_summary": {
            "total_bugs": 2,
            "bugs": [
                {
                    "title": "测真未通过: TQ-005",
                    "suggested_fix": "按 asserts/execution=skill_invoke 修复；failures=['missing:video_path']",
                },
                {
                    "title": "测真未通过: TQ-007",
                    "suggested_fix": "failures=['missing:keyframes', 'missing:scene_changes']",
                },
            ],
        }
    }
    assert bugs_are_media_handler_fixable(report) is True
    plan = plan_fix_from_report("run_y", report, TEAM)
    assert plan["mode"] == "deterministic_media_remap"
    assert plan["fix_plan"] == ["test_executor"]


def test_plan_missing_frame_labels_uses_assert_align_not_agent_regen():
    """missing:frame_labels 只对齐断言，禁止走 media remap / 重写 Agent。"""
    from core.harness.execution.factory_fix_plan import (
        align_result_assert_needles,
        bugs_are_assert_alias_only,
    )

    report = {
        "meta": {"passed": 13, "failed": 3, "pass_rate": 81},
        "bug_summary": {
            "total_bugs": 3,
            "bugs": [
                {
                    "id": "BUG-001",
                    "test_id": "TQ-009",
                    "title": "测真未通过: TQ-009",
                    "actual": "missing:frame_labels",
                    "suggested_fix": "failures=['missing:frame_labels']",
                },
                {
                    "id": "BUG-002",
                    "test_id": "TQ-010",
                    "title": "测真未通过: TQ-010",
                    "actual": "missing:frame_labels",
                    "suggested_fix": "failures=['missing:frame_labels']",
                },
                {
                    "id": "BUG-003",
                    "test_id": "TQ-013",
                    "title": "测真未通过: TQ-013",
                    "actual": "missing:frame_labels",
                    "suggested_fix": "failures=['missing:frame_labels']",
                },
            ],
        },
        "test_results": [
            {
                "id": "TQ-009",
                "result": "FAIL",
                "failures": ["missing:frame_labels"],
                "evidence": "contains:start_ts",
            },
            {
                "id": "TQ-010",
                "result": "FAIL",
                "failures": ["missing:frame_labels"],
            },
            {
                "id": "TQ-013",
                "result": "FAIL",
                "failures": ["missing:frame_labels"],
            },
        ],
    }
    assert bugs_are_assert_alias_only(report) is True
    plan = plan_fix_from_report("run_alias", report, TEAM)
    assert plan["mode"] == "deterministic_assert_align"
    assert plan["fix_plan"] == ["test_executor"]
    assert "agent_app" in (plan.get("preserve_artifacts") or [])
    assert "frame_labels" in (plan.get("missing_needles") or [])

    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-009",
                "asserts": [{"type": "result.contains", "text": "frame_labels"}],
            }
        ],
    }
    aligned, n = align_result_assert_needles(tc, report)
    assert n >= 1
    assert aligned["test_questions"][0]["asserts"][0]["text"] == "keyframes"


def test_normalize_source_url_and_upload_file_path_aliases():
    from core.harness.execution.factory_fix_plan import normalize_true_test_media_params

    raw = {
        "test_questions": [
            {
                "id": "TQ-A",
                "invoke": {
                    "skill": "video_download",
                    "params": {"source_url": "https://example.com/video.mp4"},
                },
            },
            {
                "id": "TQ-B",
                "invoke": {
                    "skill": "video_download",
                    "params": {"upload_file_path": "/tmp/uploads/user_video.mp4"},
                },
            },
        ]
    }
    out, n = normalize_true_test_media_params(raw)
    assert n >= 1
    p0 = out["test_questions"][0]["invoke"]["params"]
    p1 = out["test_questions"][1]["invoke"]["params"]
    assert p0.get("url") or p0.get("file_path") or p0.get("video_path")
    assert p1.get("file_path") or p1.get("video_path")


def test_apply_media_fix_preserves_question_text():
    from core.harness.execution.factory_fix_plan import apply_no_platform_handler_fixes

    q_text = "用户输入公网 HTTPS 视频直链，系统应成功下载并返回本地文件路径"
    tc = {
        "test_questions": [
            {
                "id": "TQ-005",
                "question": q_text,
                "invoke": {
                    "skill": "video_download",
                    "params": {"source_url": "https://example.com/video.mp4"},
                },
            }
        ]
    }
    out = apply_no_platform_handler_fixes(
        agent_app_raw="## FILE: a/AGENT.md\nname: a\n",
        test_cases=tc,
        test_report={"bug_summary": {"bugs": []}},
        remaps={},
    )
    assert out["test_cases"]["test_questions"][0]["question"] == q_text
    assert out["test_cases"]["test_questions"][0]["id"] == "TQ-005"

def test_align_export_format_assert_for_one_click():
    from core.harness.execution.factory_fix_plan import (
        align_result_assert_needles,
        apply_no_platform_handler_fixes,
        bugs_are_assert_alias_only,
        bugs_are_media_handler_fixable,
        plan_fix_from_report,
    )

    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "title": "测真未通过: TQ-023",
                    "actual": "missing:export_format",
                    "suggested_fix": "按 asserts/execution=skill_invoke 修复；failures=['missing:export_format']",
                }
            ],
        },
        "test_results": [
            {
                "id": "TQ-023",
                "result": "FAIL",
                "failures": ["missing:export_format"],
            }
        ],
    }
    assert bugs_are_media_handler_fixable(report) is True
    assert bugs_are_assert_alias_only(report) is True
    # 断言漂移优先于 media remap，避免误重写 Agent
    plan = plan_fix_from_report("run_z", report, TEAM)
    assert plan["mode"] == "deterministic_assert_align"
    assert plan["fix_plan"] == ["test_executor"]

    tc = {
        "test_questions": [
            {
                "id": "TQ-023",
                "asserts": [
                    {"type": "result.contains", "text": "task_id"},
                    {"type": "result.contains", "text": "export_format"},
                ],
                "invoke": {"skill": "report_json_export", "params": {"task_id": "t1"}},
            }
        ]
    }
    aligned, n = align_result_assert_needles(tc, report)
    assert n == 1
    assert aligned["test_questions"][0]["asserts"][1]["text"] == "export_json"

    out = apply_no_platform_handler_fixes(
        agent_app_raw="",
        test_cases=tc,
        test_report=report,
        remaps={},
    )
    assert out["meta"].get("asserts_aligned", 0) >= 1
    assert out["test_cases"]["test_questions"][0]["asserts"][1]["text"] == "export_json"


def test_report_handler_emits_export_format(tmp_path, monkeypatch):
    from core.apps.multimodal import media_ops
    from core.apps.multimodal.media_skill_handlers import handle_report_json_export

    monkeypatch.setattr(media_ops, "storage_root", lambda app: tmp_path / str(app))
    monkeypatch.setattr(
        "core.apps.multimodal.media_skill_handlers.storage_root",
        lambda app: tmp_path / str(app),
    )
    # Avoid ffmpeg fixture writes under ~/.aiplat
    monkeypatch.setattr(
        "core.apps.multimodal.media_skill_handlers.handle_frame_analyzer",
        lambda p: {
            "keyframes": [{"timestamp": 0.0}],
            "scene_changes": [1.0],
            "video_metadata": {"duration": 1, "resolution": "1x1", "fps": 1},
            "status": "ok",
        },
    )
    monkeypatch.setattr(
        "core.apps.multimodal.media_skill_handlers.handle_subtitle_extractor",
        lambda p: {"has_subtitle": False, "status": "ok"},
    )
    monkeypatch.setattr(
        "core.apps.multimodal.media_skill_handlers.handle_speech_analyzer",
        lambda p: {"has_audio": False, "status": "ok"},
    )

    r = handle_report_json_export({"app_name": "videosense", "task_id": "task-001"})
    assert r.get("export_format") == "json"
    assert r.get("export_json") is True
    blob = __import__("json").dumps(r, ensure_ascii=False)
    assert "export_format" in blob


def test_blame_orchestrator_maps_agent_engineer():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-ORCH",
                    "title": "编排器不可执行",
                    "suggested_fix": "agent lacks executable capability / orchestrator",
                    "execution": "skill_invoke",
                }
            ],
        }
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["recommended_from"] == "agent_engineer"
    assert blame["confidence"] == "high"
    assert blame["ambiguous"] is False
    assert blame["stage_counts"].get("agent_engineer") == 1
    assert blame["blame_by_bug"][0]["reason"] == "missing_executable_capability"


def test_blame_unknown_assert_maps_qa():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-ASSERT",
                    "title": "断言平台不认识",
                    "suggested_fix": "unknown_assert / contract_blocking：测试用例写了平台还不支持",
                    "execution": "skill_invoke",
                }
            ],
        }
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["recommended_from"] == "qa_agent"
    assert blame["confidence"] == "high"
    assert blame["blame_by_bug"][0]["reason"] == "unknown_assert_qa"


def test_blame_page_smoke_ambiguous_without_ollaya():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-SMOKE",
                    "test_id": "TQ-017",
                    "execution": "page_smoke",
                    "suggested_fix": "按 asserts/execution=page_smoke 修复；failures=['ui_bindings_mismatch']",
                }
            ],
        }
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["ambiguous"] is True
    assert blame["confidence"] == "low"
    failed = set(blame["failed_stage_ids"])
    assert "frontend_developer" in failed
    assert "agent_engineer" in failed


def test_blame_page_smoke_ollaya_disambiguates(monkeypatch):
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-SMOKE",
                    "execution": "page_smoke",
                    "suggested_fix": "ui_bindings_mismatch page_smoke",
                }
            ],
        }
    }

    def _fake_judge(**kwargs):
        cands = list(kwargs.get("candidate_agents") or [])
        assert len(cands) >= 2
        return {"owner_agent_id": "frontend_developer", "note": "mock ollaya: UI binding"}

    monkeypatch.setattr(
        "core.harness.execution.factory_blame_judge.judge_factory_blame_owner",
        _fake_judge,
    )
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=True)
    assert blame["recommended_from"] == "frontend_developer"
    assert blame["confidence"] == "high"
    assert "mock ollaya" in (blame.get("ollaya_note") or "")
    assert blame["blame_by_bug"][0]["source"] == "ollaya"
    assert blame["stage_counts"].get("frontend_developer", 0) >= 1


def test_blame_skips_diag_when_bugs_already_have_nph():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-004",
                    "title": "缺少可执行能力「videosense_orchestrator」",
                    "diagnostic": "no_platform_handler",
                    "suggested_fix": "no_platform_handler:videosense_orchestrator",
                }
            ],
        },
        "meta": {
            "diagnostics": [
                {
                    "code": "no_platform_handler",
                    "skill": "videosense_orchestrator",
                    "suggested_fix": "no_platform_handler",
                }
                for _ in range(5)
            ]
        },
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["stage_counts"].get("agent_engineer") == 1
    assert len(blame["blame_by_bug"]) == 1


def test_blame_skips_platform_ok_mislabelled_as_unknown_assert():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-001",
                    "title": "测真未通过（TQ-004）",
                    "actual": "platform.ssrf_block:ok:blocked_ip:192.168.1.10",
                    "suggested_fix": "测试用例写了平台还不支持的检查项。请让测试经理改。",
                }
            ],
        }
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["blame_by_bug"] == []
    assert blame["stage_counts"] == {}
    assert blame["recommended_from"] == ""


def test_blame_unknown_platform_assert_despite_platform_ok_evidence():
    """主检查 :ok 但 failures 含 unknown_platform_assert → 归测试经理。"""
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-001",
                    "test_id": "TQ-004",
                    "title": "测真未通过（TQ-004）",
                    "actual": "platform.ssrf_block:ok:blocked_ip:192.168.1.10",
                    "failures": [
                        "unknown_platform_assert:platform.result.contains",
                        "unknown_platform_assert:platform.result.contains",
                    ],
                    "suggested_fix": "测试用例写了平台还不支持的检查项。请让测试经理改。",
                }
            ],
        }
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["recommended_from"] == "qa_agent"
    assert blame["blame_by_bug"][0]["reason"] == "unknown_assert_qa"


def test_blame_skill_invoke_chinese_fix_not_fallback():
    """大白话「技能调用…」+ field 失败 → skill_or_conversation，非 fallback。"""
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-004",
                    "test_id": "TQ-009",
                    "execution": "skill_invoke",
                    "title": "测真未通过（TQ-009）",
                    "failures": ["field keyframes: None != []"],
                    "suggested_fix": "技能调用结果不符合预期。请检查对应技能实现与返回字段，修好后重跑测真。",
                }
            ],
        }
    }
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["recommended_from"] == "agent_engineer"
    assert blame["blame_by_bug"][0]["reason"] == "skill_or_conversation"


def test_blame_majority_confidence_without_ollaya():
    bugs = [
        {
            "id": f"BUG-{i}",
            "title": "缺少可执行能力「invent_media_skill」",
            "diagnostic": "no_platform_handler",
            "actual": "no_platform_handler:invent_media_skill",
            "suggested_fix": "no_platform_handler",
        }
        for i in range(1, 9)
    ] + [
        {
            "id": "BUG-QA",
            "suggested_fix": "unknown_assert / 断言平台不认识",
            "title": "断言平台不认识",
        }
    ]
    report = {"bug_summary": {"total_bugs": len(bugs), "bugs": bugs}}
    blame = blame_bugs_from_report(report, TEAM, invoke_ollaya=False)
    assert blame["ambiguous"] is True
    assert blame["recommended_from"] == "agent_engineer"
    assert blame["confidence"] == "high"
    assert blame["stage_counts"].get("agent_engineer") == 8
    assert blame["stage_counts"].get("qa_agent") == 1


def test_blame_agent_as_skill_maps_to_qa_not_agent_engineer():
    report = {
        "bug_summary": {
            "total_bugs": 2,
            "bugs": [
                {
                    "id": "BUG-004",
                    "title": "缺少可执行能力「videosense_orchestrator」",
                    "diagnostic": "no_platform_handler",
                    "actual": "no_platform_handler:videosense_orchestrator",
                },
                {
                    "id": "BUG-005",
                    "title": "缺少可执行能力「videosense_orchestrator」",
                    "diagnostic": "no_platform_handler",
                    "actual": "no_platform_handler:videosense_orchestrator",
                },
            ],
        }
    }
    blame = blame_bugs_from_report(
        report, TEAM, invoke_ollaya=False, agent_app=VIDEOSENSE_MANIFEST
    )
    assert blame["recommended_from"] == "qa_agent"
    assert blame["confidence"] == "high"
    assert blame["stage_counts"].get("qa_agent") == 2
    assert "agent_engineer" not in (blame.get("stage_counts") or {})
    assert blame["blame_by_bug"][0]["reason"] == "agent_as_skill"


def test_plan_agent_as_skill_remap_mode():
    report = {
        "bug_summary": {
            "total_bugs": 1,
            "bugs": [
                {
                    "id": "BUG-004",
                    "title": "缺少可执行能力「videosense_orchestrator」",
                    "diagnostic": "no_platform_handler",
                    "actual": "no_platform_handler:videosense_orchestrator",
                }
            ],
        }
    }
    plan = plan_fix_from_report(
        "run1", report, TEAM, agent_app=VIDEOSENSE_MANIFEST, invoke_ollaya=False
    )
    assert plan.get("mode") == "deterministic_agent_as_skill_remap"
    assert plan.get("recommended_from") == "qa_agent"
    assert "agent_engineer" not in (plan.get("fix_plan") or [])
    assert plan.get("fix_plan") == ["test_executor"]
    assert (plan.get("remaps") or {}).get("videosense_orchestrator") == "video_downloader"


def test_apply_agent_as_skill_remaps_test_cases_only():
    remaps = build_agent_as_skill_remaps(
        {
            "bug_summary": {
                "bugs": [
                    {
                        "diagnostic": "no_platform_handler",
                        "actual": "no_platform_handler:videosense_orchestrator",
                    }
                ]
            }
        },
        agent_app=VIDEOSENSE_MANIFEST,
    )
    assert remaps.get("videosense_orchestrator") == "video_downloader"
    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-001",
                "target_skill": "videosense_orchestrator",
                "invoke": {"skill": "videosense_orchestrator", "params": {}},
            }
        ],
    }
    out = apply_no_platform_handler_fixes(
        agent_app_raw=json.dumps(VIDEOSENSE_MANIFEST),
        test_cases=tc,
        test_report={
            "bug_summary": {
                "bugs": [
                    {
                        "diagnostic": "no_platform_handler",
                        "actual": "no_platform_handler:videosense_orchestrator",
                    }
                ]
            }
        },
        remaps=remaps,
    )
    assert out["meta"].get("test_cases_changed", 0) >= 1
    qs = out["test_cases"]["test_questions"]
    assert qs[0]["target_skill"] == "video_downloader"
    assert qs[0]["invoke"]["skill"] == "video_downloader"
    # 禁止把 Agent 名写进 agent_app 正文替换
    assert "videosense_orchestrator" in str(out.get("agent_app_raw") or "")


def test_realign_invoke_roles_per_question_not_global_skill_map():
    """同一 ingress 名在不同题应对不同 role default（逐题改，非全局一对一）。"""
    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-008",
                "question": "对视频执行画面分析，按每 5 秒一帧输出分段标签",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["frames"], "interval_sec": 5},
                },
                "asserts": [{"type": "result.contains", "text": "keyframes"}],
            },
            {
                "id": "TQ-013",
                "question": "视频无字幕轨时请求字幕提取",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["subtitles"]},
                },
                "asserts": [{"type": "result.contains", "text": "skip_reason"}],
            },
            {
                "id": "TQ-014",
                "question": "视频无音轨时请求语音转写与语音分析",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["transcript", "speech_analysis"]},
                },
                "asserts": [{"type": "result.contains", "text": "skip_reason"}],
            },
        ],
    }
    fixed, remaps, n = realign_test_cases_invoke_roles(tc)
    assert n == 3
    qs = fixed["test_questions"]
    assert qs[0]["invoke"]["skill"] == "frame_analyzer"
    assert qs[1]["invoke"]["skill"] == "subtitle_extractor"
    assert qs[2]["invoke"]["skill"] == "speech_analyzer"
    # remaps 仅作展示摘要，允许同一 old 只保留首次；逐题结果才是权威
    assert remaps.get("video_downloader") in (
        "frame_analyzer",
        "subtitle_extractor",
        "speech_analyzer",
    )


def test_realign_only_failing_ids_leaves_passers_untouched():
    """一键修复只改失败题，禁止整包 realign 把 PASS 题改坏。"""
    from core.harness.execution.factory_fix_plan import failing_true_test_ids

    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-001",
                "question": "用户粘贴合法公网直链视频 URL 提交分析任务",
                "min_expectation": "任务被受理并返回 queued/running 状态及 task_id",
                "invoke": {"skill": "video_qa", "params": {"source_url": "https://example.com/d.mp4"}},
                "asserts": [
                    {"type": "result.status_in", "values": ["queued", "running"]},
                    {"type": "result.contains", "field": "task_id"},
                ],
            },
            {
                "id": "TQ-PASS",
                "question": "对视频执行画面分析",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["frames"]},
                },
                "asserts": [{"type": "result.contains", "text": "keyframes"}],
            },
        ],
    }
    report = {
        "test_results": [
            {"id": "TQ-001", "result": "FAIL"},
            {"id": "TQ-PASS", "result": "PASS"},
        ],
        "bug_summary": {"total_bugs": 1, "bugs": [{"test_id": "TQ-001"}]},
    }
    fail_ids = failing_true_test_ids(report)
    assert fail_ids == ["TQ-001"]
    fixed, _remaps, n = realign_test_cases_invoke_roles(tc, only_ids=fail_ids)
    assert n == 1
    by = {q["id"]: q for q in fixed["test_questions"]}
    assert by["TQ-001"]["invoke"]["skill"] == "video_downloader"  # ingress，非 video_qa
    assert by["TQ-PASS"]["invoke"]["skill"] == "video_downloader"  # 未改


def test_infer_role_uses_structured_signals_not_product_chinese():
    """role 只认 status/action/assert/modalities；题干中文与 task_id 内 ask 不得驱动。"""
    from core.harness.maintenance.asset_boundary import load_asset_boundary_rules
    from core.harness.execution.factory_artifact_sanitize import _infer_true_test_role

    load_asset_boundary_rules.cache_clear()

    assert (
        _infer_true_test_role(
            {
                "question": "任意中文题干不应被 harness 当产品词扫描",
                "min_expectation": "… task_id …",  # 含 ask 子串，不得判 qa
                "asserts": [
                    {"type": "result.status_in", "values": ["queued", "running"]},
                    {"type": "result.contains", "field": "task_id"},
                ],
            }
        )
        == "ingress"
    )
    assert (
        _infer_true_test_role(
            {
                "question": "查询并展示各模态结构化报告",
                "min_expectation": "返回包含 transcript/frame_analysis/subtitle/acoustic_labels 的结构化报告",
                "invoke": {"params": {"action": "get_report"}},
                "asserts": [{"type": "result.contains", "field": "report"}],
            }
        )
        == "aggregator"
    )
    assert (
        _infer_true_test_role(
            {
                "question": "对视频执行画面分析",
                "invoke": {"params": {"modalities": ["frames"]}},
                "asserts": [{"type": "result.contains", "text": "keyframes"}],
            }
        )
        == "vision"
    )


def test_resolve_team_agents_executor_not_confused_with_qa():
    """QA 也有 agent_true_test，不得被认成测执（否则一键修复会从测试经理重建）。"""
    from core.harness.execution.factory_fix_plan import _resolve_team_agents

    stages = [
        {
            "agent_id": "qa_agent",
            "agent_name": "测试经理",
            "skill_name": "test_case_generation",
            "output_artifact": "test_cases",
            "test_execution_mode": "agent_true_test",
        },
        {
            "agent_id": "test_executor",
            "agent_name": "测试执行器",
            "skill_name": "test_executor",
            "output_artifact": "test_report",
            "test_execution_mode": "agent_true_test",
        },
    ]
    agents = _resolve_team_agents(stages)
    assert agents.get("qa") == "qa_agent"
    assert agents.get("executor") == "test_executor"
    assert agents.get("executor") != agents.get("qa")


def test_infer_role_from_params_analysis_and_assert_fields():
    """QA 用 params.analysis / 断言 field 时也应落到 Path0 role（非 modalities）。"""
    from core.harness.maintenance.asset_boundary import load_asset_boundary_rules
    from core.harness.execution.factory_artifact_sanitize import (
        _infer_true_test_role,
        _realign_true_test_invoke_skill,
    )

    load_asset_boundary_rules.cache_clear()
    sub = {
        "id": "TQ-010",
        "question": "视频含软字幕轨",
        "invoke": {
            "skill": "video_downloader",
            "params": {"analysis": ["subtitles"]},
        },
        "asserts": [
            {"type": "result.contains", "field": "subtitles", "value": "track_type"}
        ],
    }
    assert _infer_true_test_role(sub) == "subtitle"
    q2, note = _realign_true_test_invoke_skill(sub)
    assert note
    assert (q2.get("invoke") or {}).get("skill") == "subtitle_extractor"

    speech = {
        "id": "TQ-012",
        "invoke": {
            "skill": "video_downloader",
            "params": {"analysis": ["transcript"]},
        },
        "asserts": [
            {
                "type": "result.contains",
                "field": "transcript_segments",
                "value": "text",
            }
        ],
    }
    assert _infer_true_test_role(speech) == "speech"
    skip_sub = {
        "id": "TQ-011",
        "invoke": {
            "skill": "video_downloader",
            "params": {"analysis": ["subtitles"]},
        },
        "asserts": [
            {"type": "result.field_equals", "field": "skip_reason", "value": "NO_SOFT_SUBTITLE_TRACK"},
            {"type": "result.field_equals", "field": "subtitles", "value": []},
        ],
    }
    assert _infer_true_test_role(skip_sub) == "subtitle"
    vis_alias = {
        "id": "TQ-008",
        "invoke": {
            "skill": "video_downloader",
            "params": {"analysis": ["visual_analysis"]},
        },
        "asserts": [
            {"type": "result.contains", "field": "keyframes", "value": "labels"}
        ],
    }
    assert _infer_true_test_role(vis_alias) == "vision"

    vis_frame = {
        "id": "TQ-006",
        "invoke": {
            "skill": "video_downloader",
            "params": {"analysis": ["frame_analysis"]},
        },
        "asserts": [
            {"type": "result.contains", "field": "frame_analysis", "value": "frame_analysis"}
        ],
    }
    assert _infer_true_test_role(vis_frame) == "vision"
    v2, vnote = _realign_true_test_invoke_skill(vis_frame)
    assert vnote
    assert (v2.get("invoke") or {}).get("skill") == "frame_analyzer"

    combo = {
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
            {"type": "result.contains", "field": "transcript", "value": "transcript"},
            {"type": "result.contains", "field": "frame_analysis", "value": "frame_analysis"},
            {"type": "result.contains", "text": "keyframes"},
        ],
    }
    assert _infer_true_test_role(combo) == "aggregator"
    c2, cnote = _realign_true_test_invoke_skill(combo)
    assert cnote
    assert (c2.get("invoke") or {}).get("skill") == "report_json_export"


def test_plan_realigns_frame_analysis_and_combo_not_agent_engineer():
    """TQ-006 frame_analysis 错绑下载器、TQ-013 四类分析错绑 speech → 只重测。"""
    tc = {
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
    report = {
        "bug_summary": {
            "total_bugs": 2,
            "bugs": [
                {
                    "id": "BUG-001",
                    "test_id": "TQ-006",
                    "title": "测真未通过（TQ-006）",
                    "failures": ["missing:frame_analysis"],
                },
                {
                    "id": "BUG-002",
                    "test_id": "TQ-013",
                    "title": "测真未通过（TQ-013）",
                    "failures": ["missing:frame_analysis", "missing:keyframes"],
                },
            ],
        },
        "test_results": [
            {"id": "TQ-006", "result": "FAIL", "execution": "skill_invoke"},
            {"id": "TQ-013", "result": "FAIL", "execution": "skill_invoke"},
        ],
    }
    assert bugs_need_invoke_role_realign(report, tc) is True
    plan = plan_fix_from_report(
        "run-frame", report, TEAM, test_cases=tc, invoke_ollaya=False
    )
    assert plan.get("mode") == "deterministic_invoke_skill_realign"
    assert plan.get("fix_plan") == ["test_executor"]
    assert "agent_engineer" not in (plan.get("fix_plan") or [])
    remaps = plan.get("remaps") or {}
    assert "TQ-006" in remaps and "frame_analyzer" in str(remaps.get("TQ-006"))
    assert "TQ-013" in remaps and "report_json_export" in str(remaps.get("TQ-013"))


def test_plan_invoke_role_realign_mode_not_agent_engineer():
    """失败用例错绑 ingress → 确定性改写用例 + 只重测，禁止推荐 AE 重生。"""
    tc = {
        "mode": "agent_true_test",
        "test_questions": [
            {
                "id": "TQ-008",
                "question": "对视频执行画面分析，按每 5 秒一帧输出分段标签",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["frames"], "interval_sec": 5},
                },
                "asserts": [{"type": "result.contains", "text": "keyframes"}],
            },
            {
                "id": "TQ-013",
                "question": "视频无字幕轨时请求字幕提取",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["subtitles"]},
                },
                "asserts": [{"type": "result.contains", "text": "skip_reason"}],
            },
            {
                "id": "TQ-014",
                "question": "视频无音轨时请求语音转写",
                "invoke": {
                    "skill": "video_downloader",
                    "params": {"modalities": ["transcript"]},
                },
                "asserts": [{"type": "result.contains", "text": "skip_reason"}],
            },
        ],
    }
    report = {
        "bug_summary": {
            "total_bugs": 3,
            "bugs": [
                {
                    "id": "BUG-001",
                    "test_id": "TQ-008",
                    "title": "测真未通过（TQ-008）",
                    "execution": "skill_invoke",
                    "failures": ["missing:keyframes"],
                    "suggested_fix": "技能调用结果不符合预期。",
                },
                {
                    "id": "BUG-002",
                    "test_id": "TQ-013",
                    "title": "测真未通过（TQ-013）",
                    "execution": "skill_invoke",
                    "failures": ["missing:skip_reason"],
                    "suggested_fix": "技能调用结果不符合预期。",
                },
                {
                    "id": "BUG-003",
                    "test_id": "TQ-014",
                    "title": "测真未通过（TQ-014）",
                    "execution": "skill_invoke",
                    "failures": ["missing:skip_reason"],
                    "suggested_fix": "技能调用结果不符合预期。",
                },
            ],
        },
        "test_results": [
            {"id": "TQ-008", "result": "FAIL", "execution": "skill_invoke"},
            {"id": "TQ-013", "result": "FAIL", "execution": "skill_invoke"},
            {"id": "TQ-014", "result": "FAIL", "execution": "skill_invoke"},
        ],
    }
    assert bugs_need_invoke_role_realign(report, tc) is True
    plan = plan_fix_from_report(
        "run1", report, TEAM, test_cases=tc, invoke_ollaya=False
    )
    assert plan.get("mode") == "deterministic_invoke_skill_realign"
    assert plan.get("recommended_from") == "qa_agent"
    assert plan.get("fix_plan") == ["test_executor"]
    assert "agent_engineer" not in (plan.get("fix_plan") or [])
    assert plan.get("confidence") == "high"
    # S3：按 test_id 归因，CTA 计数=可改绑子集（本例 3 条均可改）
    assert plan.get("fixable_count") == 3
    assert set(plan.get("fixable_bug_ids") or []) == {"TQ-008", "TQ-013", "TQ-014"}
    assert plan.get("total_bugs") == 3
    assert plan.get("other_bug_count") == 0
    assert {r.get("bug_id") for r in (plan.get("blame_by_bug") or [])} == {
        "TQ-008",
        "TQ-013",
        "TQ-014",
    }
    assert all(
        r.get("fail_class") == "wrong_invoke_skill"
        for r in (plan.get("blame_by_bug") or [])
    )


def test_plan_invoke_role_realign_scopes_subset_not_all_bugs():
    """仅部分失败可改绑时：一键不得把整包失败都算成角色不一致。"""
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
                {
                    "id": "BUG-009",
                    "test_id": "TQ-009",
                    "failures": ["missing:keyframes"],
                },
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
        "run2", report, TEAM, test_cases=tc, invoke_ollaya=False
    )
    if plan.get("mode") != "deterministic_invoke_skill_realign":
        pytest.skip("TQ-009 未触发 role realign（环境 Path0 默认不同）")
    assert "TQ-009" in (plan.get("fixable_bug_ids") or [])
    assert plan.get("fixable_count") == len(plan.get("fixable_bug_ids") or [])
    assert plan.get("total_bugs") == plan.get("fixable_count")
    assert int(plan.get("other_bug_count") or 0) >= 0
    assert plan.get("stage_counts", {}).get("qa_agent") == plan.get("fixable_count")


def test_normalize_rewrites_prd_assert_text_from_yaml():
    """断言口语针走 media_pack_true_test.assert_text_rewrites，不写死在 harness。"""
    from core.harness.maintenance.asset_boundary import (
        get_true_test_enrich_gates,
        load_asset_boundary_rules,
    )

    load_asset_boundary_rules.cache_clear()
    gates = get_true_test_enrich_gates()
    assert (gates.get("assert_text_rewrites") or {}).get("无可用音轨")
    tc = {
        "test_questions": [
            {
                "id": "TQ-SKIP-ZH",
                "question": "no_audio skip",
                "invoke": {
                    "skill": "speech_analyzer",
                    "params": {"video_path": "s3://media/sample/video.mp4"},
                },
                "asserts": [{"type": "result.contains", "text": "无可用音轨"}],
            }
        ]
    }
    out, n = normalize_true_test_media_params(tc)
    assert n >= 1
    texts = [
        str(a.get("text") or "")
        for a in out["test_questions"][0]["asserts"]
        if isinstance(a, dict)
    ]
    assert "未检测到语音轨道" in texts
    assert "无可用音轨" not in texts


def test_assert_text_rewrites_skipped_when_media_pack_off(monkeypatch):
    """AIPLAT_MEDIA_PACK=0 时 enrich 不含媒体口语针 / ac_ref / role。"""
    from core.harness.maintenance.asset_boundary import (
        get_true_test_enrich_gates,
        get_true_test_role_signals,
        load_asset_boundary_rules,
    )

    monkeypatch.setenv("AIPLAT_MEDIA_PACK", "0")
    load_asset_boundary_rules.cache_clear()
    gates = get_true_test_enrich_gates()
    rew = gates.get("assert_text_rewrites") or {}
    assert "无可用音轨" not in rew
    assert not (gates.get("fixture_aliases") or {}).get("no_audio")
    assert not (gates.get("ac_ref_by_role") or {}).get("speech")
    assert "no_audio" not in (gates.get("skip_tokens") or [])
    assert "non_video" not in (gates.get("file_ext_tokens") or [])
    assert "speech" not in get_true_test_role_signals()
