"""Ontology Editor — Domain CRUD endpoints.

Routes:
  GET    /domains                  — list all ontology domains
  GET    /domains/{id}/schema      — get domain schema as JSON
  POST   /domains                  — create empty domain
  PUT    /domains/{id}             — update domain metadata
  DELETE /domains/{id}             — delete domain
  POST   /domains/{id}/classes     — upsert a class definition
  DELETE /domains/{id}/classes/{name} — delete a class
  GET    /domains/{id}/rule-versions — list rule version snapshots
  POST   /domains/{id}/rule-versions/{vid}/rollback — restore snapshot
  POST   /domains/{id}/publish     — write YAML + invalidate caches
"""
from fastapi import APIRouter, HTTPException, Request
from typing import Any, Dict, List

# 为什么：走 apps.common_schemas，避免 `from api.*` 触发 api/__init__→routes→本模块环依赖
from apps.common_schemas import StatusResponse
from auth.request_identity import resolve_request_tenant

router = APIRouter(tags=["ontology-editor"])


def _live_yaml_or_500(exc: Exception, fallback: str) -> HTTPException:
    from core.api.core_facade import LiveYamlDirectWriteDenied

    if isinstance(exc, LiveYamlDirectWriteDenied):
        return HTTPException(
            status_code=409,
            detail={"reason": "live_yaml_requires_approved_proposal", "message": str(exc)},
        )
    return HTTPException(status_code=500, detail=f"{fallback}: {exc}")


@router.get("/domains", response_model=StatusResponse)
async def list_domains():
    u"""List all ontology domains with class/property/rule counts."""
    try:
        from core.api.core_facade import list_ontology_domains
        domains = list_ontology_domains()
        return {"domains": domains, "total": len(domains)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list domains: {e}")


@router.get("/domains/{domain_id}/schema", response_model=StatusResponse)
async def get_domain_schema(domain_id: str):
    """Get full domain schema as JSON (classes, properties, rules).

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import get_ontology_domain_schema
        schema = get_ontology_domain_schema(domain_id)
        return {"domain_id": domain_id, "schema": schema}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load domain schema: {e}")


@router.post("/domains", response_model=StatusResponse)
async def create_domain(data: Dict[str, Any]):
    """Create a new empty ontology domain YAML.

    Args:
        data: data 参数。
    """
    try:
        from core.api.core_facade import create_ontology_domain
        domain_id = data.get("id") or data.get("domain_id", "")
        name = data.get("name", "")
        if not domain_id or not name:
            raise HTTPException(status_code=400, detail="id and name are required")
        result = create_ontology_domain(
            domain_id=domain_id,
            name=name,
            namespace=data.get("namespace", ""),
            description=data.get("description", ""),
            version=data.get("version", "1.0.0"),
        )
        # 为什么：默认路径 — ontology domain create 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.domain.create",
                run_id=sid,
                extra={"name": str(name or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.domain.create",
                exc_info=True,
            )
        return result
    except FileExistsError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise _live_yaml_or_500(e, "Failed to create domain")


@router.put("/domains/{domain_id}", response_model=StatusResponse)
async def update_domain_meta(domain_id: str, data: Dict[str, Any], request: Request):
    """Update domain metadata (name, description, version, namespace).

    Args:
        domain_id: domain 标识。
        data: data 参数。
        request: FastAPI Request（经身份解析取 tenant）。
    """
    try:
        from core.api.core_facade import update_ontology_domain_meta
        # 为什么：N09 K10 — domain meta 变更后按租户清 GraphIndex 缓存
        tenant_id = resolve_request_tenant(request)
        result = update_ontology_domain_meta(
            domain_id=domain_id,
            name=data.get("name", ""),
            description=data.get("description", ""),
            version=data.get("version", ""),
            namespace=data.get("namespace", ""),
            tenant_id=tenant_id,
        )
        # 为什么：默认路径 — ontology domain meta update 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.domain.update",
                run_id=sid,
                extra={"tenant_id": str(tenant_id or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.domain.update",
                exc_info=True,
            )
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise _live_yaml_or_500(e, "Failed to update domain")


@router.delete("/domains/{domain_id}", response_model=StatusResponse)
async def delete_domain(domain_id: str):
    """Delete an ontology domain YAML and remove from registry.

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import delete_ontology_domain
        result = delete_ontology_domain(domain_id)
        # 为什么：默认路径 — ontology domain delete 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.domain.delete",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.domain.delete",
                exc_info=True,
            )
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise _live_yaml_or_500(e, "Failed to delete domain")


@router.post("/domains/{domain_id}/classes", response_model=StatusResponse)
async def upsert_class(domain_id: str, data: Dict[str, Any], request: Request):
    """Create or update a class definition within a domain.

    Args:
        domain_id: domain 标识。
        data: data 参数。
        request: FastAPI Request（经身份解析取 tenant）。
    """
    try:
        from core.api.core_facade import upsert_ontology_class
        class_name = data.get("class_name") or data.get("name", "")
        class_data = data.get("class_data") or data.get("data", {})
        if not class_name:
            raise HTTPException(status_code=400, detail="class_name is required")
        if not class_data:
            class_data = {k: v for k, v in data.items()
                          if k not in ("class_name", "name")}
        # 为什么：N09 K9 — class CRUD 后清租户 GraphIndex 缓存
        tenant_id = resolve_request_tenant(request)
        result = upsert_ontology_class(
            domain_id, class_name, class_data, tenant_id=tenant_id
        )
        # 为什么：默认路径 — ontology class upsert 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.class.upsert",
                run_id=str(class_name or sid),
                extra={"tenant_id": str(tenant_id or ""), "class_name": class_name},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.class.upsert",
                exc_info=True,
            )
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise _live_yaml_or_500(e, "Failed to upsert class")


@router.delete("/domains/{domain_id}/classes/{class_name}", response_model=StatusResponse)
async def delete_class(domain_id: str, class_name: str, request: Request):
    """Remove a class via proposal apply (F2: no direct live YAML write).

    Args:
        domain_id: domain 标识。
        class_name: class_name 参数。
        request: FastAPI Request（经身份解析取 tenant）。
    """
    try:
        from core.api.core_facade import delete_ontology_class_async
        from urllib.parse import unquote

        name = unquote(class_name)
        # 为什么：N09 K9 — class 删除后清租户 GraphIndex 缓存
        tenant_id = resolve_request_tenant(request)
        result = await delete_ontology_class_async(
            domain_id, name, tenant_id=tenant_id
        )
        # 为什么：默认路径 — ontology class delete 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.class.delete",
                run_id=str(name or sid),
                extra={"tenant_id": str(tenant_id or ""), "class_name": name},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.class.delete",
                exc_info=True,
            )
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Class or domain not found")
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e)[:300])
    except Exception as e:
        raise _live_yaml_or_500(e, "Failed to delete class")


@router.get("/domains/{domain_id}/rule-versions", response_model=StatusResponse)
async def list_rule_versions(domain_id: str, request: Request):
    """List saved rule version snapshots for a domain.

    Args:
        domain_id: domain 标识。
        request: FastAPI Request（经身份解析取 tenant）。
    """
    try:
        from core.api.core_facade import list_rule_versions
        # 为什么：N09 K8 — snapshot 按租户分库；HTTP 须注入解析后的 tenant
        tenant_id = resolve_request_tenant(request)
        versions = list_rule_versions(domain_id, tenant_id=tenant_id)
        return {
            "domain_id": domain_id,
            "tenant_id": tenant_id,
            "versions": versions,
            "total": len(versions),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list rule versions: {e}")


@router.post(
    "/domains/{domain_id}/rule-versions/{version_id}/rollback",
    response_model=StatusResponse,
)
async def rollback_rule_version(domain_id: str, version_id: str, request: Request):
    """Restore GraphIndex snapshot for a prior rule version.

    Args:
        domain_id: domain 标识。
        version_id: snapshot 版本 id。
        request: FastAPI Request（经身份解析取 tenant）。
    """
    try:
        from core.api.core_facade import note_external_resume, rollback_rule_version as _rollback
        # 为什么：N09 K9 — rollback 必须命中租户分库，禁止省略 tenant
        tenant_id = resolve_request_tenant(request)
        out = _rollback(domain_id, version_id, tenant_id=tenant_id)
        # 为什么：默认路径 — rule version rollback 登记 Session
        try:
            import logging

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.rule.rollback",
                run_id=sid,
                extra={"version_id": str(version_id), "tenant_id": str(tenant_id or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.rule.rollback",
                exc_info=True,
            )
        return out
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to rollback: {e}")


@router.post("/domains/{domain_id}/rules/generate-from-description", response_model=StatusResponse)
async def generate_rule_from_description(domain_id: str, data: Dict[str, Any]):
    """NL→Rule: LLM generates inference rule draft from natural language description.

    Args:
        domain_id: domain 标识。
        data: data 参数。
    """
    try:
        from core.api.core_facade import get_ontology_domain_schema, best_model_for_purpose, resolve_prompt
        import json as _json

        description = data.get("description", "")
        if not description:
            raise HTTPException(status_code=400, detail="description is required")

        schema = get_ontology_domain_schema(domain_id)
        domain_context = schema.get("name", domain_id)
        existing_relations = ", ".join(
            p.get("name", "") for p in schema.get("object_properties", [])[:10]
        )

        prompt = resolve_prompt(
            "nl-to-inference-rule",
            domain_context=domain_context,
            existing_relations=existing_relations,
            description=description,
        )

        model = best_model_for_purpose("code_gen")
        response = await model.agenerate(prompt)
        text = getattr(response, "content", str(response))
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:]) if lines[0].startswith("```") else text
            if text.endswith("```"):
                text = text[:-3].strip()

        suggestion = _json.loads(text)
        # NL→Rule generates a candidate, NOT directly into YAML
        # User must review and approve before publish
        suggestion["_status"] = "candidate"
        suggestion["_requires_review"] = True

        # 为什么：默认路径 — NL→rule generate 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.rule.generate",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.rule.generate",
                exc_info=True,
            )
        return {"domain_id": domain_id, "suggestion": suggestion}
    except _json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="LLM returned invalid JSON")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")


@router.post("/domains/{domain_id}/rules/audit", response_model=StatusResponse)
async def audit_rules(domain_id: str):
    """Audit inference rules for conflicts, unreachable premises, missing transitions.

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import get_ontology_domain_schema
        from core.api.core_facade import audit_rules as _audit_rules

        schema = get_ontology_domain_schema(domain_id)
        result = _audit_rules(schema)
        out = {"domain_id": domain_id, **result}
        # 为什么：默认路径 — ontology rules audit 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.rules.audit",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.rules.audit",
                exc_info=True,
            )
        return out
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Audit failed: {e}")


@router.post("/domains/{domain_id}/publish", response_model=StatusResponse)
async def publish_domain(domain_id: str, request: Request):
    """Validate and publish domain YAML — snapshot + cache invalidation.

    Args:
        domain_id: domain 标识。
        request: FastAPI Request（经身份解析取 tenant）。
    """
    try:
        from core.api.core_facade import publish_ontology_domain, note_external_resume
        # 为什么：N09 K8 — publish snapshot 写入租户分库，禁止省略 tenant
        tenant_id = resolve_request_tenant(request)
        result = publish_ontology_domain(domain_id, tenant_id=tenant_id)
        # 为什么：默认路径 — ontology domain publish 登记 Session
        try:
            import logging

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.domain.publish",
                run_id=sid,
                extra={"tenant_id": str(tenant_id or "")},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.domain.publish",
                exc_info=True,
            )
        return result
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to publish domain: {e}")


@router.post("/domains/{domain_id}/generate-from-description", response_model=StatusResponse)
async def generate_from_description(domain_id: str, data: Dict[str, Any]):
    """NL→YAML: LLM generates ontology class draft from natural language description.

    Args:
        domain_id: domain 标识。
        data: data 参数。
    """
    try:
        from core.api.core_facade import get_ontology_domain_schema, best_model_for_purpose, resolve_prompt

        description = data.get("description", "")
        target_class = data.get("target_class_name", "")
        if not description:
            raise HTTPException(status_code=400, detail="description is required")

        schema = get_ontology_domain_schema(domain_id)
        domain_context = schema.get("name", domain_id)
        existing_classes = ", ".join(list(schema.get("classes", {}).keys())[:10])

        prompt = resolve_prompt(
            "nl-to-ontology-class",
            domain_context=domain_context,
            existing_classes=existing_classes,
            description=description,
            target_class=target_class or "(auto)",
        )

        model = best_model_for_purpose("code_gen")
        response = await model.agenerate(prompt)
        text = getattr(response, "content", str(response))

        import json as _json
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:]) if lines[0].startswith("```") else text
            if text.endswith("```"):
                text = text[:-3].strip()
        suggestion = _json.loads(text)

        # 为什么：默认路径 — NL→ontology class generate 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="ontology_editor.domain.generate",
                run_id=sid,
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on ontology_editor.domain.generate",
                exc_info=True,
            )
        return {"domain_id": domain_id, "suggestion": suggestion}
    except _json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="LLM returned invalid JSON")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Domain not found: {domain_id}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")
