"""小朱答法金标评测 API — 问句+pageData 确定性回归。"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from auth.deps import require_auth
from apps.common_schemas import ItemResponse

router = APIRouter(prefix="/xiaozhu-answer-gold", tags=["xiaozhu-answer-gold"])


@router.post("/evaluate", response_model=ItemResponse)
async def evaluate_gold(
    body: Dict[str, Any],
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """跑小朱答法金标（默认 guides_match_only，无 LLM）。

    Args:
        body: 请求体（gold_dir / case_ids / limit / tenant_id / persist）。
        _auth: 鉴权依赖。
    """
    from core.api.core_facade import run_xiaozhu_answer_gold_eval

    case_ids = body.get("case_ids")
    if isinstance(case_ids, str):
        case_ids = [case_ids]
    if case_ids is not None and not isinstance(case_ids, list):
        case_ids = None

    try:
        out = run_xiaozhu_answer_gold_eval(
            gold_dir=str(body.get("gold_dir") or "") or None,
            case_ids=case_ids,
            limit=int(body.get("limit") or 0),
            tenant_id=str(body.get("tenant_id") or ""),
            persist=bool(body.get("persist", True)),
        )
    except ValueError as e:
        return {"data": {"ok": False, "error": str(e)}}

    # 为什么：默认路径 — 评测运行登记 Session，便于值班板/轨迹回看
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("report_path")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(
            body.get("session_id")
            or rid
            or f"xz-gold-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="eval.xiaozhu_answer_gold.evaluate",
            run_id=rid,
            extra={"pass_rate": (out or {}).get("pass_rate") if isinstance(out, dict) else None},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.xiaozhu_answer_gold.evaluate",
            exc_info=True,
        )
    return {"data": out}


@router.get("/reports", response_model=ItemResponse)
async def get_xiaozhu_answer_gold_reports(
    tenant_id: str = "",
    limit: int = 20,
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """列出小朱答法金标报告。

    Args:
        tenant_id: 租户 ID。
        limit: 条数上限。
        _auth: 鉴权依赖。
    """
    from core.api.core_facade import list_xiaozhu_answer_gold_reports

    rows = list_xiaozhu_answer_gold_reports(tenant_id=tenant_id, limit=limit)
    return {"data": {"items": rows, "total": len(rows)}}
