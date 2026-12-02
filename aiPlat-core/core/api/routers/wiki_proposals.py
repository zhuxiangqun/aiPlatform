"""
Proposal Workflow API (P2: branch/merge semantics).
"""

from typing import Any, Dict
from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["wiki-proposals"])


@router.get("/proposals", response_model=Dict[str, Any])
async def list_proposals(status: str = "", limit: int = 50):
    """List proposals with optional status filter.

    Args:
        status: 状态。
        limit: 返回条数上限。
    """
    from core.apps.learning.proposal_store import get_proposal_store
    store = get_proposal_store()
    items = store.list(status=status or None, limit=limit)
    return {"items": items, "stats": store.get_stats()}


@router.post("/proposals/{proposal_id}/submit", response_model=Dict[str, Any])
async def submit_proposal(proposal_id: str):
    """Submit a draft for review (draft -> pending_approval).

    Args:
        proposal_id: proposal 标识。
    """
    from core.apps.learning.proposal_store import get_proposal_store
    store = get_proposal_store()
    if store.submit(proposal_id):
        # 为什么：默认路径 — wiki proposal submit 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(proposal_id)
            note_external_resume(
                sid,
                source="wiki.proposals.submit",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on wiki.proposals.submit",
                exc_info=True,
            )
        return {"proposal_id": proposal_id, "status": "pending_approval"}
    raise HTTPException(status_code=404, detail="Not found or already submitted")


@router.post("/proposals/{proposal_id}/approve", response_model=Dict[str, Any])
async def approve_proposal(proposal_id: str, approved_by: str = "admin"):
    """Approve -> auto-merge.

    Args:
        proposal_id: proposal 标识。
        approved_by: approved_by 参数。
    """
    from core.apps.learning.proposal_store import get_proposal_store
    store = get_proposal_store()
    if store.approve(proposal_id, approved_by):
        # 为什么：默认路径 — wiki proposal approve 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(proposal_id)
            note_external_resume(
                sid,
                source="wiki.proposals.approve",
                run_id=sid,
                extra={"approved_by": str(approved_by or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on wiki.proposals.approve",
                exc_info=True,
            )
        return {"proposal_id": proposal_id, "status": "merged"}
    raise HTTPException(status_code=404, detail="Not found or not pending_approval")


@router.post("/proposals/{proposal_id}/reject", response_model=Dict[str, Any])
async def reject_proposal(proposal_id: str, reason: str = ""):
    """Reject a proposal.

    Args:
        proposal_id: proposal 标识。
        reason: reason 参数。
    """
    from core.apps.learning.proposal_store import get_proposal_store
    store = get_proposal_store()
    if store.reject(proposal_id, reason):
        # 为什么：默认路径 — wiki proposal reject 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(proposal_id)
            note_external_resume(
                sid,
                source="wiki.proposals.reject",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on wiki.proposals.reject",
                exc_info=True,
            )
        return {"proposal_id": proposal_id, "status": "rejected"}
    raise HTTPException(status_code=404, detail="Not found")
