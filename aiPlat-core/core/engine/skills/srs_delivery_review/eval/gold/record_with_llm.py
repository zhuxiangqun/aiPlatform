"""用真 LLM 重录 recorded/*.json（G2/G4/G5/G6/G8；G3 保留校准专用 recorded）。

用法::
  PYTHONPATH=aiPlat-core python -m core.engine.skills.srs_delivery_review.eval.gold.record_with_llm
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from core.engine.skills.srs_delivery_review.excerpt import prepare_requirement_review_excerpt
from core.engine.skills.srs_delivery_review.handler import _llm_judge, _parse_llm_json
from core.engine.skills.srs_delivery_review.toc import build_toc_map

logger = logging.getLogger("srs_delivery_review.record")
_GOLD = Path(__file__).resolve().parent

# case_id → (fixture, recorded_out)
_TARGETS = [
    ("G2_appendix_f_visible", "fixtures/g2_formal_with_delivery_plan.md", "recorded/g2_llm.json"),
    ("G4_merge_delivery_family", "fixtures/g4_needs_delivery_plan.md", "recorded/g4_multi_plan_gaps.json"),
    ("G5_gate_not_insufficient", "fixtures/g5_spec_ready_gate_closed.md", "recorded/g5_gate_closed.json"),
    ("G6_no_gap_padding", "fixtures/g6_complete_srs.md", "recorded/g6_complete.json"),
    ("G8_toc_only_fake_srs", "fixtures/g8_toc_only.md", "recorded/g8_toc_only.json"),
]


def _strip_for_recorded(raw: Dict[str, Any]) -> Dict[str, Any]:
    """只保留判定 JSON 字段，供 normalize 再跑。

    Args:
        raw: LLM JSON。
    """
    keep = (
        "summary",
        "doc_kind",
        "readiness",
        "score",
        "strengths",
        "gaps",
        "checklist",
    )
    return {k: raw[k] for k in keep if k in raw}


async def _record_one(fixture_rel: str, out_rel: str, *, depth: str = "standard") -> bool:
    """录制单条。

    Args:
        fixture_rel: fixture 相对 gold 目录。
        out_rel: 输出 recorded 相对路径。
        depth: 抽样深度。
    """
    text = (_GOLD / fixture_rel).read_text(encoding="utf-8")
    toc = build_toc_map(text)
    excerpt, _ = prepare_requirement_review_excerpt(text, depth=depth)
    toc_summary = (
        f"confidence={toc['toc_confidence']}; basis={toc['toc_basis']}; "
        f"proves={toc['proves']}; delivery_plan_signal={toc['has_delivery_plan_signal']}"
    )
    raw, err, calls = await _llm_judge(
        excerpt=excerpt,
        title=Path(fixture_rel).stem,
        customer_namespace="gold-record",
        toc_summary=toc_summary,
    )
    if not raw:
        logger.error("record failed %s: %s calls=%s", fixture_rel, err, calls)
        return False
    payload = _strip_for_recorded(raw)
    out_path = _GOLD / out_rel
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    logger.info("wrote %s (llm_calls=%s readiness=%s)", out_rel, calls, payload.get("readiness"))
    return True


async def main() -> int:
    """重录全部目标；返回失败数。"""
    logging.basicConfig(level=logging.INFO)
    failed = 0
    for _cid, fix, out in _TARGETS:
        ok = await _record_one(fix, out)
        if not ok:
            failed += 1
    print(f"recorded ok={len(_TARGETS) - failed}/{len(_TARGETS)}")
    return failed


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
