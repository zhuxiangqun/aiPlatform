"""KB Evaluation API — thin HTTP over CoreFacade kb_eval_* (ARCH_CONSOLIDATION v1.1)."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, File, HTTPException, UploadFile
from apps.common_schemas import StatusResponse, ItemResponse

router = APIRouter(prefix="/kb-eval", tags=["kb-eval"])


def _as_item(out: Any) -> Dict[str, Any]:
    """Wrap facade payloads for ItemResponse ({data: dict}).

    Args:
        out: 服务层返回值。
    """
    if isinstance(out, list):
        return {"data": {"items": out, "total": len(out)}}
    if isinstance(out, dict):
        return {"data": out}
    return {"data": {"value": out}}


@router.get("/samples", response_model=ItemResponse)
async def list_samples(limit: int = 100, offset: int = 0, tag: Optional[str] = None):
    """列出 samples。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        tag: tag 参数。
    """
    from core.api.core_facade import kb_eval_list_samples

    return _as_item(kb_eval_list_samples(limit=limit, offset=offset, tag=tag))


@router.post("/samples", response_model=StatusResponse)
async def create_sample(body: Dict[str, Any]):
    """创建 sample。

    Args:
        body: 请求体 dict。
    """
    from core.api.core_facade import kb_eval_create_sample

    out = kb_eval_create_sample(body)
    # 为什么：默认路径 — kb_eval sample create 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(
            (out or {}).get("sample_id")
            or (out or {}).get("id")
            or (body or {}).get("session_id")
            or "kb-eval-sample"
        ) if isinstance(out, dict) else str((body or {}).get("session_id") or "kb-eval-sample")
        note_external_resume(
            sid,
            source="eval.kb_eval.sample.create",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.kb_eval.sample.create",
            exc_info=True,
        )
    return out


@router.delete("/samples/{sample_id}", response_model=StatusResponse)
async def delete_sample(sample_id: str):
    """删除 sample。

    Args:
        sample_id: sample 标识。
    """
    from core.api.core_facade import kb_eval_delete_sample

    out = kb_eval_delete_sample(sample_id)
    # 为什么：默认路径 — kb_eval sample delete 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(sample_id)
        note_external_resume(
            sid,
            source="eval.kb_eval.sample.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.kb_eval.sample.delete",
            exc_info=True,
        )
    return out


@router.post("/run", response_model=StatusResponse)
async def run_evaluation(body: Dict[str, Any]):
    """执行 evaluation。

    Args:
        body: 请求体 dict。
    """
    from core.api.core_facade import kb_eval_run

    try:
        out = await kb_eval_run(body)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    # 为什么：默认路径 — kb_eval run 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        sid = str(
            (body or {}).get("session_id")
            or f"kb-eval-{_uuid.uuid4().hex[:12]}"
        )
        note_external_resume(
            sid,
            source="eval.kb_eval.run",
            run_id=str((out or {}).get("run_id") or (out or {}).get("report_id") or "")
            if isinstance(out, dict)
            else "",
            extra={},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.kb_eval.run",
            exc_info=True,
        )
    return out


@router.get("/reports", response_model=ItemResponse)
async def list_reports(limit: int = 50, offset: int = 0):
    """列出 reports。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.api.core_facade import kb_eval_list_reports

    return _as_item(kb_eval_list_reports(limit=limit, offset=offset))


@router.post("/samples/import", response_model=StatusResponse)
async def import_samples_csv(file: UploadFile = File(...)):
    """import_samples_csv。

    Args:
        file: file 参数。
    """
    from core.api.core_facade import kb_eval_import_csv_text

    content = await file.read()
    text = content.decode("utf-8", errors="replace")
    try:
        out = kb_eval_import_csv_text(text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # 为什么：默认路径 — kb_eval samples import 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        fname = str(getattr(file, "filename", None) or "kb-eval-import")
        note_external_resume(
            fname,
            source="eval.kb_eval.samples_import",
            run_id=fname,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on eval.kb_eval.samples_import",
            exc_info=True,
        )
    return out


@router.get("/reports/series", response_model=ItemResponse)
async def reports_time_series(days: int = 30):
    """reports_time_series。

    Args:
        days: days 参数。
    """
    from core.api.core_facade import kb_eval_reports_series

    return _as_item(kb_eval_reports_series(days=days))


@router.get("/reports/compare", response_model=ItemResponse)
async def compare_reports(session_a: str = "", session_b: str = ""):
    """compare_reports。

    Args:
        session_a: session_a 参数。
        session_b: session_b 参数。
    """
    from core.api.core_facade import kb_eval_compare_reports

    return _as_item(
        kb_eval_compare_reports(session_a=session_a, session_b=session_b)
    )
