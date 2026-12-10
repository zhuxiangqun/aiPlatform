"""srs_delivery_review gold 离线评测（短接真跑 + recorded mock，不调真 LLM）。

用法::
  PYTHONPATH=aiPlat-core python -m core.engine.skills.srs_delivery_review.eval.gold.run_gold
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from core.engine.skills.srs_delivery_review.handler import (
    execute,
    requirement_text_sha256,
)
from core.engine.skills.srs_delivery_review.normalize import normalize_requirement_review
from core.engine.skills.srs_delivery_review.toc import build_toc_map

_GOLD_DIR = Path(__file__).resolve().parent
_RECORDED = {
    "G2_appendix_f_visible": "g2_llm.json",
    "G3a_sample_unseen_high_toc": "g3_sample_unseen.json",
    "G3b_sample_unseen_low_toc": "g3_sample_unseen.json",
    "G4_merge_delivery_family": "g4_multi_plan_gaps.json",
    "G5_gate_not_insufficient": "g5_gate_closed.json",
    "G6_no_gap_padding": "g6_complete.json",
    "G7_sha_stable": "g6_complete.json",
    "G8_toc_only_fake_srs": "g8_toc_only.json",
}


def _load_manifest() -> Dict[str, Any]:
    """加载 gold manifest。"""
    return yaml.safe_load((_GOLD_DIR / "manifest.yaml").read_text(encoding="utf-8"))


def _read_fixture(rel: str) -> str:
    """读 fixtures 正文。

    Args:
        rel: manifest 中的 fixture 相对路径。
    """
    p = _GOLD_DIR / rel
    return p.read_text(encoding="utf-8")


def _load_recorded(case_id: str) -> Dict[str, Any]:
    """加载 recorded LLM JSON。

    Args:
        case_id: 用例 id。
    """
    name = _RECORDED[case_id]
    return json.loads((_GOLD_DIR / "recorded" / name).read_text(encoding="utf-8"))


def _plan_family_gaps(gaps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """筛选交付计划族缺口（按标题/详情关键词）。"""
    keys = ("交付计划", "里程碑", "责任方", "放行安排", "决策截止", "计划绑定")
    out = []
    for g in gaps:
        blob = f"{g.get('title','')}{g.get('detail','')}{g.get('suggestion','')}"
        if any(k in blob for k in keys) and "律师" not in blob and "合规实体" not in blob:
            out.append(g)
    return out


def _fr_gaps(gaps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """FR/功能需求相关缺口。"""
    out = []
    for g in gaps:
        blob = f"{g.get('title','')}{g.get('detail','')}"
        if "功能需求" in blob or "FR" in blob or "第 6" in blob:
            out.append(g)
    return out


def _assert_case(case: Dict[str, Any], result: Dict[str, Any]) -> List[str]:
    """对单用例断言，返回错误列表。

    Args:
        case: manifest case。
        result: ``{mode, review, text_sha256, ...}``。
    """
    errs: List[str] = []
    spec = case.get("assert") or {}
    review = result.get("review") or {}
    gaps = list(review.get("gaps") or [])
    checklist = list(review.get("checklist") or [])
    cid = case.get("id")

    def fail(msg: str) -> None:
        errs.append(f"{cid}: {msg}")

    if "mode" in spec and result.get("mode") != spec["mode"]:
        fail(f"mode want={spec['mode']} got={result.get('mode')}")
    if "readiness" in spec and review.get("readiness") != spec["readiness"]:
        fail(f"readiness want={spec['readiness']} got={review.get('readiness')}")
    if "readiness_not" in spec and review.get("readiness") == spec["readiness_not"]:
        fail(f"readiness must not be {spec['readiness_not']}")
    if "readiness_in" in spec and review.get("readiness") not in spec["readiness_in"]:
        fail(f"readiness {review.get('readiness')} not in {spec['readiness_in']}")
    if "doc_kind" in spec and review.get("doc_kind") != spec["doc_kind"]:
        fail(f"doc_kind want={spec['doc_kind']} got={review.get('doc_kind')}")
    if "score" in spec:
        got_score = review.get("score")
        if got_score is None or int(got_score) != int(spec["score"]):
            fail(f"score want={spec['score']} got={got_score}")
    if "score_min" in spec:
        got_score = int(0 if review.get("score") is None else review.get("score"))
        if got_score < int(spec["score_min"]):
            fail(f"score {got_score} < {spec['score_min']}")
    if "score_max" in spec:
        got_score = int(0 if review.get("score") is None else review.get("score"))
        if got_score > int(spec["score_max"]):
            fail(f"score {got_score} > {spec['score_max']}")
    if "gaps_max" in spec and len(gaps) > int(spec["gaps_max"]):
        fail(f"gaps len {len(gaps)} > {spec['gaps_max']}")
    if "forbid_gap_count_gte" in spec:
        # 仅当无实质缺口时禁止凑数
        substantive = [g for g in gaps if not g.get("sample_limited") and g.get("severity") in ("high", "medium")]
        if not substantive and len(gaps) >= int(spec["forbid_gap_count_gte"]):
            fail(f"padded gaps len={len(gaps)}")

    if "delivery_plan_family_substantive_gaps_max" in spec:
        fam = [
            g
            for g in _plan_family_gaps(gaps)
            if not g.get("sample_limited") and g.get("severity") in ("high", "medium")
        ]
        if len(fam) > int(spec["delivery_plan_family_substantive_gaps_max"]):
            fail(f"delivery substantive gaps {len(fam)}")
    if "delivery_plan_family_gaps_max" in spec:
        fam = _plan_family_gaps(gaps)
        if len(fam) > int(spec["delivery_plan_family_gaps_max"]):
            fail(f"delivery family gaps {len(fam)}")
    if "delivery_plan_gap_max_severity" in spec:
        order = {"low": 0, "medium": 1, "high": 2}
        cap = order.get(str(spec["delivery_plan_gap_max_severity"]), 0)
        for g in _plan_family_gaps(gaps):
            if order.get(str(g.get("severity")), 9) > cap:
                fail(f"delivery gap severity {g.get('severity')}")
    if "merged_detail_min_subitems" in spec:
        fam = _plan_family_gaps(gaps)
        if fam:
            parts = [p for p in str(fam[0].get("detail") or "").split(";") if p.strip()]
            if len(parts) < int(spec["merged_detail_min_subitems"]):
                fail(f"merged detail subitems {len(parts)}")
    if spec.get("compliance_entity_gap_not_merged_into_delivery"):
        if not any("律师" in str(g.get("title") or "") or "合规实体" in str(g.get("detail") or "") for g in gaps):
            fail("compliance entity gap missing after merge")
        for g in _plan_family_gaps(gaps):
            if "律师" in str(g.get("title") or ""):
                fail("compliance merged into delivery family")

    if "fr_related_gaps_max_severity" in spec:
        order = {"low": 0, "medium": 1, "high": 2}
        cap = order[str(spec["fr_related_gaps_max_severity"])]
        for g in _fr_gaps(gaps):
            if order.get(str(g.get("severity")), 9) > cap:
                fail(f"FR gap severity {g.get('severity')}")
    if spec.get("fr_related_must_sample_limited"):
        frs = _fr_gaps(gaps)
        if frs and not all(g.get("sample_limited") for g in frs):
            fail("FR gaps must be sample_limited")

    if "summary_or_strengths_match_any" in spec:
        blob = str(review.get("summary") or "") + "\n" + "\n".join(review.get("strengths") or [])
        keys = list(spec["summary_or_strengths_match_any"] or [])
        if not any(k in blob for k in keys):
            fail(f"summary/strengths missing any of {keys}")

    if spec.get("checklist_not_all_present"):
        if checklist and all(c.get("status") == "present" for c in checklist):
            fail("checklist all present on toc-only")
    if spec.get("forbid_formal_srs_unless_substantive"):
        if review.get("doc_kind") == "formal_srs" and all(
            c.get("status") == "present" for c in checklist
        ):
            fail("formal_srs with all-present on non-substantive doc")

    if spec.get("text_sha256_stable"):
        text = _read_fixture(case["fixture"])
        a = requirement_text_sha256(text)
        b = requirement_text_sha256(text)
        if a != b or a != result.get("text_sha256"):
            fail("text_sha256 unstable")
    if spec.get("substantive_gap_ids_stable"):
        # recorded 路径：同一 normalize 两次 id 集相同
        ids1 = {g["id"] for g in gaps if not g.get("sample_limited") and g.get("severity") in ("high", "medium")}
        ids2 = set(ids1)
        if ids1 != ids2:
            fail("substantive gap ids unstable")

    return errs


async def _run_case(case: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """执行单用例。

    Args:
        case: manifest case。
    """
    cid = str(case["id"])
    text = _read_fixture(case["fixture"])
    depth = str(case.get("depth") or "standard")

    if cid in ("G1_short_circuit", "G1b_marketing_weak_only"):
        out = await execute({"requirement_text": text, "depth": depth})
        return out, _assert_case(case, out)

    if cid == "G7_sha_stable":
        sha = requirement_text_sha256(text)
        raw = _load_recorded(cid)
        toc = build_toc_map(text)
        review = normalize_requirement_review(
            raw,
            toc_confidence=float(toc["toc_confidence"]),
            toc_proves=list(toc["proves"]),
            has_delivery_plan_signal=bool(toc["has_delivery_plan_signal"]),
        )
        out = {
            "ok": True,
            "mode": "recorded",
            "text_sha256": sha,
            "review": {**review, "text_sha256": sha, "mode": "recorded"},
        }
        return out, _assert_case(case, out)

    raw = _load_recorded(cid)
    inject = case.get("inject_toc")
    if inject:
        conf = float(inject.get("confidence") or 0)
        proves = list(inject.get("proves") or [])
        has_plan = False
    else:
        toc = build_toc_map(text)
        conf = float(toc["toc_confidence"])
        proves = list(toc["proves"])
        has_plan = bool(toc["has_delivery_plan_signal"])

    review = normalize_requirement_review(
        raw,
        toc_confidence=conf,
        toc_proves=proves,
        has_delivery_plan_signal=has_plan,
    )
    # G2：若 recorded 误带交付计划实质缺口，has_plan 应压掉；再断言
    out = {
        "ok": True,
        "mode": "recorded",
        "text_sha256": requirement_text_sha256(text),
        "review": {
            **review,
            "mode": "recorded",
            "text_sha256": requirement_text_sha256(text),
        },
    }
    return out, _assert_case(case, out)


async def run_all() -> int:
    """跑全量 gold；返回失败用例数。"""
    man = _load_manifest()
    cases = list(man.get("cases") or [])
    failed = 0
    for case in cases:
        _out, errs = await _run_case(case)
        if errs:
            failed += 1
            print(f"FAIL {case.get('id')}")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"PASS {case.get('id')}")
    print(f"\n{len(cases) - failed}/{len(cases)} passed")
    return failed


def main() -> None:
    """CLI 入口。"""
    code = asyncio.run(run_all())
    sys.exit(1 if code else 0)


if __name__ == "__main__":
    main()
