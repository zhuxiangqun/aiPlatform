"""knowledge：评测服务模块。

职责：见同目录 README / 调用方。
"""

from __future__ import annotations

from core.harness.knowledge.domain_router import DomainRouter



from typing import Dict, Optional, Any



from fastapi import APIRouter, Depends, HTTPException



from core.api.core_facade import KernelRuntime  # P0-A2: 经 CoreFacade

from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade

from core.schemas_knowledge import CollectionCreateRequest, DocumentCreateRequest, SearchRequest

from core.schemas_common import MessageResponse

import logging



router = APIRouter()



RuntimeDep = Optional[KernelRuntime]





def _km(rt: RuntimeDep):

    return getattr(rt, "knowledge_manager", None) if rt else None





# ==================== Knowledge Management ====================





@router.get("/knowledge/collections", response_model=Dict[str, Any])

async def list_collections(limit: int = 100, offset: int = 0, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """List knowledge collections。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    collections = await km.list_collections(limit=limit, offset=offset)

    counts = km.get_collection_count()

    return {

        "collections": [

            {

                "collection_id": c.id,

                "name": c.name,

                "description": c.description,

                "status": c.status,

                "document_count": c.document_count,

                "created_at": c.created_at.isoformat() if c.created_at else None,

                "updated_at": c.updated_at.isoformat() if c.updated_at else None,

            }

            for c in collections

        ],

        "total": counts["total"],

    }





@router.post("/knowledge/collections", response_model=MessageResponse)

async def create_collection(request: CollectionCreateRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Create knowledge collection。

    Args:
        request: request 参数。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    collection = await km.create_collection(name=request.name, description=request.description, metadata=request.metadata)

    # 为什么：默认路径 — knowledge collection create 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(collection.id)
        note_external_resume(
            sid,
            source="knowledge.collections.create",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on knowledge.collections.create",
            exc_info=True,
        )
    return {"collection_id": collection.id, "status": "created"}





@router.get("/knowledge/collections/{collection_id}", response_model=Dict[str, Any])

async def get_collection(collection_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Get collection details。

    Args:
        collection_id: collection 标识。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    collection = await km.get_collection(collection_id)

    if not collection:

        raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found")

    return {

        "collection_id": collection.id,

        "name": collection.name,

        "description": collection.description,

        "status": collection.status,

        "config": collection.config,

        "document_count": collection.document_count,

        "total_size_mb": collection.total_size_mb,

        "created_at": collection.created_at.isoformat() if collection.created_at else None,

        "updated_at": collection.updated_at.isoformat() if collection.updated_at else None,

        "metadata": collection.metadata,

    }





@router.put("/knowledge/collections/{collection_id}", response_model=Dict[str, Any])

async def update_collection(collection_id: str, request: dict, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Update collection。

    Args:
        collection_id: collection 标识。
        request: request 参数。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    collection = await km.update_collection(collection_id, name=request.get("name"), description=request.get("description"), config=request.get("config"))

    if not collection:

        raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found")

    # 为什么：默认路径 — knowledge collection update 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(collection_id)
        note_external_resume(
            sid,
            source="knowledge.collections.update",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on knowledge.collections.update",
            exc_info=True,
        )
    return {"status": "updated", "collection_id": collection_id}





@router.delete("/knowledge/collections/{collection_id}", response_model=MessageResponse)

async def delete_collection(collection_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Delete collection。

    Args:
        collection_id: collection 标识。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    success = await km.delete_collection(collection_id)

    if not success:

        raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found")

    # 为什么：默认路径 — knowledge collection delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(collection_id)
        note_external_resume(
            sid,
            source="knowledge.collections.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on knowledge.collections.delete",
            exc_info=True,
        )
    return {"status": "deleted", "collection_id": collection_id}





@router.post("/knowledge/collections/{collection_id}/reindex", response_model=MessageResponse)

async def reindex_collection(collection_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Reindex collection。

    Args:
        collection_id: collection 标识。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    success = await km.reindex_collection(collection_id)

    if not success:

        raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found")

    docs = await km.list_documents(collection_id)

    # Invalidate semantic cache for this collection after reindex

    try:

        from core.api.core_facade import get_semantic_cache  # P0-A2: 经 CoreFacade

        cache = get_semantic_cache()

        if cache.enabled:

            await cache.invalidate_domain(collection_id)

    except Exception as e:

        logging.warning(str(e), exc_info=True)

    # 为什么：默认路径 — knowledge reindex 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(collection_id)
        note_external_resume(
            sid,
            source="knowledge.collections.reindex",
            run_id=sid,
            extra={"documents_reindexed": len(docs)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on knowledge.collections.reindex",
            exc_info=True,
        )
    return {"status": "reindexed", "documents_reindexed": len(docs)}





@router.post("/knowledge/documents", response_model=MessageResponse)

async def create_document(request: DocumentCreateRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Create document。

    Args:
        request: request 参数。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    collection_id = request.metadata.get("collection_id") if request.metadata else None

    if collection_id:

        collection = await km.get_collection(collection_id)

        if not collection:

            raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found")

    doc = await km.upload_document(

        collection_id=collection_id or DomainRouter.default_collection(),

        name=request.metadata.get("name", "untitled") if request.metadata else "untitled",

        doc_type=request.metadata.get("type", "txt") if request.metadata else "txt",

        content=b"",

        metadata=request.metadata,

    )

    # ── Cache invalidation ──

    try:

        from core.harness.knowledge.semantic_cache import SemanticCache

        cache = SemanticCache()

        cache.invalidate_domain(collection_id or DomainRouter.default_collection())

    except Exception:

        logging.getLogger(__name__).debug('create_document failed', exc_info=True)
    # 为什么：默认路径 — knowledge document create 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(doc.id)
        note_external_resume(
            sid,
            source="knowledge.documents.create",
            run_id=sid,
            extra={"collection_id": str(collection_id or DomainRouter.default_collection())},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on knowledge.documents.create",
            exc_info=True,
        )
    return {"document_id": doc.id, "status": "created"}





@router.get("/knowledge/documents/{document_id}", response_model=Dict[str, Any])

async def get_document(document_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Get document。

    Args:
        document_id: document 标识。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    doc = await km.get_document(document_id)

    if not doc:

        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")

    return {

        "document_id": doc.id,

        "collection_id": doc.collection_id,

        "name": doc.name,

        "type": doc.type,

        "size_mb": doc.size_mb,

        "status": doc.status,

        "chunks": doc.chunks,

        "created_at": doc.created_at.isoformat() if doc.created_at else None,

    }





@router.get("/knowledge/collections/{collection_id}/documents", response_model=Dict[str, Any])

async def list_documents(collection_id: str, limit: int = 100, offset: int = 0, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """List documents。

    Args:
        collection_id: collection 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    collection = await km.get_collection(collection_id)

    if not collection:

        raise HTTPException(status_code=404, detail=f"Collection {collection_id} not found")

    docs = await km.list_documents(collection_id, limit=limit, offset=offset)

    return {

        "documents": [{"document_id": d.id, "name": d.name, "type": d.type, "status": d.status, "chunks": d.chunks} for d in docs],

        "total": collection.document_count,

    }





@router.delete("/knowledge/documents/{document_id}", response_model=MessageResponse)

async def delete_document(document_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Delete document。

    Args:
        document_id: document 标识。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    success = await km.delete_document(document_id)

    if not success:

        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")

    # 为什么：默认路径 — knowledge document delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(document_id)
        note_external_resume(
            sid,
            source="knowledge.documents.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on knowledge.documents.delete",
            exc_info=True,
        )
    return {"status": "deleted", "document_id": document_id}





@router.post("/knowledge/search", response_model=Dict[str, Any])

async def search_knowledge(request: SearchRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):

    """Search knowledge。

    Args:
        request: request 参数。
        rt: rt 参数。
    """

    km = _km(rt)

    if not km:

        raise HTTPException(status_code=503, detail="KnowledgeManager not initialized")

    results = await km.search(collection_id=request.metadata.get("collection_id") if request.metadata else "", query=request.query, top_k=request.limit)

    return {"results": [{"content": r.content, "score": r.score, "metadata": r.metadata} for r in results], "total": len(results)}





@router.get("/knowledge/collections/{collection_id}/search/logs", response_model=Dict[str, Any])

async def get_search_logs(collection_id: str, limit: int = 100, offset: int = 0):

    """Get search logs（诚实不可用：尚无检索日志持久化）。

    Args:
        collection_id: collection 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    # Why: 空 logs+total=0 会被 UI 当成「从未检索」；无 store 时必须标 unavailable。
    _ = (collection_id, limit, offset)
    return {
        "logs": [],
        "total": 0,
        "available": False,
        "reason": "search_log_store_unavailable",
        "message": "Knowledge search logs are not persisted; refusing empty-list as success",
    }

