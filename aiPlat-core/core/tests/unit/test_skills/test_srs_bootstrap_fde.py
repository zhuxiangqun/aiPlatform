"""srs_delivery_review.bootstrap — FDE 规格引导（不调真 LLM）。"""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

from core.engine.skills.srs_delivery_review.bootstrap import (
    PLATFORM_PLACEHOLDER_DOMAINS,
    bootstrap_fde_from_requirement,
    empty_bootstrap_payload,
)


def test_empty_bootstrap_payload_shape():
    p = empty_bootstrap_payload(error="x", method="empty")
    assert p["skill"] == "srs_delivery_review"
    assert p["purpose"] == "fde_bootstrap"
    assert p["domain_recommendation"]["decision"] == "create_new"
    assert "company_name" in p["assess_fields"]


def test_bootstrap_rejects_short_text():
    out = asyncio.run(bootstrap_fde_from_requirement(requirement_text="太短"))
    assert out["method"] == "short"
    assert out["text_sha256"]


def test_bootstrap_uses_skill_excerpt_and_rejects_placeholder():
    fake_llm = {
        "assess_fields": {
            "company_name": "江苏锁安",
            "industry": "安装服务",
            "pain_points": "派单慢",
        },
        "domain_recommendation": {
            "decision": "bind_existing",
            "domain_id": "ai-knowledge",
            "confidence": 0.9,
            "reason": "应被拒绝",
            "create_meta": {},
        },
    }

    async def _run():
        with patch(
            "core.engine.skills.srs_delivery_review.bootstrap.build_ontology_domain_cards",
            return_value=[
                {
                    "id": "lock-service",
                    "name": "锁安",
                    "description": "安装维保",
                    "class_labels": ["工单"],
                    "class_count": 3,
                }
            ],
        ), patch(
            "core.api.core_facade.best_model_for_purpose",
            return_value="mock-model",
        ), patch(
            "core.api.core_facade.sys_llm_generate",
            new_callable=AsyncMock,
            return_value={"content": __import__("json").dumps(fake_llm, ensure_ascii=False)},
        ), patch(
            "core.engine.skills.srs_delivery_review.bootstrap.prepare_requirement_review_excerpt",
            return_value=("【精读抽样】工单派单与验收", [{"id": "w1"}]),
        ) as excerpt_mock:
            text = "范围\n角色\nFR-01 派单\n验收\n" + ("业务描述。" * 40)
            out = await bootstrap_fde_from_requirement(
                requirement_text=text,
                customer_namespace="suoan",
                title="锁安SRS",
            )
            excerpt_mock.assert_called_once()
            assert out["method"] == "llm"
            assert out["skill"] == "srs_delivery_review"
            assert out["assess_fields"]["company_name"] == "江苏锁安"
            # 占位域被拒绝 → create_new
            assert out["domain_recommendation"]["decision"] == "create_new"
            assert out["domain_recommendation"]["domain_id"] == ""
            assert "占位" in out["domain_recommendation"]["reason"]
            return out

    asyncio.run(_run())
    assert "ai-knowledge" in PLATFORM_PLACEHOLDER_DOMAINS
