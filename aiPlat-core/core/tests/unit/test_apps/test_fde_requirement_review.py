"""srs_delivery_review 规范化与抽样（不调真实 LLM）。"""
from __future__ import annotations

from core.engine.skills.srs_delivery_review.excerpt import prepare_requirement_review_excerpt
from core.engine.skills.srs_delivery_review.handler import requirement_text_sha256
from core.engine.skills.srs_delivery_review.normalize import normalize_requirement_review
from core.engine.skills.srs_delivery_review.toc import build_toc_map


def test_normalize_ready():
    r = normalize_requirement_review(
        {
            "summary": "正式 SRS",
            "doc_kind": "formal_srs",
            "readiness": "ready",
            "score": 88,
            "strengths": ["有范围", "有验收"],
            "gaps": [
                {
                    "id": "g1",
                    "severity": "low",
                    "title": "预算未写",
                    "detail": "可选",
                    "suggestion": "现场补",
                }
            ],
            "checklist": [
                {"id": "scope", "label": "范围", "status": "present", "note": "ok", "evidence": "§1"},
                {"id": "acceptance", "status": "weak", "note": "偏少"},
            ],
        }
    )
    assert r["readiness"] == "ready"
    assert r["block_without_ack"] is False
    assert r["score"] == 88
    assert len(r["checklist"]) == 9
    assert r["checklist"][0]["id"] == "scope"


def test_insufficient_blocks_without_ack():
    r = normalize_requirement_review(
        {
            "summary": "碎片笔记",
            "doc_kind": "notes",
            "readiness": "insufficient",
            "score": 15,
            "gaps": [],
            "checklist": [],
        }
    )
    assert r["block_without_ack"] is True
    assert r["can_generate_after_ack"] is True


def test_sha_stable():
    assert requirement_text_sha256("abc") == requirement_text_sha256("abc")
    assert requirement_text_sha256("abc") != requirement_text_sha256("abd")


def test_sample_unseen_gap_downgraded_and_ready_with_high_toc():
    r = normalize_requirement_review(
        {
            "summary": "正式 SRS",
            "doc_kind": "formal_srs",
            "readiness": "needs_work",
            "score": 62,
            "gaps": [
                {
                    "id": "fr-sample",
                    "severity": "medium",
                    "title": "功能需求条目正文在抽样中未见",
                    "detail": "抽样未见第 6 章",
                    "suggestion": "补齐第 6 章全部 FR",
                }
            ],
            "checklist": [
                {"id": "functional", "status": "weak", "note": "抽样未见 FR 正文"},
                {"id": "open_questions", "status": "weak", "note": "抽样未见状态表"},
            ],
        },
        toc_confidence=0.85,
        toc_proves=["scope", "functional", "acceptance"],
    )
    assert r["gaps"][0]["severity"] == "low"
    assert r["gaps"][0]["sample_limited"] is True
    assert "对照全文" in r["gaps"][0]["suggestion"]
    assert r["readiness"] == "ready"
    assert r["score"] >= 72
    func = next(c for c in r["checklist"] if c["id"] == "functional")
    assert func["status"] == "weak"
    assert func["sample_limited"] is True


def test_sample_unseen_low_toc_needs_work_score_cap():
    r = normalize_requirement_review(
        {
            "summary": "正式 SRS",
            "doc_kind": "formal_srs",
            "readiness": "needs_work",
            "score": 90,
            "gaps": [
                {
                    "id": "fr-sample",
                    "severity": "medium",
                    "title": "功能需求抽样未见",
                    "detail": "抽样未见",
                    "suggestion": "对照全文",
                }
            ],
            "checklist": [],
        },
        toc_confidence=0.4,
        toc_proves=[],
    )
    assert r["readiness"] == "needs_work"
    assert r["score"] <= 84


def test_prepare_excerpt_long_doc_keeps_head_tail_and_markers():
    head = "1 范围与目标\n" + ("甲" * 5000)
    mid = "\n## 开放问题\nQ-22 律师判定书\n## 功能需求\nFR-24 偏见审计\n" + ("乙" * 3000)
    tail = "\n## 验收\n成功标准\n" + ("丙" * 5000)
    full = head + mid + tail
    excerpt, meta = prepare_requirement_review_excerpt(full, max_chars=8000)
    assert "审阅抽样" in excerpt
    assert excerpt.startswith("1 范围")
    assert "开放问题" in excerpt or "FR-24" in excerpt
    assert len(excerpt) <= 9000
    assert isinstance(meta, list) and meta


def test_prepare_excerpt_deep_prefers_delivery_plan_appendix():
    head = "概述\n" + ("头" * 12000)
    mid = (
        "\n## 功能需求\nFR-01 面试\n"
        + ("功" * 3000)
        + "\n## 开放问题\nQ-1 待决\n"
        + ("开" * 2500)
        + "\n## 附录 F · 交付计划与里程碑门禁\nM0 立项\nM4 一期验收\n"
        + ("计" * 2500)
    )
    tail = "\n## 修订\n" + ("尾" * 10000)
    full = head + mid + tail
    deep, _ = prepare_requirement_review_excerpt(full, depth="deep", max_chars=16000)
    assert "重点章重评" in deep or "全文重点" in deep
    assert "功能需求" in deep or "FR-01" in deep
    assert "附录 F" in deep or "交付计划" in deep or "M0" in deep


def test_toc_map_detects_core_sections():
    text = "## 范围\n## 功能需求\nFR-01\n## 验收\n成功标准\n## 附录 F 交付计划\n"
    toc = build_toc_map(text)
    assert toc["toc_confidence"] >= 0.65
    assert "functional" in toc["proves"]
    assert toc["has_delivery_plan_signal"] is True


def test_merge_delivery_plan_family():
    r = normalize_requirement_review(
        {
            "summary": "草案",
            "doc_kind": "brief",
            "readiness": "needs_work",
            "score": 55,
            "gaps": [
                {
                    "id": "a",
                    "severity": "medium",
                    "title": "开放问题未写入交付计划",
                    "detail": "缺决策截止进计划",
                    "suggestion": "写入里程碑",
                },
                {
                    "id": "b",
                    "severity": "medium",
                    "title": "效标缺里程碑视图",
                    "detail": "未绑定责任方",
                    "suggestion": "补交付计划",
                },
                {
                    "id": "c",
                    "severity": "high",
                    "title": "律师判定书实体缺失",
                    "detail": "合规实体未取得",
                    "suggestion": "取得判定书",
                },
            ],
            "checklist": [],
        }
    )
    plan_gaps = [g for g in r["gaps"] if "交付计划" in g["title"] or "里程碑" in g["title"]]
    assert len(plan_gaps) <= 1
    assert any("律师" in g["title"] or "合规" in g["detail"] for g in r["gaps"])
