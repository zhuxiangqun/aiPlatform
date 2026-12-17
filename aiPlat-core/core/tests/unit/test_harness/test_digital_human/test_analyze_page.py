"""析页 / 受控知识查询单元测。"""

from __future__ import annotations

import json

from core.apps.digital_human.service.analyze_page import (
    analyze_page_map,
    format_page_analysis_for_prompt,
)
from core.apps.digital_human.service.query_platform_knowledge import (
    query_platform_knowledge,
)


def test_analyze_page_map_from_embedded_json():
    page_map = {
        "route": "/knowledge/business",
        "headings": ["业务说明书", "推理路径"],
        "buttons": [
            {"label": "从说明书建议", "disabled": False},
            {"label": "保存（供 FDE 诊断用）", "disabled": False},
            {"label": "添加一条诊断路径", "disabled": False},
        ],
        "fields": [{"label": "从哪个类开始查", "value": "JobSeeker"}],
        "tabs": [{"label": "推理路径", "selected": True}],
        "statusChips": ["已配路径 0 条"],
        "dialogs": [],
        "selected": [],
        "sparse": False,
    }
    page_data = "本页名词解释: x；\n页面地图JSON:" + json.dumps(page_map, ensure_ascii=False)
    out = analyze_page_map(page_data, question="这个画面怎么操作？推理路径")
    assert out["ok"] is True
    assert "从说明书建议" in out["summary"]
    assert any("保存" in s or "建议" in s for s in out["suggestions"])
    text = format_page_analysis_for_prompt(out)
    assert "析页结果" in text
    assert "诚实" in text or "地图" in text


def test_analyze_prefers_save_plot_for_plot_question():
    page_map = {
        "route": "/knowledge/business",
        "headings": ["情节"],
        "buttons": [
            {"label": "保存情节", "disabled": False},
            {"label": "添加一条诊断路径", "disabled": False},
            {"label": "下一跳：matches → JobPlacement", "disabled": False},
        ],
        "fields": [],
        "tabs": [{"label": "情节", "selected": True}],
        "statusChips": [],
        "dialogs": [],
        "sparse": False,
    }
    out = analyze_page_map("", question="情节状态机怎么拖怎么保存？", page_map=page_map)
    assert out["ok"] is True
    assert out["suggestions"] and "保存情节" in out["suggestions"][0]


def test_analyze_prefers_next_hop_over_add_path_for_add_node_question():
    page_map = {
        "route": "/knowledge/business",
        "headings": ["推理路径"],
        "buttons": [
            {"label": "添加一条诊断路径", "disabled": False},
            {"label": "下一跳：matches → JobPlacement", "disabled": False},
            {"label": "保存（供 FDE 诊断用）", "disabled": False},
        ],
        "fields": [],
        "tabs": [{"label": "推理路径", "selected": True}],
        "statusChips": [],
        "dialogs": [],
        "sparse": False,
    }
    out = analyze_page_map("", question="如何给推理路径里增加一个节点？", page_map=page_map)
    assert out["ok"] is True
    joined = "；".join(out.get("suggestions") or [])
    assert "下一跳" in joined
    # 不得把「添加一条」放在加节点建议的首位
    if out.get("suggestions"):
        assert "下一跳" in out["suggestions"][0]


def test_analyze_page_map_sparse_honesty():
    page_map = {
        "route": "/x",
        "headings": ["空"],
        "buttons": [],
        "fields": [],
        "tabs": [],
        "statusChips": [],
        "dialogs": [],
        "selected": [],
        "sparse": True,
        "notes": ["可见控件很少"],
    }
    out = analyze_page_map("", question="怎么操作", page_map=page_map)
    assert out["ok"] is True
    assert out["sparse"] is True
    assert any("可见" in a for a in out["anti_patterns"])


def test_analyze_page_map_missing():
    out = analyze_page_map("只有简报没有地图", question="怎么操作")
    assert out["ok"] is False


def test_analyze_factory_next_prefers_main_cta_not_toolbar():
    """进度/下一步问句：有主区 CTA 时不得建议「通知中心」等顶栏。"""
    page_map = {
        "route": "/app/factory",
        "headings": ["新建应用", "我的应用 (3)"],
        "buttons": [
            {"label": "通知中心", "zone": "toolbar"},
            {"label": "A Admin 管理员", "zone": "toolbar"},
            {"label": "开始构建", "zone": "main"},
            {"label": "全部清空", "zone": "main"},
        ],
        "fields": [{"label": "输入需求", "value": "智能视频内容理解工具"}],
        "tabs": [],
        "statusChips": [],
        "dialogs": [],
        "sparse": False,
    }
    q = "现在这个智能视频内容理解工具应用做到什么程度啦，下一步应该做什么？"
    out = analyze_page_map("", question=q, page_map=page_map)
    assert out["ok"] is True
    joined = "；".join(out.get("suggestions") or [])
    assert "开始构建" in joined
    assert "通知中心" not in joined


def test_analyze_page_salvages_truncated_json():
    page = (
        '页面地图JSON:{"route":"/diagnostics/fde","headings":["应用工厂"],'
        '"buttons":[{"label":"审批"},{"label":"部署","zone":"toolbar"},{"label":"智能澄清"'
        "…"
    )
    out = analyze_page_map(page, question="审批怎么点")
    assert out["ok"] is True
    assert "未见页面地图" not in (out.get("summary") or "")
    labels = [b["label"] for b in out["buttons"]]
    assert "审批" in labels
    assert "部署" in labels
    assert out.get("sparse") is True


def test_analyze_page_marker_without_body_not_unseen():
    out = analyze_page_map("页面地图JSON:", question="怎么操作")
    assert "未见页面地图" not in (out.get("summary") or "")
    assert "已注入" in (out.get("summary") or "")
    assert out.get("source") == "truncated_marker"


def test_query_platform_knowledge_domain_excerpt(tmp_path, monkeypatch):
    ont = tmp_path / "ontologies"
    ont.mkdir()
    (ont / "demo-hire.yaml").write_text(
        "name: Demo\nclasses:\n  JobSeeker:\n    label: 求职者\n"
        "    required_fields: [seeker_id, name, phone]\n"
        "reasoning_paths:\n  p1: {label: 匹配}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AIPLAT_ONTOLOGY_DIR", str(ont))
    out = query_platform_knowledge(
        "推理路径怎么配",
        page_data="当前域: demo-hire；",
        force=True,
    )
    assert out["domain_id"] == "demo-hire"
    excerpt = out.get("excerpt") or ""
    assert "JobSeeker" in excerpt
    assert "类必填字段" in excerpt
    assert "seeker_id" in excerpt
    assert "name" in excerpt
