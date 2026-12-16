"""xiaozhu_answer_gold — job-plane smoke：对 payload.cases 的 ok 旗标做集合对账。

Honesty: 本 runner 不调小朱热路径；真评测走 cohost POST …/xiaozhu-answer-gold/evaluate。
accuracy_claim=false。
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.worker.runners._common import runner_result


def run_xiaozhu_answer_gold(job: Dict[str, Any]) -> Dict[str, Any]:
    """对账 payload.cases[*].ok 与 expected_pass_count（工程烟雾，非准确率）。

    Args:
        job: 评测任务（含 payload）。
    """
    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    job_id = str(job.get("job_id") or "")
    cases: List[Any] = payload.get("cases") if isinstance(payload.get("cases"), list) else []
    if not cases:
        return runner_result(
            runner_id="xiaozhu_answer_gold",
            job_id=job_id,
            ok=False,
            metrics={"pass_rate": 0.0, "accuracy_claim": False},
            evidence={},
            detail="xiaozhu_answer_gold requires payload.cases",
        )
    oks = [bool(c.get("ok")) for c in cases if isinstance(c, dict)]
    pass_count = sum(1 for x in oks if x)
    expected = payload.get("expected_pass_count")
    if expected is None:
        expected = len(oks)
    try:
        expected_n = int(expected)
    except (TypeError, ValueError):
        expected_n = len(oks)
    ok = pass_count == expected_n and pass_count == len(oks)
    rate = round(pass_count / len(oks), 4) if oks else 0.0
    return runner_result(
        runner_id="xiaozhu_answer_gold",
        job_id=job_id,
        ok=ok,
        metrics={"pass_rate": rate, "pass_count": pass_count, "accuracy_claim": False},
        evidence={"case_count": len(oks), "expected_pass_count": expected_n},
        detail="" if ok else f"pass_count={pass_count} expected={expected_n}",
    )
