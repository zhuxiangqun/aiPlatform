"""数字人口令 fde.srs_delivery_review → 同一 Skill。"""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

from core.apps.digital_human.service.consultant_command_dispatch import DispatchContext
from core.apps.digital_human.service.consultant_command_handlers import handle_srs_delivery_review


def test_srs_review_command_need_input():
    out = handle_srs_delivery_review(DispatchContext(text="审阅需求", params={}))
    assert out["ok"] is False
    assert out["result_code"] == "need_input"


def test_srs_review_command_calls_facade():
    fake = {
        "ok": True,
        "text_sha256": "abc",
        "mode": "llm",
        "review": {
            "readiness": "ready",
            "score": 88,
            "gaps": [],
            "summary": "ok",
        },
    }
    with patch(
        "core.engine.skills.srs_delivery_review.handler.review_requirement_for_delivery",
        new_callable=AsyncMock,
        return_value=fake,
    ):
        out = handle_srs_delivery_review(
            DispatchContext(
                text="审阅需求",
                params={"requirement_text": "范围与目标。角色。功能需求 FR-01。验收标准。" * 3},
            )
        )
    assert out["ok"] is True
    assert out["skill"] == "srs_delivery_review"
    assert "ready" in out["reply"]
