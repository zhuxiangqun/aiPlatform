"""
Action execution REST API — list available actions and execute them.

Mounted at: /api/platform/apps/fde/actions
"""
from __future__ import annotations

from core.api.core_facade import DomainRouter

from apps.fde.api.graph_tenant import fde_graph_domain, fde_graph_tenant
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Header, HTTPException, Query, Request

router = APIRouter(tags=["fde-actions"])

logger = logging.getLogger(__name__)


def _note_graph_entity_created(out: Dict[str, Any]) -> None:
    """默认路径：graph entity create 成功后登记 Session（吞异常）。"""
    try:
        from core.api.core_facade import note_external_resume

        sid = str(out.get("entity_id") or out.get("domain_id") or "graph-entity")
        note_external_resume(
            sid,
            source="fde.graph.entities.create",
            run_id=sid,
            extra={
                "domain_id": str(out.get("domain_id") or ""),
                "scenario": str(out.get("scenario") or ""),
            },
        )
    except Exception:
        logger.debug(
            "note_external_resume failed on fde.graph.entities.create",
            exc_info=True,
        )


def _parse_scopes(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    return [p.strip() for p in str(raw).replace(";", ",").split(",") if p.strip()]


def _resolve_role_from_request(
    request: Optional[Request],
    *,
    explicit_role: str = "",
    header_role: Optional[str] = None,
    scopes_header: Optional[str] = None,
) -> str:
    from auth.request_identity import header_identity_allowed, resolve_request_role
    from core.api.core_facade import resolve_abox_actor_role

    scopes = _parse_scopes(scopes_header)
    if request is None:
        return resolve_abox_actor_role(
            explicit_role="",
            header_role="",
            scopes=scopes,
        )
    if not scopes:
        scopes = _parse_scopes(request.headers.get("X-AIPLAT-SCOPES"))
    trusted = resolve_request_role(request)
    # Query/Header role claims are spoofable unless identity trust is on.
    if header_identity_allowed(request.headers.get("X-AIPLAT-IDENTITY-SECRET")):
        return resolve_abox_actor_role(
            explicit_role=explicit_role or "",
            header_role=trusted or (header_role or ""),
            scopes=scopes,
        )
    return resolve_abox_actor_role(
        explicit_role="",
        header_role=trusted,
        scopes=scopes,
    )


def _safe_contract(contract) -> Dict[str, Any]:
    """Extract frontend-safe fields from ActionContractModel (no handler paths)."""
    ns = getattr(contract, "action_namespace", "") or ""
    return {
        "action_id": contract.action_id,
        "label": contract.label,
        "description": contract.description,
        "category": contract.category.value,
        "scope": contract.scope.value,
        "domain_id": contract.domain_id,
        "target_class": contract.target_class,
        "required_state": contract.required_state,
        "forbidden_states": contract.forbidden_states,
        "effect_semantics": contract.effect_semantics,
        "compensation": contract.compensation,
        "risk_level": contract.risk_level.value,
        "require_approval": contract.require_approval,
        "input_schema": contract.input_schema,
        "action_namespace": ns,
        "action_kind": (
            "customer" if ns == "customer_action"
            else "platform" if ns == "platform_action"
            else "legacy"
        ),
        "aliases": list(getattr(contract, "aliases", None) or []),
    }


@router.get("/actions")
async def list_actions(
    class_name: str = Query("", description="Entity class to filter actions for", alias="class"),
    state: str = Query("", description="Entity state to filter actions for"),
    domain: str = Query("", description="Domain ID"),
    role: str = Query("", description="Caller's role (optional)"),
    include_cross_domain: bool = Query(False, description="Include cross-domain actions"),
):
    """List actions available for a given entity class + state.

    Args:
        class_name: class_name 参数。
        state: state 参数。
        domain: domain 参数。
        role: role 参数。
        include_cross_domain: include_cross_domain 参数。
    """
    try:
        from core.api.core_facade import get_action_registry
        reg = get_action_registry()
        actions = reg.list_for_class(
            domain_id=domain or fde_graph_domain(),
            class_name=class_name,
            state=state,
            role=role,
            include_cross_domain=include_cross_domain,
        )
        return {"actions": [_safe_contract(a) for a in actions], "count": len(actions)}
    except Exception as e:
        logger.error("Failed to list actions: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/graph/entities")
async def list_graph_entities(
    request: Request,
    domain: str = Query(..., description="Domain ID"),
    class_name: str = Query("", alias="class", description="Entity class label"),
    limit: int = Query(50, ge=1, le=200),
    actor_role: str = Query("", description="Optional role for ABox ACL filter/redact"),
    x_aiplat_actor_role: Optional[str] = Header(None, alias="X-AIPLAT-ACTOR-ROLE"),
    x_aiplat_scopes: Optional[str] = Header(None, alias="X-AIPLAT-SCOPES"),
):
    """List GraphIndex entities (for AcceptTab picker / live state).

    Args:
        request: FastAPI Request。
        domain: domain 参数。
        class_name: class_name 参数。
        limit: 返回条数上限。
        actor_role: actor_role 参数。
        x_aiplat_actor_role: x_aiplat_actor_role 参数。
        x_aiplat_scopes: x_aiplat_scopes 参数。
    """
    try:
        from core.api.core_facade import GraphIndex, check_graph_entity_acl, redact_graph_entity_fields

        role = _resolve_role_from_request(
            request,
            explicit_role=actor_role,
            header_role=x_aiplat_actor_role,
            scopes_header=x_aiplat_scopes,
        )
        g = GraphIndex.load(domain, tenant_id=fde_graph_tenant())
        nodes = g.get_entities_by_class(class_name) if class_name else list(g._nodes.values())
        out = []
        for n in nodes:
            if role and not check_graph_entity_acl(domain, n.entity_id, role, "read"):
                continue
            meta = dict(n.metadata or {})
            row = {
                "entity_id": n.entity_id,
                "name": n.entity_name,
                "class": n.class_name,
                "state": meta.get("state") or meta.get("status") or "",
                "metadata": meta,
            }
            if role:
                row = redact_graph_entity_fields(domain, n.entity_id, row, role)
                meta2 = row.get("metadata") if isinstance(row.get("metadata"), dict) else meta
                row["state"] = meta2.get("state") or meta2.get("status") or row.get("state") or ""
            out.append(row)
            if len(out) >= limit:
                break
        return {"domain": domain, "entities": out, "count": len(out), "actor_role": role or None}
    except Exception as e:
        logger.error("list_graph_entities failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/graph/entities")
async def create_graph_entity(body: Dict[str, Any]):
    """Create a demo ABox entity in GraphIndex.

    Args:
        body: 请求体。
    """
    scenario = str(body.get("scenario") or "").strip()
    profile = str(body.get("profile") or "").strip().lower()
    if scenario in ("it-ops-alert", "it-ops-alert-complex") or (
        scenario == "" and profile in ("minimal", "complex") and body.get("domain_id") == DomainRouter.it_ops_domain()
    ):
        domain_id = DomainRouter.it_ops_domain()
        if scenario == "it-ops-alert-complex" or profile == "complex":
            seed_profile = "complex"
            scenario_out = "it-ops-alert-complex"
        else:
            seed_profile = "minimal"
            scenario_out = "it-ops-alert"
        state = str(body.get("state") or "open")
        name = str(body.get("name") or (
            "积分系统告警洪水（教学复杂）" if seed_profile == "complex" else "积分系统告警洪水（演示）"
        ))
        entity_id = str(body.get("entity_id") or "").strip()
        if not entity_id:
            import time
            entity_id = f"ALT-DEMO-{int(time.time()) % 100000:05d}"
        try:
            from core.api.core_facade import GraphIndex
            from core.apps.fde.service.it_ops_demo_seed import (
                ensure_it_ops_fault_ontology,
                seed_it_ops_demo_graph,
            )

            # Path C needs fault-diagnosis it-ops.yaml (not knowledge「基础设施」版)
            ensure_it_ops_fault_ontology()
            GraphIndex._loaded_instances.clear()
            g = GraphIndex.load(domain_id, tenant_id=fde_graph_tenant())
            meta = seed_it_ops_demo_graph(
                g,
                profile=seed_profile,
                primary_alert_id=entity_id,
                primary_alert_name=name,
                primary_state=state,
                source_doc_id="ui-demo",
                ensure_ontology=False,  # already ensured above
            )
            g.save()
            out = {
                "status": "created",
                "domain_id": domain_id,
                "entity_id": entity_id,
                "class": "告警",
                "state": state,
                "scenario": scenario_out,
                "profile": meta["profile"],
                "topology": meta["topology"],
                "alerts": meta.get("alerts", [entity_id]),
                "default_root": meta["default_root"],
                "ontology_ensure": meta.get("ontology_ensure") or {"action": "pre_ensured"},
            }
            _note_graph_entity_created(out)
            return out
        except Exception as e:
            logger.error("create_graph_entity it-ops demo failed: %s", e, exc_info=True)
            raise HTTPException(status_code=500, detail=str(e)[:300])

    if scenario in ("data-gov-assets", "data-gov-b4"):
        domain_id = DomainRouter.data_gov_domain()
        try:
            from core.api.core_facade import GraphIndex
            from core.apps.fde.service.data_gov_demo_seed import (
                ensure_data_gov_ontology,
                seed_data_gov_demo_graph,
            )

            ensure_data_gov_ontology()
            GraphIndex._loaded_instances.clear()
            g = GraphIndex.load(domain_id, tenant_id=fde_graph_tenant())
            meta = seed_data_gov_demo_graph(g, ensure_ontology=False, seed_acl=True)
            g.save()
            out = {
                "status": "created",
                "domain_id": domain_id,
                "entity_id": meta.get("primary_asset_id"),
                "class": "数据资产",
                "state": "meta_ready",
                "scenario": "data-gov-assets",
                "profile": meta.get("profile"),
                "topology": meta.get("topology"),
                "ghost_id": meta.get("ghost_id"),
                "catalog_id": meta.get("catalog_id"),
                "acl_seeded": meta.get("acl_seeded"),
                "ontology_ensure": meta.get("ontology_ensure"),
            }
            _note_graph_entity_created(out)
            return out
        except Exception as e:
            logger.error("create_graph_entity data-gov demo failed: %s", e, exc_info=True)
            raise HTTPException(status_code=500, detail=str(e)[:300])

    domain_id = str(body.get("domain_id") or "lock-service")
    class_name = str(body.get("class_name") or "安装工单")
    state = str(body.get("state") or "pending")
    name = str(body.get("name") or "演示安装工单")
    with_tech = bool(body.get("with_technician", True))
    entity_id = str(body.get("entity_id") or "").strip()
    if not entity_id:
        import time
        entity_id = f"IO-DEMO-{int(time.time()) % 100000:05d}"

    try:
        from core.api.core_facade import GraphIndex
        GraphIndex._loaded_instances.clear()
        g = GraphIndex.load(domain_id, tenant_id=fde_graph_tenant())
        tech_id = str(body.get("technician_id") or "TECH-DEMO-001")
        if with_tech:
            g.add_entity(tech_id, "演示安装师傅", "安装师傅", source_doc_id="ui-demo")
        g.add_entity(entity_id, name, class_name, source_doc_id="ui-demo")
        g.add_entity_property(entity_id, "state", state)
        g.add_entity_property(entity_id, "status", state)
        g.save()
        out = {
            "status": "created",
            "domain_id": domain_id,
            "entity_id": entity_id,
            "class": class_name,
            "state": state,
            "technician_id": tech_id if with_tech else None,
        }
        _note_graph_entity_created(out)
        return out
    except Exception as e:
        logger.error("create_graph_entity failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/graph/import")
async def import_graph_payload(body: Dict[str, Any]):
    """Path B: import monitor/JSON/table ABox into GraphIndex (it-ops / connector domains).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.it_ops_domain()).strip() or DomainRouter.it_ops_domain()
    source_type = str(body.get("source_type") or "").strip().lower()
    try:
        from core.api.core_facade import GraphIndex
        from core.apps.fde.service.abox_connector import (
            ensure_connector_config,
            import_abox_payload,
            import_table_map_payload,
            load_connector_config,
        )

        # ── table / CSV Path B ──
        if source_type == "table_map":
            if domain_id == DomainRouter.it_ops_domain():
                from core.apps.fde.service.it_ops_demo_seed import ensure_it_ops_fault_ontology

                ensure_it_ops_fault_ontology()
            else:
                ensure_connector_config(domain_id)
            GraphIndex._loaded_instances.clear()
            g = GraphIndex.load(domain_id, tenant_id=fde_graph_tenant())
            rows = body.get("rows") if isinstance(body.get("rows"), list) else None
            relation_rows = (
                body.get("relation_rows")
                if isinstance(body.get("relation_rows"), list)
                else None
            )
            meta = import_table_map_payload(
                g,
                domain_id=domain_id,
                rows=rows,
                csv_text=str(body.get("csv_text") or "") or None,
                relation_rows=relation_rows,
                use_sample=bool(body.get("use_sample")),
                source_doc_id=str(body.get("source") or "table-map"),
            )
            g.save()
            out = {
                "status": "imported",
                "domain_id": domain_id,
                "path": "B",
                "source_type": "table_map",
                **meta,
            }
            # 为什么：默认路径 — graph import 登记 Session
            try:
                from core.api.core_facade import note_external_resume

                sid = str(body.get("session_id") or domain_id)
                note_external_resume(
                    sid,
                    source="fde.graph.import",
                    run_id=sid,
                    extra={"domain_id": domain_id, "source_type": "table_map"},
                )
            except Exception:
                logger.debug(
                    "note_external_resume failed on fde.graph.import",
                    exc_info=True,
                )
            return out

        payload = body.get("payload")
        if not isinstance(payload, dict) or not payload:
            if body.get("use_sample") and domain_id == DomainRouter.it_ops_domain():
                from core.apps.fde.service.it_ops_demo_seed import load_it_ops_import_sample

                payload = load_it_ops_import_sample()
            else:
                raise HTTPException(
                    status_code=400,
                    detail="payload object required (or use_sample=true for it-ops)",
                )

        if domain_id == DomainRouter.it_ops_domain():
            from core.apps.fde.service.it_ops_demo_seed import (
                ensure_it_ops_fault_ontology,
                import_it_ops_alert_payload,
            )

            ensure_it_ops_fault_ontology()
            GraphIndex._loaded_instances.clear()
            g = GraphIndex.load(domain_id, tenant_id=fde_graph_tenant())
            meta = import_it_ops_alert_payload(
                g,
                payload,
                source_doc_id=str(payload.get("source") or "monitor-import"),
                ensure_ontology=False,
            )
        else:
            ensure_connector_config(domain_id)
            cfg = load_connector_config(domain_id)
            allow_cls = set(cfg.get("allowed_classes") or [])
            if not allow_cls:
                raise HTTPException(
                    status_code=400,
                    detail=f"domain {domain_id} has empty allowed_classes in connector.json",
                )
            GraphIndex._loaded_instances.clear()
            g = GraphIndex.load(domain_id, tenant_id=fde_graph_tenant())
            meta = import_abox_payload(
                g,
                payload,
                allowed_classes=allow_cls,
                allowed_relations=set(cfg.get("allowed_relations") or []),
                source_doc_id=str(payload.get("source") or "monitor-import"),
                primary_class=str(cfg.get("primary_class") or ""),
            )
        g.save()
        out = {
            "status": "imported",
            "domain_id": domain_id,
            "path": "B",
            **meta,
        }
        # 为什么：默认路径 — graph import 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(body.get("session_id") or domain_id)
            note_external_resume(
                sid,
                source="fde.graph.import",
                run_id=sid,
                extra={"domain_id": domain_id, "source_type": source_type or "abox"},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.import",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        logger.error("import_graph_payload failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/ontology/pillars/{domain_id}")
async def ontology_pillars(domain_id: str):
    """Read-only data / logic / action three-pillar view for a domain.

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.apps.fde.service.ontology_pillars import get_ontology_pillars

        return get_ontology_pillars(domain_id)
    except Exception as e:
        logger.error("ontology_pillars failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/code-suggestions")
async def ontology_code_suggestions(body: Dict[str, Any]):
    """Code/doc → proposal drafts only (never auto-apply).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.it_ops_domain()).strip() or DomainRouter.it_ops_domain()
    try:
        from core.apps.fde.service.ontology_code_suggestions import (
            suggest_classes_from_snippets_async,
        )

        snippets = body.get("snippets") if isinstance(body.get("snippets"), list) else None
        file_paths = body.get("file_paths") if isinstance(body.get("file_paths"), list) else None
        enqueue = bool(body.get("enqueue", True))
        out = await suggest_classes_from_snippets_async(
            domain_id,
            snippets=snippets,
            file_paths=file_paths,
            author=str(body.get("author") or "code-suggest"),
            enqueue=enqueue,
        )
        # 为什么：默认路径 — ontology code suggestions 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.code_suggestions",
                run_id=sid,
                extra={"enqueue": bool(enqueue)},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.code_suggestions",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_code_suggestions failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/schema-suggestions")
async def ontology_schema_suggestions(body: Dict[str, Any]):
    """Table/CSV headers → Path A proposal draft only (never auto-apply, never write graph).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.it_ops_domain()).strip() or DomainRouter.it_ops_domain()
    try:
        from core.api.core_facade import suggest_ontology_from_table_schema

        columns = body.get("columns") if isinstance(body.get("columns"), list) else None
        sample_rows = body.get("sample_rows") if isinstance(body.get("sample_rows"), list) else None
        result = await suggest_ontology_from_table_schema(
            domain_id,
            table_name=str(body.get("table_name") or body.get("table") or ""),
            columns=columns,
            csv_text=str(body.get("csv_text") or body.get("csv") or ""),
            sample_rows=sample_rows,
            author=str(body.get("author") or "schema-suggest"),
            enqueue=bool(body.get("enqueue", True)),
        )
        result["auto_apply"] = False
        result["writes_graph"] = False
        # 为什么：默认路径 — ontology schema suggestions 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.schema_suggestions",
                run_id=sid,
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.schema_suggestions",
                exc_info=True,
            )
        return result
    except Exception as e:
        logger.error("ontology_schema_suggestions failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/ontology/governance-loop")
async def ontology_governance_loop():
    """Read-only 8-step data-governance scenario map (honest status; no material KPIs)."""
    try:
        from core.api.core_facade import get_governance_scenario_loop

        return get_governance_scenario_loop()
    except Exception as e:
        logger.error("ontology_governance_loop failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/ontology/governance/quality")
async def ontology_governance_quality(domain_id: str = Query("")):
    """Step ⑥: OCS + data-gov actions + value links (vertical slice).

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import governance_quality_view

        return governance_quality_view(domain_id or DomainRouter.data_gov_domain())
    except Exception as e:
        logger.error("ontology_governance_quality failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/governance/locate")
async def ontology_governance_locate(body: Dict[str, Any]):
    """Step ⑦: locate GraphIndex entities by business query (not raw DB fetch).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.data_gov_domain()).strip() or DomainRouter.data_gov_domain()
    query = str(body.get("query") or body.get("q") or "").strip()
    try:
        from core.api.core_facade import governance_locate_view

        out = await governance_locate_view(
            domain_id,
            query,
            top_k=int(body.get("top_k") or 8),
            with_graphrag=bool(body.get("with_graphrag", False)),
            # 为什么：N09 K4 — HTTP 入口透传租户到 GraphRAG 向量层
            tenant_id=str(body.get("tenant_id") or "").strip(),
        )
        # 为什么：默认路径 — governance locate 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.governance.locate",
                run_id=sid,
                extra={"query": query[:80], "domain_id": domain_id},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.governance.locate",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_governance_locate failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/governance/fetch")
async def ontology_governance_fetch(body: Dict[str, Any]):
    """Compat shim → CoreFacade (canonical also under /api/platform/apps/org/connectors/fetch).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.it_ops_domain()).strip() or DomainRouter.it_ops_domain()
    entity_id = str(body.get("entity_id") or body.get("id") or "").strip()
    purpose = str(body.get("purpose") or "org_pilot").strip() or "org_pilot"
    try:
        from core.api.core_facade import governance_fetch_view

        out = governance_fetch_view(domain_id, entity_id, purpose=purpose)
        if isinstance(out, dict):
            out = {
                **out,
                "deprecated_path": True,
                "canonical": "POST /api/platform/apps/org/connectors/fetch",
            }
        # 为什么：默认路径 — governance fetch 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id or domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.governance.fetch",
                run_id=sid,
                extra={"domain_id": domain_id, "purpose": purpose},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.governance.fetch",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_governance_fetch failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/governance/write-preview")
async def ontology_governance_write_preview(body: Dict[str, Any]):
    """Compat shim → CoreFacade (canonical: /api/platform/apps/org/connectors/write-preview).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.it_ops_domain()).strip() or DomainRouter.it_ops_domain()
    entity_id = str(body.get("entity_id") or body.get("id") or "").strip()
    patch = body.get("patch") if isinstance(body.get("patch"), dict) else {}
    try:
        from core.api.core_facade import governance_write_preview

        out = governance_write_preview(domain_id, entity_id, patch)
        if isinstance(out, dict):
            out = {
                **out,
                "deprecated_path": True,
                "canonical": "POST /api/platform/apps/org/connectors/write-preview",
            }
        # 为什么：默认路径 — governance write-preview 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id or domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.governance.write_preview",
                run_id=sid,
                extra={"domain_id": domain_id, "patch_keys": list(patch.keys())[:20]},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.governance.write_preview",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_governance_write_preview failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/owl-review/{domain_id}")
async def ontology_owl_review(
    domain_id: str,
    body: Optional[Dict[str, Any]] = Body(default=None),
):
    """Offline OWL consistency review — suggestion only; unchecked ≠ valid.

    Args:
        domain_id: domain 标识。
        body: 可选载荷；可含 actor_role / actor_scopes / collection_id。
    """
    try:
        from core.apps.fde.service.offline_owl_review import review_domain_owl_offline

        payload = body if isinstance(body, dict) else {}
        scopes = payload.get("actor_scopes")
        if isinstance(scopes, str):
            scopes = [s.strip() for s in scopes.split(",") if s.strip()]
        # 为什么：离线审稿经 export_to_owl_rdf，须透传身份做 A-Box 字段 ACL
        result = review_domain_owl_offline(
            domain_id,
            actor_role=str(payload.get("actor_role") or ""),
            actor_scopes=scopes if isinstance(scopes, list) else None,
            collection_id=str(payload.get("collection_id") or ""),
        )
        if result.get("status") in ("unchecked", "error"):
            result["valid"] = False
        # 为什么：默认路径 — ontology OWL review 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.owl_review",
                run_id=sid,
                extra={"status": str(result.get("status") or "")},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.owl_review",
                exc_info=True,
            )
        return result
    except Exception as e:
        logger.error("ontology_owl_review failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/cases")
async def ontology_record_case(body: Dict[str, Any]):
    """P0: record an ontology learning case (no TBox mutate).

    Args:
        body: 请求体。
    """
    domain_id = str(body.get("domain_id") or DomainRouter.default_graph_domain()).strip() or DomainRouter.default_graph_domain()
    try:
        from core.api.core_facade import record_ontology_case

        out = record_ontology_case(
            domain_id,
            title=str(body.get("title") or body.get("summary") or "case"),
            summary=str(body.get("summary") or body.get("title") or ""),
            outcome=str(body.get("outcome") or "success"),
            reward=body.get("reward"),
            action_id=str(body.get("action_id") or ""),
            entity_id=str(body.get("entity_id") or ""),
            tags=body.get("tags") if isinstance(body.get("tags"), list) else None,
            metadata=body.get("metadata") if isinstance(body.get("metadata"), dict) else None,
            write_graph=bool(body.get("write_graph", False)),
        )
        # 为什么：默认路径 — ontology case record 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            cid = str(
                (out or {}).get("case_id")
                or (out or {}).get("id")
                or ""
            ) if isinstance(out, dict) else ""
            sid = str(cid or domain_id)
            note_external_resume(
                sid,
                source="fde.ontology.cases.create",
                run_id=sid,
                extra={"domain_id": str(domain_id)},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.cases.create",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_record_case failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/ontology/cases/search")
async def ontology_search_cases(
    domain_id: str = Query(DomainRouter.default_graph_domain()),
    q: str = Query(""),
    top_k: int = Query(5, ge=1, le=50),
    outcome: str = Query(""),
):
    """P0: reward-weighted case retrieval.

    Args:
        domain_id: domain 标识。
        q: q 参数。
        top_k: top_k 参数。
        outcome: outcome 参数。
    """
    try:
        from core.api.core_facade import search_ontology_cases

        return search_ontology_cases(domain_id, q, top_k=top_k, outcome=outcome or "")
    except Exception as e:
        logger.error("ontology_search_cases failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/ontology/cases/meta")
async def ontology_cases_meta(domain_id: str = Query("")):
    """P2.5: learning flags (UCB / EDGE_AUTO_APPLY) + optional domain counters.

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import ontology_case_learning_status

        return ontology_case_learning_status(domain_id or "")
    except Exception as e:
        logger.error("ontology_cases_meta failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/cases/{case_id}/feedback")
async def ontology_case_feedback(case_id: str, body: Dict[str, Any]):
    """P0 feedback; optional P1 draft proposal when reward threshold met.

    Args:
        case_id: case 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import feedback_ontology_case

        rating = body.get("rating")
        if rating is None:
            raise HTTPException(status_code=400, detail="rating required (0..1)")
        out = await feedback_ontology_case(
            case_id,
            rating=float(rating),
            note=str(body.get("note") or ""),
            actor=str(body.get("actor") or "user"),
            auto_enqueue=bool(body.get("auto_enqueue", True)),
        )
        # 为什么：默认路径 — ontology case feedback 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(case_id)
            note_external_resume(
                sid,
                source="fde.ontology.cases.feedback",
                run_id=sid,
                extra={"rating": float(rating)},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.cases.feedback",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        logger.error("ontology_case_feedback failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/cases/{case_id}/evolve")
async def ontology_case_evolve(case_id: str, body: Optional[Dict[str, Any]] = None):
    """P1/P2: enqueue VersionedOntologyStore draft; edge auto-apply only if env enabled.

    Args:
        case_id: case 标识。
        body: 请求体。
    """
    body = body or {}
    try:
        from core.api.core_facade import evolve_ontology_from_case

        from core.api.core_facade import note_external_resume

        result = await evolve_ontology_from_case(
            case_id,
            force=bool(body.get("force", False)),
            author=str(body.get("author") or "ontology-case-learning"),
        )
        # Preserve honesty: default path never auto-applies unless env + edge gate
        if "auto_apply" not in result:
            result["auto_apply"] = False
        # 为什么：默认路径 — ontology case evolve 登记 Session
        try:
            sid = str(body.get("session_id") or case_id)
            note_external_resume(
                sid,
                source="fde.ontology.case_evolve",
                run_id=str(case_id),
                extra={"force": bool(body.get("force", False))},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.case_evolve",
                exc_info=True,
            )
        return result
    except Exception as e:
        logger.error("ontology_case_evolve failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/cases/{case_id}/rollback")
async def ontology_case_rollback(case_id: str):
    """P2: rollback live YAML for case-linked applied proposal.

    Args:
        case_id: case 标识。
    """
    try:
        from core.api.core_facade import rollback_ontology_case_evolution, note_external_resume

        out = await rollback_ontology_case_evolution(case_id)
        # 为什么：默认路径 — ontology case rollback 登记 Session
        try:
            note_external_resume(
                str(case_id),
                source="fde.ontology.case_rollback",
                run_id=str(case_id),
                extra={},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.case_rollback",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_case_rollback failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/ontology/proposals/{proposal_id}/rollback")
async def ontology_proposal_rollback(proposal_id: str, body: Optional[Dict[str, Any]] = None):
    """P2: rollback applied proposal by id (requires domain_id).

    Args:
        proposal_id: proposal 标识。
        body: 请求体。
    """
    body = body or {}
    domain_id = str(body.get("domain_id") or "").strip()
    if not domain_id:
        raise HTTPException(status_code=400, detail="domain_id required")
    try:
        from core.api.core_facade import rollback_ontology_proposal, note_external_resume

        out = await rollback_ontology_proposal(domain_id, proposal_id)
        # 为什么：默认路径 — ontology proposal rollback 登记 Session
        try:
            sid = str(body.get("session_id") or proposal_id)
            note_external_resume(
                sid,
                source="fde.ontology.proposal_rollback",
                run_id=str(proposal_id),
                extra={"domain_id": domain_id},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.ontology.proposal_rollback",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("ontology_proposal_rollback failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/graph/webhook/{source_id}")
async def graph_webhook_ingest(
    source_id: str,
    body: Dict[str, Any],
    x_aiplat_webhook_secret: Optional[str] = Header(None, alias="X-AIPLAT-WEBHOOK-SECRET"),
):
    """Production Path B: monitoring / external systems push ABox JSON.

    Args:
        source_id: source 标识。
        body: 请求体。
        x_aiplat_webhook_secret: x_aiplat_webhook_secret 参数。
    """
    try:
        from core.api.core_facade import ingest_abox_webhook

        payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="JSON object payload required")
        result = ingest_abox_webhook(
            source_id,
            payload,
            secret=x_aiplat_webhook_secret or str(body.get("secret") or "") or None,
            domain_id=str(body.get("domain_id") or "").strip() or None,
        )
        if result.get("status") == "unauthorized":
            raise HTTPException(status_code=401, detail=result.get("reason") or "unauthorized")
        if result.get("status") == "rejected":
            raise HTTPException(status_code=404, detail=result.get("reason") or "unknown source")
        # 为什么：默认路径 — graph webhook ingest 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(
                (result or {}).get("session_id")
                or body.get("session_id")
                or source_id
            )
            note_external_resume(
                sid,
                source="fde.graph.webhook_ingest",
                run_id=str(source_id),
                extra={"status": (result or {}).get("status")},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.webhook_ingest",
                exc_info=True,
            )
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error("graph_webhook_ingest failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/actions/executions/lookup")
async def lookup_action_execution_route(
    tenant_id: str = Query(..., description="租户 id"),
    idempotency_key: str = Query(..., description="幂等键"),
):
    """W7：按 tenant + idempotency_key 查询 ActionExecution（只读）。

    Args:
        tenant_id: 租户。
        idempotency_key: 幂等键。
    """
    from core.api.core_facade import lookup_action_execution

    rec = lookup_action_execution(tenant_id, idempotency_key)
    if not rec:
        raise HTTPException(status_code=404, detail="execution_not_found")
    return {"status": "ok", "execution": rec}


@router.post("/actions/execute")
async def execute_action(
    body: Dict[str, Any],
    request: Request,
    x_aiplat_actor_role: Optional[str] = Header(None, alias="X-AIPLAT-ACTOR-ROLE"),
    x_aiplat_scopes: Optional[str] = Header(None, alias="X-AIPLAT-SCOPES"),
):
    """Execute a registered action.

    Args:
        body: 请求体。
        request: FastAPI Request。
        x_aiplat_actor_role: x_aiplat_actor_role 参数。
        x_aiplat_scopes: x_aiplat_scopes 参数。
    """
    action_id = str(body.get("action_id", "")).strip()
    entity_ref = body.get("entity_id")
    params = body.get("params", {}) or {}
    actor = str(body.get("actor", "system"))
    role = _resolve_role_from_request(
        request,
        explicit_role=str(body.get("role", "")),
        header_role=x_aiplat_actor_role,
        scopes_header=x_aiplat_scopes,
    )

    if not action_id:
        raise HTTPException(status_code=400, detail="action_id is required")

    if not entity_ref:
        raise HTTPException(status_code=400, detail="entity_id is required")

    # Support cross-domain tuple: entity_ref = ["domain_id", "entity_id"]
    if isinstance(entity_ref, list):
        if len(entity_ref) >= 2:
            entity_ref = (str(entity_ref[0]), str(entity_ref[1]))
        else:
            entity_ref = str(entity_ref[0])

    try:
        from core.api.core_facade import (
            check_graph_entity_acl,
            execute_action as facade_execute_action,
        )

        # Resolve domain + entity id for ABox ACL (T9)
        acl_domain = ""
        acl_eid = ""
        if isinstance(entity_ref, tuple) and len(entity_ref) >= 2:
            acl_domain, acl_eid = str(entity_ref[0]), str(entity_ref[1])
        else:
            acl_eid = str(entity_ref)
            # infer domain from action_id customer_action:{domain}:...
            parts = action_id.split(":")
            if len(parts) >= 3 and parts[0] == "customer_action":
                acl_domain = parts[1]
        if role and acl_domain and acl_eid:
            if not check_graph_entity_acl(acl_domain, acl_eid, role, "state_change"):
                return {
                    "status": "blocked",
                    "reason": f"ABox ACL denies state_change for role={role} on {acl_eid}",
                    "constraint_type": "abox_acl",
                }

        # G2 L1：把身份 scopes 作为 permissions 传入；缺省则无法满足 required_permissions。
        # 为什么：经 Facade 才能命中 W7 customer_action 幂等账本，禁止直调 Registry
        permissions = _parse_scopes(x_aiplat_scopes)
        if not permissions and request is not None:
            permissions = _parse_scopes(request.headers.get("X-AIPLAT-SCOPES"))
        result = await facade_execute_action(
            action_id=action_id,
            entity_ref=entity_ref,
            params=params,
            actor=actor,
            role=role,
            permissions=permissions or None,
        )

        # Map constraint types to HTTP-friendly responses
        status = result.get("status", "unknown")
        if status == "blocked":
            return {
                "status": "blocked",
                "reason": result.get("reason", "Unknown constraint"),
                "constraint_type": result.get("constraint_type", "unknown"),
            }
        if status == "pending_approval":
            return {
                "status": "pending_approval",
                "action_id": result.get("action_id"),
                "entity_id": result.get("entity_id"),
                "lock_id": result.get("lock_id"),
                "locked_until": result.get("locked_until"),
                "message": result.get("message", "Approval required"),
            }
        if status == "invalid_params":
            raise HTTPException(status_code=400, detail=result.get("errors", ["Invalid params"]))
        if status == "invalid":
            # W7：缺 tenant_id / idempotency_key 等执行账本硬门
            raise HTTPException(
                status_code=400,
                detail=result.get("error") or result.get("reason") or "invalid",
            )

        # 为什么：默认路径 — FDE action execute 登记 Session（经 CoreFacade）
        try:
            import uuid as _uuid

            from core.api.core_facade import note_external_resume

            sid = str(
                body.get("session_id")
                or f"fde-action-{_uuid.uuid4().hex[:12]}"
            )
            note_external_resume(
                sid,
                source="fde.actions.execute",
                run_id=str(result.get("run_id") or result.get("action_id") or ""),
                extra={
                    "action_id": str(action_id),
                    "status": str(status),
                },
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.actions.execute",
                exc_info=True,
            )

        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Action execution failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/graph/acl/{domain_id}")
async def get_graph_acl(domain_id: str):
    """Load ABox ACL document + CRUD matrix + H.1 投影列表 (T9 / Phase 3 lite).

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import (
            get_abox_acl_doc,
            get_abox_crud_matrix,
            list_graph_h1_policies,
        )

        return {
            "domain_id": domain_id,
            "acl": get_abox_acl_doc(domain_id),
            "crud_matrix": get_abox_crud_matrix(),
            "h1_policies": list_graph_h1_policies(domain_id),
            # 为什么：诚实锁 — 管理端薄 UI 可读 ACL，不宣称 N07/N22 certified
            "certified": False,
        }
    except Exception as e:
        logger.error("get_graph_acl failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/graph/acl/{domain_id}/h1")
async def get_graph_acl_h1(domain_id: str):
    """List domain ABox ACL as appendix H.1 projections（薄导出；非 certified）。

    Args:
        domain_id: domain 标识。
    """
    try:
        from core.api.core_facade import list_graph_h1_policies

        return {
            "domain_id": domain_id,
            "h1_policies": list_graph_h1_policies(domain_id),
            "certified": False,
        }
    except Exception as e:
        logger.error("get_graph_acl_h1 failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.get("/graph/acl/{domain_id}/entities/{entity_id}/h1")
async def get_graph_entity_acl_h1(domain_id: str, entity_id: str):
    """Get one entity ABox ACL as appendix H.1 projection（薄导出；非 certified）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
    """
    try:
        from core.api.core_facade import get_graph_h1_policy

        return {
            "domain_id": domain_id,
            "entity_id": entity_id,
            "h1_policy": get_graph_h1_policy(domain_id, entity_id),
            "certified": False,
        }
    except KeyError:
        raise HTTPException(status_code=404, detail="h1_entity_not_found")
    except Exception as e:
        logger.error("get_graph_entity_acl_h1 failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.put("/graph/acl/{domain_id}/entities/{entity_id}")
async def put_graph_entity_acl(domain_id: str, entity_id: str, body: Dict[str, Any]):
    """Upsert instance ACL (deny/allow / condition / masked_properties / h1_policy)。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        body: 请求体；可含 condition（{} 清除）、masked_properties（[] 清除）；
            若含 h1_policy 对象则走附录 H.1 薄导入（优先于 deny/allow 字段）。
    """
    try:
        from core.api.core_facade import apply_graph_h1_policy, set_graph_entity_acl

        h1 = body.get("h1_policy")
        if isinstance(h1, dict):
            entry = apply_graph_h1_policy(domain_id, entity_id, h1)
            out = {
                "domain_id": domain_id,
                "entity_id": entity_id,
                "entry": entry,
                "h1_applied": True,
                "certified": False,
            }
        else:
            cond = body.get("condition")
            masks = body.get("masked_properties")
            entry = set_graph_entity_acl(
                domain_id,
                entity_id,
                deny_roles=body.get("deny_roles"),
                allow_roles=body.get("allow_roles"),
                condition=cond if isinstance(cond, dict) else None,
                masked_properties=masks if isinstance(masks, list) else None,
            )
            out = {"domain_id": domain_id, "entity_id": entity_id, "entry": entry}
        # 为什么：默认路径 — graph entity ACL upsert 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id or domain_id)
            note_external_resume(
                sid,
                source="fde.graph.acl.entity.put",
                run_id=sid,
                extra={
                    "domain_id": str(domain_id),
                    "h1_applied": bool(isinstance(h1, dict)),
                },
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.acl.entity.put",
                exc_info=True,
            )
        return out
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)[:300])
    except Exception as e:
        logger.error("put_graph_entity_acl failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.put("/graph/acl/{domain_id}/fields/{entity_id}/{field_name}")
async def put_graph_field_acl(
    domain_id: str, entity_id: str, field_name: str, body: Dict[str, Any]
):
    """Upsert field visibility / redaction rule.

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        field_name: field_name 参数。
        body: 请求体。
    """
    try:
        from core.api.core_facade import set_graph_field_acl

        entry = set_graph_field_acl(
            domain_id,
            entity_id,
            field_name,
            visibility=str(body.get("visibility") or "all"),
            redaction=str(body.get("redaction") or "mask"),
            replace_with=str(body.get("replace_with") or "[REDACTED]"),
        )
        out = {
            "domain_id": domain_id,
            "entity_id": entity_id,
            "field": field_name,
            "entry": entry,
        }
        # 为什么：默认路径 — graph field ACL upsert 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id or domain_id)
            note_external_resume(
                sid,
                source="fde.graph.acl.field.put",
                run_id=sid,
                extra={
                    "domain_id": str(domain_id),
                    "field": str(field_name),
                },
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.acl.field.put",
                exc_info=True,
            )
        return out
    except Exception as e:
        logger.error("put_graph_field_acl failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.delete("/graph/acl/{domain_id}/entities/{entity_id}")
async def delete_graph_entity_acl(domain_id: str, entity_id: str):
    """Remove instance ACL entry（薄 UI 删除；非 certified）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
    """
    try:
        from core.api.core_facade import remove_graph_entity_acl

        ok = remove_graph_entity_acl(domain_id, entity_id)
        # 为什么：默认路径 — graph entity ACL delete 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id or domain_id)
            note_external_resume(
                sid,
                source="fde.graph.acl.entity.delete",
                run_id=sid,
                extra={"domain_id": str(domain_id), "found": bool(ok)},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.acl.entity.delete",
                exc_info=True,
            )
        return {
            "domain_id": domain_id,
            "entity_id": entity_id,
            "status": "ok" if ok else "not_found",
            "certified": False,
        }
    except Exception as e:
        logger.error("delete_graph_entity_acl failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.delete("/graph/acl/{domain_id}/fields/{entity_id}/{field_name}")
async def delete_graph_field_acl(domain_id: str, entity_id: str, field_name: str):
    """Remove ABox field ACL entry（薄 UI 删除；非 certified）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        field_name: field_name 参数。
    """
    try:
        from core.api.core_facade import remove_graph_field_acl

        ok = remove_graph_field_acl(domain_id, entity_id, field_name)
        # 为什么：默认路径 — graph field ACL delete 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id or domain_id)
            note_external_resume(
                sid,
                source="fde.graph.acl.field.delete",
                run_id=sid,
                extra={
                    "domain_id": str(domain_id),
                    "field": str(field_name),
                    "found": bool(ok),
                },
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.acl.field.delete",
                exc_info=True,
            )
        return {
            "domain_id": domain_id,
            "entity_id": entity_id,
            "field": field_name,
            "status": "ok" if ok else "not_found",
            "certified": False,
        }
    except Exception as e:
        logger.error("delete_graph_field_acl failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/graph/acl/{domain_id}/preview")
async def preview_graph_acl(domain_id: str, body: Dict[str, Any]):
    """Dry-run ABox ACL as a role（薄 UI 预览；非 certified）。

    Args:
        domain_id: domain 标识。
        body: 含 entity_id / role / action / 可选 payload。
    """
    try:
        from core.api.core_facade import preview_graph_abox_acl

        entity_id = str(body.get("entity_id") or "").strip()
        if not entity_id:
            raise HTTPException(status_code=400, detail="entity_id_required")
        payload = body.get("payload")
        out = preview_graph_abox_acl(
            domain_id,
            entity_id,
            payload if isinstance(payload, dict) else None,
            role=str(body.get("role") or ""),
            action=str(body.get("action") or "read"),
        )
        # 为什么：默认路径 — graph ACL preview 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(entity_id)
            note_external_resume(
                sid,
                source="fde.graph.acl.preview",
                run_id=sid,
                extra={
                    "domain_id": str(domain_id),
                    "action": str(body.get("action") or "read"),
                },
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.graph.acl.preview",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        logger.error("preview_graph_acl failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/actions/from-yaml")
async def register_from_yaml(body: Dict[str, Any]):
    """Register actions from a YAML file (business expert entry point).

    Args:
        body: 请求体。
    """
    yaml_path = str(body.get("yaml_path", "")).strip()
    if not yaml_path:
        raise HTTPException(status_code=400, detail="yaml_path is required")

    try:
        from core.api.core_facade import ActionContractModel
        from core.api.core_facade import get_action_registry

        contracts = ActionContractModel.from_yaml_batch(yaml_path)
        reg = get_action_registry()
        count = reg.register_batch(contracts)

        out = {
            "status": "registered",
            "registered_count": count,
            "action_ids": [c.action_id for c in contracts],
        }
        # 为什么：默认路径 — actions from-yaml 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(body.get("session_id") or yaml_path or "actions-yaml")
            note_external_resume(
                sid,
                source="fde.actions.register_from_yaml",
                run_id=sid,
                extra={"registered_count": int(count or 0)},
            )
        except Exception:
            logger.debug(
                "note_external_resume failed on fde.actions.register_from_yaml",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        logger.error("YAML registration failed: %s", e, exc_info=True)
        raise HTTPException(status_code=400, detail=str(e)[:300])


# ═══════════════════════════════════════════════════════════
# Approval workflow
# ═══════════════════════════════════════════════════════════

@router.get("/actions/approvals/pending")
async def list_pending_approvals(
    entity_ref: str = Query("", description="Filter by entity (domain:entity_id)"),
):
    """List pending approval requests.

    Args:
        entity_ref: entity_ref 参数。
    """
    try:
        from core.api.core_facade import get_action_registry
        reg = get_action_registry()
        items = await reg._store.list_pending_by_entity(entity_ref) if entity_ref else []
        return {"pending": items, "count": len(items)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/actions/approvals/{lock_id}/approve")
async def approve_action(lock_id: str, body: Dict[str, Any] = None):
    """Approve a pending action.

    Args:
        lock_id: lock 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_action_registry, note_external_resume
        reg = get_action_registry()
        result = await reg.approve(lock_id, resolver=body.get("resolver", "approver") if body else "approver")
        # 为什么：默认路径 — FDE action approval approve 登记 Session
        try:
            sid = str((body or {}).get("session_id") or lock_id)
            note_external_resume(
                sid,
                source="fde.actions.approval_approve",
                run_id=str(lock_id),
                extra={},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.actions.approval_approve",
                exc_info=True,
            )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:300])


@router.post("/actions/approvals/{lock_id}/reject")
async def reject_action(lock_id: str, body: Dict[str, Any] = None):
    """Reject a pending action.

    Args:
        lock_id: lock 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_action_registry, note_external_resume
        reg = get_action_registry()
        result = await reg.reject(
            lock_id,
            resolver=body.get("resolver", "approver") if body else "approver",
            reason=body.get("reason", "") if body else "",
        )
        # 为什么：默认路径 — FDE action approval reject 登记 Session
        try:
            sid = str((body or {}).get("session_id") or lock_id)
            note_external_resume(
                sid,
                source="fde.actions.approval_reject",
                run_id=str(lock_id),
                extra={},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on fde.actions.approval_reject",
                exc_info=True,
            )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:300])
