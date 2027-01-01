"""
aiPlat-core REST API Server

Provides REST API endpoints for agent, skill, tool, memory, knowledge, and harness management.
Runs on port 8002.
"""

from core.harness.knowledge.domain_router import DomainRouter

import os as _os
import sys as _sys
# Diagnostic: dump Python stacks on SIGUSR1 (for busy-loop / spin debugging).
try:
    import faulthandler as _faulthandler
    import signal as _signal
    _faulthandler.register(_signal.SIGUSR1, all_threads=True)
except Exception:
    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
# Ensure aiPlat-platform modules can be imported (avoids name collision with stdlib platform)
_aiplat_root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
_aiplat_platform = _os.path.join(_aiplat_root, 'aiPlat-platform')
if _aiplat_platform not in _sys.path:
    _sys.path.insert(0, _aiplat_platform)

from fastapi import FastAPI, HTTPException, APIRouter, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager, suppress
import asyncio
import os
import shutil
import time
import logging
from pathlib import Path
import uvicorn

from core.utils.ids import new_prefixed_id
from core.utils.paths import get_aiplat_data_dir, get_aiplat_home
from core.security.rbac import check_permission as rbac_check_permission, should_enforce as rbac_should_enforce
from core.api.deps.rbac import actor_from_http as _actor_from_http_dep, rbac_guard as _rbac_guard_dep
from core.api.utils import governance as _gov

from core.schemas_run import RunStatus
from core.management import (
    AgentManager,
    SkillManager,
    MemoryManager,
    KnowledgeManager,
    AdapterManager,
    HarnessManager,
)
from core.management.job_scheduler import JobScheduler, SchedulerConfig, next_run_from_cron
from core.apps.mcp.runtime import MCPRuntime
from core.apps.tools.base import ToolRegistry, get_tool_registry, create_tool
from core.apps.tools.permission import PermissionManager, Permission, get_permission_manager
from core.apps.agents import get_agent_registry
from core.apps.skills import get_skill_registry
from core.apps.plugins.manager import PluginManager
from core.services import get_execution_store
from core.services.trace_service import TraceService, TraceServiceTracer

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

# Server readiness flag: set to True after all startup initialization completes.
# Any request arriving before this point gets 503 with Retry-After header.
_server_ready = False


class ServerReadinessMiddleware(BaseHTTPMiddleware):
    """Reject all requests until the server has finished startup initialization."""
    async def dispatch(self, request, call_next):
        """dispatch。

        Args:
            request: FastAPI Request。
            call_next: call_next 参数。
        """
        if not _server_ready:
            return JSONResponse(
                status_code=503,
                content={"detail": "Server starting, please retry in a few seconds"},
                headers={"Retry-After": "3"},
            )
        return await call_next(request)


# ── 协议级背压（对齐 codex -32001：过载 → 429 + Retry-After 指数退避语义） ──
# HTTP/WS 层统一"过载 → 429 + Retry-After"：并发 inflight 请求超限时拒绝新请求，
# Retry-After 按指数退避给出（client 按建议延迟重试）。AIPLAT_BACKPRESSURE_MAX_INFLIGHT=0
# 默认关闭（行为与现状一致）；>0 时启用（对齐 Codex JSON-RPC -32001 语义的 HTTP 表达）。
_BACKPRESSURE_MAX_INFLIGHT = int(os.getenv("AIPLAT_BACKPRESSURE_MAX_INFLIGHT", "0"))
_backpressure_inflight = 0  # asyncio 单事件循环内计数（uvicorn 单 worker 语义）


def backpressure_stats() -> Dict[str, Any]:
    """背压诊断：当前 inflight / 上限 / 是否启用（供诊断面板与测试断言）。"""
    return {
        "inflight": _backpressure_inflight,
        "max_inflight": _BACKPRESSURE_MAX_INFLIGHT,
        "enabled": _BACKPRESSURE_MAX_INFLIGHT > 0,
        "retry_after_semantics": "exponential_backoff",
    }


def _backpressure_retry_after() -> int:
    """指数退避 Retry-After：随超限程度指数增长，上限 60s（对齐 -32001 语义）。"""
    overflow = _backpressure_inflight - _BACKPRESSURE_MAX_INFLIGHT
    if overflow <= 0:
        return 1
    return min(60, 2 ** min(overflow, 6))  # 2^1=2s ... 2^6=64 → cap 60


class BackpressureMiddleware(BaseHTTPMiddleware):
    """并发过载背压：inflight 请求数超过上限 → 429 + Retry-After（指数退避）。

    AIPLAT_BACKPRESSURE_MAX_INFLIGHT=0（默认）关闭，行为与现状完全一致；
    >0 时启用协议级背压（对齐 Codex JSON-RPC -32001 语义的 HTTP 表达）。
    """
    async def dispatch(self, request, call_next):
        """dispatch。

        Args:
            request: FastAPI Request。
            call_next: call_next 参数。
        """
        global _backpressure_inflight
        if _BACKPRESSURE_MAX_INFLIGHT <= 0:
            return await call_next(request)
        _backpressure_inflight += 1
        try:
            if _backpressure_inflight > _BACKPRESSURE_MAX_INFLIGHT:
                retry_after = _backpressure_retry_after()
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Server overloaded, retry after backoff",
                             "retry_after": retry_after},
                    headers={"Retry-After": str(retry_after)},
                )
            return await call_next(request)
        finally:
            _backpressure_inflight -= 1
from core.harness.integration import get_harness, KernelRuntime
from core.harness.utils.model_injection import best_model_for_purpose
import uuid

# Backward-compatible governance preview helper (used by unit tests / legacy callers)
from core.api.utils.skills_meta import skill_governance_preview as _skill_governance_preview


def _run_agent_config_validation(agents_dir: str, scope: str = "engine") -> None:
    """Validate all AGENT.md files in a directory at startup."""
    import logging
    _log = logging.getLogger(__name__)
    try:
        from core.management.agent_config_validator import validate_all_agents
        errors, warnings = validate_all_agents(agents_dir)
        label = f"[{scope} agents]"
        for w in warnings:
            _log.warning("%s %s: %s", label, w.agent, w.message)
        for e in errors:
            _log.error("%s %s: %s", label, e.agent, e.message)
        if errors and os.environ.get("AIPLAT_STRICT_AGENT_CONFIG", "false").lower() in ("true", "1", "yes"):
            raise RuntimeError(
                f"{len(errors)} agent config error(s) in {scope} scope. "
                f"Fix AGENT.md files or set AIPLAT_STRICT_AGENT_CONFIG=false."
            )
        if warnings:
            _log.info("%s %d warning(s) found", label, len(warnings))
    except RuntimeError:
        raise
    except Exception:
        _log.warning("Agent config validation skipped for %s agents", scope, exc_info=True)


def _run_skill_config_validation(skills_dir: str, scope: str = "engine") -> None:
    """Validate all SKILL.md files in a directory at startup."""
    import logging
    _log = logging.getLogger(__name__)
    try:
        from core.management.skill_config_validator import validate_all_skills
        errors, warnings = validate_all_skills(skills_dir)
        label = f"[{scope} skills]"
        for w in warnings:
            _log.warning("%s %s: %s", label, w.skill, w.message)
        for e in errors:
            _log.error("%s %s: %s", label, e.skill, e.message)
        if errors and os.environ.get("AIPLAT_STRICT_SKILL_CONFIG", "false").lower() in ("true", "1", "yes"):
            raise RuntimeError(
                f"{len(errors)} skill config error(s) in {scope} scope."
            )
        if warnings:
            _log.info("%s %d warning(s) found", label, len(warnings))
    except RuntimeError:
        raise
    except Exception:
        _log.warning("Skill config validation skipped for %s skills", scope, exc_info=True)


def _seed_default_permissions(
    perm_mgr: PermissionManager,
    tool_names: List[str],
    skill_names: List[str],
    agent_names: List[str],
    users: Optional[List[str]] = None,
) -> None:
    """Seed default permissions for built-in resources.

    Policy (default):
    - system/admin get EXECUTE on all currently registered tools/skills/agents
    - others remain deny-by-default
    """
    users = users or ["system", "admin"]
    for user_id in users:
        for name in tool_names:
            perm_mgr.grant_permission(user_id, name, Permission.EXECUTE, granted_by="bootstrap")
        for name in skill_names:
            perm_mgr.grant_permission(user_id, name, Permission.EXECUTE, granted_by="bootstrap")
        for name in agent_names:
            perm_mgr.grant_permission(user_id, name, Permission.EXECUTE, granted_by="bootstrap")


def _create_llm_adapter(model_name: str = None):
    """Create an LLM adapter instance from a model name.
    
    Uses AdapterManager if available, otherwise falls back to create_adapter().
    """
    if not model_name:
        from core.harness.utils.model_injection import best_model_for_purpose
        model_name = best_model_for_purpose("chat")
    try:
        from core.harness.utils.model_injection import create_selected_adapter

        return create_selected_adapter(model_name=model_name)
    except Exception:
        return None


def _inject_model_into_agent(agent: object, model_name: str = None):
    """Inject LLM adapter into an agent if it doesn't have one."""
    if not model_name:
        from core.harness.utils.model_injection import best_model_for_purpose
        model_name = best_model_for_purpose("chat")
    if hasattr(agent, '_model') and agent._model is None:
        adapter = _create_llm_adapter(model_name)
        if adapter and hasattr(agent, 'set_model'):
            agent.set_model(adapter)
        elif adapter:
            agent._model = adapter


def _inject_model_into_skill(skill: object, model_name: str = None):
    """Inject LLM adapter into a skill if it doesn't have one."""
    if not model_name:
        from core.harness.utils.model_injection import best_model_for_purpose
        model_name = best_model_for_purpose("chat")
    if hasattr(skill, '_model') and skill._model is None:
        adapter = _create_llm_adapter(model_name)
        if adapter and hasattr(skill, 'set_model'):
            skill.set_model(adapter)
        elif adapter:
            skill._model = adapter


_agent_discovery = None
_skill_discovery = None
_mcp_manager = None
_workspace_agent_manager = None
_workspace_skill_manager = None
_workspace_mcp_manager = None
_package_manager = None
_workspace_package_manager = None

_execution_store = None
_trace_service: Optional[TraceService] = None





_agent_manager: Optional[AgentManager] = None
_skill_manager: Optional[SkillManager] = None
_memory_manager: Optional[MemoryManager] = None
_knowledge_manager: Optional[KnowledgeManager] = None
_adapter_manager: Optional[AdapterManager] = None
_harness_manager: Optional[HarnessManager] = None
_approval_manager: Optional[Any] = None
_job_scheduler: Optional[JobScheduler] = None
_plugin_manager: Optional[PluginManager] = None
_ops_prune_task: Optional[asyncio.Task] = None


async def _get_trusted_skill_pubkeys_map() -> Dict[str, str]:
    """
    Global trusted public keys for skill signature verification.
    Stored in global_setting: trusted_skill_pubkeys = {"keys":[{"key_id","public_key"}]}
    """
    from core.security.skill_signature_gate import get_trusted_skill_pubkeys_map

    return await get_trusted_skill_pubkeys_map(_execution_store)


async def _maybe_verify_and_audit_skill_signature(*, skill: Any, scope: str) -> None:
    """
    Best-effort: compute verification status and record a changeset event.
    """
    try:
        meta = getattr(skill, "metadata", None)
        if not isinstance(meta, dict):
            return
        prov = meta.get("provenance") if isinstance(meta.get("provenance"), dict) else {}
        integ = meta.get("integrity") if isinstance(meta.get("integrity"), dict) else {}
        if not prov.get("signature") or not integ.get("bundle_sha256"):
            return

        trusted = await _get_trusted_skill_pubkeys_map()
        mgr = _workspace_skill_manager if scope == "workspace" else _skill_manager
        if not mgr:
            return
        prov2 = mgr.compute_skill_signature_verification(skill, trusted)
        if prov2:
            meta["provenance"] = prov2

        status = "success" if bool(prov2.get("signature_verified")) else "failed"
        if not trusted:
            status = "failed"
        await _record_changeset(
            name="skill_signature_verify",
            target_type="skill",
            target_id=str(getattr(skill, "id", "") or ""),
            status=status,
            args={"scope": scope, "trusted_keys_count": len(trusted)},
            result={
                "bundle_sha256": integ.get("bundle_sha256"),
                "signature_verified": prov2.get("signature_verified"),
                "signature_verified_key_id": prov2.get("signature_verified_key_id"),
                "signature_verified_reason": prov2.get("signature_verified_reason"),
            },
        )
    except Exception:
        return


async def _require_skill_signature_gate_approval(*, user_id: str, skill_id: str, action: str, details: str, metadata: Dict[str, Any]) -> str:
    """
    Create approval request for unverified skill signature actions.
    """
    from core.security.skill_signature_gate import require_skill_signature_gate_approval

    return await require_skill_signature_gate_approval(
        approval_manager=_approval_manager,
        user_id=user_id,
        skill_id=skill_id,
        action=action,
        details=details,
        metadata=metadata,
    )


def _signature_gate_eval(*, metadata: Optional[Dict[str, Any]], trusted_keys_count: int) -> Dict[str, Any]:
    """
    Determine whether signature gate should trigger.
    Rule: require approval unless signature_verified == True.
    """
    from core.security.skill_signature_gate import signature_gate_eval

    return signature_gate_eval(metadata=metadata, trusted_keys_count=int(trusted_keys_count or 0))


def _reload_workspace_managers() -> None:
    """Deprecated: delegate to core.workspace.reload and sync KernelRuntime (best-effort)."""
    global _workspace_agent_manager, _workspace_skill_manager, _workspace_mcp_manager
    try:
        from core.workspace.reload import rebuild_workspace_managers
        from core.harness.kernel.runtime import get_kernel_runtime

        out = rebuild_workspace_managers(engine_agent_manager=_agent_manager, engine_skill_manager=_skill_manager, engine_mcp_manager=_mcp_manager)
        _workspace_agent_manager = out.get("workspace_agent_manager")
        _workspace_skill_manager = out.get("workspace_skill_manager")
        _workspace_mcp_manager = out.get("workspace_mcp_manager")

        rt = get_kernel_runtime()
        if rt is not None:
            setattr(rt, "workspace_agent_manager", _workspace_agent_manager)
            setattr(rt, "workspace_skill_manager", _workspace_skill_manager)
            setattr(rt, "workspace_mcp_manager", _workspace_mcp_manager)
    except Exception:
        return


@asynccontextmanager
async def lifespan(app: FastAPI):
    """lifespan。

    Args:
        app: app 参数。
    """
    from pathlib import Path as _Path  # explicit local import to avoid Python 3.13 scoping bug
    global _agent_discovery, _skill_discovery
    global _agent_manager, _skill_manager, _memory_manager
    global _knowledge_manager, _adapter_manager, _harness_manager
    global _approval_manager
    global _execution_store
    global _trace_service
    global _diag_task
    
    from core.apps.agents import create_agent_discovery
    from core.apps.skills import create_discovery
    from core.harness.infrastructure.approval import ApprovalManager, ApprovalRule, RuleType
    import logging
    log = logging.getLogger(__name__)
    
    _approval_manager = ApprovalManager(execution_store=_execution_store)
    _approval_manager.register_rule(ApprovalRule(
        rule_id="sensitive-ops",
        rule_type=RuleType.SENSITIVE_OPERATION,
        name="Sensitive Operations",
        description="Require approval for sensitive operations",
        # NOTE: ApprovalRule.matches currently checks metadata.sensitive_operations.
        # Keep condition for future expression evaluation, but set metadata now for correctness.
        condition="tool in ['code','file_operations','database']",
        auto_approve=False,
        enabled=True,
        priority=10,
        metadata={"sensitive_operations": ["tool:code", "tool:file_operations", "tool:database"]},
    ))

    # ExecutionStore (SQLite) - persistent execution/history
    _execution_store = get_execution_store()
    await _execution_store.init()

    # E5: FAIL_OPEN escape hatch — audit sidecar + execution_store on startup
    try:
        from core.harness.registry.execution_type_policy import record_fail_open_audit_async

        _fo = await record_fail_open_audit_async(source="server_lifespan")
        if _fo.get("flag") and _fo.get("authorized"):
            log.warning(
                "execution_type FAIL_OPEN active by=%s until=%s",
                _fo.get("by"),
                _fo.get("until"),
            )
        elif _fo.get("flag") and not _fo.get("authorized"):
            log.error(
                "execution_type FAIL_OPEN set but unauthorized — staying fail-closed"
            )
    except Exception:
        log.debug("fail_open startup audit skipped", exc_info=True)

    # ── v3.1: cleanup orphaned pipelines from previous crash ──
    try:
        from core.api.routers.pipeline_execution import cleanup_orphaned_pipelines
        await cleanup_orphaned_pipelines()
    except Exception:
        log.warning("Orphan pipeline cleanup failed", exc_info=True)

    # Auto-init dev signing keys if not configured
    try:
        from core.security.skill_signature_gate import auto_init_dev_keys
        created = await auto_init_dev_keys(_execution_store)
        if created:
            log.info("Governance: auto-generated dev signing keypair")
        elif not created:
            log.warning("Governance: dev key init returned False (keys may already exist or generation failed)")
        # Auto-sign built-in engine entities with dev key
        import json as _json
        from core.harness.infrastructure.crypto.signature import sign_skill
        gs = await _execution_store.get_global_setting(key="dev_signing_key")
        dev_key_raw = (gs.get("value") if isinstance(gs, dict) else None)
        dev_key = dev_key_raw if isinstance(dev_key_raw, str) and dev_key_raw else None
        if dev_key:
            signed_count = 0
            engine_root = _Path(__file__).resolve().parent / "engine"
            for ent_type, mf_name in [("skills", "SKILL.manifest.json"), ("agents", "AGENT.manifest.json")]:
                mf_dir = engine_root / ent_type
                if not mf_dir.is_dir():
                    continue
                for ent_dir in mf_dir.iterdir():
                    mf_path = ent_dir / mf_name
                    if not mf_path.exists():
                        continue
                    try:
                        with open(mf_path) as f:
                            mf = _json.load(f)
                        if mf.get("signature"):
                            continue
                        eid = mf.get("id") or ent_dir.name
                        ever = mf.get("version", "1.0.0")
                        sig = sign_skill(private_key=dev_key, skill_id=eid, version=str(ever), bundle_sha256="")
                        mf["signature"] = sig
                        with open(mf_path, "w") as f:
                            _json.dump(mf, f, indent=2)
                        signed_count += 1
                    except Exception:
                        log.debug(f"Governance: failed to sign engine entity {ent_dir.name}", exc_info=True)
            # Also auto-sign workspace entities
            ws_root = _Path(get_aiplat_home())
            for ent_type, mf_name in [("skills", "SKILL.manifest.json"), ("agents", "AGENT.manifest.json"),
                                       ("mcps", "MCP.manifest.json"), ("workflows", "WORKFLOW.manifest.json"),
                                       ("projects", "PROJECT.manifest.json"), ("prompt-apps", "TEMPLATE.manifest.json")]:
                ws_dir = ws_root / ent_type
                if not ws_dir.is_dir():
                    continue
                for ent_dir in ws_dir.iterdir():
                    mf_path = ent_dir / mf_name
                    if not mf_path.exists():
                        continue
                    try:
                        with open(mf_path) as f:
                            mf = _json.load(f)
                        if mf.get("signature"):
                            continue
                        eid = mf.get("id") or ent_dir.name
                        ever = mf.get("version", "1.0.0")
                        sig = sign_skill(private_key=dev_key, skill_id=eid, version=str(ever), bundle_sha256="")
                        mf["signature"] = sig
                        with open(mf_path, "w") as f:
                            _json.dump(mf, f, indent=2)
                        signed_count += 1
                    except Exception:
                        log.debug(f"Governance: failed to sign workspace entity {ent_dir.name}", exc_info=True)
    except Exception as e:
        log.error(f"Governance: auto_init or auto-sign failed: {e}", exc_info=True)
    # Ensure ApprovalManager is store-backed (tests may swap db_path between runs)
    try:
        if _approval_manager is not None:
            setattr(_approval_manager, "_execution_store", _execution_store)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Canary block auto-action (next-step): when the canary-block approval is approved,
    # automatically mark release_candidate as blocked (non-destructive) and record changeset.
    try:
        if _approval_manager is not None:
            import asyncio
            import time as _time
            from core.apps.ops.canary.escalation import change_id_for_release_candidate

            async def _apply_canary_block_approved(req) -> None:
                try:
                    if not _execution_store:
                        return
                    op = str(getattr(req, "operation", "") or "")
                    meta = getattr(req, "metadata", None) if isinstance(getattr(req, "metadata", None), dict) else {}
                    request_id = str(getattr(req, "request_id", "") or "")
                    details = str(getattr(req, "details", "") or "")
                    now_ts = _time.time()

                    if op == "canary:block_release_candidate":
                        cand_id = str(meta.get("candidate_id") or "").strip()
                        if cand_id:
                            cand = await _execution_store.get_learning_artifact(cand_id)
                            if isinstance(cand, dict) and cand.get("kind") == "release_candidate":
                                md = cand.get("metadata") if isinstance(cand.get("metadata"), dict) else {}
                                md["blocked"] = True
                                md["blocked_via"] = "canary"
                                md["blocked_at"] = now_ts
                                md["blocked_approval_request_id"] = request_id
                                md["blocked_reason"] = details or str(meta.get("recommendation", {}) or "")
                                cand["metadata"] = md
                                await _execution_store.upsert_learning_artifact(cand)
                            # record a change-control event for the candidate stream
                            try:
                                await _execution_store.add_syscall_event(
                                    {
                                        "trace_id": str(meta.get("trace_id") or ""),
                                        "run_id": str(meta.get("run_id") or ""),
                                        "kind": "changeset",
                                        "name": "canary_block_release_candidate_approved",
                                        "status": "blocked",
                                        "args": {"candidate_id": cand_id, "source": "canary"},
                                        "result": {"approval_request_id": request_id, "details": details},
                                        "target_type": "change",
                                        "target_id": change_id_for_release_candidate(cand_id),
                                        "approval_request_id": request_id,
                                        "user_id": str(getattr(req, "user_id", None) or "system"),
                                        "session_id": str(meta.get("session_id") or DomainRouter.default_session()),
                                        "tenant_id": str(meta.get("project_id") or meta.get("tenant_id") or "") or None,
                                    }
                                )
                            except Exception as e:
                                logging.debug(str(e), exc_info=True)
                    elif op == "canary:block_repo_changeset":
                        repo_change_id = str(meta.get("repo_change_id") or "").strip()
                        if repo_change_id:
                            try:
                                await _execution_store.add_syscall_event(
                                    {
                                        "trace_id": str(meta.get("trace_id") or ""),
                                        "run_id": str(meta.get("run_id") or ""),
                                        "kind": "changeset",
                                        "name": "canary_block_repo_changeset_approved",
                                        "status": "blocked",
                                        "args": {"repo_change_id": repo_change_id, "source": "canary"},
                                        "result": {"approval_request_id": request_id, "details": details},
                                        "target_type": "change",
                                        "target_id": repo_change_id,
                                        "approval_request_id": request_id,
                                        "user_id": str(getattr(req, "user_id", None) or "system"),
                                        "session_id": str(meta.get("session_id") or DomainRouter.default_session()),
                                        "tenant_id": str(meta.get("project_id") or meta.get("tenant_id") or "") or None,
                                    }
                                )
                            except Exception as e:
                                logging.debug(str(e), exc_info=True)
                except Exception:
                    return

            def _on_approved(req) -> None:
                try:
                    asyncio.create_task(_apply_canary_block_approved(req))
                except Exception as e:
                    logging.debug(str(e), exc_info=True)

            _approval_manager.register_callback("on_approved", _on_approved)
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    # Plugins
    try:
        global _plugin_manager
        _plugin_manager = PluginManager(execution_store=_execution_store)
    except Exception:
        _plugin_manager = None

    # TraceService (optional persistence) + tool tracer wiring
    try:
        _trace_service = TraceService(execution_store=_execution_store)
        # inject tracer into tool registry (so BaseTool wrapper can create spans)
        try:
            registry = get_tool_registry()
            if hasattr(registry, "set_tracer"):
                registry.set_tracer(TraceServiceTracer(_trace_service))
        except Exception as e:
            logging.debug(str(e), exc_info=True)
    except Exception:
        _trace_service = None

    # Persist LangGraph checkpoints/traces (best-effort) via callback manager
    try:
        from core.harness.execution.langgraph.callbacks import CallbackManager, CallbackEvent

        cb = CallbackManager.get_instance()

        async def _persist_graph_events(ctx):  # type: ignore[no-redef]
            try:
                store = _execution_store
                if not store:
                    return
                state = ctx.state if isinstance(getattr(ctx, "state", None), dict) else {}
                meta = state.get("metadata") if isinstance(state.get("metadata"), dict) else {}
                run_id = meta.get("graph_run_id")
                if not run_id:
                    return

                if ctx.event == CallbackEvent.GRAPH_START:
                    await store.start_graph_run(
                        graph_name=ctx.graph_name,
                        run_id=run_id,
                        initial_state=state,
                        parent_run_id=meta.get("parent_run_id"),
                        resumed_from_checkpoint_id=meta.get("resumed_from_checkpoint_id"),
                    )
                elif ctx.event == CallbackEvent.CHECKPOINT:
                    ckpt_id = (ctx.metadata or {}).get("checkpoint_id")
                    step = int(state.get("step_count", 0) or 0)
                    await store.add_graph_checkpoint(run_id=run_id, step=step, state=state, checkpoint_id=ckpt_id)
                elif ctx.event == CallbackEvent.GRAPH_END:
                    await store.finish_graph_run(run_id=run_id, status="completed", final_state=state, summary=state.get("metadata", {}).get("trace", {}))
                elif ctx.event == CallbackEvent.GRAPH_ERROR:
                    await store.finish_graph_run(run_id=run_id, status="failed", final_state=state, summary={"error": str(getattr(ctx, "error", "") or "")})
            except Exception:
                return

        cb.register_global(_persist_graph_events)
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    _approval_manager.register_rule(ApprovalRule(
        rule_id="first-time-ops",
        rule_type=RuleType.FIRST_TIME,
        name="First Time Operations",
        description="Auto-approve known safe operations",
        condition="",
        auto_approve=True,
        enabled=True,
        priority=5,
    ))
    
    # Engine agents (AGENT.md): core/engine/agents
    try:
        from pathlib import Path
        engine_agents = str(Path(__file__).resolve().parent / "engine" / "agents")
        agents_path = os.environ.get("AIPLAT_ENGINE_AGENTS_PATH") or engine_agents
    except Exception:
        agents_path = "agents"

    _agent_discovery = create_agent_discovery(agents_path)
    await _agent_discovery.discover()

    # ── AGENT.md config validation ──
    _run_agent_config_validation(agents_path, scope="engine")
    
    # Engine skills (SKILL.md): core/engine/skills
    try:
        from pathlib import Path
        engine_skills = str(Path(__file__).resolve().parent / "engine" / "skills")
        fixture_skills = str(Path(__file__).resolve().parent / "tests" / "fixtures" / "skills")
        skills_path_raw = os.environ.get("AIPLAT_ENGINE_SKILLS_PATH") or engine_skills
        # Include test fixtures in scan if the directory exists
        if os.path.isdir(fixture_skills):
            skills_path = f"{skills_path_raw},{fixture_skills}"
        else:
            skills_path = skills_path_raw
    except Exception:
        skills_path = "skills"

    _skill_discovery = create_discovery(skills_path)
    await _skill_discovery.discover()

    # ── SKILL.md config validation ──
    _run_skill_config_validation(skills_path, scope="engine")
    
    # Engine managers (core-only)
    _agent_manager = AgentManager(seed=False, scope="engine")
    _skill_manager = SkillManager(seed=False, scope="engine")
    # Engine packages (filesystem)
    try:
        from core.management.package_manager import PackageManager

        global _package_manager
        _package_manager = PackageManager(scope="engine")
    except Exception:
        _package_manager = None
    try:
        from core.management.mcp_manager import MCPManager
        global _mcp_manager
        _mcp_manager = MCPManager(scope="engine")
    except Exception:
        _mcp_manager = None

    # Initialize KB knowledge providers (needed by materials_chat_agent)
    try:
        # Must be after _execution_store is created
        from core.api.core_facade import set_knowledge_db, set_knowledge_providers
        import os as _os2

        # Use same DB path as platform
        _kb_db_path = _os2.path.expanduser(
            get_aiplat_data_dir("data/kb/aiplat_knowledge.sqlite3"))
        _os2.makedirs(_os2.path.dirname(_kb_db_path), exist_ok=True)

        # Minimal SQLite-backed KB provider
        import sqlite3
        _kb_conn = sqlite3.connect(_kb_db_path)
        _kb_conn.execute("PRAGMA journal_mode=WAL")
        _kb_conn.execute("PRAGMA busy_timeout=5000")

        def _kb_load_doc_kinds(*, tenant_id: str, doc_ids: list) -> list:
            if not doc_ids:
                return []
            placeholders = ",".join(["?" for _ in doc_ids])
            rows = _kb_conn.execute(
                f"SELECT doc_id, kind FROM documents WHERE tenant_id=? AND doc_id IN ({placeholders})",
                (tenant_id, *doc_ids),
            ).fetchall()
            return [str(dict(r).get("kind") or "").strip().lower() for r in rows if str(dict(r).get("kind") or "").strip()]

        from core.apps.document_intelligence.kb_provider import set_kb_load_doc_kinds_fn
        set_kb_load_doc_kinds_fn(_kb_load_doc_kinds)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Workspace seeds (user-facing). Best-effort materialization into ~/.aiplat (do NOT overwrite).
    # This ensures "workspace skills" can exist out-of-the-box while keeping engine minimal and stable.
    try:
        from pathlib import Path

        seeds_dir = Path(__file__).resolve().parent / "workspace_seeds" / "skills"
        workspace_dir = Path(get_aiplat_data_dir("skills"))
        if seeds_dir.exists():
            workspace_dir.mkdir(parents=True, exist_ok=True)
            for item in seeds_dir.iterdir():
                if not item.is_dir():
                    continue
                dst = workspace_dir / item.name
                if dst.exists():
                    continue
                try:
                    shutil.copytree(item, dst)
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Workspace agent seeds：平台创建/启动物化；缺失安装，种子 version 更高则升级重导入
    try:
        from core.management.agent_seed_sync import materialize_workspace_agent_seeds

        _agent_seed_sync = materialize_workspace_agent_seeds(refresh_newer=True)
        if _agent_seed_sync.get("refreshed") or _agent_seed_sync.get("installed"):
            logging.getLogger(__name__).info(
                "workspace agent seeds: installed=%s refreshed=%s",
                _agent_seed_sync.get("installed"),
                _agent_seed_sync.get("refreshed"),
            )
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Workspace persona seeds (OpenWorker-style coworker packaging) → ~/.aiplat/personas
    try:
        from pathlib import Path

        seeds_dir = Path(__file__).resolve().parent / "workspace_seeds" / "personas"
        workspace_dir = Path(get_aiplat_data_dir("personas"))
        if seeds_dir.exists():
            workspace_dir.mkdir(parents=True, exist_ok=True)
            for item in seeds_dir.iterdir():
                if not item.is_dir():
                    continue
                dst = workspace_dir / item.name
                if dst.exists():
                    continue
                try:
                    shutil.copytree(item, dst)
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Workspace team seeds → ~/.aiplat/teams (do NOT overwrite). Enables security_review etc.
    try:
        from pathlib import Path

        seeds_dir = Path(__file__).resolve().parent / "workspace_seeds" / "teams"
        workspace_dir = Path(get_aiplat_data_dir("teams"))
        if seeds_dir.exists():
            workspace_dir.mkdir(parents=True, exist_ok=True)
            for item in seeds_dir.iterdir():
                if not item.is_file() or item.suffix not in (".yaml", ".yml"):
                    continue
                dst = workspace_dir / item.name
                if dst.exists():
                    continue
                try:
                    shutil.copy2(item, dst)
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
        # Fill missing coding closed-loop keys (refactor_sop / tdd_enforce) on stale copies.
        try:
            from core.harness.team.factory_seeds import sync_coding_closed_loop_team_seeds

            sync_coding_closed_loop_team_seeds()
        except Exception as e:
            logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Workspace MCP seeds (user-facing). Best-effort materialization into ~/.aiplat/mcps (do NOT overwrite).
    try:
        from pathlib import Path

        seeds_dir = Path(__file__).resolve().parent / "workspace_seeds" / "mcps"
        workspace_dir = Path(get_aiplat_data_dir("mcps"))
        if seeds_dir.exists():
            workspace_dir.mkdir(parents=True, exist_ok=True)
            for item in seeds_dir.iterdir():
                if not item.is_dir():
                    continue
                dst = workspace_dir / item.name
                if dst.exists():
                    continue
                try:
                    shutil.copytree(item, dst)
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Workspace hooks seeds (user-facing). Best-effort materialization into ~/.aiplat/hooks (do NOT overwrite).
    try:
        from pathlib import Path

        seeds_dir = Path(__file__).resolve().parent / "workspace_seeds" / "hooks"
        workspace_dir = Path(get_aiplat_data_dir("hooks"))
        if seeds_dir.exists():
            workspace_dir.mkdir(parents=True, exist_ok=True)
            for item in seeds_dir.iterdir():
                dst = workspace_dir / item.name
                if dst.exists():
                    continue
                try:
                    if item.is_file():
                        shutil.copy2(item, dst)
                    else:
                        shutil.copytree(item, dst)
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # PRD quality-gate packs: seed vertical domains → ~/.aiplat/prd_gates (kernel keeps _common only).
    try:
        from core.harness.execution.prd_gate_loader import materialize_prd_gate_seeds

        materialize_prd_gate_seeds(overwrite=False)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # T1b: optional team harness autosync (default off). Delayed; never blocks startup.
    try:
        import asyncio as _asyncio

        async def _team_harness_autosync_later():
            await _asyncio.sleep(5)
            try:
                from core.harness.team.harness import maybe_autosync_team_harness

                maybe_autosync_team_harness(background=True)
            except Exception as _e:
                logging.debug("team harness autosync startup kick skipped: %s", _e)

        _asyncio.create_task(_team_harness_autosync_later())
    except Exception as e:
        logging.debug("team harness autosync schedule failed: %s", e)

    # Workspace managers (user-facing). Strictly separated: no override of engine ids.
    try:
        global _workspace_agent_manager, _workspace_skill_manager, _workspace_mcp_manager
        _workspace_agent_manager = AgentManager(seed=False, scope="workspace", reserved_ids=set(_agent_manager.get_agent_ids()))
        _workspace_skill_manager = SkillManager(seed=False, scope="workspace", reserved_ids=set(_skill_manager.get_skill_ids()))
        _workspace_mcp_manager = MCPManager(scope="workspace", reserved_names=set(_mcp_manager.get_server_names()) if _mcp_manager else set())
    except Exception:
        _workspace_agent_manager = None
        _workspace_skill_manager = None
        _workspace_mcp_manager = None
    # Workspace packages
    try:
        from core.management.package_manager import PackageManager

        global _workspace_package_manager
        _workspace_package_manager = PackageManager(
            scope="workspace",
            reserved_names=set([p.name for p in (_package_manager.list_packages() if _package_manager else [])]),
        )
    except Exception:
        _workspace_package_manager = None
    _memory_manager = MemoryManager(seed=True)
    _knowledge_manager = KnowledgeManager()
    _adapter_manager = AdapterManager(execution_store=_execution_store)
    try:
        await _adapter_manager.init_from_store()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    _harness_manager = HarnessManager()
    
    # Seed execution-layer registries with real instances
    skill_registry = get_skill_registry()
    skill_registry.seed_data()

    # Initialize SubagentRegistry — ensures built-in agents are discoverable
    try:
        from core.apps.agents.subagent.registry import initialize_registry
        await initialize_registry()
    except Exception:
        logging.getLogger("aiplat.server").warning("SubagentRegistry initialization failed", exc_info=True)

    # ── Entity Registry: auto-discover agents/skills/mcps/workflows ──
    # Synchronizes ~/.aiplat/registry/*.yaml with filesystem. Zero-cost if already in sync.
    try:
        from core.harness.registry.registry_loader import auto_discover_and_register
        import asyncio as _asyncio2
        for _etype in ("agents", "skills", "mcps", "workflows"):
            await _asyncio2.to_thread(auto_discover_and_register, _etype)
    except Exception:
        logging.getLogger("aiplat.server").debug("Entity registry auto-discover skipped", exc_info=True)
    
    # Register discovered skills into registry
    if _skill_discovery:
        from core.apps.skills.registry import _GenericSkill
        from core.harness.interfaces import SkillConfig
        for skill_name, discovered in _skill_discovery._discovered.items():
            try:
                if skill_registry.get(skill_name) is not None:
                    continue
                # P0-1: carry contract fields (schema/permissions/risk/approval) and SOP body into registry
                meta = {
                    "category": getattr(discovered, "category", "general"),
                    "version": getattr(discovered, "version", "1.0.0"),
                    "trigger_conditions": getattr(discovered, "trigger_conditions", []) or getattr(discovered, "trigger_keywords", []) or [],
                    "permissions": getattr(discovered, "permissions", []) or [],
                    "sop_markdown": getattr(discovered, "sop_markdown", "") or "",
                    # default posture for discovered SKILL.md skills
                    "skill_kind": str(getattr(discovered, "skill_kind", None) or "rule"),
                    "filesystem": {
                        "skill_dir": getattr(discovered, "skill_dir", None),
                        "skill_md": getattr(discovered, "skill_md_path", None),
                        "references_dir": getattr(discovered, "references_path", None),
                        "scripts_dir": getattr(discovered, "scripts_path", None),
                    },
                }
                # Optional governance fields
                if getattr(discovered, "auto_trigger_allowed", None) is not None:
                    meta["auto_trigger_allowed"] = bool(getattr(discovered, "auto_trigger_allowed"))
                if getattr(discovered, "requires_approval", None) is not None:
                    meta["requires_approval"] = bool(getattr(discovered, "requires_approval"))
                if getattr(discovered, "risk_level", None) is not None:
                    meta["risk_level"] = str(getattr(discovered, "risk_level"))

                # If handler.py exists and provides build_skill(), prefer registering the real implementation.
                handler_mod = None
                try:
                    handler_mod = _skill_discovery.load_handler(discovered)
                except Exception:
                    handler_mod = None
                if handler_mod is not None and hasattr(handler_mod, "build_skill"):
                    try:
                        build_fn = getattr(handler_mod, "build_skill")
                        skill_obj = None
                        try:
                            skill_obj = build_fn(discovered)
                        except TypeError:
                            skill_obj = build_fn()
                        if skill_obj is not None:
                            # Best-effort: merge discovered metadata (filesystem/SOP/permissions) into skill config.
                            try:
                                cfg0 = getattr(skill_obj, "_config", None) or (skill_obj.get_config() if hasattr(skill_obj, "get_config") else None)
                                if cfg0 is not None:
                                    m0 = dict(getattr(cfg0, "metadata", {}) or {})
                                    for k, v in meta.items():
                                        m0.setdefault(k, v)
                                    m0.setdefault("impl", "handler")
                                    setattr(cfg0, "metadata", m0)
                            except Exception as e:
                                logging.debug(str(e), exc_info=True)
                            skill_registry.register(skill_obj)
                            continue
                    except Exception as e:
                        logging.debug(str(e), exc_info=True)
                config = SkillConfig(
                    name=skill_name,
                    description=getattr(discovered, 'description', ''),
                    input_schema=getattr(discovered, "input_schema", {}) or {},
                    output_schema=getattr(discovered, "output_schema", {}) or {},
                    metadata=meta,
                )
                skill_instance = _GenericSkill(config)
                try:
                    config.metadata = dict(config.metadata or {})
                    config.metadata.setdefault("impl", "generic")
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
                skill_registry.register(skill_instance)
            except Exception as e:
                logging.debug(str(e), exc_info=True)
        # Second pass: if handler-based implementation exists, prefer it (override generic fallback).
        # This also makes handler loading more robust in environments with import-order quirks.
        for skill_name, discovered in _skill_discovery._discovered.items():
            try:
                handler_mod = None
                try:
                    handler_mod = _skill_discovery.load_handler(discovered)
                except Exception:
                    handler_mod = None
                if handler_mod is None or not hasattr(handler_mod, "build_skill"):
                    continue
                cur = skill_registry.get(skill_name)
                if cur is not None and cur.__class__.__name__ != "_GenericSkill":
                    continue
                build_fn = getattr(handler_mod, "build_skill")
                try:
                    skill_obj = build_fn(discovered)
                except TypeError:
                    skill_obj = build_fn()
                if skill_obj is None:
                    continue
                # Merge discovered meta into handler config (same as first pass)
                try:
                    cfg0 = getattr(skill_obj, "_config", None) or (skill_obj.get_config() if hasattr(skill_obj, "get_config") else None)
                    if cfg0 is not None:
                        m0 = dict(getattr(cfg0, "metadata", {}) or {})
                        # Use the same meta fields as above (best-effort)
                        m0.setdefault("category", getattr(discovered, "category", "general"))
                        m0.setdefault("version", getattr(discovered, "version", "1.0.0"))
                        m0.setdefault("trigger_conditions", getattr(discovered, "trigger_conditions", []) or getattr(discovered, "trigger_keywords", []) or [])
                        m0.setdefault("permissions", getattr(discovered, "permissions", []) or [])
                        m0.setdefault("filesystem", {
                            "skill_dir": getattr(discovered, "skill_dir", None),
                            "skill_md": getattr(discovered, "skill_md_path", None),
                            "references_dir": getattr(discovered, "references_path", None),
                            "scripts_dir": getattr(discovered, "scripts_path", None),
                        })
                        m0.setdefault("impl", "handler")
                        setattr(cfg0, "metadata", m0)
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
                skill_registry.register(skill_obj)
            except Exception as e:
                logging.debug(str(e), exc_info=True)

    # ── Workspace AGENT.md config validation ──
    try:
        workspace_dir = Path(get_aiplat_data_dir("agents"))
        if workspace_dir.exists():
            _run_agent_config_validation(str(workspace_dir), scope="workspace")
    except Exception:
        logging.getLogger(__name__).warning("Workspace agent config validation skipped", exc_info=True)

    # ── Workspace SKILL.md config validation ──
    try:
        workspace_skills_dir = Path(get_aiplat_data_dir("skills"))
        if workspace_skills_dir.exists():
            _run_skill_config_validation(str(workspace_skills_dir), scope="workspace")
    except Exception:
        logging.getLogger(__name__).warning("Workspace skill config validation skipped", exc_info=True)

    # Register discovered agents into registry
    if _agent_discovery:
        from core.apps.agents import create_agent, get_agent_registry as _get_ag_reg
        from core.harness.interfaces import AgentConfig
        agent_registry = get_agent_registry()
        for agent_name, discovered in _agent_discovery._discovered.items():
            try:
                if agent_registry.get(agent_name) is not None:
                    continue
                agent_type = getattr(discovered, 'agent_type', 'base')
                schema = getattr(discovered, 'config_schema', {}) or {}
                agent_config = AgentConfig(
                    name=getattr(discovered, 'display_name', agent_name),
                    model=schema.get('model') or best_model_for_purpose("chat"),
                    metadata={
                        **schema,
                        'category': schema.get('category', ''),
                        'phase': schema.get('phase', ''),
                    }
                )
                agent_instance = create_agent(agent_type=agent_type, config=agent_config)
                agent_registry.register(
                    agent_name,
                    agent_instance,
                    config=agent_config.metadata if isinstance(agent_config.metadata, dict) else {},
                    metadata=discovered,
                    skills=schema.get('skills', schema.get('required_skills', [])),
                    tools=schema.get('tools', schema.get('required_tools', [])),
                    category=schema.get('category', ''),
                    tags=getattr(discovered, 'tags', []),
                    phase=schema.get('phase', ''),
                )
            except Exception as e:
                logging.debug(str(e), exc_info=True)

    # Register discovered agents into SwarmBroker (best-effort, in-memory)
    if _agent_discovery:
        try:
            from core.harness.coordination.swarm_broker import get_swarm_broker
            _swarm = get_swarm_broker()
            for agent_name, discovered in _agent_discovery._discovered.items():
                try:
                    _swarm.register_from_discovered(
                        agent_name,
                        name=getattr(discovered, "display_name", "") or agent_name,
                        description=getattr(discovered, "description", "") or "",
                        tags=getattr(discovered, "tags", None),
                        capabilities=getattr(discovered, "capabilities", None),
                    )
                except Exception as e:
                    logging.debug(
                        "SwarmBroker register skipped for %s: %s",
                        agent_name, e, exc_info=True,
                    )
        except Exception as e:
            logging.debug("SwarmBroker register_from_discovered wiring skipped: %s", e, exc_info=True)

        # Seed DynamicOrchestrator capability map from discovery tags (best-effort)
        try:
            from core.harness.coordination.dynamic_orchestrator import get_dynamic_orchestrator
            orch = get_dynamic_orchestrator()
            orch.seed_from_discovered(
                (name, getattr(d, "tags", None) or [], getattr(d, "capabilities", None) or [])
                for name, d in _agent_discovery._discovered.items()
            )
        except Exception as e:
            logging.debug("DynamicOrchestrator seed_from_discovered wiring skipped: %s", e, exc_info=True)

    # Register all available tools
    registry = get_tool_registry()
    # Inject permission manager to tools (so BaseTool wrapper can enforce when user_id is provided)
    try:
        perm_mgr = get_permission_manager()
        if hasattr(registry, "set_permission_manager"):
            registry.set_permission_manager(perm_mgr)
    except Exception:
        perm_mgr = None
    
    # Built-in tools via create_tool factory
    # NOTE: tool_search is used to discover tools on-demand when tool list is large.
    for tool_type in ["calculator", "search", "tool_search", "file_operations"]:
        try:
            tool = create_tool(tool_type)
            registry.register(tool)
        except ValueError as e:
            logging.getLogger("aiplat.server").debug(
                "Built-in tool '%s' registration skipped: %s", tool_type, e, exc_info=True)
    
    # Tools from dedicated modules (real implementations and stubs)
    _tool_modules = [
        ("core.apps.tools.webfetch", "WebFetchTool", {"timeout": 30000, "max_content_size": 1048576}),
        ("core.apps.tools.http", "HTTPClientTool", {"timeout": 30000, "max_response_size": 10485760}),
        ("core.apps.tools.code", "CodeExecutionTool", {"timeout": 30000}),
        ("core.apps.tools.database", "DatabaseTool", {"timeout": 60000}),
        ("core.apps.tools.browser", "BrowserTool", {"navigation_timeout": 30000}),
        ("core.apps.tools.repo", "RepoTool", {"timeout": 20000}),
        # OpenCode-style skills (discover + lazy load)
        ("core.apps.tools.skill_tools", "SkillFindTool", {}),
        ("core.apps.tools.skill_tools", "SkillLoadTool", {}),
        # P1-3: guarded script runner for skill scripts/
        ("core.apps.tools.skill_script_tools", "SkillRunScriptTool", {"timeout": 20000}),
        # System Graph MCP tools — expose code/capability graph to AI agents
        ("core.apps.tools.sysgraph_tools", "SysGraphContextTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphSearchTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphImpactTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphCallersTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphNodeTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphAffectedTestsTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphReviewTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphDepsTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphDiffTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphRelatedTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphStatsTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphTestsTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphHotspotsTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphFindTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysGraphChurnTool", {}),
        ("core.apps.tools.sysgraph_tools", "SysLspFixTool", {}),
        # Phase 54: Local TTS (Piper)
        ("core.apps.tools.tts", "TTSTool", {}),
        # P0-B3: voice_loop / wake_agent wiring
        ("core.apps.tools.voice_loop_tool", "VoiceLoopTool", {}),
        ("core.apps.tools.wake_agent_tool", "WakeAgentTool", {}),
        # Phase 55: Unified Web Tools (Firecrawl alignment)
        ("core.apps.tools.web.web_search", "WebSearchTool", {}),
        ("core.apps.tools.web.web_crawl", "WebCrawlTool", {}),
        ("core.apps.tools.web.web_crawl", "WebMapTool", {}),
        # P0-2: 意图路由统一检索（AnySearch 借鉴，2026-08-28）
        ("core.apps.tools.routed_retrieve", "RoutedRetrieveTool", {}),
        # 上下文工程 P0：外置压缩锚点按需取回（CCR 同构）
        ("core.apps.tools.compact_retrieve", "RetrieveCompactedTool", {}),
        ("core.apps.tools.kb_tools", "KBIngestTool", {}),
        ("core.apps.tools.kb_tools", "KBQueryTool", {}),
        # v4.3.1 W6 Agent Tool min (appendix F.2)
        ("core.apps.tools.knowledge_agent_tools", "ObjectQueryTool", {}),
        ("core.apps.tools.knowledge_agent_tools", "FunctionCallTool", {}),
        ("core.apps.tools.knowledge_agent_tools", "LinkTraverseTool", {}),
        ("core.apps.tools.knowledge_agent_tools", "ObjectSetAggregateTool", {}),
        ("core.apps.tools.knowledge_agent_tools", "ActionExecuteTool", {}),
    ]
    for module_path, cls_name, kwargs in _tool_modules:
        try:
            import importlib
            module = importlib.import_module(module_path)
            cls = getattr(module, cls_name)
            tool = cls(**kwargs)
            registry.register(tool)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # ── Tool config validation: ensure all registered tools have descriptions ──
    try:
        empty_desc = []
        for name in registry.list_tools():
            tool = registry.get(name)
            if tool:
                desc = getattr(tool, 'description', '') or ''
                if not desc.strip():
                    empty_desc.append(name)
        if empty_desc:
            logging.getLogger(__name__).warning(
                "Tools with empty descriptions: %s. "
                "This wastes context budget as tools without descriptions are harder for LLMs to select.",
                ", ".join(empty_desc)
            )
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Seed default permissions so the system is usable out-of-the-box.
    # Can be disabled by setting AIPLAT_SEED_DEFAULT_PERMISSIONS=false
    seed_enabled = os.getenv("AIPLAT_SEED_DEFAULT_PERMISSIONS", "true").lower() in ("1", "true", "yes", "y")
    if seed_enabled:
        try:
            perm_mgr = perm_mgr or get_permission_manager()
            tool_names = registry.list_tools()
            skill_names = skill_registry.list_skills()
            agent_registry = get_agent_registry()
            agent_names = agent_registry.list_all()
            _seed_default_permissions(
                perm_mgr=perm_mgr,
                tool_names=tool_names,
                skill_names=skill_names,
                agent_names=agent_names,
                users=os.getenv("AIPLAT_DEFAULT_PERMISSION_USERS", "system,admin,anonymous").split(","),
            )
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # Roadmap-2: wire MCP servers into ToolRegistry (background, don't block startup).
    try:
        from core.mcp.runtime_sync import sync_mcp_runtime
        asyncio.create_task(sync_mcp_runtime(mcp_manager=_mcp_manager, workspace_mcp_manager=_workspace_mcp_manager))
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Model discovery now handled by infra ModelManager (env vars + local scan).
    # The legacy ModelRegistry seed below is retired — infra is the single source of truth.

    # Phase-1: wire application runtime into HarnessIntegration (single entry execute)
    try:
        from core.harness.kernel.runtime import set_kernel_runtime

        harness = get_harness()
        rt = KernelRuntime(
            agent_manager=_agent_manager,
            skill_manager=_skill_manager,
            workspace_agent_manager=_workspace_agent_manager,
            workspace_skill_manager=_workspace_skill_manager,
            workspace_mcp_manager=_workspace_mcp_manager,
            mcp_manager=_mcp_manager,
            harness=harness,
            execution_store=_execution_store,
            trace_service=_trace_service,
            approval_manager=_approval_manager,
            plugin_manager=_plugin_manager,
            package_manager=_package_manager,
            workspace_package_manager=_workspace_package_manager,
            memory_manager=_memory_manager,
            knowledge_manager=_knowledge_manager,
            adapter_manager=_adapter_manager,
            harness_manager=_harness_manager,
        )
        # Make runtime available to syscalls / API routers via core.harness.kernel.runtime.get_kernel_runtime().
        set_kernel_runtime(rt)
        # Keep legacy behavior: also attach to harness when supported.
        if hasattr(harness, "attach_runtime"):
            harness.attach_runtime(rt)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Roadmap-3: Jobs/Cron scheduler (default enabled)
    global _job_scheduler
    try:
        enable_jobs = os.getenv("AIPLAT_ENABLE_JOBS", "true").lower() in ("1", "true", "yes", "y")
        if enable_jobs and _execution_store is not None:
            # Initialize SecretsManager for encrypted credential storage
            from core.harness.infrastructure.secrets_manager import get_secrets_manager
            get_secrets_manager()
            # D-vault-1: wire SecretsManager into infra.secrets proxy
            try:
                from core.harness.infrastructure.secret_handle_bridge import wire_secret_resolver

                wire_secret_resolver()
            except Exception as e:
                logging.debug("secret_handle wire skipped: %s", e, exc_info=True)
            # Discover user-defined tools from ~/.aiplat/tools/ (COMPAT gate + report)
            try:
                from core.apps.tools.discovery import get_tool_discovery

                _disc_report = get_tool_discovery().register_with_report()
                n = int(_disc_report.get("registered") or 0)
                _skipped = _disc_report.get("skipped") or []
                logging.getLogger(__name__).info(
                    "tool_discovery registered=%s skipped=%s",
                    n,
                    len(_skipped) if isinstance(_skipped, list) else 0,
                )
            except Exception as e:
                logging.debug(str(e), exc_info=True)
            # MCP server auto-connect
            try:
                from core.apps.tools.mcp_adapter import get_mcp_adapter
                adapter = await get_mcp_adapter()
                tools = await adapter.discover_tools()
                if tools:
                    reg = get_tool_registry()
                    for t in tools:
                        try:
                            from core.apps.tools.discovery import _make_discovery_tool
                            reg.register(_make_discovery_tool(t))
                        except Exception as e:
                            logging.debug(str(e), exc_info=True)
                        logging.info(f"MCP: discovered {len(tools)} tools, registered into ToolRegistry")
            except Exception as e:
                logging.debug(str(e), exc_info=True)
            _job_scheduler = JobScheduler(
                execution_store=_execution_store,
                harness=get_harness(),
                config=SchedulerConfig(
                    poll_interval_seconds=float(os.getenv("AIPLAT_JOBS_POLL_SECONDS", "2") or "2"),
                    batch_size=int(os.getenv("AIPLAT_JOBS_BATCH_SIZE", "20") or "20"),
                ),
            )
            await _job_scheduler.start()

            # Self-evolution cron: background learning & optimization tasks
            try:
                from core.harness.scheduler.cron import get_cron_scheduler, register_builtin_jobs
                cron_sched = get_cron_scheduler()
                await register_builtin_jobs()
                await cron_sched.start()
            except Exception as e:
                logging.debug(str(e), exc_info=True)

            # Initialize artifact registry and embedding provider for cross-process availability
            try:
                from core.harness.artifacts.registry import get_artifact_registry
                get_artifact_registry()
            except Exception as e:
                logging.debug(str(e), exc_info=True)
            try:
                from core.harness.memory.embedding import get_embedding_provider
                get_embedding_provider()
            except Exception as e:
                logging.debug(str(e), exc_info=True)

            # Skill lint-scan cron (opt-out; graded enforcement is on enable, cron is for observability)
            try:
                enable_lint_cron = os.getenv("AIPLAT_ENABLE_SKILL_LINT_CRON", "true").lower() in ("1", "true", "yes", "y")
                if enable_lint_cron:
                    from core.management.job_scheduler import next_run_from_cron

                    job_id = "cron-skill-lint-scan"
                    cron = (os.getenv("AIPLAT_SKILL_LINT_CRON", "0 * * * *") or "0 * * * *").strip()
                    scopes_raw = (os.getenv("AIPLAT_SKILL_LINT_SCOPES", "workspace") or "workspace").strip()
                    scopes = [x.strip() for x in scopes_raw.split(",") if x.strip()]
                    now = time.time()
                    rec = await _execution_store.get_job(job_id)
                    patch = {
                        "name": "Skill Lint Scan",
                        "enabled": True,
                        "cron": cron,
                        "kind": "skill_lint_scan",
                        "target_id": "skill_lint_scan",
                        "user_id": "system",
                        "session_id": "ops",
                        "payload": {"scopes": scopes, "tenant_id": "ops", "actor_id": "system", "job_id": job_id, "cron": cron},
                        "next_run_at": next_run_from_cron(cron, from_ts=now),
                        "updated_at": now,
                    }
                    if rec is None:
                        await _execution_store.create_job({"id": job_id, "created_at": now, **patch})
                    else:
                        await _execution_store.update_job(job_id, patch)
            except Exception as e:
                logging.debug(str(e), exc_info=True)
    except Exception:
        _job_scheduler = None

    # Update runtime in-place now that job_scheduler is available.
    try:
        from core.harness.kernel.runtime import get_kernel_runtime

        rt = get_kernel_runtime()
        if rt is not None:
            setattr(rt, "job_scheduler", _job_scheduler)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # PR-14: background retention pruning loop (opt-in)
    global _ops_prune_task
    try:
        enable_prune = os.getenv("AIPLAT_ENABLE_PRUNE_SCHEDULER", "false").lower() in ("1", "true", "yes", "y")
        interval = float(os.getenv("AIPLAT_PRUNE_INTERVAL_SECONDS", "3600") or "3600")
        if enable_prune and _execution_store is not None and interval > 0:
            async def _prune_loop():
                while True:
                    try:
                        await asyncio.sleep(interval)
                        await _execution_store.prune()
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        # best-effort: never crash the server due to pruning
                        continue

            _ops_prune_task = asyncio.create_task(_prune_loop())
    except Exception:
        _ops_prune_task = None

    # Phase 6.x: Learning metrics snapshot + optional auto-rollback loop (opt-in)
    global _learning_task
    try:
        enable_learning = os.getenv("AIPLAT_ENABLE_LEARNING_SCHEDULER", "false").lower() in ("1", "true", "yes", "y")
        interval = float(os.getenv("AIPLAT_LEARNING_INTERVAL_SECONDS", "600") or "600")
        enable_autorollback = os.getenv("AIPLAT_ENABLE_LEARNING_AUTOROLLBACK", "false").lower() in ("1", "true", "yes", "y")
        require_rb_approval = os.getenv("AIPLAT_LEARNING_AUTOROLLBACK_REQUIRE_APPROVAL", "true").lower() in ("1", "true", "yes", "y")
        if enable_learning and _execution_store is not None and interval > 0:
            from core.learning.autorollback import auto_rollback_regression, compute_exec_metrics

            async def _learning_loop():
                while True:
                    try:
                        await asyncio.sleep(interval)
                        # NOTE: multi-tenant support can be added by enumerating tenants; current default treats "" as tenant.
                        tenant_id = ""
                        rollouts = await _execution_store.list_release_rollouts(tenant_id=tenant_id, target_type="agent", limit=200, offset=0)
                        for ro in (rollouts.get("items") or []):
                            if not isinstance(ro, dict) or not ro.get("enabled"):
                                continue
                            agent_id = str(ro.get("target_id") or "")
                            candidate_id = str(ro.get("candidate_id") or "")
                            if not agent_id or not candidate_id:
                                continue
                            hist, _total = await _execution_store.list_agent_history(agent_id, limit=200, offset=0)
                            # Filter to runs that actually used this candidate (by run metadata.active_release.candidate_id)
                            rows = []
                            for r in hist:
                                meta = r.get("metadata") if isinstance(r.get("metadata"), dict) else {}
                                ar = meta.get("active_release") if isinstance(meta.get("active_release"), dict) else {}
                                cid = ar.get("candidate_id")
                                if cid == candidate_id:
                                    rows.append(r)
                                if len(rows) >= 50:
                                    break
                            m = compute_exec_metrics(rows)
                            if m.get("error_rate") is None:
                                continue
                            er = float(m.get("error_rate") or 0.0)
                            sr = 1.0 - er
                            dur = m.get("avg_duration_ms")
                            await _execution_store.add_release_metric_snapshot(
                                tenant_id=tenant_id,
                                candidate_id=candidate_id,
                                metric_key="error_rate",
                                value=float(er),
                                metadata={"source": "learning_scheduler", "samples": m.get("samples")},
                            )
                            await _execution_store.add_release_metric_snapshot(
                                tenant_id=tenant_id,
                                candidate_id=candidate_id,
                                metric_key="success_rate",
                                value=float(sr),
                                metadata={"source": "learning_scheduler", "samples": m.get("samples")},
                            )
                            if dur is not None:
                                await _execution_store.add_release_metric_snapshot(
                                    tenant_id=tenant_id,
                                    candidate_id=candidate_id,
                                    metric_key="avg_duration_ms",
                                    value=float(dur),
                                    metadata={"source": "learning_scheduler", "samples": m.get("samples")},
                                )
                            # Optional: auto-rollback by regression (best-effort; non-blocking)
                            if enable_autorollback and _approval_manager is not None:
                                try:
                                    await auto_rollback_regression(
                                        store=_execution_store,
                                        approval_manager=_approval_manager,
                                        agent_id=agent_id,
                                        candidate_id=candidate_id,
                                        require_approval=require_rb_approval,
                                        user_id="learning_scheduler",
                                        dry_run=False,
                                    )
                                except Exception as e:
                                    logging.debug(str(e), exc_info=True)
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        # best-effort: never crash server due to learning loop
                        continue

            _learning_task = asyncio.create_task(_learning_loop())
    except Exception:
        _learning_task = None

    # Ensure WAL mode on all known SQLite databases (one-time, startup only)
    try:
        from core.harness.infrastructure.db_utils import ensure_wal_enabled
        # Core execution store
        ensure_wal_enabled()
        # Knowledge bases (tenant-specific paths will be handled on first access)
        kb_base = get_aiplat_data_dir("kb/tenants")
        for root, dirs, files in os.walk(kb_base):
            for f in files:
                if f.endswith(".sqlite3"):
                     ensure_wal_enabled(os.path.join(root, f))
            break  # only top-level; sub-tenants are created on demand
    except Exception:
        logging.debug("WAL enablement scan failed", exc_info=True)

    # Hot-reload: watch code/config files for changes
    try:
        from core.harness.infrastructure.hot_reload import wire_hot_reload
        wire_hot_reload()
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ═══════════════════════════════════════════════════════════════
    # Server is now ready to accept requests.
    # All code below this line is deferred/background initialization
    # that must NOT block request processing.
    # ═══════════════════════════════════════════════════════════════
    global _server_ready
    _server_ready = True
    logging.getLogger(__name__).info("Server ready — accepting requests")

    # ── Orphan pipeline recovery (background, non-blocking) ──
    async def _recover_orphan_pipelines():
        """Recover pipelines stuck after server restart.

        Strategy: mark orphaned runs as 'failed' with descriptive error.
        Users rebuild from the UI — no auto-retrigger (Platform may not be ready).
        """
        await asyncio.sleep(20)  # extended: Platform takes 30-45s to start
        try:
            from core.harness.execution.pipeline_run_store import get_pipeline_run_store
            store = get_pipeline_run_store()
            orphans = store.list_orphan_runs()

            for run_id in orphans:
                run = store.get_run_by_id(run_id)
                if not run:
                    continue

                stages = store.get_stages(run_id)
                idx = run.get("current_stage_idx", 0)
                has_progress = any(
                    s.get("artifact_output") or s.get("status") == "completed"
                    for s in stages
                )

                if has_progress:
                    store.update_run_phase(
                        run_id, "failed",
                        f"Pipeline interrupted at stage {idx} by server restart"
                    )
                    logging.getLogger(__name__).warning(
                        "Orphan run %s: interrupted at stage %d, marked failed",
                        run_id[:12], idx)
                else:
                    store.update_run_phase(
                        run_id, "failed",
                        "Server restart before pipeline started"
                    )
                    logging.getLogger(__name__).debug(
                        "Orphan run %s: no progress, marked failed", run_id[:12])

            if orphans:
                logging.getLogger(__name__).warning(
                    "Recovered %d orphan pipeline(s)", len(orphans))

        except Exception:
            logging.getLogger(__name__).debug(
                "Orphan pipeline recovery skipped", exc_info=True)

    asyncio.create_task(_recover_orphan_pipelines())

    # ── Stdio JSON-RPC kernel (P0-a, 对标 Codex app-server; AIPLAT_STDIO_KERNEL=1 启用) ──
    # 外部程序 spawn `python -m core.acp.stdio_server` 即可使用（独立进程入口）；
    # 此处仅做进程内实例创建与 env 日志提示，供 server 生命周期内复用。
    if os.environ.get("AIPLAT_STDIO_KERNEL", "false").lower() in ("1", "true", "yes"):
        try:
            from core.api.core_facade import start_stdio_kernel
            _stdio_kernel = start_stdio_kernel()
            logging.info("stdio JSON-RPC kernel ready (AIPLAT_STDIO_KERNEL=1); use `python -m core.acp.stdio_server` for stdio transport")
        except Exception as e:
            logging.warning("stdio kernel init failed: %s", str(e)[:200], exc_info=True)

    # ── Docs → Wiki auto-sync (v2.3) ──
    # B: 启动时自动导入 docs/ 到 Wiki（可通过 AIPLAT_DOCS_AUTO_SYNC=false 关闭）
    #    使用后台线程执行，避免阻塞 health check
    if os.environ.get("AIPLAT_DOCS_AUTO_SYNC", "true").lower() in ("true", "1", "yes"):
        async def _bg_sync_docs():
            try:
                from core.apps.evaluation.docs_sync import sync_docs_to_wiki
                import asyncio as _asyncio
                result = await _asyncio.to_thread(sync_docs_to_wiki)
                if result.get("created", 0) > 0:
                    logging.info("Docs startup sync: %d pages created/updated", result["created"])
                if result.get("errors", 0) > 0:
                    logging.warning("Docs startup sync: %d errors", result["errors"])
            except Exception as e:
                logging.warning("Docs startup sync failed: %s", str(e)[:200], exc_info=True)
        # Wiki doc sync — defer to background for fast startup
        async def _bg_sync_docs_deferred():
            await asyncio.sleep(30)  # delay to keep startup responsive
            await _bg_sync_docs()
        asyncio.create_task(_bg_sync_docs_deferred())
    # C: 文件变更监视（可通过 AIPLAT_DOCS_WATCH=false 关闭）
    if os.environ.get("AIPLAT_DOCS_WATCH", "true").lower() in ("true", "1", "yes"):
        try:
            from core.apps.evaluation.docs_sync import start_docs_watcher
            start_docs_watcher()
        except Exception as e:
            logging.debug("Docs watcher skipped: %s", str(e)[:200], exc_info=True)

    # Cache warming: pre-build knowledge graphs on startup to avoid cold-start latency
    # ── Graph warmup disabled by default (saves ~100MB startup memory) ──
    # Both code_graph and capability_graph are lazily loaded on first API request.
    # 2026-08-28: 预热默认开启（AIPLAT_WARM_GRAPHS 默认 true）——避免冷启动首请求
    # 触发同步全量构建（5 仓库可达数十秒）导致诊断端点 502；预热在后台线程完成。
    if os.environ.get("AIPLAT_WARM_GRAPHS", "true").lower() in ("true", "1", "yes"):
        try:
            import asyncio as _aw
            def _warm_code_graph():
                from core.harness.knowledge.code_graph import build_graph, default_roots, repo_root
                r = repo_root()
                roots = [(r / d).resolve() for d in default_roots()]
                build_graph(r, roots)
            def _warm_cap_graph():
                from core.harness.knowledge.capability_graph import build_capability_graph
                build_capability_graph()
            import asyncio
            asyncio.create_task(asyncio.to_thread(_warm_code_graph))
            asyncio.create_task(asyncio.to_thread(_warm_cap_graph))
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # SLA Monitor: background thread scans state_history for time_elapsed triggers
    try:
        from core.apps.evaluation.sla_monitor import start as start_sla_monitor
        start_sla_monitor()
        log.info("SLA monitor started (background thread)")

        # v2.8: Auto-populate registry maturity fields on first startup
        from core.harness.knowledge.domain_router import DomainRouter
        DomainRouter().refresh_domain_maturity()
        log.info("Domain maturity populated in registry")
    except Exception as e:
        logging.debug("SLA monitor startup skipped: %s", e)

    # Governance pipeline: scheduled governance cycle (v2.8)
    governance_cron_hours = float(os.getenv("AIPLAT_GOVERNANCE_CRON_HOURS", "24") or "24")
    if governance_cron_hours > 0:
        async def _governance_cron_loop():
            await asyncio.sleep(120)  # delay initial run
            while True:
                try:
                    from core.apps.evaluation.governance_pipeline import run_all_domains
                    results = await run_all_domains()
                    critical = [r for r in results if r.health_level == "critical"]
                    if critical:
                        log.warning("Governance cron: %d domain(s) in critical health", len(critical))
                    log.info("Governance cron completed: %d domains checked", len(results))
                    # v2.9: Knowledge drift monitoring + auto-rebuild
                    try:
                        from core.apps.evaluation.staleness_monitor import (
                            aggregate_stale_summary,
                            auto_rebuild_stale_tenants,
                        )
                        # 为什么：N09 K15 — cron 枚举 kb/tenants/*/kb.sqlite3，禁止只扫 default
                        summary = await asyncio.to_thread(aggregate_stale_summary)
                        if summary["total_stale"] > 0:
                            log.warning(
                                "Knowledge drift: %d/%d pages flagged stale across %d tenants",
                                summary["total_stale"],
                                summary["total_scanned"],
                                len(summary.get("tenant_ids") or []),
                            )
                            if summary["drift_ratio"] >= 0.3:
                                log.info(
                                    "Aggregate drift ratio %.1f%% exceeds threshold, "
                                    "triggering per-tenant auto-rebuild...",
                                    summary["drift_ratio"] * 100,
                                )
                                rebuild = await auto_rebuild_stale_tenants()
                                log.info(
                                    "Auto-rebuild: %d built, %d errors (tenants=%s)",
                                    rebuild.get("rebuilt", 0),
                                    rebuild.get("errors", 0),
                                    rebuild.get("tenants_checked"),
                                )
                    except Exception:
                        logging.debug("Governance cron: staleness monitor failed", exc_info=True)
                    try:
                        from core.apps.evaluation.config_drift_detector import ConfigDriftDetector
                        cdetector = ConfigDriftDetector()
                        csummary = await asyncio.to_thread(cdetector.get_drift_summary)
                        if csummary["total_drifts"] > 0:
                            log.info("Config drift: %d agents with drift (%d total)",
                                     csummary["agents_with_drift"], csummary["total_drifts"])
                    except Exception:
                        logging.debug("Governance cron: config drift detection failed", exc_info=True)
                    # v2.9: P2 Error-to-Fix + P3 SelfHealGate
                    try:
                        from core.apps.evaluation.self_heal_gate import SelfHealGate
                        from core.apps.evaluation.constraint_validator import ConstraintValidator
                        gate = SelfHealGate()
                        validator = ConstraintValidator()
                        issues = await asyncio.to_thread(validator.scan_all)
                        for issue in issues:
                            if issue.level in ("CRITICAL", "HIGH"):
                                gate.apply(issue.issue_type, {
                                    "source": issue.source, "detail": issue.detail})
                        log.info("SelfHeal: %d constraint issues checked", len(issues))
                    except Exception:
                        logging.debug("Governance cron: self-heal/constraint check failed", exc_info=True)
                    # v3.0: Ontology audit + adoption metrics
                    try:
                        from core.apps.evaluation.ontology_audit import OntologyAuditor
                        from core.apps.evaluation.adoption_metrics import AdoptionTracker
                        auditor = OntologyAuditor()
                        tracker = AdoptionTracker()
                        for domain_id in await asyncio.to_thread(auditor.list_domains):
                            try:
                                report = await asyncio.to_thread(auditor.audit_domain, domain_id)
                                if report.get("orphan_count", 0) > 0:
                                    log.info("OntologyAudit: %s orphans=%d classes=%d", 
                                             domain_id, report["orphan_count"], report["class_count"])
                            except Exception:
                                logging.debug("Governance cron: ontology audit failed for %s", domain_id, exc_info=True)
                        adoption = await asyncio.to_thread(tracker.compute_metrics)
                        log.info("AdoptionMetrics: usage=%d grill_rate=%.2f", 
                                 adoption.get("agent_usage", 0), adoption.get("grill_rate", 0))
                    except Exception:
                        logging.debug("Governance cron: adoption metrics failed", exc_info=True)
                except Exception as e:
                    logging.debug("Governance cron error: %s", e)
                await asyncio.sleep(governance_cron_hours * 3600)
        asyncio.create_task(_governance_cron_loop())
        log.info("Governance cron started (interval=%sh)", governance_cron_hours)

    # Phase 41: External system auto-discovery listener
    if os.getenv("AIPLAT_DISCOVERY_ENABLED", "true").lower() in ("1", "true", "yes"):
        try:
            from core.harness.infrastructure.discovery_listener import get_discovery_listener
            listener = get_discovery_listener()
            asyncio.create_task(listener.start())
            log.info("DiscoveryListener started (watch dir=%s)",
                     get_aiplat_data_dir("datasources/auto_discovered"))
        except Exception as e:
            logging.debug("DiscoveryListener startup skipped: %s", e)

    # Agent event ingress: file inbox (+ optional Kafka/Redis) → run_workspace_agent
    if os.getenv("AIPLAT_AGENT_EVENT_INGRESS", "false").lower() in ("1", "true", "yes", "y"):
        try:
            from core.harness.infrastructure.agent_event_ingress import get_agent_event_ingress
            ingress = get_agent_event_ingress()
            asyncio.create_task(ingress.start())
            log.info(
                "AgentEventIngress started (inbox=%s)",
                os.path.expanduser(
                    os.getenv(
                        "AIPLAT_AGENT_EVENT_INBOX",
                        get_aiplat_data_dir("agent_events/inbox"),
                    )
                ),
            )
        except Exception as e:
            logging.debug("AgentEventIngress startup skipped: %s", e)

    # Cross-graph ontology bridge: scan AGENT.md/SKILL.md for dependency triples
    try:
        async def _bootstrap_ontology_triples():
            from core.apps.evaluation.triple_scanner import scan_and_populate
            stats = await scan_and_populate()
            if stats.get("total_triples", 0) > 0:
                log.info(f"Ontology bridge: {stats['total_triples']} triples indexed")
        asyncio.create_task(_bootstrap_ontology_triples())
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Auto-diagnostic scheduler: runs diagnostics periodically in background
    # Controlled by AIPLAT_ENABLE_AUTO_DIAG (default: true) and AIPLAT_AUTO_DIAG_INTERVAL_SECONDS (default: 300)
    global _diag_task
    _diag_task = None
    try:
        enable_auto_diag = os.getenv("AIPLAT_ENABLE_AUTO_DIAG", "true").lower() in ("1", "true", "yes", "y")
        diag_interval = float(os.getenv("AIPLAT_AUTO_DIAG_INTERVAL_SECONDS", "300") or "300")
        if enable_auto_diag and diag_interval > 0:
            async def _auto_diag_loop():
                # Wait for first run (spread out from startup)
                await asyncio.sleep(60)
                while True:
                    try:
                        import core.api.routers.diagnostics as _diag_mod
                        # Run in thread to avoid blocking event loop
                        import threading as _th
                        def _run():
                            import asyncio as _aio
                            _loop = _aio.new_event_loop()
                            try:
                                result = _loop.run_until_complete(_diag_mod._run_diag_impl(quick=True))
                                _diag_mod._DIAG_CACHE = result
                                _diag_mod._DIAG_CACHE_TS = __import__('time').time()
                                _diag_mod._save_diag_cache()
                                _diag_mod._append_diag_history(result)
                            finally:
                                _loop.close()
                        _th.Thread(target=_run, daemon=True).start()
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:
                        logging.debug(str(e), exc_info=True)
                    await asyncio.sleep(diag_interval)
            _diag_task = asyncio.create_task(_auto_diag_loop())
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Cron loader: scan ~/.aiplat/cron/*.yaml and register jobs (A2.3 kanban+cron)
    try:
        from core.harness.scheduler.cron_loader import load_cron_from_profile
        load_cron_from_profile()
    except Exception as e:
        logging.debug("Cron loader skipped: %s", e)

    # PR: Scheduled auto-heal — periodically run SystemHealer to detect+fix issues
    try:
        from core.apps.evaluation.system_diagnostician import SystemDiagnostician, SystemHealer
        _heal_interval = int(os.getenv("AIPLAT_AUTO_HEAL_INTERVAL", "3600"))  # default 1h
        async def _auto_heal_loop():
            while True:
                await asyncio.sleep(_heal_interval)
                try:
                    diag = SystemDiagnostician().diagnose()
                    if diag.get("findings"):
                        healer = SystemHealer()
                        result = healer.auto_heal(diag)
                        if result.get("auto_fixed"):
                            logging.getLogger("auto_heal").info(
                                "Auto-heal: fixed %d issues", result["auto_fixed"])
                except Exception:
                    logging.getLogger("auto_heal").debug("skipped", exc_info=True)
        asyncio.create_task(_auto_heal_loop())
        logging.getLogger("auto_heal").info("Started (interval=%ds)", _heal_interval)
    except Exception as e:
        logging.getLogger("auto_heal").debug("skipped: %s", e)

    # Wake scheduler: autonomous idle-wake trigger (A1.4 zero-token)
    try:
        from core.harness.scheduler.wake_scheduler import get_wake_scheduler
        ws = get_wake_scheduler()
        if ws.enabled:
            asyncio.create_task(ws.start())
            logger.info("Wake scheduler started (idle=%ds)", ws._WakeScheduler__idle_seconds)
    except Exception as e:
        logging.debug("Wake scheduler skipped: %s", e)

    # Phase 40: Autonomous goal executor — background loop for auto-improvement
    try:
        from core.harness.optimization.goal_executor import get_goal_executor
        executor = get_goal_executor()
        executor.enabled = True
        executor.start()
        interval_min = getattr(executor, '_interval', 3600) // 60
        logger.info("GoalExecutor started (interval=%dmin, auto-execute=on)", interval_min)
    except Exception as e:
        logging.debug("GoalExecutor startup skipped: %s", e)

    from core.harness.observation.event_bus import EventBus
    EventBus.start()

    # 为什么：GraphSync 订的是 observability.events.EventBus（RESOURCE bus），
    # 与上方 observation.event_bus 同名不同类；必须单独 await start 才有派发循环。
    _resource_bus = None
    try:
        from core.harness.observability.events import EventBus as ResourceEventBus
        _resource_bus = ResourceEventBus.get_instance()
        await _resource_bus.start()
        logger.info("Resource EventBus started (observability.events for graph sync)")
    except Exception as e:
        logging.warning("Resource EventBus startup skipped: %s", e)

    # Phase 36: GossipProtocol — cross-instance knowledge sync (D-axis L5)
    try:
        from core.harness.memory.gossip_protocol import get_gossip_protocol
        _gossip = get_gossip_protocol()
        await _gossip.start()
        logger.info("GossipProtocol started (push-pull sync for cross-instance knowledge)")
    except Exception as e:
        logging.debug("GossipProtocol startup skipped: %s", e)

    # Start wiki background task worker (metrics rebuild, auto-atomize)
    try:
        from core.harness.knowledge._bg_tasks import start_worker as _wiki_bg_start
        await _wiki_bg_start()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    
    # Wire graph sync handler to keep capability + code graphs in sync with resource mutations
    try:
        from core.harness.knowledge.graph_sync import GraphSyncHandler
        await GraphSyncHandler.wire()
    except Exception as e:
        logging.warning("GraphSyncHandler wire failed: %s", e, exc_info=True)

    # Start Loop Scheduler (cron + webhook triggers)
    try:
        from core.harness.execution.event_loop import start_loop_scheduler
        start_loop_scheduler(interval=60)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Start EvolutionEngine nightly cron
    _evolution_task = None
    try:
        from core.harness.evo_compute.evolution_engine import get_evolution_engine
        engine = get_evolution_engine()
        _cron_hour = int(os.getenv("AIPLAT_EVOLUTION_CRON_HOUR", "3"))
        _last_run_file = get_aiplat_data_dir("evolution/last_run.json")

        # Read last run date (YYYY-MM-DD) to prevent double-runs
        _last_run_date = ""
        try:
            import json as _json
            os.makedirs(os.path.dirname(_last_run_file), exist_ok=True)
            if os.path.isfile(_last_run_file):
                with open(_last_run_file) as f:
                    data = _json.load(f)
                _last_run_date = data.get("date", "")
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

        async def _evolution_cron():
            import time, json as _json
            nonlocal _last_run_date
            while True:
                now = time.localtime()
                today = time.strftime("%Y-%m-%d")
                # Wide window: hour >= cron_hour AND not already run today
                if now.tm_hour >= _cron_hour and _last_run_date != today:
                    try:
                        result = await engine.nightly_evolution()
                        # Persist last run evidence
                        _last_run_date = today
                        with open(_last_run_file, "w") as f:
                            _json.dump({
                                "date": today,
                                "run_id": getattr(result, "run_id", ""),
                                "status": getattr(result, "status", ""),
                                "step_count": len(getattr(result, "steps", [])),
                            }, f)
                        logging.getLogger("aiplat.evolution").info(
                            "Evolution completed: %s (date=%s)", result.run_id if hasattr(result, 'run_id') else '?', today
                        )
                    except Exception:
                        logging.getLogger("aiplat.evolution").error("Evolution failed", exc_info=True)
                await asyncio.sleep(60)
        _evolution_task = asyncio.create_task(_evolution_cron())
        logging.getLogger("aiplat.server").info("EvolutionEngine cron started (hour=%d)", _cron_hour)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Start EnterpriseGateway (Phase 2.3)
    try:
        from core.gateway import get_enterprise_gateway, FeishuAdapter, WeComAdapter, SlackAdapter
        gateway = get_enterprise_gateway()
        feishu_webhook = os.getenv("AIPLAT_FEISHU_WEBHOOK", "").strip()
        wecom_webhook = os.getenv("AIPLAT_WECOM_WEBHOOK", "").strip()
        slack_token = os.getenv("AIPLAT_SLACK_BOT_TOKEN", "").strip()
        if feishu_webhook:
            gateway.register("feishu", FeishuAdapter(webhook_url=feishu_webhook))
        if wecom_webhook:
            gateway.register("wecom", WeComAdapter(webhook_url=wecom_webhook))
        if slack_token:
            gateway.register("slack", SlackAdapter(bot_token=slack_token))
        if feishu_webhook or wecom_webhook or slack_token:
            await gateway.start()
            logging.getLogger("aiplat.gateway").info(
                f"EnterpriseGateway started: {len(gateway._adapters)} channels")
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Start ProcessRegistry health monitor (P2-21)
    try:
        from core.harness.infrastructure.process_registry import get_process_registry
        pr = get_process_registry()
        await pr.start_health_monitor()
        logging.getLogger("aiplat.process").info("ProcessRegistry health monitor started")
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Start TrendDetector (entropy trend awareness — detects error-rate volatility)
    try:
        from core.harness.infrastructure.trend_detector import get_trend_detector
        td = get_trend_detector()
        await td.start()
        logging.getLogger("aiplat.trends").info("TrendDetector started")
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Start DocumentQualityMonitor (proactive parsing quality degradation detection)
    try:
        from core.apps.document.doc_quality_monitor import get_doc_quality_monitor
        dqm = get_doc_quality_monitor()
        await dqm.start()
        logging.getLogger("aiplat.quality").info("DocumentQualityMonitor started")
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Initialize WikiQualityMonitor (content fidelity vs source documents)
    try:
        from core.apps.evaluation.wiki_quality_monitor import get_wiki_quality_monitor
        get_wiki_quality_monitor()
        logging.getLogger("aiplat.quality").info("WikiQualityMonitor initialized")
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    yield

    _server_ready = False
    # Shutdown background services
    EventBus.stop()
    try:
        from core.harness.observability.events import EventBus as ResourceEventBus
        await ResourceEventBus.get_instance().stop()
    except Exception as e:
        logging.debug("ResourceEventBus stop skipped: %s", e, exc_info=True)
    try:
        from core.apps.document.doc_quality_monitor import get_doc_quality_monitor
        dqm = get_doc_quality_monitor()
        await dqm.stop()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        from core.harness.infrastructure.trend_detector import get_trend_detector
        td = get_trend_detector()
        await td.stop()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        from core.harness.infrastructure.process_registry import get_process_registry
        pr = get_process_registry()
        await pr.stop_health_monitor()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        from core.harness.ontology_engine.state_history import close_connection
        close_connection()
        logging.debug("state_history connection closed")
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        from core.harness.knowledge._bg_tasks import stop_worker as _wiki_bg_stop
        await _wiki_bg_stop()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        if _job_scheduler is not None:
            await _job_scheduler.stop()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        from core.harness.scheduler.cron import get_cron_scheduler
        await get_cron_scheduler().stop()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    # Cancel + await long-running background tasks so they unwind before the event
    # loop closes — prevents leaked while-True tasks accumulating across reload(server).
    # Uses contextlib.suppress (explicit intent) rather than bare except-pass.
    with suppress(Exception):
        if _ops_prune_task is not None:
            _ops_prune_task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await _ops_prune_task
    with suppress(Exception):
        if _learning_task is not None:
            _learning_task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await _learning_task
    with suppress(Exception):
        if _diag_task is not None:
            _diag_task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await _diag_task
    with suppress(Exception):
        if _evolution_task is not None:
            _evolution_task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await _evolution_task
    # Release loaded models (Ollama GPU/RAM + local LLM in-process memory)
    try:
        from infra.llm.providers.openai_compatible import OpenAICompatibleClient
        result = OpenAICompatibleClient.unload_ollama_models()
        if result["unloaded"]:
            logging.info("Unloaded Ollama models: %s", ", ".join(result["unloaded"]))
        if result["errors"]:
            logging.debug("Ollama unload errors: %s", result["errors"])
    except Exception as e:
        logging.debug("Ollama unload skipped: %s", str(e)[:200], exc_info=True)
    try:
        from infra.llm.providers.local import LocalLLMClient
        LocalLLMClient.clear_cache()
        logging.debug("LocalLLMClient cache cleared")
    except Exception as e:
        logging.debug("LocalLLMClient cleanup skipped: %s", str(e)[:200], exc_info=True)


app = FastAPI(
    title="aiPlat-core API",
    description="Core layer API for Agent, Skill, Tool, Memory, Knowledge, and Harness management",
    version="0.1.0",
    lifespan=lifespan,
)

from core.api.bind_gate import CoreTokenMiddleware  # noqa: E402
from core.api.routers.eval_legacy_shim import EvalCoreLegacyDeprecationMiddleware  # noqa: E402

app.add_middleware(CoreTokenMiddleware)
app.add_middleware(EvalCoreLegacyDeprecationMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("AIPLAT_CORS_ORIGINS", "*").split(","),
    allow_credentials=os.getenv("AIPLAT_CORS_CREDENTIALS", "false").lower() in ("1", "true", "yes"),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Reject requests before server is fully initialized
app.add_middleware(ServerReadinessMiddleware)

# 协议级背压：并发 inflight 超限 → 429 + Retry-After（指数退避语义，对齐 -32001）
app.add_middleware(BackpressureMiddleware)

# ── OpenTelemetry + Prometheus (Phase 0.2) ────────────────────────────
# Lazy-load to avoid import overhead when disabled.
_OTEL_ENABLED = os.getenv("AIPLAT_OTEL_ENABLED", "false").lower() in ("1", "true", "yes")
_PROM_ENABLED = os.getenv("AIPLAT_PROMETHEUS_ENABLED", "true").lower() in ("1", "true", "yes")

if _OTEL_ENABLED:
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        FastAPIInstrumentor.instrument_app(app)
    except ImportError:
        pass  # noqa: optional-dependency

if _PROM_ENABLED:
    try:
        from prometheus_fastapi_instrumentator import Instrumentator
        _instrumentator = Instrumentator(
            should_group_status_codes=False,
            should_ignore_untemplated=True,
        )
        _instrumentator.instrument(app).expose(app, endpoint="/metrics")
    except ImportError:
        pass  # noqa: optional-dependency

api_router = APIRouter(prefix="/api/core")


@api_router.post("/ops/prune")
async def ops_prune():
    """Prune execution history data (best-effort)."""
    try:
        store = get_execution_store()
        result = await store.prune()
        return {"status": "ok", "pruned": result}
    except Exception as e:
        return {"status": "error", "detail": str(e)}

# Dynamic router autodiscovery — one import replaces 63 individual router imports.
# Each router module in core.api.routers/ is auto-discovered and registered.
# Reduces static import edges from 63→1, improving code graph health score.
import importlib
import pkgutil
import core.api.routers as _routers_pkg

_routers_pkg_path = getattr(_routers_pkg, '__path__', [])
for _finder, _name, _ispkg in pkgutil.iter_modules(_routers_pkg_path, _routers_pkg.__name__ + "."):
    if _name.startswith("__"):
        continue
    try:
        _mod = importlib.import_module(_name)
        _router = getattr(_mod, "router", None)
        if _router is not None:
            api_router.include_router(_router)
    except Exception as e:
        import logging
        logging.warning("Failed to auto-load router %s: %s", _name, e, exc_info=True)


def _runtime_env() -> str:
    """Runtime environment string for policy gates (dev/staging/prod)."""
    from core.mcp.prod_policy import runtime_env

    return runtime_env()


def _inject_http_request_context(payload: Any, http_request: Request, *, entrypoint: str) -> Any:
    """
    Best-effort: inject tenant/actor/request identity from headers into payload.context.
    Used for PR-01 tenant/actor propagation into harness/syscalls.
    """
    if not isinstance(payload, dict):
        return payload
    try:
        ctx = payload.get("context") if isinstance(payload.get("context"), dict) else {}
        ctx = dict(ctx) if isinstance(ctx, dict) else {}
        ctx.setdefault("entrypoint", str(entrypoint or "api"))

        # Spoofable identity only via actor_from_http (DEV_MODE / identity secret).
        actor = _actor_from_http_dep(http_request, payload)
        tenant_id = actor.get("tenant_id")
        actor_id = actor.get("actor_id")
        actor_role = actor.get("actor_role")
        req_id = http_request.headers.get("X-AIPLAT-REQUEST-ID") or http_request.headers.get("x-aiplat-request-id")
        if tenant_id:
            ctx.setdefault("tenant_id", str(tenant_id))
        if actor_id:
            ctx.setdefault("actor_id", str(actor_id))
        if actor_role:
            ctx.setdefault("actor_role", str(actor_role))
        if req_id:
            ctx.setdefault("request_id", str(req_id))
        payload["context"] = ctx
    except Exception:
        return payload
    return payload


def _rbac_actor_from_http(http_request: Request, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return _actor_from_http_dep(http_request, payload)


async def _rbac_guard(
    *,
    http_request: Request,
    payload: Optional[Dict[str, Any]],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Optional[JSONResponse]:
    """
    返回 JSONResponse 表示拒绝；返回 None 表示允许继续。
    enforced 模式：直接 403
    warn 模式：写审计但不阻断
    """
    return await _rbac_guard_dep(
        http_request=http_request,
        payload=payload,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        run_id=run_id,
    )


async def _audit_execute(
    *,
    http_request: Request,
    payload: Optional[Dict[str, Any]],
    resource_type: str,
    resource_id: str,
    resp: Dict[str, Any],
    action: Optional[str] = None,
) -> None:
    """PR-06: enterprise audit for execute entrypoints (best-effort)."""
    if not _execution_store:
        return
    try:
        actor = _rbac_actor_from_http(http_request, payload)
        await _execution_store.add_audit_log(
            action=action or f"execute_{resource_type}",
            status=str(resp.get("legacy_status") or resp.get("status") or ("ok" if resp.get("ok") else "failed")),
            tenant_id=str(actor.get("tenant_id") or "") or None,
            actor_id=str(actor.get("actor_id") or "") or None,
            actor_role=str(actor.get("actor_role") or "") or None,
            resource_type=str(resource_type),
            resource_id=str(resource_id),
            request_id=str(resp.get("request_id") or "") or (http_request.headers.get("X-AIPLAT-REQUEST-ID") or http_request.headers.get("x-aiplat-request-id")),
            run_id=str(resp.get("run_id") or resp.get("execution_id") or "") or None,
            trace_id=str(resp.get("trace_id") or "") or None,
            detail={
                "status": resp.get("status"),
                "legacy_status": resp.get("legacy_status"),
                "error": resp.get("error"),
            },
        )
    except Exception:
        return


def _normalize_run_status_v2(*, ok: bool, legacy_status: Optional[str], error_code: Optional[str]) -> str:
    s = str(legacy_status or "").lower().strip()
    c = str(error_code or "").upper().strip()
    if s in {"accepted", "queued"}:
        return RunStatus.accepted.value
    if s in {"running"}:
        return RunStatus.running.value
    if s in {"approval_required", "waiting_approval"} or c == "APPROVAL_REQUIRED":
        return RunStatus.waiting_approval.value
    if s in {"timeout"} or c == "TIMEOUT":
        return RunStatus.timeout.value
    if ok:
        return RunStatus.completed.value
    if s in {"publish_required", "blocked"} or c == "PUBLISH_REQUIRED":
        return RunStatus.aborted.value
    if s in {"aborted"}:
        return RunStatus.aborted.value
    return RunStatus.failed.value


def _normalize_run_error(*, code: Optional[str], message: Optional[str], detail: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not code and not message and not detail:
        return None
    return {"code": str(code or "EXECUTION_FAILED"), "message": str(message or "Execution failed"), "detail": detail or None}


def _wrap_execution_result_as_run_summary(result: Any) -> Dict[str, Any]:
    """
    PR-02: Run Contract v2
    Return: {ok, run_id, trace_id, status, output, error{code,message,detail}, ...legacy fields...}
    """
    payload = dict(getattr(result, "payload", None) or {}) if isinstance(getattr(result, "payload", None), dict) else {}
    # Determine ok semantics: allow payload override
    ok0 = bool(getattr(result, "ok", False))
    if payload.get("ok") is False:
        ok0 = False
    legacy_status = payload.get("status")
    # Run id: prefer ExecutionResult.run_id then payload
    run_id = (
        getattr(result, "run_id", None)
        or payload.get("run_id")
        or payload.get("execution_id")
        or payload.get("executionId")
        or new_prefixed_id("run")
    )
    trace_id = getattr(result, "trace_id", None) or payload.get("trace_id")

    # Error normalization
    err_detail = getattr(result, "error_detail", None) if isinstance(getattr(result, "error_detail", None), dict) else None
    # payload may already have structured error
    err_obj = payload.get("error") if isinstance(payload.get("error"), dict) else None
    err_code = None
    err_msg = None
    if isinstance(err_obj, dict):
        err_code = err_obj.get("code")
        err_msg = err_obj.get("message")
        err_detail = err_obj.get("detail") if isinstance(err_obj.get("detail"), dict) else (err_detail or None)
    else:
        err_code = payload.get("error_code") or (err_detail or {}).get("code") if isinstance(err_detail, dict) else None
        err_msg = payload.get("error_message") or (err_detail or {}).get("message") if isinstance(err_detail, dict) else None
        if not err_msg:
            err_msg = getattr(result, "error", None)
    run_status = _normalize_run_status_v2(ok=ok0, legacy_status=legacy_status, error_code=err_code)

    out = dict(payload)
    out.setdefault("legacy_status", legacy_status)
    out["ok"] = ok0
    out["run_id"] = str(run_id)
    out["trace_id"] = trace_id
    out["status"] = run_status
    out["output"] = payload.get("output")
    if ok0:
        out["error"] = None
    else:
        out["error"] = _normalize_run_error(code=err_code, message=err_msg, detail=err_detail)
    # Keep old aliases for compatibility
    if not ok0:
        out.setdefault("error_detail", out.get("error"))
        out.setdefault("error_message", (out.get("error") or {}).get("message") if isinstance(out.get("error"), dict) else None)
        out.setdefault("error_code", (out.get("error") or {}).get("code") if isinstance(out.get("error"), dict) else None)
    return out


async def _audit_event(kind: str, name: str, status: str, *, args: Dict[str, Any] | None = None, result: Dict[str, Any] | None = None, error: str | None = None) -> None:
    """Best-effort append to ExecutionStore syscall_events for auditability."""
    try:
        if not _execution_store:
            return
        await _execution_store.add_syscall_event(
            {
                "kind": kind,
                "name": name,
                "status": status,
                "args": args or {},
                "result": result or {},
                "error": error,
            }
        )
    except Exception:
        return


async def _record_changeset(
    *,
    name: str,
    target_type: str,
    target_id: str,
    status: str = "success",
    args: Dict[str, Any] | None = None,
    result: Dict[str, Any] | None = None,
    error: str | None = None,
    trace_id: str | None = None,
    run_id: str | None = None,
    user_id: str = "admin",
    session_id: str | None = None,
    approval_request_id: str | None = None,
    tenant_id: str | None = None,
) -> None:
    from core.governance.changeset import record_changeset

    return await record_changeset(
        store=_execution_store,
        name=name,
        target_type=target_type,
        target_id=target_id,
        status=status,
        args=args,
        result=result,
        error=error,
        trace_id=trace_id,
        run_id=run_id,
        user_id=user_id,
        session_id=session_id,
        approval_request_id=approval_request_id,
        tenant_id=tenant_id,
    )


def _new_change_id() -> str:
    return f"chg-{uuid.uuid4().hex[:12]}"


def _governance_links(
    *,
    change_id: str | None = None,
    approval_request_id: str | None = None,
    run_id: str | None = None,
    trace_id: str | None = None,
) -> Dict[str, Any]:
    return _gov.governance_links(
        change_id=str(change_id) if change_id else None,
        approval_request_id=str(approval_request_id) if approval_request_id else None,
        run_id=str(run_id) if run_id else None,
        trace_id=str(trace_id) if trace_id else None,
    )


def _change_links(change_id: str) -> Dict[str, Any]:
    return _gov.change_links(str(change_id))


def _is_approval_resolved_approved(approval_request_id: str) -> bool:
    """
    仅用于仍在 server.py 内的少量遗留端点（例如 signature gate）。
    Router 化的模块应各自通过 KernelRuntime.approval_manager 判断。
    """
    if not approval_request_id or not _approval_manager:
        return False
    from core.harness.infrastructure.approval.types import RequestStatus

    r = _approval_manager.get_request(str(approval_request_id))
    if not r:
        return False
    return r.status in (RequestStatus.APPROVED, RequestStatus.AUTO_APPROVED)


# ==================== Permission Management ====================
#
# Moved to: core.api.routers.permissions


# ==================== Agent / Workspace Agent Endpoints ====================
#
# Moved to:
# - core.api.routers.agents (engine scope: /agents*)
# - core.api.routers.workspace_agents (workspace scope: /workspace/agents*)
#
# ==================== Remaining Endpoints ====================
#
# All API endpoints have been moved to `core.api.routers.*`.
#
# `core/server.py` is now responsible only for:
# - constructing FastAPI app
# - wiring runtime dependencies (KernelRuntime)
# - including routers


# ==================== Skill Management ====================
#
# Engine scope (/skills*) endpoints are implemented in core.api.routers.engine_skills
#
# Workspace scope (/workspace/skills/meta/*, /workspace/skills/installer/*, /workspace/skills/governance-preview)
# endpoints are implemented in core.api.routers.workspace_skills_meta


# ==================== Trace / Graph Persistence ====================
#
# Moved to: core.api.routers.executions_trace


# ==================== Memory / Knowledge / Adapters / Harness ====================
#
# Moved to:
# - core.api.routers.memory
# - core.api.routers.knowledge
# - core.api.routers.adapters
# - core.api.routers.harness（harness_admin 未挂载副本已删除）


# /tools* endpoints moved to core.api.routers.tools


# ==================== Gateway / Channels (Roadmap-3) ====================
# (migrated) Gateway endpoints moved to aiPlat-platform/api/routers/gateway.py


# ==================== Skill Packs + Long-term Memory (Roadmap-4 minimal) ====================
#
# Moved to: core.api.routers.skill_packs


# /memory/longterm* endpoints moved to core.api.routers.memory

# ==================== Health Check ====================
#
# Moved to: core.api.routers.health


# ==================== Ops: Export / Retention (PR-14) ====================
#
# Moved to: core.api.routers.ops_exports
#
# Root endpoint moved to: core.api.routers.root


# ── Gateway execute (HTTP entry point for platform's internal agent/skill execution) ──
from core.harness.kernel.types import ExecutionRequest  # noqa: E402
from core.harness.integration import get_harness  # noqa: E402
from core.api.utils.run_contract import wrap_execution_result_as_run_summary  # noqa: E402

# ── Health check endpoints ──────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Simple liveness probe — returns 200 if the server is running."""
    return {"status": "ok", "service": "aiPlat-core"}

@app.get("/api/core/health")
async def core_health_check():
    """Core layer health with component status."""
    try:
        from core.harness.kernel.runtime import get_kernel_runtime
        rt = get_kernel_runtime()
        store_ok = getattr(rt, "execution_store", None) is not None
    except Exception:
        store_ok = False
    return {
        "status": "healthy",
        "service": "aiPlat-core",
        "components": {
            "execution_store": "ok" if store_ok else "unavailable",
        },
    }

@app.post("/api/core/gateway/execute")
async def gateway_execute(http_request: Request, body: Dict[str, Any] = None):
    """Execute agent/skill/tool via HTTP — used by platform's conversations/kb modules.

    Args:
        http_request: http_request 参数。
        body: 请求体。
    """
    if not body:
        raise HTTPException(status_code=400, detail="body_required")
    # Read cross-service tracing ID from platform proxy headers
    req_id = (
        http_request.headers.get("X-AIPLAT-REQUEST-ID")
        or http_request.headers.get("x-aiplat-request-id")
    )
    from core.harness.utils.execute_session import mint_execute_session_id

    kind = str(body.get("kind") or "agent")
    target_id = str(body.get("target_id") or "")
    exec_req = ExecutionRequest(
        kind=kind,
        target_id=target_id,
        payload=body.get("payload", {}),
        user_id=body.get("user_id", "system"),
        session_id=mint_execute_session_id(
            kind=kind,
            target_id=target_id,
            session_id=body.get("session_id"),
        ),
        request_id=req_id,
    )
    result = await get_harness().execute(exec_req)
    return wrap_execution_result_as_run_summary(result)


@app.get("/api/core/gateway/dlq")
async def gateway_dlq_list():
    """List dead-letter queue entries."""
    from core.gateway import get_enterprise_gateway
    gw = get_enterprise_gateway()
    entries = gw.get_dlq() if gw else []
    return {"entries": entries, "total": len(entries)}


@app.delete("/api/core/gateway/dlq/{entry_id}")
async def gateway_dlq_delete(entry_id: str):
    """Delete a DLQ entry.

    Args:
        entry_id: entry 标识。
    """
    from core.gateway import get_enterprise_gateway
    gw = get_enterprise_gateway()
    if not gw or not gw.delete_dlq_entry(entry_id):
        raise HTTPException(status_code=404, detail=f"DLQ entry {entry_id} not found")
    return {"id": entry_id, "status": "deleted"}


@app.post("/api/core/gateway/dlq/{entry_id}/retry")
async def gateway_dlq_retry(entry_id: str):
    """Retry a DLQ entry.

    Args:
        entry_id: entry 标识。
    """
    from core.gateway import get_enterprise_gateway
    gw = get_enterprise_gateway()
    if not gw:
        raise HTTPException(status_code=503, detail="Gateway not available")
    result = await gw.retry_dlq_entry(entry_id)
    return result


@app.get("/api/core/quota/snapshot")
async def quota_snapshot(tenant_id: str = Query(DomainRouter.default_tenant())):
    """Return a quota snapshot — aggregate execution store stats.

    Args:
        tenant_id: 租户 ID。
    """
    try:
        import time as _time
        store = get_execution_store()
        stats = await store.get_syscall_event_stats(window_hours=720, top_n=500)
        total_events = stats.get("total", 0) if isinstance(stats, dict) else 0
        by_kind = stats.get("by_kind", {}) if isinstance(stats, dict) else {}
        return {
            "tenant_id": tenant_id,
            "version": 1,
            "quota": {"total_events": total_events, "by_kind": by_kind},
            "updated_at": _time.time(),
        }
    except Exception:
        return {"tenant_id": tenant_id, "version": 1, "quota": {}, "updated_at": 0}


@app.get("/api/core/quota/usage")
async def quota_usage(
    tenant_id: str = Query(DomainRouter.default_tenant()),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """Return quota usage items — paginated execution event stats.

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    try:
        store = get_execution_store()
        stats = await store.get_syscall_event_stats(window_hours=720, top_n=limit + offset)
        items = []
        if isinstance(stats, dict):
            by_kind = stats.get("by_kind", {})
            for kind, count in list(by_kind.items())[offset:offset+limit]:
                items.append({"tenant_id": tenant_id, "day": "", "metric_key": kind, "count": count})
        total = len(by_kind) if isinstance(stats, dict) and "by_kind" in stats else 0
        return {"items": items, "total": total, "limit": limit, "offset": offset}
    except Exception:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}


app.include_router(api_router)

# Kanban task board (A2.3 看板+Cron)
try:
    from core.api.routers.kanban import router as kanban_router
    api_router.include_router(kanban_router)
except Exception as e:
    logging.debug("Kanban router: %s", e)

# Pipeline execution API (POST /run, GET /state, POST /cancel)
try:
    from core.api.routers.pipeline_execution import router as pipeline_exec_router
    api_router.include_router(pipeline_exec_router)
except Exception as e:
    logging.debug("Pipeline execution router: %s", e)

# Capability admin API (scan/read/manage core_guarantees)
try:
    from core.api.routers.capability_admin import router as cap_admin_router
    api_router.include_router(cap_admin_router)
except Exception as e:
    logging.debug("Capability admin router: %s", e)

# FDE Toolkit (Field Deployment Engineer — unified entry point)
# Routers are registered via apps.fde.__init__.py → router_registry.register()
# which decouples core server startup from platform-specific router imports.
# Uses importlib to avoid creating a static import edge in the code graph.
try:
    import importlib
    importlib.import_module("apps.fde")  # triggers router + handler registration
    from core.api.router_registry import mount_all
    mount_all(app)
except Exception as e:
    logging.warning(str(e), exc_info=True)

# Wiki API (knowledge base endpoints)
try:
    from core.api.routers.wiki import router as wiki_router
    api_router.include_router(wiki_router)
except Exception as e:
    logging.debug("Wiki router: %s", e)

# ARCH v1.2: core kb_eval stub removed — EvalCoreLegacyDeprecationMiddleware 308 → platform

# System self-evolution (core capability, not FDE-specific)
try:
    from core.api.routers.system import router as system_router
    api_router.include_router(system_router)
    # Start the self-evolution background scheduler (zero token cost)
    from core.api.routers.system import start_background_scheduler
    start_background_scheduler(interval_seconds=3600)
except Exception as e:
    logging.debug("System router: %s", e)

# A2A Protocol — Google Agent-to-Agent standard (external agent interoperability)
try:
    from core.apps.a2a import a2a_router
    app.include_router(a2a_router)
except Exception as e:
    logging.debug(str(e), exc_info=True)

# ── Unified Ontology Query API — 跨域 SPO 三元组查询 ──────────
try:
    from core.api.routers.ontology_routes import router as ontology_router
    app.include_router(ontology_router, prefix="/api/core/ontology")
except Exception as e:
    logging.debug(str(e), exc_info=True)


# ── Digital Human Voice Chat WebSocket ─────────────────────────
try:
    from fastapi import WebSocket, WebSocketDisconnect
    from core.apps.digital_human.service.voice_pipeline import voice_chat_handler

    @app.websocket("/ws/voice-chat")
    async def ws_voice_chat(websocket: WebSocket):
        # P2-1 修复: WS 鉴权 — 配置 AIPLAT_VOICE_WS_TOKEN 后，客户端必须在 query/token
        # 或首次消息携带同名令牌，否则拒绝握手。未配置令牌时保持开放（开发/内网兼容）。
        import os as _os, json as _json
        _expected = _os.getenv("AIPLAT_VOICE_WS_TOKEN", "").strip()
        if _expected:
            _provided = (websocket.query_params.get("token") or "").strip()
            if not _provided:
                # 允许首帧携带 {"type":"auth","token":"..."}，但需在 accept 前不可读帧；
                # 因此仅支持 query/token 或 subprotocol——WebSocket 规范下握手前只能读 query。
                await websocket.close(code=4401, reason="missing token")
                return
            if _provided != _expected:
                await websocket.close(code=4403, reason="invalid token")
                return
        await websocket.accept()
        try:
            await voice_chat_handler(websocket)
        except WebSocketDisconnect:
            pass  # noqa: normal-disconnect
        except Exception as e:
            logging.getLogger("aiplat.digital_human").warning(
                "WebSocket error: %s", e)
        finally:
            try:
                await websocket.close()
            except Exception:
                logging.debug("WebSocket close failed", exc_info=True)

except Exception as e:
    logging.getLogger("aiplat.digital_human").debug(
        "Voice chat WebSocket skipped: %s", e)


def run_server(host: str = "127.0.0.1", port: int = 8002):
    """Run the server (loopback by default; non-loopback needs API token).

    Args:
        host: host 参数。
        port: port 参数。
    """
    from core.api.bind_gate import assert_core_bind_allowed

    assert_core_bind_allowed(host)
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()

