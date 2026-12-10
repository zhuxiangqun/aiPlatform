"""srs_delivery_review gold 离线评测（无真 LLM）。"""
from __future__ import annotations

import asyncio

from core.engine.skills.srs_delivery_review.eval.gold.run_gold import run_all


def test_srs_delivery_review_gold_all_pass():
    failed = asyncio.run(run_all())
    assert failed == 0
