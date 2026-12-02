"""Ontology Editor — Scoring Models API endpoints (v2.7)."""
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Query, Request

# 为什么：走 apps.common_schemas，避免 `from api.*` 环依赖
from apps.common_schemas import StatusResponse
from auth.request_identity import resolve_request_tenant

router = APIRouter(tags=["ontology-editor-scoring"])


@router.get("/domains/{domain_id}/scoring-models", response_model=StatusResponse)
async def list_scoring_models(domain_id: str, request: Request):
    """List all scoring models for a domain.

    Args:
        domain_id: domain 标识。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import get_ontology_domain_schema, load_models

        schema = get_ontology_domain_schema(domain_id)
        models = load_models(schema)
        return {
            "domain_id": domain_id,
            "tenant_id": tenant_id,
            "models": [
                {
                    "name": m.name,
                    "label": m.label,
                    "binds_to": m.binds_to,
                    "rule_count": len(m.rules),
                }
                for m in models
            ],
            "total": len(models),
        }
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/domains/{domain_id}/scoring-models/{model_name}/evaluate", response_model=StatusResponse)
async def evaluate_entity(
    domain_id: str,
    model_name: str,
    request: Request,
    entity: str = Query(""),
):
    """Evaluate a single entity against a scoring model.

    Args:
        domain_id: domain 标识。
        model_name: model_name 参数。
        request: FastAPI Request；身份租户（N09 K18）。
        entity: entity 参数。
    """
    if not entity:
        raise HTTPException(status_code=400, detail="entity query parameter required")
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import get_ontology_domain_schema, evaluate, load_models

        schema = get_ontology_domain_schema(domain_id)
        models = {m.name: m for m in load_models(schema)}
        model = models.get(model_name)
        if not model:
            raise HTTPException(status_code=404, detail=f"Scoring model not found: {model_name}")
        # 为什么：N09 K18 — scoring 评估须加载租户 GraphIndex
        result = evaluate(entity, model, domain_id, tenant_id=tenant_id)
        return {
            "domain_id": domain_id,
            "tenant_id": tenant_id,
            "model": model_name,
            "entity": entity,
            "total_score": result.total_score,
            "level": result.level,
            "action": result.action,
            "rule_scores": result.rule_scores,
            "details": result.details,
        }
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/domains/{domain_id}/scoring-models/{model_name}/evaluate-batch",
    response_model=StatusResponse,
)
async def evaluate_batch(domain_id: str, model_name: str, data: Dict[str, Any], request: Request):
    """Batch evaluate all entities of a class against a scoring model.

    Args:
        domain_id: domain 标识。
        model_name: model_name 参数。
        data: data 参数。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        class_name = data.get("class_name", "")
        if not class_name:
            raise HTTPException(status_code=400, detail="class_name is required")
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import get_ontology_domain_schema, evaluate_batch, load_models

        schema = get_ontology_domain_schema(domain_id)
        models = {m.name: m for m in load_models(schema)}
        model = models.get(model_name)
        if not model:
            raise HTTPException(status_code=404, detail=f"Scoring model not found: {model_name}")
        results = evaluate_batch(class_name, model, domain_id, tenant_id=tenant_id)
        out = {
            "domain_id": domain_id,
            "tenant_id": tenant_id,
            "model": model_name,
            "class": class_name,
            "results": [
                {
                    "entity": r.entity_name,
                    "score": r.total_score,
                    "level": r.level,
                    "action": r.action,
                }
                for r in results
            ],
            "total_evaluated": len(results),
        }
        # 为什么：默认路径 — ontology scoring batch evaluate 登记 Session
        try:
            import logging
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                data.get("session_id")
                or f"ont-score-{domain_id}-{_uuid.uuid4().hex[:10]}"
            )
            note_external_resume(
                sid,
                source="ontology_editor.scoring.evaluate_batch",
                run_id=str(data.get("run_id") or ""),
                extra={
                    "domain_id": str(domain_id),
                    "model": str(model_name),
                    "class_name": str(class_name),
                },
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.scoring.evaluate_batch",
                exc_info=True,
            )
        return out
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/domains/{domain_id}/scoring-models/{model_name}/alerts", response_model=StatusResponse)
async def get_alerts(domain_id: str, model_name: str, request: Request):
    """Get all high/medium level alerts for a scoring model.

    Args:
        domain_id: domain 标识。
        model_name: model_name 参数。
        request: FastAPI Request；身份租户（N09 K18）。
    """
    try:
        tenant_id = resolve_request_tenant(request)
        from core.api.core_facade import get_ontology_domain_schema, get_alerts, load_models

        schema = get_ontology_domain_schema(domain_id)
        models = {m.name: m for m in load_models(schema)}
        model = models.get(model_name)
        if not model:
            raise HTTPException(status_code=404, detail=f"Scoring model not found: {model_name}")
        alerts = get_alerts(model, domain_id, tenant_id=tenant_id)
        return {
            "domain_id": domain_id,
            "tenant_id": tenant_id,
            "model": model_name,
            "alerts": [
                {
                    "entity": r.entity_name,
                    "score": r.total_score,
                    "level": r.level,
                    "action": r.action,
                }
                for r in alerts
            ],
            "total": len(alerts),
        }
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
