"""析页：DOM 地图 JSON 优先；可见按钮摘可降级拼装。"""
from __future__ import annotations

from core.apps.digital_human.service.analyze_page import analyze_page_map


def test_analyze_page_prefers_json_map_toolbar_buttons():
    page = (
        '页面地图JSON:{"buttons":[{"label":"沙盒推演","zone":"toolbar"},'
        '{"label":"生成计划"}],"headings":["FDE"],"fields":[],"tabs":[],"dialogs":[]}'
    )
    out = analyze_page_map(page, question="沙盒推演怎么点")
    assert out["ok"] is True
    assert out["source"] == "page_map"
    assert any(b.get("label") == "沙盒推演" for b in out["buttons"])
    assert any("沙盒推演" in s for s in out["suggestions"])


def test_analyze_page_falls_back_to_toolbar_button_text():
    page = "顶栏按钮: 计划、全体、沙盒推演、决策血缘\n按钮: 生成计划、清除已载入"
    out = analyze_page_map(page, question="如何操作沙盒推演")
    assert out["ok"] is True
    assert out["source"] == "visible_text"
    labels = [b["label"] for b in out["buttons"]]
    assert "沙盒推演" in labels
    assert any("沙盒推演" in s for s in out["suggestions"])


def test_analyze_page_scenario_howto_points_at_plan_cards_not_mode_select():
    """「在哪里选场景」须指地图里的方案卡片按钮，禁止当成推演模式下拉。"""
    page = (
        '页面地图JSON:{"headings":["沙盒推演","选择测试场景"],'
        '"buttons":['
        '{"label":"方案A: DeepSeek-V4"},{"label":"方案B: Qwen2.5-7B"},'
        '{"label":"开始推演"},{"label":"沙盒推演","zone":"toolbar"}],'
        '"fields":[{"label":"推演模式","value":"完整推演（选项:完整推演/快速参数变异）"}],'
        '"tabs":[],"dialogs":[]}'
    )
    out = analyze_page_map(page, question="在哪里选场景？")
    assert out["ok"] is True
    blob = " ".join(out.get("suggestions") or []) + " " + str(out.get("summary") or "")
    assert "方案A" in blob or "方案B" in blob
    assert "场景下拉" not in blob
