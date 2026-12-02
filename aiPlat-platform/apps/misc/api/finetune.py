"""
Fine-tuning API router — 数据集管理 + 微调作业 + Provider 查询。
"""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Request

from core.schemas_common import PaginatedResponse
from core.apps.finetune.schemas import (
    TrainingJobResponse, TrainingJobListResponse, TrainingJobCreatedResponse,
    ModelListItem, ModelListResponse, DistillJobResult, ScratchJobResult,
    DatasetCreateRequest, DatasetUpdateRequest, DatasetImportRequest,
    DatasetResponse, DatasetListResponse, DatasetPreviewResponse,
    JobCreateRequest, JobResponse, JobListResponse,
    ProviderInfo, ProviderListResponse, FineTuneProvider,
)
from core.apps.finetune.dataset_manager import DatasetManager
from core.apps.finetune.job_manager import JobManager

from fastapi import APIRouter, HTTPException, Request, Depends
import os
from apps.common_schemas import StatusResponse, ListResponse, ItemResponse
from auth.request_identity import platform_dev_mode, resolve_request_role

# ── Auth passthrough (shared with workbench) ──

def _require_auth(request: Request) -> str:
    """API-key auth or gated identity; never trust raw tenant headers alone."""
    api_key = os.getenv("AIPLAT_API_KEY", "")
    if api_key:
        h_key = request.headers.get("X-AIPLAT-API-KEY", "")
        if h_key != api_key:
            raise HTTPException(status_code=401, detail="Invalid API key")
        request.state.role = resolve_request_role(request) or "service"
        return h_key
    from api.rest.routes import _resolve_identity

    ident = _resolve_identity(request)
    tenant = str(ident.tenant_id or "").strip() or "dev-default"
    role = resolve_request_role(request)
    if not role:
        if platform_dev_mode():
            dev_user = os.getenv("AIPLAT_DEV_USER", "anonymous")
            admin_users = os.getenv("AIPLAT_ADMIN_USERS", "").split(",")
            dev_users = os.getenv("AIPLAT_DEVELOPER_USERS", "").split(",")
            if dev_user in admin_users:
                role = "admin"
            elif dev_user in dev_users:
                role = "developer"
            else:
                role = os.getenv("AIPLAT_DEFAULT_ROLE", "developer")
        else:
            role = "service"
    request.state.role = role
    return tenant

router = APIRouter(prefix="/finetune", tags=["finetune"], dependencies=[Depends(_require_auth)])

# ── Lazy singletons ──────────────────────────────────────────────────

_dataset_mgr: DatasetManager | None = None
_job_mgr: JobManager | None = None


def _get_dataset_mgr() -> DatasetManager:
    global _dataset_mgr
    if _dataset_mgr is None:
        _dataset_mgr = DatasetManager()
    return _dataset_mgr


def _get_job_mgr() -> JobManager:
    global _job_mgr
    if _job_mgr is None:
        _job_mgr = JobManager()
    return _job_mgr


# ── Datasets ──────────────────────────────────────────────────────────

@router.get("/datasets", response_model=DatasetListResponse)
async def list_datasets(limit: int = 100, offset: int = 0):
    """列出 datasets。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    return _get_dataset_mgr().list_all(limit=limit, offset=offset)


@router.post("/datasets", response_model=DatasetResponse)
async def create_dataset(req: DatasetCreateRequest):
    """创建 dataset。

    Args:
        req: req 参数。
    """
    out = _get_dataset_mgr().create(req)
    # 为什么：默认路径 — finetune dataset create 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(getattr(out, "id", None) or req.name or "finetune-ds")
        note_external_resume(
            sid,
            source="finetune.datasets.create",
            run_id=sid,
            extra={"name": str(req.name or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on finetune.datasets.create",
            exc_info=True,
        )
    return out


@router.get("/datasets/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(dataset_id: str):
    """获取 dataset。

    Args:
        dataset_id: dataset 标识。
    """
    ds = _get_dataset_mgr().get(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail=f"Dataset {dataset_id} not found")
    return ds


@router.put("/datasets/{dataset_id}", response_model=DatasetResponse)
async def update_dataset(dataset_id: str, req: DatasetUpdateRequest):
    """更新 dataset。

    Args:
        dataset_id: dataset 标识。
        req: req 参数。
    """
    updates = {}
    if req.name is not None:
        updates["name"] = req.name
    if req.description is not None:
        updates["description"] = req.description
    ds = _get_dataset_mgr().update(dataset_id, updates)
    if not ds:
        raise HTTPException(status_code=404, detail=f"Dataset {dataset_id} not found")
    # 为什么：默认路径 — finetune dataset update 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(dataset_id)
        note_external_resume(
            sid,
            source="finetune.datasets.update",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on finetune.datasets.update",
            exc_info=True,
        )
    return ds


@router.delete("/datasets/{dataset_id}", response_model=StatusResponse)
async def delete_dataset(dataset_id: str):
    """删除 dataset。

    Args:
        dataset_id: dataset 标识。
    """
    ok = _get_dataset_mgr().delete(dataset_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Dataset {dataset_id} not found")
    # 为什么：默认路径 — finetune dataset delete 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(dataset_id)
        note_external_resume(
            sid,
            source="finetune.datasets.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on finetune.datasets.delete",
            exc_info=True,
        )
    return {"status": "deleted", "id": dataset_id}


@router.post("/datasets/{dataset_id}/import", response_model=DatasetResponse)
async def import_dataset(dataset_id: str, req: DatasetImportRequest):
    """import_dataset。

    Args:
        dataset_id: dataset 标识。
        req: req 参数。
    """
    try:
        out = _get_dataset_mgr().import_jsonl(dataset_id, req.content)
        # 为什么：默认路径 — finetune dataset import 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(dataset_id)
            note_external_resume(
                sid,
                source="finetune.datasets.import",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on finetune.datasets.import",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/datasets/{dataset_id}/preview", response_model=DatasetPreviewResponse)
async def preview_dataset(dataset_id: str, limit: int = 100):
    """preview_dataset。

    Args:
        dataset_id: dataset 标识。
        limit: 返回条数上限。
    """
    try:
        return _get_dataset_mgr().preview(dataset_id, limit=limit)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── Jobs ─────────────────────────────────────────────────────────────

@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(limit: int = 100, offset: int = 0):
    """列出 jobs。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    return _get_job_mgr().list_all(limit=limit, offset=offset)


@router.post("/jobs", response_model=JobResponse)
async def create_job(req: JobCreateRequest):
    """创建 job。

    Args:
        req: req 参数。
    """
    try:
        out = _get_job_mgr().create(req)
        # 为什么：默认路径 — finetune job create 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(getattr(out, "id", None) or req.dataset_id or "finetune-job")
            note_external_resume(
                sid,
                source="finetune.jobs.create",
                run_id=sid,
                extra={"dataset_id": str(req.dataset_id or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on finetune.jobs.create",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    """获取 job。

    Args:
        job_id: job 标识。
    """
    job = _get_job_mgr().get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return job


@router.delete("/jobs/{job_id}", response_model=StatusResponse)
async def cancel_job(job_id: str):
    """cancel_job。

    Args:
        job_id: job 标识。
    """
    ok = _get_job_mgr().cancel(job_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found or already completed")
    # 为什么：默认路径 — finetune job cancel 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(job_id)
        note_external_resume(
            sid,
            source="finetune.jobs.cancel",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on finetune.jobs.cancel",
            exc_info=True,
        )
    return {"status": "cancelled", "id": job_id}


# ── Providers ────────────────────────────────────────────────────────

@router.get("/providers", response_model=ProviderListResponse)
async def list_providers():
    """列出 providers。
    """
    from core.apps.finetune.providers.deepseek import DeepSeekFineTuneProvider
    providers = []
    for prov_cls, name in [
        (DeepSeekFineTuneProvider, FineTuneProvider.DEEPSEEK),
        (_local_provider, FineTuneProvider.LOCAL),  # class/constructor, not instance
    ]:
        try:
            p = prov_cls()
            quota = p.check_quota()
            providers.append(ProviderInfo(
                name=name,
                display_name=p.display_name,
                available=p.available,
                quota_total=quota.get("total", 0),
                quota_used=quota.get("used", 0),
                supported_base_models=p.supported_base_models,
                estimated_cost_per_job=p.estimate_cost(100),
            ))
        except Exception as e:
            providers.append(ProviderInfo(
                name=name,
                display_name="本地 LoRA 微调 (MLX)" if name == FineTuneProvider.LOCAL else "DeepSeek",
                available=False,
                supported_base_models=[],
                estimated_cost_per_job="N/A",
            ))
    return ProviderListResponse(providers=providers)


# ── RL Training ──────────────────────────────────────────────────────────

@router.post("/train", response_model=TrainingJobResponse)
async def start_training(body: Dict[str, Any]) -> Dict[str, Any]:
    """Start an RL training job.

    Args:
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_rl_trainer
        base_model = body.get("base_model", "")
        dataset_id = body.get("dataset_id", "")
        if not base_model:
            raise HTTPException(status_code=400, detail="base_model is required")

        trainer = get_rl_trainer(base_model=base_model)
        run = await trainer.train(
            num_iterations=body.get("num_iterations", 1),
            episodes_per_iter=body.get("episodes_per_iter", 8),
        )
        out = {
            "status": run.status,
            "iterations": run.iterations,
            "episodes": run.total_episodes,
            "avg_reward": run.avg_reward,
            "avg_loss": getattr(run, "avg_loss", 0),
        }
        # 为什么：默认路径 — platform RL train 登记 Session（≠ core finetune.train）
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            rid = str(
                getattr(run, "run_id", None)
                or getattr(run, "job_id", None)
                or body.get("session_id")
                or ""
            )
            sid = str(
                body.get("session_id")
                or rid
                or f"rl-train-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="finetune.rl.train",
                run_id=rid,
                extra={
                    "base_model": str(base_model)[:80],
                    "status": str(run.status or ""),
                },
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on finetune.rl.train",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/train/{job_id}", response_model=TrainingJobResponse)
async def get_training_status(job_id: str) -> Dict[str, Any]:
    """Get RL training job status.

    Args:
        job_id: job 标识。
    """
    try:
        from core.api.core_facade import get_rl_trainer
        trainer = get_rl_trainer(base_model="")
        status = getattr(trainer, "_latest_run", None)
        if status:
            return {
                "job_id": job_id,
                "status": status.status if hasattr(status, 'status') else "running",
                "iterations": getattr(status, 'iterations', 0),
                "episodes": getattr(status, 'total_episodes', 0),
                "avg_reward": getattr(status, 'avg_reward', 0),
            }
        return {"job_id": job_id, "status": "unknown"}
    except Exception as e:
        return {"job_id": job_id, "status": "error", "error": str(e)[:200]}


# ── Knowledge Distillation ───────────────────────────────────────────────

@router.post("/distill", response_model=TrainingJobCreatedResponse)
async def start_distillation(body: Dict[str, Any]) -> Dict[str, Any]:
    """Start a knowledge distillation job (Teacher→Student).

    Args:
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_distillation_engine
        engine = get_distillation_engine()
        job_id = await engine.distill(
            teacher_model=body.get("teacher_model", ""),
            student_model=body.get("student_model", ""),
            dataset_id=body.get("dataset_id", ""),
            temperature=float(body.get("temperature", 2.0)),
            alpha=float(body.get("alpha", 0.5)),
            mode=body.get("mode", "lora"),
            epochs=int(body.get("epochs", 3)),
        )
        out = {"job_id": job_id, "status": "running"}
        # 为什么：默认路径 — finetune distill 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(body.get("session_id") or job_id)
            note_external_resume(
                sid,
                source="finetune.distill.start",
                run_id=str(job_id),
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on finetune.distill.start",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/distill/{job_id}", response_model=ItemResponse)  # dynamic delegate output, keep Dict
async def get_distillation_status(job_id: str) -> DistillJobResult:
    """Get knowledge distillation job status.

    Args:
        job_id: job 标识。
    """
    try:
        from core.api.core_facade import get_distillation_engine
        engine = get_distillation_engine()
        status = engine.get_status(job_id)
        if not status:
            raise HTTPException(status_code=404, detail="Job not found")
        return status
    except HTTPException:
        raise
    except Exception as e:
        return {"job_id": job_id, "status": "error", "error": str(e)[:200]}


@router.get("/distill", response_model=PaginatedResponse[dict])
async def list_distillation_jobs() -> Dict[str, Any]:
    """List all distillation jobs."""
    try:
        from core.api.core_facade import get_distillation_engine
        engine = get_distillation_engine()
        jobs = engine.list_jobs()
        return {"jobs": jobs, "total": len(jobs)}
    except Exception as e:
        return {"jobs": [], "total": 0, "error": str(e)[:200]}


# ── From-Scratch Training ────────────────────────────────────────────────

@router.post("/scratch", response_model=TrainingJobCreatedResponse)
async def start_scratch_training(body: Dict[str, Any]) -> Dict[str, Any]:
    """Start a from-scratch model training job (random initialization).

    Args:
        body: 请求体。
    """
    try:
        from core.api.core_facade import FullTrainingConfig
        from core.api.core_facade import get_full_training_engine
        engine = get_full_training_engine()
        config = FullTrainingConfig(
            model_architecture=body.get("model_architecture", "gpt2"),
            dataset_id=body.get("dataset_id", ""),
            output_model_name=body.get("output_model_name", ""),
            epochs=int(body.get("epochs", 3)),
            batch_size=int(body.get("batch_size", 4)),
            learning_rate=float(body.get("learning_rate", 5e-5)),
        )
        job_id = await engine.train_from_scratch(config)
        out = {"job_id": job_id, "status": "running"}
        # 为什么：默认路径 — finetune scratch train 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(body.get("session_id") or job_id)
            note_external_resume(
                sid,
                source="finetune.scratch.start",
                run_id=str(job_id),
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on finetune.scratch.start",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/scratch/{job_id}", response_model=ItemResponse)  # dynamic delegate output, keep Dict
async def get_scratch_status(job_id: str) -> ScratchJobResult:
    """Get from-scratch training job status.

    Args:
        job_id: job 标识。
    """
    try:
        from core.api.core_facade import get_full_training_engine
        engine = get_full_training_engine()
        status = engine.get_status(job_id)
        if not status:
            raise HTTPException(status_code=404, detail="Job not found")
        return status
    except HTTPException:
        raise
    except Exception as e:
        return {"job_id": job_id, "status": "error", "error": str(e)[:200]}


@router.get("/scratch", response_model=PaginatedResponse[dict])
async def list_scratch_jobs() -> Dict[str, Any]:
    """List all from-scratch training jobs."""
    try:
        from core.api.core_facade import get_full_training_engine
        engine = get_full_training_engine()
        jobs = engine.list_jobs()
        return {"jobs": jobs, "total": len(jobs)}
    except Exception as e:
        return {"jobs": [], "total": 0, "error": str(e)[:200]}


@router.get("/models", response_model=ModelListResponse)
async def list_registered_models() -> Dict[str, Any]:
    """List all registered models from infra ModelManager."""
    try:
        from aiPlat_infra.infra.management.model.manager import ModelManager
        mgr = ModelManager()
        models = await mgr.list_models()
        return {"models": [{
            "name": m.get("name", ""),
            "display_name": m.get("display_name", m.get("name", "")),
            "provider_name": m.get("provider_name", ""),
            "purpose": m.get("purpose", "chat"),
            "capability_score": m.get("capability_score", 0),
            "available": m.get("available", True),
        } for m in (models or [])], "total": len(models or [])}
    except Exception as e:
        return {"models": [], "total": 0, "error": str(e)[:200]}


def _local_provider():
    """Lazy load LocalFineTuneProvider class to avoid MLX import errors."""
    from core.apps.finetune.providers.local import LocalFineTuneProvider
    return LocalFineTuneProvider
