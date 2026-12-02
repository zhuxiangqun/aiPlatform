"""FDE N21 查询 abstain+citations — 薄路由，经 CoreFacade。"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(tags=["fde-query-abstain-citations"])
_log = logging.getLogger(__name__)


def _note_qac(sid: str, source: str, *, extra: Optional[Dict[str, Any]] = None) -> None:
    """默认路径：query-abstain-citations 产品 mutate 登记 Session。

    Args:
        sid: Session 标识。
        source: note source。
        extra: 附加字段。
    """
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            str(sid),
            source=str(source),
            run_id=str(sid),
            extra=dict(extra or {}),
        )
    except Exception:
        _log.debug("note_external_resume failed on %s", source, exc_info=True)


class ValidateBody(BaseModel):
    """校验查询响应。"""

    response: Dict[str, Any] = Field(default_factory=dict)
    require_citations_on_hit: bool = True


class EnforceBody(BaseModel):
    """归一化查询响应。"""

    response: Dict[str, Any] = Field(default_factory=dict)
    require_citations_on_hit: bool = True


class GateBody(BaseModel):
    """门槛门探针。"""

    suite: Optional[Dict[str, Any]] = None


class WikiQueryBody(BaseModel):
    """Wiki 查询形 + abstain。"""

    query: str = ""
    tenant_id: str = ""
    collection_ids: Optional[List[str]] = None
    top_k: int = 8
    require_citations_on_hit: bool = True


class KbQueryBody(BaseModel):
    """KB 查询形 + abstain。"""

    query: str = ""
    tenant_id: str = ""
    doc_ids: Optional[List[str]] = None
    collection_id: str = ""
    top_k: int = 8
    require_citations_on_hit: bool = True


class MaterialsBody(BaseModel):
    """MaterialsChat RAG 出口 enforce。"""

    output: Dict[str, Any] = Field(default_factory=dict)
    require_citations_on_hit: bool = True


class GraphragBody(BaseModel):
    """GraphRAG 信封。"""

    result: Dict[str, Any] = Field(default_factory=dict)
    query: str = ""
    require_citations_on_hit: bool = True


class ListShapeBody(BaseModel):
    """Wiki/KB list 命中挂 n21_query。"""

    hits: Any = Field(default_factory=list)
    channel: str = "wiki"
    query: str = ""
    require_citations_on_hit: bool = True


@router.post("/query-abstain-citations/validate")
async def validate_query_abstain_citations_route(
    body: ValidateBody = Body(...),
):
    """校验 abstain+citations 防假绿规则。

    Args:
        body: 响应载荷。
    """
    from core.api.core_facade import validate_query_abstain_citations

    try:
        out = validate_query_abstain_citations(
            response=body.response,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac("qac-validate", "fde.query_abstain_citations.validate")
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/enforce")
async def enforce_query_abstain_citations_route(
    body: EnforceBody = Body(...),
):
    """归一化查询响应。

    Args:
        body: 响应载荷。
    """
    from core.api.core_facade import enforce_query_abstain_citations

    try:
        out = enforce_query_abstain_citations(
            response=body.response,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac("qac-enforce", "fde.query_abstain_citations.enforce")
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/suite")
async def run_query_abstain_citations_suite_route():
    """运行 abstain+citations 套件。"""
    from core.api.core_facade import run_query_abstain_citations_suite

    out = await run_query_abstain_citations_suite()
    # 为什么：默认路径 — query-abstain-citations suite 登记 Session
    try:
        import logging
        import uuid as _uuid

        from core.api.core_facade import note_external_resume

        rid = str(
            (out or {}).get("run_id")
            or (out or {}).get("suite_id")
            or ""
        ) if isinstance(out, dict) else ""
        sid = str(rid or f"qac-suite-{_uuid.uuid4().hex[:12]}")
        note_external_resume(
            sid,
            source="fde.query_abstain_citations.suite",
            run_id=rid,
            extra={},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.query_abstain_citations.suite",
            exc_info=True,
        )
    return out


@router.post("/query-abstain-citations/wiki")
async def query_wiki_with_abstain_route(body: WikiQueryBody = Body(...)):
    """Wiki 查询形入口 + abstain 强制。

    Args:
        body: Wiki 查询载荷。
    """
    from core.api.core_facade import query_wiki_with_abstain

    try:
        out = query_wiki_with_abstain(
            body.query,
            tenant_id=body.tenant_id,
            collection_ids=body.collection_ids,
            top_k=body.top_k,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac(
            str(body.query or body.tenant_id or "qac-wiki")[:120],
            "fde.query_abstain_citations.wiki",
            extra={"tenant_id": str(body.tenant_id or "")},
        )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/kb")
async def query_kb_with_abstain_route(body: KbQueryBody = Body(...)):
    """KB 查询形入口 + abstain 强制。

    Args:
        body: KB 查询载荷。
    """
    from core.api.core_facade import query_kb_with_abstain

    try:
        out = query_kb_with_abstain(
            body.query,
            tenant_id=body.tenant_id,
            doc_ids=body.doc_ids,
            collection_id=body.collection_id,
            top_k=body.top_k,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac(
            str(body.query or body.tenant_id or "qac-kb")[:120],
            "fde.query_abstain_citations.kb",
            extra={"tenant_id": str(body.tenant_id or "")},
        )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/materials")
async def enforce_materials_chat_output_route(body: MaterialsBody = Body(...)):
    """MaterialsChat RAG 出口 abstain 强制。

    Args:
        body: Agent 输出载荷。
    """
    from core.api.core_facade import enforce_materials_chat_output

    try:
        out = enforce_materials_chat_output(
            output=body.output,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac("qac-materials", "fde.query_abstain_citations.materials")
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/materials-shortcut")
async def enforce_materials_chat_shortcut_output_route(
    body: MaterialsBody = Body(...),
):
    """MaterialsChat 非 RAG 捷径出口强制（time/math/greeting）。

    Args:
        body: trivial_bypass 输出载荷。
    """
    from core.api.core_facade import enforce_materials_chat_shortcut_output

    try:
        out = enforce_materials_chat_shortcut_output(output=body.output)
        _note_qac("qac-materials-shortcut", "fde.query_abstain_citations.materials_shortcut")
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/materials-cache-hit")
async def enforce_materials_chat_cache_hit_output_route(
    body: MaterialsBody = Body(...),
):
    """MaterialsChat 语义缓存命中出口强制。

    Args:
        body: cache_hit 输出载荷。
    """
    from core.api.core_facade import enforce_materials_chat_cache_hit_output

    try:
        out = enforce_materials_chat_cache_hit_output(
            output=body.output,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac("qac-materials-cache", "fde.query_abstain_citations.materials_cache_hit")
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/graphrag")
async def attach_graphrag_n21_envelope_route(body: GraphragBody = Body(...)):
    """GraphRAG 结果附加 n21_query 信封。

    Args:
        body: GraphRAG 回执载荷。
    """
    from core.api.core_facade import attach_graphrag_n21_envelope

    try:
        out = attach_graphrag_n21_envelope(
            result=body.result,
            query=body.query,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac(
            str(body.query or "qac-graphrag")[:120],
            "fde.query_abstain_citations.graphrag",
        )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/list-shape")
async def attach_list_retrieve_n21_envelope_route(
    body: ListShapeBody = Body(...),
):
    """Wiki/KB list 命中挂 n21_query（不改 list 主结构）。

    Args:
        body: list 命中载荷。
    """
    from core.api.core_facade import attach_list_retrieve_n21_envelope

    try:
        out = attach_list_retrieve_n21_envelope(
            hits=body.hits,
            channel=body.channel,
            query=body.query,
            require_citations_on_hit=body.require_citations_on_hit,
        )
        _note_qac(
            str(body.query or body.channel or "qac-list")[:120],
            "fde.query_abstain_citations.list_shape",
            extra={"channel": str(body.channel or "")},
        )
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/query-abstain-citations/gate")
async def evaluate_query_abstain_citations_gate_route(
    body: GateBody = Body(default_factory=GateBody),
):
    """abstain+citations 门槛门。

    Args:
        body: 可选 suite 回执。
    """
    from core.api.core_facade import (
        evaluate_query_abstain_citations_gate,
        run_query_abstain_citations_suite,
    )

    suite = body.suite
    if suite is None:
        suite = await run_query_abstain_citations_suite()
    return evaluate_query_abstain_citations_gate(suite)
