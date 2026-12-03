"""adapters：评测服务模块。

职责：见同目录 README / 调用方。
"""

from __future__ import annotations

import hashlib
# === capability_dependencies (Phase 43: auto-verified) ===
# depends_on:
#   - moa-multi-model-reasoning:
#       symbols: [/model-override/moa]
#   - runtime-intervention:
#       symbols: [set_model_override, clear_model_override]
# === end ===
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException

from core.governance.changeset import record_changeset
from core.api.core_facade import KernelRuntime  # P0-A2: 经 CoreFacade
from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade
from core.schemas_adapters import AdapterCreateRequest, AdapterUpdateRequest, ModelUpdateRequest
import logging

router = APIRouter()

RuntimeDep = Optional[KernelRuntime]


def _store(rt: RuntimeDep):
    return getattr(rt, "execution_store", None) if rt else None


def _am(rt: RuntimeDep):
    return getattr(rt, "adapter_manager", None) if rt else None


async def _record_changeset(rt: RuntimeDep, **kwargs) -> None:
    store = _store(rt)
    return await record_changeset(store=store, **kwargs)


# ==================== Adapter Management ====================


@router.get("/adapters", response_model=Dict[str, Any])
async def list_adapters(limit: int = 100, offset: int = 0, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """List adapters。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    adapters = await am.list_adapters(limit=limit, offset=offset)
    counts = am.get_adapter_count()
    return {
        "adapters": [{"adapter_id": a.id, "name": a.name, "provider": a.provider, "description": a.description, "status": a.status, "models": a.models} for a in adapters],
        "total": counts["total"],
    }


@router.post("/adapters", response_model=Dict[str, Any])
async def create_adapter(request: AdapterCreateRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Create adapter。

    Args:
        request: request 参数。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    adapter = await am.create_adapter(name=request.name, provider=request.provider, api_key=request.api_key, api_base_url=request.api_base_url, description=request.description)
    try:
        api_key_hash = hashlib.sha256(str(request.api_key).encode("utf-8")).hexdigest() if request.api_key else None
        await _record_changeset(
            rt,
            name="adapter_create",
            target_type="adapter",
            target_id=str(adapter.id),
            args={"name": request.name, "provider": request.provider, "api_base_url": request.api_base_url},
            result={"adapter_id": str(adapter.id), "api_key_sha256": api_key_hash, "api_key_len": len(str(request.api_key or ""))},
        )
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapter create 登记 Session（不含 api_key）
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter.id)
        note_external_resume(
            sid,
            source="adapters.create",
            run_id=sid,
            extra={"provider": str(request.provider or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.create",
            exc_info=True,
        )
    return {"adapter_id": adapter.id, "status": "created"}


@router.get("/adapters/{adapter_id}", response_model=Dict[str, Any])
async def get_adapter(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get adapter details。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    adapter = await am.get_adapter(adapter_id)
    if not adapter:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    return {
        "adapter_id": adapter.id,
        "name": adapter.name,
        "provider": adapter.provider,
        "description": adapter.description,
        "status": adapter.status,
        "api_base_url": adapter.api_base_url,
        "models": adapter.models,
        "rate_limit": adapter.rate_limit,
        "created_at": adapter.created_at.isoformat() if adapter.created_at else None,
    }


@router.put("/adapters/{adapter_id}", response_model=Dict[str, Any])
async def update_adapter(adapter_id: str, request: AdapterUpdateRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Update adapter。

    Args:
        adapter_id: adapter 标识。
        request: request 参数。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    adapter = await am.update_adapter(
        adapter_id,
        name=request.name,
        description=request.description,
        api_key=request.api_key,
        api_base_url=request.api_base_url,
        rate_limit=request.rate_limit,
    )
    if not adapter:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    try:
        api_key_hash = hashlib.sha256(str(request.api_key).encode("utf-8")).hexdigest() if request.api_key else None
        await _record_changeset(
            rt,
            name="adapter_update",
            target_type="adapter",
            target_id=str(adapter_id),
            args={"name": request.name, "api_base_url": request.api_base_url, "rate_limit": request.rate_limit},
            result={"api_key_sha256": api_key_hash, "api_key_len": len(str(request.api_key or "")) if request.api_key else 0},
        )
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapter update 登记 Session（不含 api_key）
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.update",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.update",
            exc_info=True,
        )
    return {"status": "updated"}


@router.delete("/adapters/{adapter_id}", response_model=Dict[str, Any])
async def delete_adapter(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Delete adapter。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    success = await am.delete_adapter(adapter_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    try:
        await _record_changeset(rt, name="adapter_delete", target_type="adapter", target_id=str(adapter_id), args={}, result={"status": "deleted"})
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapters delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.delete",
            exc_info=True,
        )
    return {"status": "deleted"}


@router.post("/adapters/{adapter_id}/test", response_model=Dict[str, Any])
async def test_adapter(adapter_id: str, request: dict, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Test adapter。

    Args:
        adapter_id: adapter 标识。
        request: request 参数。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    result = await am.test_connection(adapter_id)
    # 为什么：默认路径 — adapter test 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.test",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.test",
            exc_info=True,
        )
    return result


@router.post("/adapters/{adapter_id}/enable", response_model=Dict[str, Any])
async def enable_adapter(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Enable adapter。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    success = await am.enable_adapter(adapter_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    try:
        await _record_changeset(rt, name="adapter_enable", target_type="adapter", target_id=str(adapter_id), args={}, result={"status": "enabled"})
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapter enable 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.enable",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.enable",
            exc_info=True,
        )
    return {"status": "enabled"}


@router.post("/adapters/{adapter_id}/disable", response_model=Dict[str, Any])
async def disable_adapter(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Disable adapter。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    success = await am.disable_adapter(adapter_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    try:
        await _record_changeset(rt, name="adapter_disable", target_type="adapter", target_id=str(adapter_id), args={}, result={"status": "disabled"})
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapter disable 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.disable",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.disable",
            exc_info=True,
        )
    return {"status": "disabled"}


@router.get("/adapters/{adapter_id}/models", response_model=Dict[str, Any])
async def list_adapter_models(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """List adapter models。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    adapter = await am.get_adapter(adapter_id)
    if not adapter:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    return {"models": adapter.models}


@router.post("/adapters/{adapter_id}/models", response_model=Dict[str, Any])
async def add_adapter_model(adapter_id: str, request: dict, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Add model to adapter。

    Args:
        adapter_id: adapter 标识。
        request: request 参数。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    success = await am.add_model(
        adapter_id,
        request.get("name", "default"),
        request.get("max_tokens", 4096),
        request.get("temperature", 0.7),
        request.get("enabled", True),
    )
    if not success:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    try:
        await _record_changeset(
            rt,
            name="adapter_model_add",
            target_type="adapter",
            target_id=str(adapter_id),
            args={"model": request.get("name", "default"), "max_tokens": request.get("max_tokens", 4096), "temperature": request.get("temperature", 0.7), "enabled": request.get("enabled", True)},
            result={"status": "added"},
        )
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapter model add 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.models.add",
            run_id=sid,
            extra={"model": str(request.get("name") or "default")[:80]},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.models.add",
            exc_info=True,
        )
    return {"status": "added"}


@router.put("/adapters/{adapter_id}/models/{model_name}", response_model=Dict[str, Any])
async def update_adapter_model(adapter_id: str, model_name: str, request: ModelUpdateRequest, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Update adapter model。

    Args:
        adapter_id: adapter 标识。
        model_name: model_name 参数。
        request: request 参数。
        rt: rt 参数。
    """
    # 保持旧实现：目前仅返回 updated（不执行实际更新）
    # 为什么：默认路径 — adapters model update 登记 Session（即使 stub 仍记产品面）
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.models.update",
            run_id=sid,
            extra={"model": str(model_name)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.models.update",
            exc_info=True,
        )
    return {"status": "updated"}


@router.delete("/adapters/{adapter_id}/models/{model_name}", response_model=Dict[str, Any])
async def delete_adapter_model(adapter_id: str, model_name: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Delete adapter model。

    Args:
        adapter_id: adapter 标识。
        model_name: model_name 参数。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    success = await am.remove_model(adapter_id, model_name)
    if not success:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    try:
        await _record_changeset(rt, name="adapter_model_delete", target_type="adapter", target_id=str(adapter_id), args={"model": str(model_name)}, result={"status": "deleted"})
    except Exception as e:
        logging.warning(str(e), exc_info=True)
    # 为什么：默认路径 — adapters model delete 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(adapter_id)
        note_external_resume(
            sid,
            source="adapters.models.delete",
            run_id=sid,
            extra={"model": str(model_name)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on adapters.models.delete",
            exc_info=True,
        )
    return {"status": "deleted"}


@router.get("/adapters/{adapter_id}/stats", response_model=Dict[str, Any])
async def get_adapter_stats(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get adapter stats。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    stats = await am.get_call_stats(adapter_id)
    if not stats:
        raise HTTPException(status_code=404, detail=f"Adapter {adapter_id} not found")
    success_rate = stats.success_count / stats.total_calls if stats.total_calls > 0 else 0
    return {
        "total_calls": stats.total_calls,
        "success_count": stats.success_count,
        "failed_count": stats.failed_count,
        "success_rate": success_rate,
        "avg_duration_ms": stats.avg_duration_ms,
        "tokens_used": stats.tokens_used,
    }


@router.get("/adapters/{adapter_id}/calls", response_model=Dict[str, Any])
async def get_adapter_calls(adapter_id: str, limit: int = 100, offset: int = 0, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get adapter calls。

    Args:
        adapter_id: adapter 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    calls = await am.get_call_history(adapter_id, limit=limit, offset=offset)
    return {
        "calls": [{"id": c.id, "model": c.model, "status": c.status, "duration_ms": c.duration_ms, "tokens": c.tokens, "timestamp": c.timestamp.isoformat() if c.timestamp else None} for c in calls],
        "total": len(calls),
    }


@router.get("/adapters/{adapter_id}/model-distribution", response_model=Dict[str, Any])
async def get_model_distribution(adapter_id: str, rt: RuntimeDep = Depends(get_kernel_runtime)):
    """Get model distribution。

    Args:
        adapter_id: adapter 标识。
        rt: rt 参数。
    """
    am = _am(rt)
    if not am:
        raise HTTPException(status_code=503, detail="AdapterManager not initialized")
    distribution = await am.get_model_distribution(adapter_id)
    return {"distribution": distribution}


# ── Phase 13: Session model override (/model command) ──

@router.post("/model-override", response_model=Dict[str, Any])
async def set_model_override_endpoint(request: dict):
    """Set session-level model override. Equivalent to /model <name> in Hermes CLI.

    Args:
        request: request 参数。
    """
    model_name = str(request.get("model_name", "")).strip()
    session_id = str(request.get("session_id", "_global")).strip()
    try:
        from core.harness.utils.model_injection import set_model_override, clear_model_override
        if model_name:
            set_model_override(model_name, session_id)
            out = {"status": "override_set", "model_name": model_name, "session_id": session_id}
        else:
            clear_model_override(session_id)
            out = {"status": "override_cleared", "session_id": session_id}
        # 为什么：默认路径 — session model override 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(session_id)
            note_external_resume(
                sid,
                source="adapters.model_override",
                run_id=sid,
                extra={"status": out["status"], "model_name": model_name or ""},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on adapters.model_override",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Phase 42: MoA session-level override ──

@router.post("/model-override/moa", response_model=Dict[str, Any])
async def set_moa_override(request: dict):
    """Set MoA as the session model with a specific preset.

    Args:
        request: request 参数。
    """
    preset = str(request.get("preset", "general")).strip()
    session_id = str(request.get("session_id", "_global")).strip()
    valid = {"general", "creative", "analysis", "code_review", "architecture", "security"}
    if preset not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid preset: {preset}. Valid: {', '.join(sorted(valid))}")
    try:
        from core.harness.utils.model_injection import _model_overrides
        _model_overrides[session_id] = f"moa:{preset}"
        # 为什么：默认路径 — MoA session override 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(session_id)
            note_external_resume(
                sid,
                source="adapters.model_override.moa",
                run_id=sid,
                extra={"preset": preset},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on adapters.model_override.moa",
                exc_info=True,
            )
        return {"status": "moa_override_set", "preset": preset, "session_id": session_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
