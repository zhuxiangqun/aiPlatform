"""
CoreFacade — stable public API for platform to access core capabilities.

All platform→core imports MUST go through this facade, not directly into
core.harness.*, core.apps.*, or core.adapters.*. Per CLAUDE.md §5.30 Rule 4.

Intent-level API: core/api/intents.py is the PREFERRED entry point for
all AI interactions (chat, execute, query). Use intents.core_chat() instead
of chat_conversation() or CoreFacade.core_chat().

PipelineSession — the sole interface for pipeline execution.
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import logging
from core.harness.utils.llm_env import get_llm_api_key, get_llm_base_url
from core.harness.utils.model_injection import best_model_for_purpose
from core.harness.knowledge.ontology_yaml_gate import LiveYamlDirectWriteDenied, assert_live_yaml_write
from core.apps.evaluation.ontology_case_learning import (  # noqa: F401 — facade re-export / wiring
    OntologyCase,
    format_cases_for_context,
    record_case_from_action,
)
from core.apps.evaluation.staleness_monitor import (  # noqa: F401 — facade re-export / wiring
    StalenessMonitor,
    list_kb_tenant_ids,
)
from core.apps.evaluation.code_review_gold import GoldCase, GoldFinding  # noqa: F401 — facade re-export / wiring
from core.harness.knowledge.domain_router import DomainRouter  # noqa: F401 — facade re-export / signature SSOT


# ═══════════════════════════════════════════════════════════════
# Handler Registry — platform modules push capabilities to core.
# Direction: platform → core (correct). Zero core→platform imports.
# ═══════════════════════════════════════════════════════════════
#
# Runtime extension slot (P2-A2 design): registration is gated on the
# handler's defining module — dangerous stdlib modules (os/sys/subprocess/
# shutil/builtins) are rejected, mirroring action_contract.DANGEROUS. Data
# handlers (plain dict/list) are allowed from any module; callables must
# originate from a trusted platform/core prefix.

_HANDLER_ALLOWED_MODULES = (
    "core.",            # core-facade internal / core-provided handlers
    "apps.",            # platform app modules (apps.fde.*, apps.learning.*)
    "auth.",            # platform auth module
    "builder.",         # platform builder module
    "custom_handlers",  # action-contract custom handler namespace
)

_HANDLER_DANGEROUS_MODULES = (
    "os.", "sys.", "subprocess.", "shutil.", "builtins.",
)

_handlers: Dict[str, Any] = {}

_log = logging.getLogger("aiplat.core_facade")


def register_handler(name: str, handler: Any) -> None:
    """Register a handler from platform layer into CoreFacade.

    Called by platform module __init__.py during import.
    Direction: platform → core (符合单向依赖).

    Runtime extension slot (P2-A2): callable handlers are gated on their
    defining module — dangerous stdlib modules are rejected at registration
    time so dispatch() can never invoke os/sys/subprocess/etc. via this slot.

    Args:
        name: Handler name used by dispatch()
        handler: Callable or data to return on dispatch
    """
    if name in _handlers:
        _log.warning("Handler '%s' already registered, overwriting", name)
    if callable(handler):
        module = getattr(handler, "__module__", "") or ""
        if any(module.startswith(d) for d in _HANDLER_DANGEROUS_MODULES):
            raise ValueError(
                f"Handler '{name}' rejected: defining module '{module}' is "
                f"in the dangerous set {_HANDLER_DANGEROUS_MODULES} (runtime "
                f"extension slot does not allow arbitrary code execution)"
            )
        if not any(module.startswith(a) for a in _HANDLER_ALLOWED_MODULES):
            _log.warning(
                "Handler '%s' registered from unvetted module '%s' "
                "(allowed: %s)", name, module, _HANDLER_ALLOWED_MODULES)
    _handlers[name] = handler

def dispatch(name: str, *args: Any, **kwargs: Any) -> Any:
    """Dispatch a registered handler by name.

    Called by core modules (system.py, builder.py, etc.) to
    access platform capabilities without importing platform directly.

    Args:
        name: Handler name registered by platform module
        *args, **kwargs: Passed to callable handlers
    """
    handler = _handlers.get(name)
    if handler is None:
        raise KeyError(
            f"Handler '{name}' not registered. "
            f"Ensure the platform module providing it is imported "
            f"(e.g., import apps.fde). Registered handlers: {list(_handlers.keys())}")
    if callable(handler):
        return handler(*args, **kwargs)
    return handler


def get_default_model() -> Any:
    """Create a default model adapter from environment variables."""
    from core.harness.execution.pipeline_engine import PipelineEngine
    return PipelineEngine._load_default_model()


def create_pipeline_engine(
    config: Any,
    model: Any = None,
    skill_loader: Any = None,
) -> Any:
    """Create a PipelineEngine instance. Use this instead of importing。

    Args:
        config: config 参数。
        model: 模型名。
        skill_loader: skill_loader 参数。
    """
    from core.harness.execution.pipeline_engine import PipelineEngine
    return PipelineEngine(config=config, model=model, skill_loader=skill_loader)


def register_pipeline(project_id: str, engine: Any) -> None:
    """Register a running pipeline engine (pipeline registry singleton).

    Args:
        project_id: project 标识。
        engine: engine 参数。
    """
    from core.harness.execution.pipeline_engine import register_pipeline as _r
    _r(project_id, engine)


def get_running_pipeline(project_id: str) -> Any:
    """Get the running pipeline engine for a project, if any.

    Args:
        project_id: project 标识。
    """
    from core.harness.execution.pipeline_engine import get_running_pipeline as _g
    return _g(project_id)


def unregister_pipeline(project_id: str) -> None:
    """Unregister a finished/terminated pipeline engine.

    Args:
        project_id: project 标识。
    """
    from core.harness.execution.pipeline_engine import unregister_pipeline as _u
    _u(project_id)


def get_pipeline_healing_stats() -> dict:
    """Get PipelineEngine._healing_stats (diagnostics health check)."""
    from core.harness.execution.pipeline_engine import PipelineEngine
    return getattr(PipelineEngine, '_healing_stats', {})


def get_pipeline_run_store() -> Any:
    """Get the pipeline run store singleton."""
    from core.harness.execution.pipeline_run_store import get_pipeline_run_store as _g
    return _g()


def create_agent(
    agent_type: str,
    config: Any = None,
    model: Any = None,
    system_prompt: str = "",
) -> Any:
    """Create an agent instance by type.

    Args:
        agent_type: agent_type 参数。
        config: config 参数。
        model: 模型名。
        system_prompt: system_prompt 参数。
    """
    from core.harness.interfaces.agent import AgentConfig
    from core.harness.registry.registry_loader import load_agent_types

    types = load_agent_types()
    canonical = types.resolve(agent_type)

    if isinstance(config, dict):
        config = AgentConfig(
            name=config.get("name", "agent"),
            model=config.get("model") or best_model_for_purpose("chat"),
            temperature=float(config.get("temperature", 0.3)),
            max_tokens=int(config.get("max_tokens", 4096)),
            timeout=int(config.get("timeout", 600)),
            metadata=config.get("metadata", {}),
        )
    elif config is None:
        config = AgentConfig(name="agent", temperature=0.3, timeout=600)

    # Dispatch: canonical type → agent class
    _DISPATCH = {
        "conversational": lambda: __import__("core.apps.agents.conversational", fromlist=["create_conversational_agent"]).create_conversational_agent(config=config, model=model, system_prompt=system_prompt),
        "plan_execute":    lambda: __import__("core.apps.agents.plan_execute", fromlist=["PlanExecuteAgent"]).PlanExecuteAgent(config=config, model=model),
        "react":           lambda: __import__("core.apps.agents.react", fromlist=["ReActAgent"]).ReActAgent(config=config, model=model),
        "rag":             lambda: __import__("core.apps.agents.rag", fromlist=["RAGAgent"]).RAGAgent(config=config, model=model),
        "multi_agent":     lambda: __import__("core.apps.agents.multi_agent", fromlist=["MultiAgent"]).MultiAgent(config=config, model=model),
        "materials_chat":  lambda: __import__("core.apps.agents.materials_chat", fromlist=["MaterialsChatAgent"]).MaterialsChatAgent(config=config, model=model),
    }

    factory = _DISPATCH.get(canonical)
    if factory is not None:
        return factory()

    # Fallback: conversational (already resolved unknown types)
    import logging
    logging.getLogger("core_facade").warning(
        "No dispatch for agent_type '%s' (canonical='%s') — falling back to conversational",
        agent_type, canonical)
    from core.apps.agents.conversational import create_conversational_agent
    return create_conversational_agent(config=config, model=model, system_prompt=system_prompt)


def get_skill_registry() -> Any:
    """Get the global SkillRegistry singleton."""
    from core.apps.skills import get_skill_registry as _get
    return _get()


def get_tool_registry() -> Any:
    """Get the global ToolRegistry singleton."""
    from core.apps.tools.base import get_tool_registry as _get
    return _get()


def get_model_manager() -> Any:
    """Get the global ModelManager from infra (unique source of truth for models)."""
    from infra.management.model.manager import ModelManager
    return ModelManager()


def get_llm_manager() -> Any:
    """Get the LLMManager class from infra (LLM usage stats, health)."""
    from infra.management.llm.manager import LLMManager
    return LLMManager


def get_database_manager() -> Any:
    """Get the DatabaseManager class from infra (DB connection pool stats, health)."""
    from infra.management.database.manager import DatabaseManager
    return DatabaseManager


def get_vector_manager() -> Any:
    """Get the VectorManager class from infra (vector store stats, health)."""
    from infra.management.vector.manager import VectorManager
    return VectorManager


def get_cache_manager() -> Any:
    """Get the DefaultCacheManager class from infra (cache hit rates, stats)."""
    from infra.cache.manager import DefaultCacheManager
    return DefaultCacheManager


# ═══════════════════════════════════════════════════════════════
# Core subsystem access — canonical entry points for core modules
# ═══════════════════════════════════════════════════════════════

def get_policy_gate() -> Any:
    """Get PolicyGate singleton — security/access control for all syscalls."""
    from core.harness.infrastructure.gates.policy_gate import PolicyGate
    return PolicyGate()


def get_hallucination_tracker() -> Any:
    """Get HallucinationTracker for NLI fact-checking in RAG responses."""
    from core.apps.evaluation.hallucination_tracker import HallucinationTracker
    return HallucinationTracker()


def get_code_graph() -> Any:
    """Get CodeGraph for repository import graph analysis."""
    from core.harness.knowledge.code_graph import build_graph, repo_root, default_roots
    repo = repo_root()
    roots = [(repo / r).resolve() for r in default_roots()]
    return build_graph(repo, roots)


def build_security_view(**kwargs: Any) -> Any:
    """Compile deterministic security view (secview.v1) from code_graph.

    Args:
        kwargs: kwargs 参数。
    """
    from core.apps.evaluation.security_view import build_security_view as _build

    return _build(**kwargs).to_dict()


def get_security_view(**kwargs: Any) -> Any:
    """Return cached-or-fresh security view dict (secview.v1).

    Args:
        kwargs: kwargs 参数。
    """
    return build_security_view(**kwargs)


def security_view_digest(**kwargs: Any) -> Any:
    """Token-budgeted digest for Agent plan stage.

    Args:
        kwargs: kwargs 参数。
    """
    from core.apps.evaluation.security_view import (
        build_security_view as _build,
        compact_security_digest,
    )

    sv = _build(**kwargs)
    return compact_security_digest(sv)


def _run_async_handler(coro: Any) -> Any:
    import asyncio
    import concurrent.futures

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def run_security_plan(**kwargs: Any) -> Any:
    """Phase B plan stage (deterministic handler). Returns filtered digest dict.

    Args:
        kwargs: kwargs 参数。
    """
    from core.engine.skills.security_plan.handler import execute as _plan_execute

    return _run_async_handler(_plan_execute(dict(kwargs)))


def run_security_review_dry(**kwargs: Any) -> Any:
    """Phase B(+optional C) dry-run: plan→trace→critique→report→evidence.

    Args:
        kwargs: kwargs 参数。
    """
    from core.engine.skills.security_critique.handler import execute as _critique
    from core.engine.skills.security_evidence.handler import (
        execute as _evidence,
        merge_evidence_into_report,
    )
    from core.engine.skills.security_plan.handler import execute as _plan
    from core.engine.skills.security_report.handler import execute as _report
    from core.engine.skills.security_trace.handler import execute as _trace

    phase_c = bool(kwargs.pop("phase_c_enabled", False) or kwargs.pop("enabled", False))
    plan_kwargs = dict(kwargs)

    plan = _run_async_handler(_plan(plan_kwargs))
    trace = _run_async_handler(_trace({"security_plan": plan}))
    critique = _run_async_handler(
        _critique({"security_plan": plan, "security_trace": trace})
    )
    report = _run_async_handler(
        _report(
            {
                "security_plan": plan,
                "security_trace": trace,
                "security_critique": critique,
            }
        )
    )
    evidence = _run_async_handler(
        _evidence(
            {
                "security_report": report,
                "security_critique": critique,
                "enabled": phase_c,
                "max_findings": int(kwargs.get("max_findings") or 5),
            }
        )
    )
    if evidence.get("enabled"):
        report = merge_evidence_into_report(report, evidence)
    return {
        "status": "ok",
        "phase": "C" if evidence.get("enabled") else "B",
        "security_plan": plan,
        "security_trace": trace,
        "security_critique": critique,
        "security_report": report,
        "security_evidence": evidence,
    }


def get_domain_router() -> Any:
    """Get DomainRouter for multi-domain classification (process singleton)."""
    from core.harness.knowledge.domain_router import get_domain_router as _get

    return _get()


def domain_router_route_stats() -> Dict[str, Any]:
    """Process-wide DomainRouter T1/T2/T3 + T2 boundary/reject + T3 latency (Ollaya Phase 0)."""
    from core.harness.knowledge.domain_router import get_domain_router as _get

    return dict(_get().route_stats() or {})


def decision_shadow_status() -> Dict[str, Any]:
    """Muted decision-shadow skeleton status (default off; classify not hooked)."""
    from core.harness.decision_shadow import get_shadow_dispatcher

    return dict(get_shadow_dispatcher().status() or {})


def decision_shadow_try_enqueue(payload: Dict[str, Any]) -> bool:
    """Non-blocking enqueue probe (honors enabled=false; no classify hook).

    Args:
        payload: 载荷 dict。
    """
    from core.harness.decision_shadow import get_shadow_dispatcher

    return bool(get_shadow_dispatcher().try_enqueue(dict(payload or {})))


def independent_decide(
    *,
    kind: str,
    decision_state: str,
    trigger: str = "",
    candidates: Any = None,
    candidate_labels: Any = None,
    options: Any = None,
    query_hash: str = "",
    timeout_ms: Any = None,
    extra: Any = None,
) -> Dict[str, Any]:
    """平台统一第三方裁决（Ollaya typed decide；≠ 评审 Agent）。

    Args:
        kind: 题型包（answer_audit_tri_state / factory_hitl_prereview / …）。
        decision_state: 证据文本。
        trigger: 可选触发名。
        candidates: choice 候选。
        candidate_labels: 候选说明。
        options: 审计选项。
        query_hash: 可选追踪键。
        timeout_ms: 可选超时覆盖。
        extra: 附加 payload 字段。
    """
    from core.harness.decision_shadow import independent_decide as _fn

    return dict(
        _fn(
            kind=kind,
            decision_state=decision_state,
            trigger=trigger,
            candidates=candidates,
            candidate_labels=candidate_labels,
            options=options,
            query_hash=query_hash,
            timeout_ms=timeout_ms,
            extra=extra,
        )
        or {}
    )


def get_skill_registry() -> Any:
    """Get SkillRegistry for skill discovery and management."""
    from core.harness.integration import get_skill_registry
    return get_skill_registry()


def verify_skill_acceptance(skill_id: str) -> Dict[str, Any]:
    """Run SkillVerifier five-check acceptance and return a report dict.

    Args:
        skill_id: Skill identifier to verify.

    Returns:
        VerifyReport.to_dict() payload (checks / overall / suggestion).
    """
    from core.apps.skills.skill_verify import SkillVerifier

    return SkillVerifier().verify(str(skill_id or "")).to_dict()


def get_system_diagnostician() -> Any:
    """Get SystemDiagnostician for cross-subsystem health checks."""
    from core.apps.evaluation.system_diagnostician import SystemDiagnostician
    return SystemDiagnostician()


def get_wiki_retriever() -> Any:
    """Get WikiPageRetriever for domain-aware knowledge retrieval."""
    from core.harness.knowledge.wiki_retriever import WikiPageRetriever
    return WikiPageRetriever()


def get_context_bus() -> Any:
    """Get ContextBus for field-assessment knowledge injection."""
    from core.harness.knowledge.context_bus import assemble_field_assessment
    return assemble_field_assessment


def resolve_graph_tenant(params: Any = None) -> str:
    """Resolve tenant for GraphIndex loads (CoreFacade canonical; N09 K31).

    Args:
        params: 可选 skill/上下文参数。

    Returns:
        非空租户 id。
    """
    from core.harness.knowledge.context_bus import _resolve_graph_tenant
    return _resolve_graph_tenant(params)


def get_skill_marketplace(db_path: str = "") -> Any:
    """Get SkillMarketplace (P1-A5 agentskills.io 对接, CoreFacade canonical 入口).

    Args:
        db_path: db_path 参数。
    """
    from core.apps.learning.skill_marketplace import SkillMarketplace
    return SkillMarketplace(db_path=db_path) if db_path else SkillMarketplace()


def marketplace_create_submission(
    *,
    submission_id: str,
    tenant_id: str,
    skill_id: str,
    test_result: Optional[Dict[str, Any]] = None,
    db_path: str = "",
) -> Dict[str, Any]:
    """Persist a marketplace publish submission (pending_review).

    Args:
        submission_id: Unique submission id.
        tenant_id: Tenant id.
        skill_id: Skill under review.
        test_result: Optional SkillSimulator payload.
        db_path: Optional marketplace.db override.
    """
    mkt = get_skill_marketplace(db_path=db_path)
    return mkt.create_submission(
        submission_id=submission_id,
        tenant_id=tenant_id,
        skill_id=skill_id,
        test_result=test_result,
    )


def marketplace_list_submissions(
    *,
    status: str = "",
    limit: int = 50,
    db_path: str = "",
) -> List[Dict[str, Any]]:
    """List marketplace publish submissions.

    Args:
        status: Optional status filter.
        limit: Max rows.
        db_path: Optional marketplace.db override.
    """
    mkt = get_skill_marketplace(db_path=db_path)
    return mkt.list_submissions(status=status, limit=limit)


def marketplace_decide_submission(
    submission_id: str,
    *,
    decision: str,
    decided_by: str = "admin",
    reason: str = "",
    db_path: str = "",
) -> Dict[str, Any]:
    """Approve or reject a pending marketplace submission.

    Args:
        submission_id: Submission id.
        decision: ``approve`` or ``reject``.
        decided_by: Actor id.
        reason: Optional note.
        db_path: Optional marketplace.db override.
    """
    mkt = get_skill_marketplace(db_path=db_path)
    return mkt.decide_submission(
        submission_id,
        decision=decision,
        decided_by=decided_by,
        reason=reason,
    )


def marketplace_list_listed_skills(*, limit: int = 50, db_path: str = "") -> List[Dict[str, Any]]:
    """Skills with marketplace listed=1 visibility.

    Args:
        limit: Max rows.
        db_path: Optional marketplace.db override.
    """
    mkt = get_skill_marketplace(db_path=db_path)
    return mkt.list_listed_skills(limit=limit)


def list_pending_heal_fixes() -> Any:
    """List pending self-heal fixes awaiting human approval."""
    from core.apps.evaluation.self_heal_gate import SelfHealGate
    return SelfHealGate().list_pending()


def approve_heal_fix(fix_id: str) -> Any:
    """Approve and apply a pending self-heal fix.

    Args:
        fix_id: fix 标识。
    """
    from core.apps.evaluation.self_heal_gate import SelfHealGate
    return SelfHealGate().approve_fix(fix_id)


def reject_heal_fix(fix_id: str, reason: str = "") -> Any:
    """Reject a pending self-heal fix.

    Args:
        fix_id: fix 标识。
        reason: reason 参数。
    """
    from core.apps.evaluation.self_heal_gate import SelfHealGate
    return SelfHealGate().reject_fix(fix_id, reason)


def get_fde_pipeline_health() -> Any:
    """Get FDE pipeline health stats (via handler registry)."""
    return dispatch("fde_pipeline_health")


def get_fde_health() -> Any:
    """Get full FDE health check (via handler registry)."""
    return dispatch("fde_health")


def fde_clarify(**kwargs: Any) -> Any:
    """Run FDE clarification (via handler registry).

    Args:
        kwargs: kwargs 参数。
    """
    return dispatch("fde_clarify", **kwargs)


def get_builder_project_service() -> Any:
    """Get builder project service (via handler registry)."""
    return dispatch("builder_project_service")


def get_route_permissions() -> Any:
    """Get route permissions from platform auth (via handler registry)."""
    return dispatch("route_permissions")


def get_method_restrictions() -> Any:
    """Get method restrictions from platform auth (via handler registry)."""
    return dispatch("method_restrictions")


def llm_generate(model: Any, prompt: Any, **kwargs: Any) -> Any:
    """Call LLM through the syscall boundary. Use this instead of importing。

    Args:
        model: 模型名。
        prompt: prompt 参数。
        kwargs: kwargs 参数。
    """
    from core.harness.syscalls.llm import sys_llm_generate
    return sys_llm_generate(model, prompt, **kwargs)

# Alias for platform code that was batch-migrated from core.harness.syscalls.llm
sys_llm_generate = llm_generate


def envelope_status_summary() -> Dict[str, Any]:
    """OS Capability Envelope 诊断摘要（矩阵版本 + 计数 + 近样本）。

    Returns:
        含 matrix_version / counters / recent 的字典。
    """
    from core.harness.assembly.envelope import envelope_status_summary as _sum

    return _sum()


def list_envelope_families(*, plane: str = "") -> List[Dict[str, Any]]:
    """列出 OS Envelope 能力族（可按 plane 过滤）。

    Args:
        plane: always|gated|offline；空=全部。

    Returns:
        能力族字典列表。
    """
    from core.harness.assembly.envelope import list_envelope_families as _list

    return _list(plane=plane or None)


def resolve_envelope_session_id(
    session_id: Optional[str] = None,
    *,
    trace_context: Optional[Dict[str, Any]] = None,
) -> Any:
    """解析信封 session_id（arg → trace → ActiveRequestContext）。

    Args:
        session_id: 显式会话 id。
        trace_context: 可选 trace 字典。

    Returns:
        ``(session_id_or_none, source)``。
    """
    from core.harness.assembly.envelope import resolve_envelope_session_id as _resolve

    return _resolve(session_id, trace_context=trace_context)


def build_context_bus_overlay(
    *,
    tenant_id: str = "",
    route: str = "",
) -> Any:
    """OS Envelope ContextBus slim → ephemeral 文本。

    Args:
        tenant_id: 租户 hint。
        route: 弱 domain hint。

    Returns:
        ``(overlay_text, diagnostics)``。
    """
    from core.harness.assembly.envelope import build_context_bus_overlay as _build

    return _build(tenant_id=tenant_id, route=route)


def external_tokens_from_run_state(state: Any) -> int:
    """从 pipeline run state 取 external tokens（§F；优先 budget_rollups）。

    Args:
        state: pipeline state 或含 ``budget_rollups`` / ``stage_tokens`` 的 dict。

    Returns:
        该次 run 的 external 合计；无法判定则为 0。
    """
    from core.harness.assembly.budget_ledger import (
        external_tokens_from_run_state as _ext,
    )

    return _ext(state)


def build_external_baseline_receipt(
    samples: Any,
    *,
    label: str = "baseline",
    team_id: str = "default",
    force_full_rebuild: bool = True,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """构造 §F external-token 软基线回执（中位数，非合入硬门）。

    Args:
        samples: 各次 run 的 external 合计，或含 ``external_tokens`` 的 dict。
        label: 回执标签（before/after）。
        team_id: 团队配置 id。
        force_full_rebuild: 是否声明强制全量重建口径。
        meta: 附加元数据。

    Returns:
        可 JSON 落盘的回执 dict。
    """
    from core.harness.assembly.budget_ledger import (
        build_external_baseline_receipt as _build,
    )

    return _build(
        samples,
        label=label,
        team_id=team_id,
        force_full_rebuild=force_full_rebuild,
        meta=meta,
    )


def compare_external_baselines(
    baseline: Dict[str, Any],
    after: Dict[str, Any],
) -> Dict[str, Any]:
    """对比 before/after §F 回执，计算 external 降幅（软目标报告）。

    Args:
        baseline: ``build_external_baseline_receipt`` 产出（改前）。
        after: 改后同口径回执。

    Returns:
        含 ratio / pct_drop 的对比 dict。
    """
    from core.harness.assembly.budget_ledger import (
        compare_external_baselines as _cmp,
    )

    return _cmp(baseline, after)


# ═══════════════════════════════════════════════════════════════
# core_chat() — intent-level agent conversation entry.
# Automatically activates Memory, Trace, AgentRegistry, Skills.
# (chat_conversation() removed — use intents.core_chat() directly)
# ═══════════════════════════════════════════════════════════════

class ChatContext:
    """Intent-level chat context. Application only declares intent;
    CoreFacade automatically activates all relevant subsystems."""

    def __init__(
        self,
        *,
        agent_name: str,
        session_id: str,
        user_input: str,
        user_id: str = "system",
        extra_context: Optional[Dict[str, str]] = None,
        model: Any = None,
    ):
        """初始化。

        Args:
            agent_name: agent_name 参数。
            session_id: 会话 ID。
            user_input: user_input 参数。
            user_id: 用户 ID。
            extra_context: extra_context 参数。
            model: 模型名。
        """
        self.agent_name = agent_name
        self.session_id = session_id
        self.user_input = user_input
        self.user_id = user_id
        self.extra_context = extra_context or {}
        self.model = model


class ChatResult:
    """Structured chat result with observability metadata."""

    def __init__(
        self,
        *,
        reply: str,
        trace_id: Optional[str] = None,
        skills_used: Optional[List[str]] = None,
        memory_saved: bool = False,
        prd_ready: bool = False,
    ):
        """初始化。

        Args:
            reply: reply 参数。
            trace_id: trace 标识。
            skills_used: skills_used 参数。
            memory_saved: memory_saved 参数。
            prd_ready: prd_ready 参数。
        """
        self.reply = reply
        self.trace_id = trace_id
        self.skills_used = skills_used or []
        self.memory_saved = memory_saved
        self.prd_ready = prd_ready


async def core_chat(ctx: ChatContext) -> ChatResult:
    """Execute a conversational agent turn with automatic subsystem activation.

    Args:
        ctx: ctx 参数。
    """
    import time
    import uuid as _uuid

    trace_id = f"chat_{_uuid.uuid4().hex[:12]}"

    # ── 1. AgentRegistry: discover agent config ──
    system_prompt = ""
    agent_type = "conversational"
    frontmatter: Dict[str, Any] = {}
    try:
        frontmatter = get_agent_frontmatter(ctx.agent_name) or {}
        if frontmatter:
            system_prompt = frontmatter.get("_sop_body", "") or frontmatter.get("system_prompt", "")
            agent_type = frontmatter.get("agent_type", agent_type)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Fallback: load from core's AGENT.md
    if not system_prompt:
        try:
            import os as _os
            import yaml as _yaml
            seeds = _os.getenv("AIPLAT_WORKSPACE_SEEDS",
                get_aiplat_data_dir("workspace_seeds"))
            md_path = _os.path.join(seeds, "agents", ctx.agent_name, "AGENT.md")
            if not _os.path.exists(md_path):
                md_path = get_aiplat_data_dir(f"agents/{ctx.agent_name}/AGENT.md")
            if _os.path.exists(md_path):
                with open(md_path, "r") as f:
                    raw = f.read()
                if raw.startswith("---"):
                    parts = raw.split("---", 2)
                    if len(parts) >= 3:
                        fm = _yaml.safe_load(parts[1]) or {}
                        system_prompt = parts[2].strip()
                        agent_type = fm.get("agent_type", agent_type)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    if not system_prompt:
        system_prompt = f"You are {ctx.agent_name}. Respond helpfully."

    # ── 2. MemoryManager: persist conversation ──
    memory_saved = False
    message_history: List[Dict[str, str]] = [{"role": "user", "content": ctx.user_input}]
    try:
        from core.harness.memory.manager import get_memory_manager as _get_mem
        mgr = _get_mem()
        mem_ctx = await mgr.build_context(
            current_query=ctx.user_input,
            system_prompt=system_prompt,
        )
        if mem_ctx and isinstance(mem_ctx, dict):
            existing = mem_ctx.get("messages") or mem_ctx.get("history") or []
            if isinstance(existing, list):
                message_history = list(existing) + message_history
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── 3. SkillRegistry: bind matching Skills ──
    skills_used: List[str] = []
    try:
        skill_reg = get_skill_registry()
        # Auto-bind skills based on agent's required_skills from frontmatter
        required = (frontmatter or {}).get("required_skills") if frontmatter else None
        if required:
            skills_used = [s for s in required if isinstance(s, str)]
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── 4. Build context from extra_context ──
    user_prompt = ctx.user_input
    if ctx.extra_context:
        ctx_lines = [f"{k}: {v}" for k, v in ctx.extra_context.items() if v]
        if ctx_lines:
            user_prompt = f"## 上下文\n" + "\n".join(ctx_lines) + f"\n\n## 用户消息\n{ctx.user_input}"

    # ── 5. Create and execute agent ──
    from core.harness.interfaces.agent import AgentConfig, AgentContext
    model = ctx.model
    if model is None:
        model = get_default_model()

    agent = create_agent(
        agent_type=agent_type,
        config=AgentConfig(name=ctx.agent_name, temperature=0.3, timeout=600),
        model=model,
        system_prompt=system_prompt,
    )
    # Bind skills
    for skill_name in skills_used:
        try:
            if hasattr(agent, "add_skill"):
                agent.add_skill(skill_name)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    agent_ctx = AgentContext(
        session_id=ctx.session_id,
        user_id=ctx.user_id,
        messages=message_history,
    )
    result = await agent.execute(agent_ctx)

    reply = ""
    if result.success:
        if isinstance(result.output, dict):
            reply = result.output.get("content", "") or str(result.output)
        else:
            reply = str(result.output) if result.output else ""
    else:
        reply = f"Agent error: {result.error}"

    # ── 6. MemoryManager: save interaction ──
    try:
        await mgr.save_interaction(
            user_input=ctx.user_input,
            agent_output=reply,
            session_id=ctx.session_id,
            metadata={"trace_id": trace_id, "agent_name": ctx.agent_name, "skills_used": skills_used},
        )
        memory_saved = True
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    return ChatResult(
        reply=reply,
        trace_id=trace_id,
        skills_used=skills_used,
        memory_saved=memory_saved,
    )


from core.utils.json_utils import extract_json, extract_json_safe, parse_json


def parse_output(raw: str) -> Dict[str, Any]:
    """Parse an agent's raw output into structured form.

    Args:
        raw: raw 参数。
    """
    from core.harness.execution.pipeline_engine import PipelineEngine
    result = PipelineEngine._parse_output(raw)
    return {
        "artifact": result.artifact,
        "issues": [i.model_dump() for i in result.issues],
        "confidence": result.confidence.value,
        "decision": result.decision.value,
    }


def get_agent_frontmatter(agent_id: str) -> Dict[str, Any]:
    """Load AGENT.md frontmatter for an agent. Looks in:。

    Args:
        agent_id: Agent ID。
    """
    import os
    import yaml

    agent_home = get_aiplat_data_dir(f"agents/{agent_id}/AGENT.md")
    seeds = os.getenv("AIPLAT_WORKSPACE_SEEDS",
        get_aiplat_data_dir("workspace_seeds"))
    seeds_path = os.path.join(seeds, "agents", agent_id, "AGENT.md")

    found_path = None
    if os.path.exists(agent_home):
        found_path = agent_home
    elif os.path.exists(seeds_path):
        found_path = seeds_path

    if not found_path:
        return {}

    try:
        with open(found_path, "r") as f:
            raw = f.read()
        result: Dict[str, Any] = {}
        if raw.startswith("---"):
            parts = raw.split("---", 2)
            if len(parts) >= 3:
                fm = yaml.safe_load(parts[1]) or {}
                result.update(fm)
                result["_sop_body"] = parts[2].strip()
        else:
            result["_sop_body"] = raw.strip()
        return result
    except Exception:
        return {}


def get_code_gen_skill(model: Any = None) -> Any:
    """Get a CodeGenerationSkill instance. Use this instead of importing。

    Args:
        model: 模型名。
    """
    from core.apps.skills.base import CodeGenerationSkill
    return CodeGenerationSkill(model=model)


def seed_all_registries() -> None:
    """Seed SkillRegistry, ToolRegistry, and ModelManager with built-in defaults.
    Platform processes call this during startup instead of seeding registries
    with platform-specific knowledge."""
    # Skill registry — seed built-in + workspace skills
    try:
        registry = get_skill_registry()
        registry.seed_for_platform()
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    # Tool registry — register built-in tools
    try:
        from core.apps.tools import skill_tools, webfetch, http, repo
        reg = get_tool_registry()
        _modules = [
            (skill_tools, "SkillFindTool", {}),
            (skill_tools, "SkillLoadTool", {}),
            (webfetch, "WebFetchTool", {}),
            (http, "HTTPClientTool", {}),
            (repo, "RepoTool", {}),
        ]
        for mod, cls_name, kwargs in _modules:
            try:
                reg.register(getattr(mod, cls_name)(**kwargs))
            except Exception as e:
                logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Model registry now bridged to infra ModelManager (no local seed needed)


def get_secret(name: str) -> Optional[str]:
    """Get a secret by name. Falls back to env var if no SecretsManager.

    Args:
        name: name 参数。
    """
    from core.harness.infrastructure.secrets_manager import get_secrets_manager
    return get_secrets_manager().get(name)


def set_secret(name: str, value: str) -> None:
    """Store a secret (encrypted at rest via AES-256-GCM).

    Args:
        name: name 参数。
        value: value 参数。
    """
    from core.harness.infrastructure.secrets_manager import get_secrets_manager
    get_secrets_manager().set(name, value)


# ── Router-facing facade extensions (Category 2 fix) ──

def get_permission_manager() -> Any:
    """Get the PermissionManager singleton via DI or direct import."""
    from core.apps.tools.permission import get_permission_manager as _get
    return _get()

def resolve_skill_permission(skill_name: str) -> str:
    """Resolve skill permission level via DI or direct import.

    Args:
        skill_name: skill_name 参数。
    """
    from core.apps.tools.skill_tools import resolve_skill_permission as _get
    return _get(skill_name)

def resolve_executable_skill_permission(skill_name: str) -> str:
    """Resolve executable skill permission via DI or direct import.

    Args:
        skill_name: skill_name 参数。
    """
    from core.apps.tools.skill_tools import resolve_executable_skill_permission as _get
    return _get(skill_name)

async def get_exec_backend() -> Any:
    """解析 exec backend（Q6：经 harness，不经 legacy registry 抢先加载 driver）。"""
    from core.harness.execution.exec_backend import get_exec_backend as _get

    return await _get()

async def scan_security(code: str) -> Any:
    """Run security scan on code via quality scanner.

    Args:
        code: code 参数。
    """
    from core.apps.quality.scanner import create_security_scanner
    scanner = create_security_scanner()
    return scanner.scan(code)


# ═══════════════════════════════════════════════════════════════
# Service wrappers — Platform MUST use these instead of importing
# core.services.* classes directly.
# ═══════════════════════════════════════════════════════════════

def create_chat_service(model: Any = None) -> Any:
    """Create a ChatService instance. Use instead of importing。

    Args:
        model: 模型名。
    """
    from core.services.chat_service import ChatService
    return ChatService(model=model)


def create_conversation_service(store: Any = None) -> Any:
    """Create a ConversationService instance. Use instead of importing。

    Args:
        store: store 参数。
    """
    from core.services.conversations import ConversationService
    return ConversationService(store) if store else ConversationService()


# ═══════════════════════════════════════════════════════════════
# PipelineSession — the sole interface for pipeline execution.
# Platform MUST use this instead of instantiating PipelineEngine.
# ═══════════════════════════════════════════════════════════════

class PipelineSession:
    """
    Wraps PipelineEngine lifecycle. Platform creates a session via
    CoreFacade.create_pipeline_session(), then calls start/approve/reject/
    rollback/resume/snapshot.

    All internal engine management (state persistence, crash recovery,
    AGENT.md frontmatter loading) is handled by CoreFacade — platform
    only passes in pipeline config and receives state snapshots.
    """

    def __init__(self, engine: Any, config: Any = None):
        """初始化。

        Args:
            engine: engine 参数。
            config: config 参数。
        """
        self._engine = engine
        self._config = config

    @property
    def engine(self) -> Any:
        """engine。
        """
        return self._engine

    async def start(self, project_id: str, requirement: str, prd_data: Any = None) -> Dict[str, Any]:
        """Start pipeline execution. Returns initial state snapshot.

        Args:
            project_id: project 标识。
            requirement: requirement 参数。
            prd_data: prd_data 参数。
        """
        result = await self._engine.initialize(project_id, requirement, prd_data=prd_data)
        return result

    async def approve(self, state: Dict[str, Any], feedback: str = "") -> Dict[str, Any]:
        """HITL approval: resume pipeline from current HITL pause.

        Args:
            state: state 参数。
            feedback: feedback 参数。
        """
        return await self._engine.approve_session(dict(state), feedback=feedback)

    async def reject(self, state: Dict[str, Any], feedback: str = "") -> Dict[str, Any]:
        """HITL rejection: provide feedback and resume pipeline.

        Args:
            state: state 参数。
            feedback: feedback 参数。
        """
        return await self._engine.reject_session(dict(state), feedback)

    async def rollback(self, state: Dict[str, Any], stage_id: str) -> Dict[str, Any]:
        """Rollback pipeline to a previous stage.

        Args:
            state: state 参数。
            stage_id: stage 标识。
        """
        return await self._engine.rollback(dict(state), stage_id)

    async def resume_from(self, stage_idx: int, state: Dict[str, Any]) -> Dict[str, Any]:
        """Resume pipeline execution from a specific stage index.

        Args:
            stage_idx: stage_idx 参数。
            state: state 参数。
        """
        return await self._engine.resume_from(stage_idx, dict(state))

    async def get_graph(self) -> Dict[str, Any]:
        """Get pipeline execution graph for visualization."""
        return await self._engine.graph_data()

    def snapshot(self) -> Dict[str, Any]:
        """Return current pipeline state snapshot."""
        return self._engine.snapshot()

    def get_stages(self) -> List[Any]:
        """Return the list of pipeline stage configs."""
        return list(self._engine.get_stages() or [])

    def assemble_deploy(self, state: Dict[str, Any]) -> str:
        """Assemble a deploy directory from pipeline output artifacts.

        Args:
            state: state 参数。
        """
        return self._engine.assemble_deploy(dict(state))


def create_pipeline_session(
    config: Any,
    model: Any = None,
    skill_loader: Any = None,
    persist_callback: Any = None,
) -> PipelineSession:
    """Create a PipelineSession. Use this instead of importing and instantiating。

    Args:
        config: config 参数。
        model: 模型名。
        skill_loader: skill_loader 参数。
        persist_callback: persist_callback 参数。
    """
    from core.harness.execution.pipeline_engine import PipelineEngine
    engine = PipelineEngine(config=config, model=model, skill_loader=skill_loader,
                            persist_callback=persist_callback)
    return PipelineSession(engine=engine, config=config)


def validate_pipeline_stages(stages: List[Any]) -> Dict[str, Any]:
    """Validate pipeline stage configuration. Returns diagnostics dict。

    Args:
        stages: stages 参数。
    """
    import re
    diagnostics: Dict[str, Any] = {"valid": True, "errors": [], "warnings": []}

    for i, stage in enumerate(stages):
        prefix = f"stage[{i}]"
        sid = getattr(stage, 'id', f'stage_{i}')
        agent_id = getattr(stage, 'agent_id', '')
        required_skills = getattr(stage, 'required_skills', None) or []

        if not agent_id:
            diagnostics["errors"].append(f"{prefix} ({sid}): missing agent_id")
        for skill_id in required_skills:
            if not isinstance(skill_id, str) or not skill_id.strip():
                diagnostics["errors"].append(f"{prefix} ({sid}): empty skill_id in required_skills")

        failure_strategy = getattr(stage, 'failure_strategy', 'fail_pipeline')
        allowed_fs = ('fail_pipeline', 'skip_stage', 'use_fallback_result')
        if failure_strategy not in allowed_fs:
            diagnostics["warnings"].append(
                f"{prefix} ({sid}): unknown failure_strategy '{failure_strategy}' — will use 'fail_pipeline'"
            )

    # ── Change Contract 产物 key 链校验（SBA 原则 12, 2026-08-26） ──
    # 语义翻译（PRD→stage）与实现绑定（stage 产物 key）由同一契约贯通：
    # 下游 stage 的 input_artifacts 引用必须存在于上游 output_artifact 中（或内置来源），
    # 防止"上游改了产物 key、下游仍读旧 key"的隐性断裂。
    output_keys = set()
    for st in stages:
        _oa = getattr(st, 'output_artifact', '') or ''
        if _oa:
            output_keys.add(_oa)
    _builtin_inputs = {"description", "user_input", "requirement", "start.inputs"}
    for st in stages:
        prefix = f"stage[{stages.index(st)}]"
        sid = getattr(st, 'id', f'stage_{stages.index(st)}')
        for ia in (getattr(st, 'input_artifacts', None) or []):
            if isinstance(ia, str) and ia.strip() and ia not in output_keys and ia not in _builtin_inputs:
                diagnostics["errors"].append(
                    f"{prefix} ({sid}): input_artifact '{ia}' 无上游 output_artifact 提供"
                    "（Change Contract 断裂——上游产物 key 与下游消费不一致）"
                )

    diagnostics["valid"] = len(diagnostics["errors"]) == 0
    return diagnostics


def auto_wire_team_stages(stages: Any, *, resolve_contract: Any = None) -> Any:
    """任意团队阶段接线：Agent 契约 ∪ 画布前序产出。

    Args:
        stages: 阶段列表。
        resolve_contract: 可选契约解析。
    """
    from core.harness.execution.team_stage_wiring import (
        auto_wire_team_stages as _fn,
    )

    return _fn(stages, resolve_contract=resolve_contract)


def apply_agent_mode_defaults_to_stage_list(stages: Any) -> Any:
    """对阶段列表 setdefault Agent 工厂质量门（upstream/BOM 等；按 output_artifact）。

    Args:
        stages: 阶段 dict / PipelineStageConfig 列表。
    """
    from core.schemas_builder import apply_agent_mode_defaults_to_stage_list as _fn

    return _fn(stages)


def merge_agent_mode_stage_defaults_into_dict(stage: Any) -> Any:
    """对单个阶段 dict 做 agent mode quality_gate setdefault。

    Args:
        stage: 阶段配置字典。
    """
    from core.schemas_builder import merge_agent_mode_stage_defaults_into_dict as _fn

    return _fn(stage)


def diff_team_stage_wiring(stages: Any, *, resolve_contract: Any = None) -> Any:
    """Dry-run 团队接线 diff（不改入参）。

    Args:
        stages: 阶段列表。
        resolve_contract: 可选契约解析。
    """
    from core.harness.execution.team_stage_wiring import (
        diff_team_stage_wiring as _fn,
    )

    return _fn(stages, resolve_contract=resolve_contract)


def load_agent_wiring_contract(agent_id: str) -> Any:
    """读 Agent AGENT.md 接线契约。

    Args:
        agent_id: Agent id。
    """
    from core.harness.execution.team_stage_wiring import (
        load_agent_wiring_contract as _fn,
    )

    return _fn(agent_id)


def apply_agent_md_to_stage(stage: Any, agent_id: str) -> None:
    """Read AGENT.md frontmatter and apply fields to a PipelineStageConfig.

    Args:
        stage: stage 参数。
        agent_id: Agent ID。
    """
    import os
    import yaml

    # Find AGENT.md
    agent_home = get_aiplat_data_dir(f"agents/{agent_id}/AGENT.md")
    seeds = os.getenv("AIPLAT_WORKSPACE_SEEDS",
        get_aiplat_data_dir("workspace_seeds"))
    seeds_path = os.path.join(seeds, "agents", agent_id, "AGENT.md")

    found_path = None
    for p in (agent_home, seeds_path):
        if os.path.exists(p):
            found_path = p
            break
    if not found_path:
        return

    try:
        with open(found_path, "r") as f:
            raw = f.read()
    except Exception:
        return

    fm: Dict[str, Any] = {}
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            fm = yaml.safe_load(parts[1]) or {}

    # Apply frontmatter to stage config
    if fm.get("auto_hitl") and not hasattr(stage, '_auto_hitl_loaded'):
        stage.hitl = True
        stage.hitl_phase = fm.get("hitl_phase") or getattr(stage, 'hitl_phase', 'approval_required') or 'approval_required'
        stage._auto_hitl_loaded = True

    if fm.get("hitl_after_execute") and not getattr(stage, 'hitl_after_execute', False):
        stage.hitl_after_execute = True
        stage.hitl_after_phase = fm.get("hitl_after_phase", "")

    if fm.get("uses_code_skill"):
        stage.uses_code_skill = True

    if fm.get("generate_test_plan"):
        stage.generate_test_plan = True

    if fm.get("prompt_extra"):
        stage.prompt_extra = fm["prompt_extra"]

    if fm.get("required_skills"):
        stage.required_skills = fm["required_skills"]

    if fm.get("input_artifacts"):
        stage.input_artifacts = fm["input_artifacts"]

    if fm.get("depends_on"):
        stage.depends_on = fm["depends_on"]

    if fm.get("output_artifact") and not getattr(stage, 'output_artifact', ''):
        stage.output_artifact = fm["output_artifact"]

    if fm.get("test_result_key") and not getattr(stage, 'test_result_key', ''):
        stage.test_result_key = fm["test_result_key"]

    if fm.get("failure_strategy") and not getattr(stage, 'failure_strategy', ''):
        stage.failure_strategy = fm["failure_strategy"]

    if fm.get("retry_llm_on_rate_limit") is not None:
        stage.retry_llm_on_rate_limit = fm["retry_llm_on_rate_limit"]

    if fm.get("scoring_dimensions"):
        stage.scoring_dimensions = fm["scoring_dimensions"]

    if fm.get("knowledge_bases"):
        stage.knowledge_bases = fm["knowledge_bases"]

    # E1: optional architecture_profile on AGENT.md pins execution mix.
    _ap = str(fm.get("architecture_profile") or "").strip().lower()
    if _ap:
        stage.architecture_profile = _ap
        try:
            from core.schemas_builder import apply_architecture_profile

            apply_architecture_profile(stage)
        except Exception:
            logging.getLogger(__name__).debug(
                "apply_architecture_profile from AGENT.md skipped", exc_info=True
            )
    _eb = str(fm.get("execution_backend") or "").strip().lower()
    if _eb in ("llm", "agent") and not _ap:
        # Explicit backend without profile — still a pin (matrix §3).
        stage.execution_backend = _eb


# ═══════════════════════════════════════════════════════════════
# Governance facade — Platform MUST use these instead of importing
# from core.governance.* or core.api.routers.* directly.
# ═══════════════════════════════════════════════════════════════

def record_changeset(
    *,
    resource_type: str = "",
    resource_id: str = "",
    action: str = "",
    before: Any = None,
    after: Any = None,
    tenant_id: Optional[str] = None,
    actor_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> str:
    """Record a governance changeset. Use this instead of importing from。

    Args:
        resource_type: resource_type 参数。
        resource_id: resource 标识。
        action: action 参数。
        before: before 参数。
        after: after 参数。
        tenant_id: 租户 ID。
        actor_id: actor 标识。
        metadata: metadata 参数。
    """
    from core.governance.changeset import record_changeset as _fn
    return _fn(
        store=None,
        name=action,
        target_type=resource_type,
        target_id=resource_id,
        status="success",
        args=metadata,
        user_id=actor_id or "admin",
    )


def new_change_id() -> str:
    """Generate a new governance change ID. Use instead of importing
    from core.governance.gating directly."""
    from core.governance.gating import new_change_id as _fn
    return _fn()


def apply_autosmoke_result(verification_id: str, result: str,
                          *, resource_type: str = "", resource_id: str = "",
                          job_run: Optional[Dict[str, Any]] = None) -> None:
    """Apply autosmoke verification result. Use instead of importing。

    Args:
        verification_id: verification 标识。
        result: result 参数。
        resource_type: resource_type 参数。
        resource_id: resource 标识。
        job_run: job_run 参数。
    """
    from core.governance.verification import apply_autosmoke_result as _fn
    _fn(verification_id, result, resource_type=resource_type,
        resource_id=resource_id, job_run=job_run)


def mark_resource_pending(resource_type: str, resource_id: str,
                          *, workspace_agent_manager: Any = None,
                          workspace_skill_manager: Any = None,
                          workspace_mcp_manager: Any = None) -> None:
    """Mark a resource as pending verification. Use instead of importing。

    Args:
        resource_type: resource_type 参数。
        resource_id: resource 标识。
        workspace_agent_manager: workspace_agent_manager 参数。
        workspace_skill_manager: workspace_skill_manager 参数。
        workspace_mcp_manager: workspace_mcp_manager 参数。
    """
    from core.governance.verification import mark_resource_pending as _fn
    _fn(resource_type=resource_type, resource_id=resource_id,
         workspace_agent_manager=workspace_agent_manager,
         workspace_skill_manager=workspace_skill_manager,
         workspace_mcp_manager=workspace_mcp_manager)


def evaluate_tool_policy_snapshot(policy: Dict[str, Any], *, tool_name: str) -> Dict[str, Any]:
    """Evaluate a tool policy snapshot. Use instead of importing。

    Args:
        policy: policy 参数。
        tool_name: tool_name 参数。
    """
    from core.policy.engine import evaluate_tool_policy_snapshot as _fn
    return _fn(policy, tool_name=tool_name)


# ── Execution snapshot self-service facade (P1-2: user-facing checkpoint recovery) ──

def list_execution_snapshots(session_id: str) -> List[Dict[str, Any]]:
    """List all execution snapshots for a session (newest first).

    Args:
        session_id: 会话 ID。
    """
    from core.harness.execution.snapshot import list_execution_snapshots as _fn
    return _fn(session_id)


def get_execution_snapshot(snapshot_id: str, session_id: str) -> Optional[Dict[str, Any]]:
    """Load a single execution snapshot header + full state for recovery.

    Args:
        snapshot_id: snapshot 标识。
        session_id: 会话 ID。
    """
    from core.harness.execution.snapshot import load_execution_snapshot as _fn
    snap = _fn(snapshot_id, session_id)
    if snap is None:
        return None
    out = snap.to_dict()
    out["full_state"] = snap.full_state
    return out


def compare_execution_snapshots(snapshot_a_id: str, snapshot_b_id: str, session_id: str) -> Dict[str, Any]:
    """Diff two execution snapshots (before/after strategy effect).

    Args:
        snapshot_a_id: snapshot_a 标识。
        snapshot_b_id: snapshot_b 标识。
        session_id: 会话 ID。
    """
    from core.harness.execution.snapshot import compare_execution_snapshots as _fn
    return _fn(snapshot_a_id, snapshot_b_id, session_id)


def restore_execution_snapshot(snapshot_id: str, session_id: str) -> Optional[Dict[str, Any]]:
    """Return the recoverable full state of a snapshot as the restore payload.

    Args:
        snapshot_id: snapshot 标识。
        session_id: 会话 ID。
    """
    from core.harness.execution.snapshot import load_execution_snapshot as _fn
    snap = _fn(snapshot_id, session_id)
    if snap is None:
        return None
    state = snap.full_state
    if state is None:
        return None
    return {
        "snapshot_id": snap.snapshot_id,
        "session_id": snap.session_id,
        "stage_id": snap.stage_id,
        "strategy_name": snap.strategy_name,
        "phase": snap.phase,
        "restored_state": state,
    }


# ── File checkpoint self-service facade (Hermes Layer 1: physical safety net) ──

def list_file_checkpoints(*, session_id: str = "", path: str = "") -> List[Dict[str, Any]]:
    """List filesystem checkpoints captured before file write/edit overwrites.

    Args:
        session_id: 会话 ID。
        path: 路径。
    """
    from core.harness.execution.file_checkpoint import list_file_checkpoints as _fn
    return _fn(session_id=session_id, path=path)


def get_file_checkpoint(checkpoint_id: str, session_id: str = "") -> Optional[Dict[str, Any]]:
    """Return a file checkpoint header + its stored content.

    Args:
        checkpoint_id: checkpoint 标识。
        session_id: 会话 ID。
    """
    from core.harness.execution.file_checkpoint import get_file_checkpoint as _fn
    return _fn(checkpoint_id, session_id)


def restore_file_checkpoint(checkpoint_id: str, session_id: str = "") -> Dict[str, Any]:
    """Restore a file to the content captured in the given checkpoint (writes it back).

    Args:
        checkpoint_id: checkpoint 标识。
        session_id: 会话 ID。
    """
    from core.harness.execution.file_checkpoint import restore_file_checkpoint as _fn
    return _fn(checkpoint_id, session_id)


def get_howl_stats() -> Dict[str, Any]:
    """Howl stall-intervention counters (Agent KPI for Governance)."""
    from core.harness.intervention.howl import get_howl_stats as _fn
    return _fn()


def publish_learning_release(release_id: str) -> Dict[str, Any]:
    """Publish a learning release candidate (via handler registry).

    Args:
        release_id: release 标识。
    """
    return dispatch("publish_release_candidate", release_id)


def rollback_learning_release(release_id: str, reason: str = "") -> Dict[str, Any]:
    """Rollback a learning release candidate (via handler registry).

    Args:
        release_id: release 标识。
        reason: reason 参数。
    """
    return dispatch("rollback_release_candidate", release_id, reason)


def run_plugin_action(plugin_id: str, action: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run a plugin action. Use instead of importing。

    Args:
        plugin_id: plugin 标识。
        action: action 参数。
        params: params 参数。
    """
    from core.api.routers.plugins import run_plugin as _fn


# ── KB Facade ──

def kb_retrieve(query: str, doc_ids: Any, **kwargs: Any) -> Any:
    """Low-level KB chunk retrieve. Prefer kb_qa_retrieve for user-facing Q&A (W4).

    Args:
        query: 查询。
        doc_ids: doc_ids 参数。
        kwargs: kwargs 参数。
    """
    from core.harness.syscalls.retrieval import sys_kb_retrieve
    return sys_kb_retrieve(query, doc_ids, **kwargs)


async def kb_qa_retrieve(query: str, **kwargs: Any) -> Any:
    """Canonical KB Q&A retrieval via CRAG (sys_crag_retrieve). GraphRAG is L0 inside CRAG.

    Args:
        query: 查询。
        kwargs: kwargs 参数。
    """
    from core.api.facades.kb_facade import kb_qa_retrieve as _impl
    return await _impl(query, **kwargs)


def wiki_retrieve(query: str, wiki_titles: list = None, **kwargs: Any) -> Any:
    """Retrieve relevant wiki knowledge page content through the syscall boundary.

    Args:
        query: 查询。
        wiki_titles: wiki_titles 参数。
        kwargs: kwargs 参数。
    """
    from core.harness.syscalls.retrieval import sys_wiki_retrieve
    return sys_wiki_retrieve(query, wiki_titles, **kwargs)


async def wiki_auto_update(
    doc_id: str,
    file_path: str,
    collection_id: str = "",
    *,
    actor_role: str = "",
    actor_scopes: list = None,
) -> Dict[str, Any]:
    """Convert a newly ingested KB document into Wiki knowledge pages.

    Args:
        doc_id: doc 标识。
        file_path: file_path 参数。
        collection_id: collection 标识。
        actor_role: 调用方角色；透传到 EvolutionRunner suggestions OWL 落盘 ACL。
        actor_scopes: 调用方 scopes；透传到 EvolutionRunner suggestions OWL 落盘 ACL。
    """
    import os, re
    from core.harness.knowledge.wiki_engine import write_page
    from core.api.core_facade import kb_parse_document, kb_chunk_elements

    kind = os.path.splitext(file_path)[1].lstrip(".") or "txt"
    elements = kb_parse_document(file_path, kind)
    if not elements:
        return {"status": "skipped", "reason": "no elements parsed"}

    chunks = kb_chunk_elements(elements, kind=kind, target_size=1000, overlap=150)
    if not chunks:
        return {"status": "skipped", "reason": "no chunks"}

    title = os.path.basename(file_path).rsplit(".", 1)[0][:100] or doc_id[:60]
    title = re.sub(r"[<>:\"/\\|?*]", "_", title)
    body_parts = [str(ch.get("text", "") or "").strip() for ch in chunks if str(ch.get("text", "") or "").strip()]
    body = "\n\n".join(body_parts)[:50000]
    keywords = re.findall(r'[\u4e00-\u9fff]{2,8}|[A-Z][a-zA-Z]{2,}', body[:5000])
    tags = list(set(kw.lower() for kw in keywords[:8]))
    if collection_id:
        tags.append(f"collection:{collection_id}")

    # ── Image extraction & description (fire-and-forget, best-effort) ──
    image_descriptions = []
    try:
        from core.apps.document.parsers import extract_images_from_document, describe_images
        img_paths = extract_images_from_document(file_path)
        if img_paths:
            image_descriptions = await describe_images(img_paths[:8])
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    write_page(title, body, category="entities", tags=tags,
               summary=body[:300].replace("\n", " "),
               source_articles=[f"kb:{doc_id}"],
               images=image_descriptions,
               collection_id=collection_id or DomainRouter.default_collection())

    # LLM curation: extract knowledge atoms, generate proper metadata (with retry)
    import asyncio as _asyncio
    curated = None
    curation_retries = 0
    for attempt in range(3):
        try:
            from core.harness.knowledge.wiki_engine import llm_curate_page, list_all_pages, update_page
            import re as _re
            safe_title = _re.sub(r"[<>:\"/\\|?*]", "_", title)[:120]
            existing = list_all_pages()
            existing_titles = [p["title"] for p in (existing or []) if p["title"] != safe_title]
            curated = await llm_curate_page(safe_title, body, existing_titles=existing_titles, source_doc_id=doc_id)
            if not curated.get("error") and not curated.get("fallback"):
                break
        except Exception:
            if attempt < 2:
                await _asyncio.sleep(2 ** attempt)
                curation_retries += 1

    if curated and not curated.get("error") and not curated.get("fallback"):
        try:
            # Re-write main page with LLM metadata
            old_title = safe_title
            curated_tags = curated.get("tags", tags)
            if collection_id:
                curated_tags = list(set(curated_tags + [f"collection:{collection_id}"]))
            # Convert related to typed relationships for ontology A-Box
            related_pages = curated.get("related", [])
            relationships = [{"type": "cites", "target": r} for r in related_pages] if related_pages else None

            write_page(curated["title"], body,
                category=curated.get("category", "entities"),
                tags=curated_tags,
                relationships=relationships,
                summary=curated.get("summary", body[:300].replace("\n", " ")),
                source_articles=[f"kb:{doc_id}"],
                images=image_descriptions,
                collection_id=collection_id or DomainRouter.default_collection())
            if curated["title"] != old_title:
                from core.harness.knowledge.wiki_engine import delete_page
                try: delete_page(old_title, collection_id=collection_id or DomainRouter.default_collection())
                except Exception: logging.debug(f"Failed to delete old page {old_title}", exc_info=True)
            # Create knowledge atom pages with evidence tracking
            from core.harness.knowledge.wiki_engine import write_atom
            for atom in curated.get("knowledge_atoms", [])[:6]:
                if not atom.get("title") or not atom.get("body"):
                    continue
                atom_title = _re.sub(r"[<>:\"/\\|?*]", "_", str(atom["title"])[:80])
                atom_tags = list(atom.get("tags", []))[:5]
                if collection_id:
                    atom_tags.append(f"collection:{collection_id}")
                if atom_title and atom_title != curated["title"]:
                    write_atom({
                        "title": atom_title,
                        "body": str(atom.get("body", ""))[:20000],
                        "source_doc_id": f"kb:{doc_id}",
                        "evidence_text": atom.get("evidence_text", ""),
                        "confidence": float(atom.get("confidence", 0.5)),
                        "tags": atom_tags,
                        "contradicts_atom_index": atom.get("contradicts_atom_index"),
                        "supports_atom_index": atom.get("supports_atom_index"),
                    }, collection_id=collection_id or DomainRouter.default_collection())

            # Track curation success for metrics
            try:
                import json as _json, os as _os, time as _time
                stats_path = _os.path.join(get_aiplat_home(),
                                           "wiki", "curation_stats.json")
                stats = {}
                if _os.path.exists(stats_path):
                    stats = _json.loads(open(stats_path).read())
                if curated and not curated.get("error") and not curated.get("fallback"):
                    stats["successes"] = stats.get("successes", 0) + 1
                    stats["last_success"] = _time.time()
                else:
                    stats["failures"] = stats.get("failures", 0) + 1
                if curation_retries > 0:
                    stats["retries_total"] = stats.get("retries_total", 0) + curation_retries
                _os.makedirs(_os.path.dirname(stats_path), exist_ok=True)
                _json.dump(stats, open(stats_path, "w"))
            except Exception as e:
                logging.debug(str(e), exc_info=True)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # Record changelog for this ingest operation
    try:
        from core.harness.knowledge.wiki_engine import ingest_changelog
        ops = [{"type": "create", "page": title, "detail": f"从 KB 文档 {doc_id} 创建"}]
        if curated and not curated.get("error"):
            for atom in curated.get("knowledge_atoms", [])[:6]:
                if atom.get("title") and atom["title"] != curated.get("title", ""):
                    ops.append({"type": "create", "page": str(atom["title"]),
                                "detail": f"知识原子（来源：{title}）"})
            if curated.get("related"):
                ops.append({"type": "link", "page": title,
                            "detail": f"关联 {len(curated['related'])} 个页面"})
        ingest_changelog(ops)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── Ontology: incremental A-Box rebuild after ingest ──
    try:
        from core.harness.knowledge.knowledge_abox_builder import rebuild_for_doc
        rebuild_for_doc(doc_id)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── Evolution: auto-trigger if enough new pages accumulated ──
    try:
        from core.apps.evaluation.evolution_runner import EvolutionRunner
        runner = EvolutionRunner(
            collection_id=collection_id or DomainRouter.default_collection(),
            max_mutations=3,
            actor_role=actor_role or "",
            actor_scopes=actor_scopes,
        )
        if runner.can_evolve():
            await runner.run_one_generation(force=False)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    final_category = "entities"
    if curated and not curated.get("error") and not curated.get("fallback"):
        final_category = curated.get("category", "entities")

    # Update wiki_status in KB database for unified document→wiki tracking
    try:
        import sqlite3 as _sq
        kb_db = os.path.join(get_aiplat_home(),
                              "kb", "tenants", "default", "kb.sqlite3")
        if os.path.exists(kb_db):
            with _sq.connect(kb_db) as _conn:
                _conn.execute(
                    "UPDATE documents SET wiki_status='wikified' WHERE doc_id=?",
                    (doc_id,))
                _conn.commit()
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Phase G: LLM Wiki contradiction detection — flag contradictions at ingest time
    try:
        from core.harness.knowledge.wiki_engine import search_pages, update_page
        pages = search_pages(limit=1000, collection_id=collection_id or DomainRouter.default_collection())
        for p in pages:
            ptitle = p.get("title", "")
            if ptitle == title:
                continue
            # Lightweight: check if page body overlaps semantically with new knowledge
            existing_tags = set(p.get("tags", []) or [])
            new_tags = set(tags or [])
            if existing_tags & new_tags and len(existing_tags & new_tags) >= 2:
                # Same topic detected — flag potential contradiction for review
                contradictions = list(p.get("contradictions") or [])
                if title not in contradictions:
                    contradictions.append(title)
                    update_page(ptitle, contradictions=contradictions, collection_id=collection_id or DomainRouter.default_collection())
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    return {"status": "created", "title": title, "category": final_category, "chars": len(body)}


async def auto_ontology_pipeline_for_doc(
    doc_id: str,
    file_path: str,
    collection_id: str = DomainRouter.default_collection(),
    *,
    tenant_id: str = DomainRouter.default_tenant(),
) -> Dict[str, Any]:
    """Auto-run ontology engine pipeline on a newly ingested/re-ingested document.

    Args:
        doc_id: doc 标识。
        file_path: file_path 参数。
        collection_id: collection 标识。
        tenant_id: 租户；须从 ingest/身份上下文注入（N09 K13）。
    """
    import os as _os
    if _os.getenv("AIPLAT_AUTO_ONTOLOGY_PIPELINE", "true").lower() not in ("true", "1", "yes"):
        return {"status": "disabled", "reason": "AIPLAT_AUTO_ONTOLOGY_PIPELINE env var not enabled"}

    # 为什么：经 domain_router 模块属性取类，便于单测 monkeypatch DomainRouter；
    # 不用 `from … import DomainRouter` 当本地名（避免与默认参同名触发 UnboundLocal 风险）。
    from core.harness.knowledge import domain_router as _dr
    from core.harness.ontology_engine.engine import load_engine
    from core.api.core_facade import kb_parse_document, kb_chunk_elements

    router = _dr.DomainRouter()
    kb_fallback = router.default_kb_domain()
    domain_id = router.resolve(collection_id) or kb_fallback
    # If the resolved domain doesn't have a valid engine, try the fallback
    if load_engine(domain_id) is None:
        domain_id = kb_fallback

    kind = _os.path.splitext(file_path)[1].lstrip(".") or "txt"
    try:
        elements = kb_parse_document(file_path, kind)
    except Exception as e:
        return {"status": "parse_error", "error": str(e)[:200]}

    if not elements:
        return {"status": "skipped", "reason": "no elements parsed"}

    chunks = kb_chunk_elements(elements, kind=kind, target_size=2000, overlap=300)
    if not chunks:
        return {"status": "skipped", "reason": "no chunks"}

    engine_chunks = []
    max_chunks = int(_os.getenv("AIPLAT_ONTOLOGY_MAX_CHUNKS", "30"))
    for i, ch in enumerate(chunks[:max_chunks]):
        text = str(ch.get("text", "") or "").strip()
        if len(text) >= 50:
            engine_chunks.append({"id": f"{doc_id}-{i}", "text": text[:8000]})

    if not engine_chunks:
        return {"status": "skipped", "reason": "chunks too small"}

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    # 为什么：N09 K13 — 自动本体流水线必须带 ingest 租户，禁止静默落到匿名 default 写库
    engine = load_engine(domain_id, tenant_id=tid)
    if engine is None:
        return {"status": "skipped", "reason": f"no engine for domain '{domain_id}'"}

    # v2.9: Batch process large docs in groups of 10 chunks to avoid timeout
    batch_size = 10
    total_instances = 0
    total_relations = 0
    chunks_processed = 0
    last_error = None

    for batch_start in range(0, len(engine_chunks), batch_size):
        batch = engine_chunks[batch_start:batch_start + batch_size]
        try:
            result = await engine.process_chunks(batch, doc_id=doc_id, tenant_id=tid)
            total_instances += len(result.instances) if hasattr(result, "instances") else 0
            total_relations += len(result.relations) if hasattr(result, "relations") else 0
            chunks_processed += len(batch)
        except Exception as batch_err:
            last_error = str(batch_err)[:200]
            continue

    if chunks_processed == 0 and last_error:
        return {"status": "error", "doc_id": doc_id, "error": last_error}

    # v2.9: Trigger community page stale-check after ontology pipeline
    try:
        from core.harness.knowledge.wiki_engine import _sync_community_pages
        stale_count = _sync_community_pages(doc_id, collection_id=collection_id)
        if stale_count > 0:
            logging.info("Community sync: %d pages marked stale after re-ingest of %s", stale_count, doc_id)
    except Exception:
        logging.getLogger(__name__).debug('code failed', exc_info=True)

    return {
        "status": "completed",
        "domain": domain_id,
        "doc_id": doc_id,
        "tenant_id": tid,
        "instances_created": total_instances,
        "relations_detected": total_relations,
        "chunks_processed": chunks_processed,
        "batches": len(range(0, len(engine_chunks), batch_size)),
    }


# ═══════════════════════════════════════════════════════════════
# GrillingBridge — cross-cutting requirements clarification (v2.9)
# ═══════════════════════════════════════════════════════════════

_grilling_sessions: Dict[str, Dict[str, Any]] = {}


def start_grilling(entry_point: str, domain_id: str = "", context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Start a grilling clarification interview session. Returns first question.

    Args:
        entry_point: entry_point 参数。
        domain_id: domain 标识。
        context: context 参数。
    """
    import os as _os, yaml as _yaml, uuid as _uuid, time as _time
    context = context or {}
    session_id = _uuid.uuid4().hex[:12]
    dimensions = _load_grilling_dimensions(entry_point, domain_id)
    if not dimensions:
        return {"session_id": session_id, "status": "no_dimensions",
                "message": "No interview dimensions configured for this entry point and domain."}
    session = {
        "session_id": session_id, "entry_point": entry_point,
        "domain_id": domain_id, "context": context,
        "dimensions": dimensions,
        "current_idx": 0, "answers": {},
        "started_at": _time.time(), "conversation": [],
    }
    _grilling_sessions[session_id] = session
    current = dimensions[0]
    return {
        "session_id": session_id, "status": "asking",
        "progress": {"current": 1, "total": len(dimensions), "completed_required": 0, "required_count": sum(1 for d in dimensions if d.get("required"))},
        "question": {
            "id": current["id"], "text": current["question"],
            "label": current.get("label", ""),
            "options": current.get("options", []),
            "required": current.get("required", False),
        },
    }


def continue_grilling(session_id: str, answer: str) -> Dict[str, Any]:
    """Process answer and return next question or finalize.

    Args:
        session_id: 会话 ID。
        answer: answer 参数。
    """
    import time as _time
    session = _grilling_sessions.get(session_id)
    if not session:
        return {"session_id": session_id, "status": "error", "message": "Session not found or expired"}
    dimensions = session["dimensions"]
    idx = session["current_idx"]
    if idx >= len(dimensions):
        return _finalize_grilling(session_id)
    current = dimensions[idx]
    session["answers"][current["id"]] = answer
    session["conversation"].append({"question": current["question"], "answer": answer, "id": current["id"]})
    follow_ups = current.get("follow_up", {})
    if answer in follow_ups and follow_ups[answer]:
        for fu in follow_ups[answer]:
            fu["_is_follow_up"] = True
            dimensions.insert(idx + 1, fu)
    session["current_idx"] = idx + 1
    session["_last_active"] = _time.time()
    if session["current_idx"] >= len(dimensions):
        return _finalize_grilling(session_id)
    nxt = dimensions[session["current_idx"]]
    completed_required = sum(1 for d in dimensions[:session["current_idx"]] if d.get("required") and session["answers"].get(d["id"]))
    return {
        "session_id": session_id, "status": "asking",
        "progress": {"current": session["current_idx"] + 1, "total": len(dimensions),
                     "completed_required": completed_required,
                     "required_count": sum(1 for d in dimensions if d.get("required"))},
        "question": {
            "id": nxt["id"], "text": nxt["question"],
            "label": nxt.get("label", ""),
            "options": nxt.get("options", []),
            "required": nxt.get("required", False),
        },
        "previous_answer": answer,
    }


def skip_grilling_question(session_id: str) -> Dict[str, Any]:
    """Skip current question (only non-required).

    Args:
        session_id: 会话 ID。
    """
    session = _grilling_sessions.get(session_id)
    if not session:
        return {"session_id": session_id, "status": "error", "message": "Session not found"}
    dimensions = session["dimensions"]
    idx = session["current_idx"]
    current = dimensions[idx]
    if current.get("required"):
        return {"session_id": session_id, "status": "error", "message": "Cannot skip required question"}
    session["answers"][current["id"]] = "[SKIPPED]"
    session["current_idx"] = idx + 1
    if session["current_idx"] >= len(dimensions):
        return _finalize_grilling(session_id)
    nxt = dimensions[session["current_idx"]]
    return {
        "session_id": session_id, "status": "asking",
        "progress": {"current": session["current_idx"] + 1, "total": len(dimensions)},
        "question": {
            "id": nxt["id"], "text": nxt["question"],
            "label": nxt.get("label", ""),
            "options": nxt.get("options", []),
            "required": nxt.get("required", False),
        },
    }


def get_grilling_progress(session_id: str) -> Dict[str, Any]:
    """Get current grilling session state (for UI recovery).

    Args:
        session_id: 会话 ID。
    """
    session = _grilling_sessions.get(session_id)
    if not session:
        return {"session_id": session_id, "status": "not_found"}
    dimensions = session["dimensions"]
    idx = session["current_idx"]
    answered = []
    for d in dimensions[:idx]:
        answered.append({"id": d["id"], "label": d.get("label", d["id"]),
                         "answer": session["answers"].get(d["id"], "")})
    current = None
    if idx < len(dimensions):
        d = dimensions[idx]
        current = {"id": d["id"], "text": d["question"], "label": d.get("label", ""),
                   "options": d.get("options", []), "required": d.get("required", False)}
    return {
        "session_id": session_id, "status": "in_progress",
        "entry_point": session["entry_point"], "domain_id": session["domain_id"],
        "progress": {"current": idx + 1, "total": len(dimensions)},
        "answered": answered, "current_question": current,
    }


def _finalize_grilling(session_id: str) -> Dict[str, Any]:
    u"""Build structured output from completed grilling session."""
    session = _grilling_sessions.pop(session_id, {})
    if not session:
        return {"session_id": session_id, "status": "error", "message": "Session not found"}
    dimensions = session["dimensions"]
    answers = session["answers"]
    # Build structured output
    answered_items = []
    for d in dimensions:
        a = answers.get(d["id"], "")
        if a and a != "[SKIPPED]":
            answered_items.append({"id": d["id"], "dimension": d.get("label", d["id"]), "answer": a})
    answered_ids = [d["id"] for d in answered_items]
    skipped = [d for d in dimensions if d["id"] not in answered_ids and not d.get("required")]
    missed = [d for d in dimensions if d["id"] not in answered_ids and d.get("required")]
    summary_parts = ["## 需求澄清摘要\n"]
    for item in answered_items:
        summary_parts.append(f"- **{item['dimension']}**: {item['answer']}")
    if missed:
        summary_parts.append(f"\n### 未确认必填项\n" + "\n".join(f"- {d['question']}" for d in missed))
    if skipped:
        summary_parts.append(f"\n### 已跳过\n" + "\n".join(f"- {d.get('label', d['id'])}" for d in skipped))
    return {
        "session_id": session_id, "status": "completed",
        "entry_point": session["entry_point"], "domain_id": session["domain_id"],
        "total_questions": len(dimensions), "answered": len(answered_items),
        "missed_required": len(missed),
        "questions_asked": len(session.get("conversation", [])),
        "summary_markdown": "\n".join(summary_parts),
        "answers": {d["id"]: answers.get(d["id"], "") for d in dimensions},
        "answers_flat": {d.get("label", d["id"]): answers.get(d["id"], "") for d in dimensions if answers.get(d["id"]) and answers[d["id"]] != "[SKIPPED]"},
        "conversation": session.get("conversation", []),
    }


def _load_grilling_dimensions(entry_point: str, domain_id: str) -> List[Dict[str, Any]]:
    u"""Load interview dimensions from domain YAML + fallback defaults."""
    import os as _os, yaml as _yaml
    from pathlib import Path as _Path
    dimensions = []
    if domain_id:
        yaml_path = _Path(get_aiplat_home()) / "ontologies" / f"{domain_id}.yaml"
        if yaml_path.exists():
            try:
                data = _yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
                dims = data.get("interview_dimensions", {})
                dimensions = dims.get(entry_point, dims.get("default", []))
            except Exception:
                logging.getLogger(__name__).debug('_load_grilling_dimensions failed', exc_info=True)
    if not dimensions:
        dimensions = _default_grilling_dimensions(entry_point)
    return dimensions


def _default_grilling_dimensions(entry_point: str) -> List[Dict[str, Any]]:
    u"""Built-in default interview dimensions per entry point."""
    defaults = {
        "fde_builder": [
            {"id": "project_type", "label": "项目类型", "question": "你要构建什么类型的项目？", "options": ["Web应用", "API服务", "CLI工具", "不确定"], "required": True},
            {"id": "tech_stack", "label": "技术栈", "question": "前端技术栈？", "options": ["React+TS", "Vue3", "Next.js", "不确定"], "required": True},
            {"id": "deployment", "label": "部署", "question": "部署环境？", "options": ["Docker自托管", "云服务器", "K8s", "不确定"], "required": True},
        ],
        "kb_qa": [
            {"id": "domain", "label": "领域", "question": "你想了解哪个领域的内容？", "options": ["AI/大模型", "编程开发", "架构设计", "不确定"], "required": True},
        ],
        "pipeline_hitl": [
            {"id": "review", "label": "审查", "question": "对当前交付物满意吗？", "options": ["满意，继续", "需要调整", "需要更多信息"], "required": True},
        ],
        "agent_chat": [
            {"id": "task_type", "label": "任务", "question": "需要什么帮助？", "options": ["写代码", "查资料", "设计方案", "排查问题", "不确定"], "required": True},
        ],
        "workbench": [
            {"id": "capability", "label": "能力", "question": "需要什么能力？", "options": ["合同审查", "报告生成", "代码审查", "通用任务", "不确定"], "required": True},
        ],
        "document_upload": [
            {"id": "domain", "label": "领域", "question": "这个文档属于哪个领域？", "options": ["通用", "AI知识", "运维", "采购", "不确定"], "required": True},
            {"id": "marking", "label": "密级", "question": "文档密级？", "options": ["公开", "内部", "机密"], "required": True},
        ],
        "diagnostics": [
            {"id": "action", "label": "操作", "question": "如何处理这个问题？", "options": ["自动修复", "手动修复(显示步骤)", "标记为已知", "忽略"], "required": True},
        ],
        "ontology_edit": [
            {"id": "concept", "label": "概念", "question": "你想建模的现实概念是什么？", "options": [], "required": True},
            {"id": "parent", "label": "父类", "question": "这个概念属于哪个已有类？", "options": [], "required": False},
        ],
        "skill_install": [
            {"id": "overlap", "label": "重叠", "question": "已有类似 skill，要如何处理？", "options": ["覆盖安装", "合并安装", "取消安装"], "required": True},
        ],
        "watch_directory": [
            {"id": "collection", "label": "集合", "question": "文件分配到哪个集合？", "options": ["default", "system_docs", "新建"], "required": True},
            {"id": "kind", "label": "类型", "question": "文件类型？", "options": ["markdown", "pdf", "混合", "不确定"], "required": True},
        ],
        "conversational": [
            {"id": "intent", "label": "意图", "question": "你想做什么？", "options": ["聊天/问答", "执行任务", "分析资料", "配置系统"], "required": True},
        ],
    }
    return defaults.get(entry_point, [{"id": "what", "label": "确认", "question": "你能再详细描述一下需求吗？", "options": [], "required": True}])
    u"""Return skill dependency graph (Agent→Skill→Syscall)."""
    from core.harness.knowledge.skill_deps import build_skill_deps
    return build_skill_deps()


def wiki_skill_impact(skill_id: str) -> Dict[str, Any]:
    """Return agents and downstream skills affected by a given skill.

    Args:
        skill_id: Skill ID。
    """
    from core.harness.knowledge.skill_deps import skill_impact
    return skill_impact(skill_id)


def wiki_fts_index() -> int:
    u"""Rebuild wiki FTS5 index. Returns count of indexed pages."""
    from core.harness.knowledge.wiki_fts import fts_index_pages
    return fts_index_pages()


def wiki_fts_search(query: str, limit: int = 10) -> Any:
    """Keyword search wiki pages via FTS5.

    Args:
        query: 查询。
        limit: 返回条数上限。
    """
    from core.harness.knowledge.wiki_fts import fts_search
    return fts_search(query, limit)


def wiki_pages_by_source(source_key: str) -> List[Dict[str, Any]]:
    """Find wiki pages that originated from a given source key (e.g. kb:<doc_id>).

    Args:
        source_key: source_key 参数。
    """
    from core.harness.knowledge.wiki_engine import pages_by_source
    return pages_by_source(source_key)


def wiki_search_pages(
    query: str = "",
    *,
    tags: List[str] = None,
    category: str = "",
    limit: int = 20,
    collection_id: str = DomainRouter.default_collection(),
    tenant_id: str = "",
    record_hotpath_audit: bool = True,
) -> List[Dict[str, Any]]:
    """Search wiki pages — Phase 45: CoreFacade wrapper for platform layer.

    Args:
        query: 查询。
        tags: tags 参数。
        category: category 参数。
        limit: 返回条数上限。
        collection_id: collection 标识。
        tenant_id: 非空且 ``record_hotpath_audit`` 时落 N19 裸 list 审计。
        record_hotpath_audit: 上层信封（如 ``wiki_search_pages_api``）应关防双写。
    """
    import logging

    from core.harness.knowledge.wiki_engine import search_pages

    pages = search_pages(
        query=query,
        tags=tags,
        category=category,
        limit=limit,
        collection_id=collection_id,
    ) or []
    tid = (tenant_id or "").strip()
    if tid and record_hotpath_audit:
        # 为什么：平台/FDE 直调 list 旁路须可审计；不改 list 主返回类型
        try:
            from core.apps.evaluation.fact_query_audit import (
                maybe_record_bare_list_hotpath,
            )

            maybe_record_bare_list_hotpath(
                tenant_id=tid,
                hits=pages if isinstance(pages, list) else [],
                channel="wiki_search_pages",
                query=query or "",
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "N19 wiki_search_pages bare audit skipped", exc_info=True
            )
    return pages


def wiki_search_pages_api(
    query: str = "",
    *,
    tags: List[str] = None,
    category: str = "",
    limit: int = 20,
    collection_id: str = DomainRouter.default_collection(),
    tenant_id: str = "",
) -> Dict[str, Any]:
    """Wiki search with ontology.api.v0 envelope (A1 contract).

    Args:
        query: 查询。
        tags: tags 参数。
        category: category 参数。
        limit: 返回条数上限。
        collection_id: collection 标识。
        tenant_id: 非空时落 N19 Query 审计快照。
    """
    import logging

    from core.apps.evaluation.ontology_api import attach_ontology_api, from_wiki_pages

    # 为什么：信封路径关下层裸 list 审计，防与 wiki_pages 双写
    pages = wiki_search_pages(
        query,
        tags=tags,
        category=category,
        limit=limit,
        collection_id=collection_id,
        tenant_id=tenant_id or "",
        record_hotpath_audit=False,
    ) or []
    out: Dict[str, Any] = {"items": pages, "total": len(pages)}
    out = dict(
        attach_ontology_api(
            out,
            from_wiki_pages(pages, query=query, collection_id=collection_id),
        )
    )
    # 为什么：Wiki pages 搜索是 Facade/HTTP 旁路，须 best-effort 落 N19；空租户跳过
    tid = (tenant_id or "").strip()
    if tid:
        try:
            from core.apps.evaluation.fact_query_audit import (
                maybe_record_wiki_kb_hotpath,
            )

            out = maybe_record_wiki_kb_hotpath(
                tenant_id=tid,
                response=out if isinstance(out, dict) else {"result": out},
                channel="wiki_pages",
                query=query or "",
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "N19 wiki_pages hotpath audit skipped", exc_info=True
            )
    if isinstance(out, dict):
        # 为什么：禁止 Wiki pages 查询自签 certified
        out["certified"] = False
        out["n19_full_conformance"] = False
    return out


def get_graph_health(domain: str = "") -> Dict[str, Any]:
    """Phase 45: Get GraphIndex health stats for a domain.

    Args:
        domain: domain 参数。
    """
    from core.harness.ontology_engine.graph_index import GraphIndex
    from core.harness.knowledge.context_bus import _resolve_graph_tenant
    try:
        # 为什么：N09 K29 — facade 域图加载须按租户
        g = GraphIndex.load(domain, tenant_id=_resolve_graph_tenant()) if domain else None
        if g:
            return {"domain": domain, "node_count": g.stats().get("node_count", 0),
                    "exists": True}
        return {"domain": domain, "exists": False, "error": "not found"}
    except Exception as e:
        return {"domain": domain, "exists": False, "error": str(e)[:200]}


def get_graph_health_api(domain: str = "") -> Dict[str, Any]:
    """Graph health with ontology.api.v0 envelope (A1 contract).

    Args:
        domain: domain 参数。
    """
    from core.apps.evaluation.ontology_api import attach_ontology_api, from_graph_health

    raw = get_graph_health(domain)
    out = dict(raw) if isinstance(raw, dict) else {"domain": domain, "payload": raw}
    return dict(attach_ontology_api(out, from_graph_health(out, domain_id=domain)))


def wiki_structured_query_api(
    query: str,
    *,
    domain_id: str = "",
    tenant_id: str = "",
) -> Dict[str, Any]:
    """Deterministic wiki structured query + ontology.api.v0 envelope.

    Args:
        query: 查询。
        domain_id: domain 标识。
        tenant_id: 非空时落 N19 Query 审计快照（缺省可用 domain_id）。
    """
    import logging

    from core.apps.evaluation.wiki_structured_query import structured_query
    from core.apps.evaluation.ontology_api import attach_ontology_api, from_structured_query

    raw = structured_query(query)
    out = dict(raw) if isinstance(raw, dict) else {"result": raw}
    out = attach_ontology_api(out, from_structured_query(out, domain_id=domain_id))
    # 为什么：结构化 Wiki 查询是 HTTP/Facade 旁路，须 best-effort 落 N19；空租户跳过
    tid = (tenant_id or domain_id or "").strip()
    if tid:
        try:
            from core.apps.evaluation.fact_query_audit import (
                maybe_record_wiki_kb_hotpath,
            )

            out = maybe_record_wiki_kb_hotpath(
                tenant_id=tid,
                response=out if isinstance(out, dict) else {"result": out},
                channel="wiki_structured",
                query=query or "",
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "N19 wiki_structured hotpath audit skipped", exc_info=True
            )
    if isinstance(out, dict):
        # 为什么：禁止结构化查询自签 certified
        out["certified"] = False
        out["n19_full_conformance"] = False
    return out


def aiplat_healthz_payload(
    *,
    status: Any = "ok",
    version: str = "",
    hosted: Optional[List[str]] = None,
    checks: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Central host /healthz shape (aiPlat A1) + control_plane.v0 status envelope.

    Args:
        status: status 参数。
        version: version 参数。
        hosted: hosted 参数。
        checks: checks 参数。
    """
    from core.harness.meta.capability_version import resolve_capability_version
    from core.harness.meta.control_plane import (
        attach_control_plane,
        to_aiplat_healthz,
        to_control_plane_v0,
    )

    ver = str(version or "").strip() or resolve_capability_version("aiplat")
    out = to_aiplat_healthz(status=status, version=ver, hosted=hosted, checks=checks)
    return dict(
        attach_control_plane(
            out,
            to_control_plane_v0(kind="status", payload={"health": out.get("status")}),
        )
    )


def ontology_healthz_payload(*, version: str = "", mode: str = "read_only") -> Dict[str, Any]:
    """Ontology co-hosted healthz (product_id=ontology).

    Args:
        version: version 参数。
        mode: mode 参数。
    """
    from core.harness.knowledge.domain_router import DomainRouter
    from core.apps.evaluation.ontology_api import to_ontology_healthz
    from core.harness.meta.capability_version import resolve_capability_version

    ver = str(version or "").strip() or resolve_capability_version("ontology")
    domains = 0
    status = "ok"
    try:
        domains = len(DomainRouter().list_domains() or [])
    except Exception as e:
        logging.getLogger(__name__).warning("ontology_healthz domain count failed: %s", e)
        status = "degraded"
    return to_ontology_healthz(status=status, version=ver, domains=domains, mode=mode)


def evaluation_healthz_payload(*, version: str = "") -> Dict[str, Any]:
    """Evaluation co-hosted healthz (product_id=evaluation).

    Args:
        version: version 参数。
    """
    from core.apps.evaluation.eval_protocol import SCHEMA_VERSION, to_evaluation_healthz
    from core.harness.meta.capability_version import resolve_capability_version

    ver = str(version or "").strip() or resolve_capability_version("evaluation")
    return to_evaluation_healthz(status="ok", version=ver, protocol=SCHEMA_VERSION)


def fde_healthz_payload(*, version: str = "", mode: str = "field_d1") -> Dict[str, Any]:
    """FDE Field D1 healthz (ADR-FDE-FIELD-DEPLOY Accepted).

    Args:
        version: version 参数。
        mode: mode 参数。
    """
    from core.harness.meta.capability_version import resolve_capability_version

    ver = str(version or "").strip() or resolve_capability_version("fde")
    return {
        "status": "ok",
        "version": ver,
        "product_id": "fde",
        "capability_id": "fde",
        "deploy_unit": "field",
        "mode": str(mode or "field_d1"),
        "signoff": "POST /api/platform/apps/fde/acceptance/signoff",
        "field_d1_adr": "accepted",
        "production_field": True,
        "adr": "docs/decisions/products/five-products/ADR-FDE-FIELD-DEPLOY.md",
    }


def code_intel_context(task: str) -> Any:
    """Return code graph context for a development task.

    Args:
        task: task 参数。
    """
    from core.harness.syscalls.code_intel_syscall import sys_code_intel_context
    return sys_code_intel_context(task)


def code_intel_blast(file_path: str) -> Any:
    """Return forward blast radius of a file.

    Args:
        file_path: file_path 参数。
    """
    from core.harness.syscalls.code_intel_syscall import sys_code_intel_blast
    return sys_code_intel_blast(file_path)


def code_intel_hot_paths(entry_id: Any = None, max_paths: int = 20) -> Any:
    """Scored security hot_paths through the syscall boundary.

    Args:
        entry_id: entry 标识。
        max_paths: max_paths 参数。
    """
    from core.harness.syscalls.code_intel_syscall import sys_code_intel_hot_paths
    return sys_code_intel_hot_paths(entry_id, max_paths=int(max_paths or 20))


def kb_ocr_keyframes(image_paths: list, engine: str = "paddleocr", lang: str = "zh") -> Any:
    """OCR multiple image files.

    Args:
        image_paths: image_paths 参数。
        engine: engine 参数。
        lang: lang 参数。
    """
    from core.apps.document.ocr import ocr_keyframes
    return ocr_keyframes(image_paths, engine=engine, lang=lang)


def kb_probe_video_duration(video_path: str) -> int:
    """Probe video duration in milliseconds.

    Args:
        video_path: video_path 参数。
    """
    from core.apps.document.video import probe_duration_ms
    return probe_duration_ms(video_path)


def kb_extract_video_keyframes(video_path: str, output_dir: str, interval_seconds: int = 15) -> Any:
    """Extract keyframes from video at given second interval.

    Args:
        video_path: video_path 参数。
        output_dir: output_dir 参数。
        interval_seconds: interval_seconds 参数。
    """
    from core.apps.document.video import extract_keyframes
    return extract_keyframes(video_path, output_dir, interval_seconds=interval_seconds)


def kb_extract_video_audio(video_path: str, audio_path: str) -> None:
    """Extract audio track from video file into WAV.

    Args:
        video_path: video_path 参数。
        audio_path: audio_path 参数。
    """
    from core.apps.document.video import extract_audio
    return extract_audio(video_path, audio_path)


def kb_parse_document(file_path: str, kind: str) -> Any:
    """Parse a document file via the ConverterRegistry with full fallback chain.

    Args:
        file_path: file_path 参数。
        kind: kind 参数。
    """
    from core.apps.document.protocol import get_document_registry, StreamInfo
    from core.apps.document.parsers import _elements_to_dicts
    from core.api.facades.kb_facade import _KIND_TO_EXT
    import os

    _kind = str(kind).lower()
    ext = _KIND_TO_EXT.get(_kind, os.path.splitext(file_path)[1].lower())
    registry = get_document_registry()
    info = StreamInfo(local_path=file_path, extension=ext)

    try:
        with open(file_path, "rb") as f:
            elements = registry.convert_with_fallback(f, info)
            return _elements_to_dicts(elements)
    except Exception:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            if text.strip():
                return [{"type": "text", "text": text.strip(), "page_idx": 0,
                         "cells": None, "meta": {"source": _kind, "fallback": True}}]
        except Exception:
            logging.getLogger(__name__).debug('kb_parse_document failed', exc_info=True)
        return []


def kb_chunk_document(elements: Any, kind: str = "pdf", target_size: int = 1000, overlap: int = 150) -> Any:
    """Chunk parsed document elements into segments.

    Args:
        elements: elements 参数。
        kind: kind 参数。
        target_size: target_size 参数。
        overlap: overlap 参数。
    """
    from core.apps.document.chunker import chunk_document
    return chunk_document(elements, kind=kind, target_size=target_size, overlap=overlap)


def kb_chunk_elements(elements: Any, kind: str = "pdf", target_size: int = 1000, overlap: int = 150) -> Any:
    """Auto-select chunking strategy and apply to parsed document elements.

    Args:
        elements: elements 参数。
        kind: kind 参数。
        target_size: target_size 参数。
        overlap: overlap 参数。
    """
    from core.apps.document_intelligence.chunking import chunk_elements
    return chunk_elements(elements, kind=kind, target_size=target_size, overlap=overlap)


def kb_create_infra_db_client(db_path: str) -> Any:
    """Create an infrastructure database client for KB storage.

    Args:
        db_path: db_path 参数。
    """
    from core.harness.infrastructure.infra_bridge import create_infra_database_client
    return create_infra_database_client(db_path)


create_infra_database_client = kb_create_infra_db_client


def deploy_app_service(name: str, namespace: str, image: str,
                       config: Optional[Dict[str, Any]] = None) -> bool:
    """L5 v2: register a service deployment via infra bridge (platform → core → infra).

    Args:
        name: name 参数。
        namespace: namespace 参数。
        image: image 参数。
        config: config 参数。
    """
    from core.harness.infrastructure.infra_bridge import deploy_app_service as _bridge_deploy
    return _bridge_deploy(name, namespace, image, config)


def kb_classify_document(elements: Any, kind: str) -> Any:
    """Classify document content type.

    Args:
        elements: elements 参数。
        kind: kind 参数。
    """
    from core.apps.document_intelligence.classifier import classify_document
    return classify_document(elements, kind)


def kb_transcribe_audio(audio_path: str, language: str = "auto", diagnostics: Any = None) -> Any:
    """Transcribe audio file to text segments.

    Args:
        diagnostics: Optional dict, populated in-place with model_name, backend,
                     segment_count, total_chars, last_end_ms.
    """
    from core.apps.document.transcriber import transcribe_audio
    return transcribe_audio(audio_path, language=language or None, diagnostics=diagnostics)


def kb_transcribe_audio_chunked(audio_path: str, language: str = "auto", chunk_seconds: int = 60) -> Any:
    """Split audio into chunks, transcribe each, merge. Fallback for long audio.

    Args:
        audio_path: audio_path 参数。
        language: language 参数。
        chunk_seconds: chunk_seconds 参数。
    """
    from core.apps.document.transcriber import transcribe_audio_chunked
    return transcribe_audio_chunked(audio_path, language=language or None, chunk_seconds=chunk_seconds)


def kb_embed_text(text: str, dim: int = 128) -> Any:
    """Embed text into a vector. Safe to call from sync or async context.

    Args:
        text: text 参数。
        dim: dim 参数。
    """
    import asyncio as _asyncio, concurrent.futures as _cf
    from core.harness.knowledge.embedder import embed_text as _embed_async, hash_embed
    try:
        try:
            loop = _asyncio.get_running_loop()
            # In async context → run embedding in a thread pool to avoid blocking
            with _cf.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(_asyncio.run, _embed_async(text, dim)).result(timeout=30)
        except RuntimeError:
            # No running event loop → safe to use asyncio.run()
            return _asyncio.run(_embed_async(text, dim))
    except Exception:
        return hash_embed(text, dim)


def kb_embed_text_sync(text: str, dim: int = 128) -> Any:
    """Synchronous text embedding (fallback to hash).

    Args:
        text: text 参数。
        dim: dim 参数。
    """
    from core.harness.knowledge.embedder import hash_embed
    return hash_embed(text, dim)


def kb_extract_keywords(text: str) -> Any:
    """Extract CJK + alphanumeric keywords from text.

    Args:
        text: text 参数。
    """
    from core.harness.knowledge.utils import extract_keywords
    return extract_keywords(text)


def kb_score_text(text: str, keywords: Any) -> Any:
    """Score text relevance against a set of keywords.

    Args:
        text: text 参数。
        keywords: keywords 参数。
    """
    from core.harness.knowledge.utils import score_text
    return score_text(text, list(keywords) if keywords else [])


def kb_element_source(element: Any) -> Any:
    """Determine the source type of a KB element.

    Args:
        element: element 参数。
    """
    from core.harness.knowledge.utils import element_source
    return element_source(element)


def kb_get_ingest_fn() -> Any:
    """Get the registered KB ingest callback set by platform startup."""
    from core.apps.document_intelligence.kb_provider import get_ingest_fn
    return get_ingest_fn()


def kb_get_tenant_storage(tenant_id: str) -> Any:
    """Get the KB storage client for a given tenant.

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.document_intelligence.kb_provider import get_tenant_storage
    return get_tenant_storage(tenant_id)


def kb_kind_category(kind: str) -> Any:
    """Get the document category label for a given kind.

    Args:
        kind: kind 参数。
    """
    from core.apps.document_intelligence.classifier import kind_category
    return kind_category(kind)


# Re-export from core.apps for platform backward compat
from core.apps.document_intelligence.classifier import CATEGORY_LABELS  # noqa: E402


def kb_llm_chat_complete(system_prompt: str, user_prompt: str, temperature: float = 0.1, max_tokens: int = 700) -> Any:
    """Chat completion via KB LLM client.

    Args:
        system_prompt: system_prompt 参数。
        user_prompt: user_prompt 参数。
        temperature: temperature 参数。
        max_tokens: max_tokens 参数。
    """
    from core.apps.document_intelligence.llm_client import chat_complete
    return chat_complete(system_prompt=system_prompt, user_prompt=user_prompt, temperature=temperature, max_tokens=max_tokens)


def kb_llm_enabled() -> bool:
    """Check if KB LLM client is configured."""
    from core.apps.document_intelligence.llm_client import llm_enabled
    return llm_enabled()


def extract_json_block(text: str) -> Any:
    """Extract JSON block from LLM output text.

    Args:
        text: text 参数。
    """
    return parse_json(text)


async def kb_summarize_document(*, tenant_id: str, collection_id: str, doc_id: str, profile: str = "key_points", **kwargs: Any) -> Any:
    """Summarize a knowledge base document.

    Args:
        tenant_id: 租户 ID。
        collection_id: collection 标识。
        doc_id: doc 标识。
        profile: 评测 profile。
        kwargs: kwargs 参数。
    """
    from core.apps.document_intelligence.summarizer import summarize_document
    return await summarize_document(tenant_id=tenant_id, collection_id=collection_id, doc_id=doc_id, profile=profile, **kwargs)


from core.apps.tools.permission import Permission  # noqa: E402
from core.apps.tools.code import CodeExecutionTool  # noqa: E402  # production_depth / meta_tool 探针面


# P0-B4 (2026-08-19): get_agent_registry_facade 已删除 — 0 调用者，与
# integration.py::get_agent_registry 重复（入口唯一性 §10），统一走后者。

from core.apps.agents.discovery import AgentDiscovery, AgentLoader, AgentRegistry  # noqa: E402

def _get_latest_eval_score(agent_id: str):
    """Read the latest evaluation score for an agent from eval_results directory."""
    import json as _json, os as _os, glob as _glob
    from pathlib import Path as _Path
    try:
        results_dir = Path(get_aiplat_data_dir("eval_results"))
        files = sorted(
            [f for f in _glob.glob(str(results_dir / f"{agent_id}_*.json"))],
            key=_os.path.getmtime, reverse=True,
        )
        for fp in files[:1]:
            data = _json.loads(_Path(fp).read_text(encoding="utf-8"))
            if data.get("agent_id") == agent_id:
                return {"score": data.get("composite_score", 0), "grade": data.get("grade", ""),
                        "total_tasks": data.get("total_tasks", 0), "has_data": True}
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    return {"has_data": False}


async def _get_latest_eval_score_async(agent_id: str):
    import asyncio
    return await asyncio.to_thread(_get_latest_eval_score, agent_id)


async def run_workspace_agent(
    agent_info: Any, user_message: str, *, max_steps: int = 10,
    toolset: str = "", session_id: str = "", stream: bool = False,
    input_payload: Any = None,
) -> Dict[str, Any]:
    """Execute a single workspace agent via StageRunner → ReActLoop.

    Args:
        agent_info: agent_info 参数。
        user_message: user_message 参数。
        max_steps: max_steps 参数。
        toolset: toolset 参数。
        session_id: 会话 ID。
        stream: stream 参数。
        input_payload: input_payload 参数。
    """
    import asyncio as _asyncio, os as _os

    agent_id = str(getattr(agent_info, "id", "unknown"))
    # Phase B: Agent COMPAT gate — blocked denies all; needs_binding → chat-lite
    _compat_chat_lite = False
    try:
        from core.harness.maintenance.asset_compat import (
            agent_compat_error,
            is_agent_chat_ok,
            is_agent_fully_usable,
            resolve_agent_dir_from_info,
        )

        _adir = resolve_agent_dir_from_info(agent_info)
        if _adir is not None:
            if not is_agent_chat_ok(_adir):
                return agent_compat_error(_adir, agent_id=agent_id, mode="chat")
            if not is_agent_fully_usable(_adir):
                _compat_chat_lite = True
    except Exception:
        logging.debug("agent compat gate skipped", exc_info=True)
    cfg = getattr(agent_info, "config", None)
    system_prompt = cfg.get("system_prompt", "") if isinstance(cfg, dict) else ""
    import uuid as _uuid, os as _os_env, time as _time
    run_id = f"run-{_uuid.uuid4().hex[:12]}"
    trace_id = f"trace-{_uuid.uuid4().hex[:12]}"
    session_id = session_id or run_id
    # Persist original execute payload so status/review-output can restore input
    # after stream (FE lastInputRef alone is not authoritative).
    _stored_input: Any = input_payload if input_payload is not None else (
        {"message": user_message} if user_message else None
    )

    # Persist run to agent_executions via execution_store (unified path)
    _now = _time.time()
    try:
        from core.harness.utils.execute_session import agent_stream_timeout_seconds
        from core.services.execution_store import get_execution_store
        _es = get_execution_store()
        _agent_wall = float(agent_stream_timeout_seconds(int(max_steps or 10)))
        await _es.upsert_agent_execution({
            "id": run_id,
            "agent_id": agent_id,
            "status": "running",
            "input": _stored_input,
            "start_time": _now,
            "created_at": _now,
            "trace_id": trace_id,
            "metadata": {
                "stream": bool(stream),
                "timeout": _agent_wall,
                "max_steps": int(max_steps or 10),
            },
        })
        # Persist traces row so Diagnostics Links can resolve execution_id → trace
        try:
            await _es.upsert_trace({
                "trace_id": trace_id,
                "name": f"workspace_agent:{agent_id}",
                "status": "running",
                "start_time": _now,
                "end_time": None,
                "duration_ms": None,
                "attributes": {
                    "execution_id": run_id,
                    "agent_id": agent_id,
                    "session_id": session_id,
                    "source": "workspace_agent",
                },
            })
        except Exception:
            logging.debug("upsert_trace at agent start failed run_id=%s", run_id, exc_info=True)
        # Seed RunGraph meta (same as skill stream) so Links / status polling see has_graph.
        try:
            if hasattr(_es, "set_run_graph_status"):
                await _es.set_run_graph_status(str(run_id), "running")
        except Exception:
            logging.debug("seed run_graph_meta running failed run_id=%s", run_id, exc_info=True)
        # Mark gate coverage (Phase 3 GateTracer)
        try:
            from core.harness.kernel.execution_context import mark_gate_passed
            mark_gate_passed("execution_store_persist")
        except Exception:
            logging.debug("execution_store_persist gate marker failed", exc_info=True)
    except Exception:
        logging.warning(f"Failed to persist agent execution record for {agent_id} run {run_id}", exc_info=True)

    # Register TraceService in-memory so TraceGate.start_span(trace_id=…) succeeds
    # (SQLite upsert alone is not enough — start_span looks up _traces).
    try:
        from core.harness.kernel.runtime import get_kernel_runtime
        _rt = get_kernel_runtime()
        _ts = getattr(_rt, "trace_service", None) if _rt else None
        if _ts is not None:
            await _ts.start_trace(
                name=f"workspace_agent:{agent_id}",
                attributes={
                    "execution_id": run_id,
                    "agent_id": agent_id,
                    "session_id": session_id,
                    "source": "workspace_agent",
                },
                trace_id=trace_id,
            )
    except Exception:
        logging.debug("TraceService.start_trace for workspace agent failed run_id=%s", run_id, exc_info=True)

    # ── Emit run_start so ExecutionViewer + Runs page can discover this run ──
    try:
        from core.services.execution_store import get_execution_store
        _es = get_execution_store()
        await _es.append_run_event(
            run_id=run_id,
            event_type="run_start",
            trace_id=trace_id,
            tenant_id=None,
            payload={"kind": "agent", "agent_id": agent_id, "status": "running", "session_id": session_id},
        )
    except Exception:
        logging.debug(f"Failed to emit run_start event for {agent_id} run {run_id}", exc_info=True)

    # ── Stream mode: return immediately, execute off the API event loop ──
    # Running on the same Uvicorn loop starves SSE/poll while LLM is in-flight
    # (FE shows empty "loading steps"). Isolate in a daemon thread so observation
    # endpoints stay responsive; EventBus.publish is threadsafe.
    if stream:
        import threading as _threading

        # Pre-subscribe + seed agent_start BEFORE returning run_id so SSE Phase-1
        # replay / EventBus never race an empty window into premature type:done.
        try:
            from core.harness.observation.event_bus import EventBus as _EB
            _EB.subscribe(run_id)
        except Exception:
            logging.debug("EventBus pre-subscribe failed run_id=%s", run_id, exc_info=True)
        try:
            from core.harness.observation.run_graph import open_node as _rg_open
            await _rg_open(
                run_id,
                f"agent:{agent_id}:start",
                kind="agent",
                name="agent_start",
                label=str(agent_id),
                role="container",
                audit=True,
            )
        except Exception:
            logging.debug("seed agent_start run_graph failed run_id=%s", run_id, exc_info=True)

        # API-loop early watch: survives if bg thread hangs before StageRunner
        # (model resolve / skill load) — that was the stuck 「会话 进行中 · 0 步骤」case.
        try:
            import time as _time_seed
            from core.harness.utils.execute_session import watch_agent_no_progress

            _asyncio.create_task(
                watch_agent_no_progress(
                    run_id=str(run_id),
                    agent_id=str(agent_id),
                    start_time=_time_seed.time(),
                    input_payload=_stored_input,
                    trace_id=str(trace_id or ""),
                    source="api_loop_early_no_progress",
                )
            )
        except Exception:
            logging.debug("early no_progress watch schedule failed run_id=%s", run_id, exc_info=True)

        def _bg_runner() -> None:
            try:
                _asyncio.run(
                    _execute_workspace_agent_background(
                        agent_info=agent_info,
                        agent_id=agent_id,
                        run_id=run_id,
                        trace_id=trace_id,
                        user_message=user_message,
                        max_steps=max_steps,
                        toolset=toolset,
                        session_id=session_id,
                        input_payload=_stored_input,
                        chat_lite=_compat_chat_lite,
                    )
                )
            except Exception:
                logging.getLogger("aiplat.core_facade").exception(
                    "background agent run failed run_id=%s agent_id=%s", run_id, agent_id
                )

        _threading.Thread(
            target=_bg_runner,
            name=f"ws-agent-{run_id}",
            daemon=True,
        ).start()
        return {"ok": True, "status": "running", "output": None, "run_id": run_id, "execution_id": run_id,
                "eval": await _get_latest_eval_score_async(agent_id)}

    return await _execute_workspace_agent_background(
        agent_info=agent_info, agent_id=agent_id, run_id=run_id,
        trace_id=trace_id,
        user_message=user_message, max_steps=max_steps, toolset=toolset,
        session_id=session_id,
        input_payload=_stored_input,
        chat_lite=_compat_chat_lite,
    )


async def _execute_workspace_agent_background(
    agent_info: Any, agent_id: str, run_id: str, *, trace_id: str = "", user_message: str,
    max_steps: int = 10, toolset: str = "", session_id: str = "",
    input_payload: Any = None, chat_lite: bool = False,
) -> Dict[str, Any]:
    """Core execution logic used by both synchronous and stream paths."""
    import asyncio as _asyncio, os as _os, time as _time, json as _json
    _now = _time.time()
    _stored_input: Any = input_payload if input_payload is not None else (
        {"message": user_message} if user_message else None
    )
    sop_body = ""
    meta = getattr(agent_info, "metadata", None)
    if isinstance(meta, dict):
        fs = meta.get("filesystem")
        md_path = fs.get("agent_md") if isinstance(fs, dict) else None
        if md_path and _os.path.isfile(str(md_path)):
            try:
                with open(str(md_path), "r", encoding="utf-8") as fh:
                    raw = fh.read()
                if raw.startswith("---"):
                    sop_body = raw.split("---", 2)[2].strip() if len(raw.split("---", 2)) >= 3 else ""
                else:
                    sop_body = raw.strip()
            except Exception as e:
                logging.debug(str(e), exc_info=True)

    def _resolve_model():
        from core.harness.utils.model_injection import create_selected_adapter, best_model_for_purpose
        from core.harness.utils.execute_session import resolve_workspace_agent_model_purpose
        
        cfg = getattr(agent_info, "config", None)
        model_name = cfg.get("model") if isinstance(cfg, dict) else ""
        purpose = resolve_workspace_agent_model_purpose(agent_info)
        
        # Always go through infra ModelManager for model resolution (single source of truth)
        if not model_name or model_name == "auto":
            model_name = best_model_for_purpose(purpose)
        else:
            # Explicit model: validate it exists in infra registry; if not, fall back to auto
            try:
                from core.harness.utils.model_injection import _get_cached_model_manager
                mgr = _get_cached_model_manager()
                if not mgr.select(model_name=model_name):
                    import logging as _logging
                    _logging.getLogger("aiplat.core_facade").warning(
                        f"Agent '{agent_id}' specified model '{model_name}' not found in infra registry; "
                        f"falling back to best_model_for_purpose('{purpose}')")
                    model_name = best_model_for_purpose(purpose)
            except Exception:
                model_name = best_model_for_purpose(purpose)
        
        try:
            return create_selected_adapter(model_name=model_name)
        except Exception:
            return None

    agent_model = None
    try:
        agent_model = await _asyncio.wait_for(
            _asyncio.to_thread(_resolve_model),
            timeout=45.0,
        )
    except _asyncio.TimeoutError:
        logging.getLogger("aiplat.core_facade").error(
            "model resolve timed out (45s) run_id=%s agent_id=%s", run_id, agent_id
        )
        try:
            from core.harness.utils.execute_session import mark_agent_no_progress_timeout

            await mark_agent_no_progress_timeout(
                run_id=str(run_id),
                agent_id=str(agent_id),
                start_time=_now,
                input_payload=_stored_input,
                trace_id=str(trace_id or ""),
                source="model_resolve_timeout",
            )
        except Exception:
            logging.debug("model_resolve_timeout mark failed", exc_info=True)
        return {
            "ok": False,
            "status": "timeout",
            "output": None,
            "error": "Timeout: model resolve hung >45s before first LLM",
            "run_id": run_id,
        }
    except Exception:
        logging.getLogger("aiplat.core_facade").exception(
            "model resolve failed run_id=%s agent_id=%s", run_id, agent_id
        )
        agent_model = None
    if not agent_model:
        return {"ok": False, "status": "error", "output": None, "error": "No LLM model", "run_id": run_id}

    # Extract system_prompt from agent config (used by ReActLoop)
    cfg = getattr(agent_info, "config", None)
    sys_prompt = cfg.get("system_prompt", "") if isinstance(cfg, dict) else ""

    # Phase B needs_binding: keep dialogue; strip tools/skills (full surface limited)
    resolved_tools = []
    resolved_skills = []
    if not chat_lite:
        try:
            from core.harness.integration import _resolve_tool_registry
            reg = _resolve_tool_registry()
            for tn in (getattr(agent_info, "tools", []) or []):
                t = reg.get(str(tn))
                if t:
                    resolved_tools.append(t)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        try:
            from core.harness.integration import get_skill_registry
            sk_reg = get_skill_registry()
            _want = []
            for sn in (getattr(agent_info, "skills", []) or []):
                if str(sn).strip():
                    _want.append(str(sn).strip())
            _m0 = getattr(agent_info, "metadata", None) or {}
            if isinstance(_m0, dict):
                for sn in (_m0.get("required_skills") or []):
                    s = str(sn).strip()
                    if s and s not in _want:
                        _want.append(s)
            for sn in _want:
                s = sk_reg.get(str(sn)) if hasattr(sk_reg, "get") else None
                if s:
                    resolved_skills.append(s)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # ── Pre-filter tools against toolset policy (② avoid LLM seeing denied tools) ──
    if toolset:
        try:
            from core.harness.tools.toolsets import resolve_toolset, is_tool_allowed
            policy = resolve_toolset(str(toolset))
            filtered = []
            for t in resolved_tools:
                tn = getattr(t, "name", "")
                allowed, _ = is_tool_allowed(policy, str(tn))
                if allowed:
                    filtered.append(t)
            resolved_tools = filtered
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    prompt = (sop_body + "\n\n## Task\n" + user_message) if sop_body else user_message
    if sys_prompt:
        prompt = sys_prompt + "\n\n" + prompt

    from core.harness.utils.execute_session import agent_stream_timeout_seconds
    _agent_wall = float(agent_stream_timeout_seconds(int(max_steps or 10)))
    _meta_skills = []
    try:
        _m = getattr(agent_info, "metadata", None) or {}
        if isinstance(_m, dict) and isinstance(_m.get("required_skills"), list):
            _meta_skills = [str(s).strip() for s in _m["required_skills"] if str(s).strip()]
    except Exception:
        _meta_skills = []
    _skill_names = [
        str(s).strip()
        for s in (getattr(agent_info, "skills", None) or [])
        if str(s).strip()
    ]
    for s in _meta_skills:
        if s not in _skill_names:
            _skill_names.append(s)
    _cfg = cfg if isinstance(cfg, dict) else {}
    _skill_delivery = str(_cfg.get("skill_delivery") or "").strip().lower()
    if not _skill_delivery and len(_skill_names) == 1:
        _skill_delivery = "once"
    # Soft preference only — do not bypass ReAct. Bound prompt-skills still skip
    # CLAUDE.md inside sys_skill_call (constitution); agent reason step stays on ReAct.
    if len(_skill_names) == 1:
        _sid = _skill_names[0]
        prompt = (
            f"{prompt}\n\n[执行提示] 本 Agent 仅绑定技能 `{_sid}`。\n"
            f"1) 第一轮必须调用该技能（skill_call），把用户任务/PRD 作为 input；\n"
            f"2) 技能返回可用产物后，下一轮必须输出 "
            f'{{\"type\":\"done\",\"answer\":...}} 或 DONE: 总结，禁止无故重复调用同一技能。'
        )
    elif _skill_delivery == "once" and _skill_names:
        prompt = (
            f"{prompt}\n\n[执行提示] skill_delivery=once：优先调用绑定技能 "
            f"({', '.join(_skill_names[:4])})；"
            f"任一主要技能成功产出后，下一轮必须 DONE，勿反复重跑同一技能。"
        )

    # Explicit frontmatter opt-in only (never infer from output_artifact).
    _meta0 = getattr(agent_info, "metadata", None) or {}
    if not isinstance(_meta0, dict):
        _meta0 = {}
    _explicit_skip_claude = _meta0.get("skip_claude_md") in (True, "1", "true", "yes")

    from core.harness.execution.langgraph.stage_runner import StageRunner
    # Create a minimal pipeline config so StageRunner uses the caller's max_steps (default=10),
    # not the fallback of 1 when self._config is None.
    agent_loop_type = "react"
    try:
        meta = getattr(agent_info, "metadata", None) or {}
        agent_loop_type = str(meta.get("loop_type") or agent_loop_type)
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    class _RunnerConfig:
        max_steps_per_stage = max_steps
        max_tokens_per_run = 100000
        stages = []
        loop_type = agent_loop_type
    runner = StageRunner(model=agent_model, tools=resolved_tools, skills=resolved_skills, pipeline_config=_RunnerConfig())
    state = {
        "session_id": session_id,
        "_run_id": run_id,
        "_agent_id": agent_id,
        "_trace_id": trace_id,
        # Workspace trial agents are not code-gen by default; slim CLAUDE inject
        # is driven by this profile in sys_llm_generate (not by skipping Agent ReAct).
        "_coding_policy_profile": "off",
        # First-turn oral execute: never pay query-rewrite LLM before ReAct generate
        # (was True → rewrite_with_history could stall pre-LLM with Ollama idle).
        "_enable_query_rewrite": False,
        "_user_id": "system",
        "_sys_prompt": sys_prompt,
        "_skip_claude_md": _explicit_skip_claude,
        # StageRunner.resolve_stage_loop_type reads config + state; keep both in sync.
        "_loop_type": agent_loop_type,
        "_bound_skill_ids": list(_skill_names),
        "_skill_delivery": _skill_delivery,
        "_user_task": str(user_message or ""),
        "_execute_input": _stored_input if isinstance(_stored_input, dict) else {},
        # Agent-declared coding language (AGENT.md preferred_language). Injected
        # into code_generation; task text wins over preferred; preferred wins over
        # model-echoed schema default (often python).
        "_preferred_language": str(
            (_cfg.get("preferred_language") if isinstance(_cfg, dict) else None)
            or (_meta0.get("preferred_language") if isinstance(_meta0, dict) else None)
            or ""
        ).strip().lower(),
        "context": {"system_prompt": sys_prompt, "task": user_message},
    }
    # DONE Verify ring — AGENT.md quality_gate / done_verify / expected_outcomes
    try:
        from core.harness.execution.done_verify import build_done_verify_config

        _qg = _cfg.get("quality_gate") if isinstance(_cfg.get("quality_gate"), dict) else None
        if _qg is None and isinstance(_meta0.get("quality_gate"), dict):
            _qg = _meta0.get("quality_gate")
        _eo = _cfg.get("expected_outcomes") if isinstance(_cfg.get("expected_outcomes"), list) else None
        if _eo is None and isinstance(_meta0.get("expected_outcomes"), list):
            _eo = _meta0.get("expected_outcomes")
        _dv = _cfg.get("done_verify") if isinstance(_cfg.get("done_verify"), dict) else None
        if _dv is None and isinstance(_meta0.get("done_verify"), dict):
            _dv = _meta0.get("done_verify")
        state["_done_verify"] = build_done_verify_config(
            quality_gate=_qg,
            expected_outcomes=_eo,
            done_verify=_dv,
            review_gate=str(_cfg.get("review_gate") or _meta0.get("review_gate") or ""),
        )
        if isinstance(_qg, dict):
            state["quality_gate"] = _qg
        if isinstance(_eo, list):
            state["expected_outcomes"] = _eo
    except Exception:
        logging.debug("done_verify agent inject skipped", exc_info=True)

    # Coding closed loop for workspace Execute (same defaults as factory file-output stages).
    # Opt-in via uses_file_output / coding_closed_loop / coding_intensity — not agent_id.
    try:
        from core.schemas_builder import inject_workspace_coding_defaults

        _extra_coding = inject_workspace_coding_defaults(
            state,
            agent_cfg=_cfg,
            agent_meta=_meta0,
            skills=resolved_skills,
        )
        if _extra_coding:
            try:
                from core.harness.integration import get_skill_registry

                _sk_reg = get_skill_registry()
                for _sn in _extra_coding:
                    _sk = _sk_reg.get(str(_sn)) if hasattr(_sk_reg, "get") else None
                    if _sk is not None and _sk not in resolved_skills:
                        resolved_skills.append(_sk)
                runner._skills = list(resolved_skills)
            except Exception:
                logging.debug("workspace coding skill bind skipped", exc_info=True)
    except Exception:
        logging.debug("workspace coding defaults skipped", exc_info=True)

    # Code meta-tool — AGENT.md meta_tool: {enabled, auto_bind, force}
    try:
        from core.harness.execution.meta_tool import apply_meta_tool_config

        _mt = _cfg.get("meta_tool") if isinstance(_cfg.get("meta_tool"), dict) else None
        if _mt is None and isinstance(_meta0.get("meta_tool"), dict):
            _mt = _meta0.get("meta_tool")
        apply_meta_tool_config(state, _mt)
    except Exception:
        logging.debug("meta_tool agent inject skipped", exc_info=True)

    # ── Routing classification (ability-level, before ReAct loop) ──
    try:
        from core.harness.routing.classifier import classify
        from core.schemas_routing import RoutingContext as _Rctx
        _agent_skills = [s for s in (getattr(agent_info, "skills", None) or []) if s]
        _agent_tools = [t for t in (getattr(agent_info, "tools", None) or []) if t]
        _rctx = _Rctx(
            user_message=user_message,
            agent_id=agent_id,
            agent_type=getattr(agent_info, "type", "") or "",
            agent_name=getattr(agent_info, "name", "") or "",
            agent_description=str((meta or {}).get("description", "")) if isinstance(meta, dict) else "",
            available_skills=list(_agent_skills),
            available_tools=list(_agent_tools),
        )
        _routing = classify(_rctx)
        # Inject routing hints into state for LLM reasoning
        state["_routing_intent"] = _routing.intent.value if _routing.intent else ""
        state["_routing_confidence"] = _routing.confidence
        state["_routing_entities"] = _routing.entities
        state["_routing_suggested_skills"] = _routing.suggested_skill_ids
        state["_routing_suggested_tools"] = _routing.suggested_tool_ids
        # Auto-select skill subset when classifier has high confidence (v2.4)
        if _routing.confidence >= 0.80 and _routing.suggested_skill_ids and \
           meta.get("auto_select_skills", True):
            auto_skills = [s for s in _routing.suggested_skill_ids if s in _agent_skills]
            if auto_skills and len(auto_skills) < len(_agent_skills):
                state["_auto_skill_filter"] = auto_skills
                logging.info("auto_skill_select_state", extra={
                    "agent": agent_id, "intent": _routing.intent.value,
                    "confidence": round(_routing.confidence, 2),
                    "selected_skills": auto_skills,
                })
        # Augment task context with routing hints
        if _routing.confidence >= 0.5 and _routing.intent.value != "unknown":
            routing_hint = (
                f"\n\n[路由建议] 检测到意图: {_routing.intent.value} (置信度 {_routing.confidence:.0%})"
                f"\n建议技能: {', '.join(_routing.suggested_skill_ids[:5]) or '无'}"
                f"\n建议工具: {', '.join(_routing.suggested_tool_ids[:5]) or '无'}"
                f"{' 实体: ' + str(_routing.entities) if _routing.entities else ''}"
            )
            state["context"]["task"] = (state["context"]["task"] or "") + routing_hint
        if _routing.should_clarify:
            state["_should_clarify"] = True
            state["_clarification_prompt"] = _routing.clarification_prompt
    except Exception as e:
        # Best-effort: routing must not break execution
        logging.debug(str(e), exc_info=True)

    # ── Inject workspace context (toolset + mcp_ids + agent_ids + workflow_ids) ──
    ws_token = None
    mcp_ids = None
    agent_ids = None
    workflow_ids = None
    # Fallback: if request didn't specify toolset, use agent-level binding
    if not toolset:
        try:
            meta = getattr(agent_info, "metadata", None) or {}
            toolset = str(meta.get("toolset") or "")
        except Exception as e:
            logging.debug(str(e), exc_info=True)
    try:
        agent_mcp_ids = getattr(agent_info, "mcp_ids", None)
        mcp_ids = list(agent_mcp_ids) if isinstance(agent_mcp_ids, list) else None
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        agent_agent_ids = getattr(agent_info, "agent_ids", None)
        agent_ids = list(agent_agent_ids) if isinstance(agent_agent_ids, list) else None
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    try:
        agent_workflow_ids = getattr(agent_info, "workflow_ids", None)
        workflow_ids = list(agent_workflow_ids) if isinstance(agent_workflow_ids, list) else None
    except Exception as e:
        logging.debug(str(e), exc_info=True)
    if toolset or mcp_ids or agent_ids or workflow_ids:
        from core.harness.kernel.execution_context import (
            set_active_workspace_context,
            reset_active_workspace_context,
            ActiveWorkspaceContext,
        )
        ws_token = set_active_workspace_context(
            ActiveWorkspaceContext(
                toolset=str(toolset) if toolset else None,
                mcp_ids=mcp_ids,
                agent_ids=agent_ids,
                workflow_ids=workflow_ids,
            )
        )
        # Mark gate coverage (Phase 3 GateTracer)
        try:
            from core.harness.kernel.execution_context import mark_gate_passed
            mark_gate_passed("workspace_context_injected")
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # ── Inject request identity context (aligns with Path B integration.py:1805) ──
    req_token = None
    try:
        from core.harness.kernel.execution_context import (
            set_active_request_context,
            reset_active_request_context,
            ActiveRequestContext,
        )
        req_token = set_active_request_context(
            ActiveRequestContext(
                user_id="system",
                session_id=str(session_id),
                entrypoint="workspace_agent_api",
            )
        )
        # Mark gate coverage (Phase 3 GateTracer)
        try:
            from core.harness.kernel.execution_context import mark_gate_passed
            mark_gate_passed("request_context_injected")
        except Exception as e:
            logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── Emit agent_start via RunGraph (authoritative) + audit syscall ──
    # Brief yield so HTTP response/SSE can flush before heavy work.
    await _asyncio.sleep(0.05)
    try:
        from core.harness.observation.run_graph import open_node as _rg_open
        t0_agent = _time.time()
        await _rg_open(
            run_id,
            f"agent:{agent_id}:start",
            kind="agent",
            name="agent_start",
            label=str(agent_id),
            role="container",
            audit=True,
        )
    except Exception:
        t0_agent = _now

    status = "completed"
    result_text = ""
    error_msg = None
    # Factory-in way4 Workspace Execute Pi bypass was merge-closed (2026-10-14):
    # blank_not_proven — coding_closed_loop already has sandbox + sys_file_*.
    # Offline CLI probes remain under packages/aiplat-pi-runtime/; see FACTORY_IN_EXPERIMENT.md §⓪.

    watch_task = None
    try:
        run_task = _asyncio.create_task(runner.run(prompt, state))
        # note: status may flip to approval_required / policy_denied after runner returns

        async def _agent_no_progress_watch() -> None:
            from core.harness.utils.execute_session import watch_agent_no_progress

            await watch_agent_no_progress(
                run_id=str(run_id),
                agent_id=str(agent_id),
                start_time=float(t0_agent or _now),
                input_payload=_stored_input,
                trace_id=str(trace_id or ""),
                cancel_cb=run_task.cancel,
                source="bg_loop_no_progress",
            )

        watch_task = _asyncio.create_task(_agent_no_progress_watch())
        try:
            result_text = await _asyncio.wait_for(run_task, timeout=_agent_wall)
        except _asyncio.CancelledError:
            status = "timeout"
            if not error_msg:
                error_msg = (
                    "Timeout (no_progress): hung before first LLM/skill syscall"
                )
        except _asyncio.TimeoutError:
            status = "timeout"
            error_msg = f"Timeout ({int(_agent_wall)}s)"
            try:
                from core.harness.utils.local_llm_recover import unload_local_llm_best_effort
                import anyio as _anyio

                await _anyio.to_thread.run_sync(unload_local_llm_best_effort)
            except Exception:
                logging.debug("agent timeout ollama unload failed", exc_info=True)
            try:
                from core.services.execution_store import get_execution_store as _ges

                _es_to = _ges()
                if hasattr(_es_to, "close_running_syscall_events"):
                    await _es_to.close_running_syscall_events(
                        str(run_id),
                        status="timeout",
                        error=error_msg,
                        error_code="AGENT_WALL_TIMEOUT",
                    )
            except Exception:
                logging.debug("agent timeout close syscalls failed", exc_info=True)
        except Exception as e:
            status = "failed"
            error_msg = str(e) or repr(e) or type(e).__name__
            _log = __import__('logging').getLogger(__name__)
            _log.error(f"Agent {agent_id} execution failed (run_id={run_id}): {error_msg}", exc_info=True)
            # Phase 25 diagnostic: capture full traceback for debugging
            import traceback as _tb
            state["_error_traceback"] = _tb.format_exc()
    finally:
        if watch_task is not None and not watch_task.done():
            watch_task.cancel()
            try:
                await watch_task
            except Exception:
                pass  # noqa: cleanup-best-effort
            except _asyncio.CancelledError:
                # Py3.8+: CancelledError is BaseException — must not escape finally
                # or the HTTP request becomes Starlette "No response returned" 500.
                pass  # noqa: normal-cancellation
        if ws_token is not None:
            try:
                from core.harness.kernel.execution_context import reset_active_workspace_context
                reset_active_workspace_context(ws_token)
            except Exception as e:
                logging.debug(str(e), exc_info=True)
        if req_token is not None:
            try:
                from core.harness.kernel.execution_context import reset_active_request_context
                reset_active_request_context(req_token)
            except Exception as e:
                logging.debug(str(e), exc_info=True)

    # ── Close agent root + agent_end via RunGraph, then mark_run_done ──
    _end = _time.time()
    _duration_ms = int((_end - (t0_agent or _now)) * 1000)
    _rg_status = "ok" if status == "completed" else "error"

    try:
        from core.harness.observation.run_graph import close_node as _rg_close, open_node as _rg_open2, mark_run_done as _rg_done
        await _rg_close(
            run_id,
            f"agent:{agent_id}:start",
            status=_rg_status,
            result={"text": str(result_text or "")[:5000]},
            error=error_msg,
            duration_ms=_duration_ms,
            audit=True,
        )
        await _rg_open2(
            run_id,
            f"agent:{agent_id}:end",
            kind="agent",
            name="agent_end",
            parent_id=f"agent:{agent_id}:start",
            label="完成",
            role="work",
            audit=True,
        )
        await _rg_close(
            run_id,
            f"agent:{agent_id}:end",
            status=_rg_status,
            result={"text": str(result_text or "")[:5000]},
            error=error_msg,
            duration_ms=_duration_ms,
            audit=True,
        )
        await _rg_done(run_id, status="completed" if status == "completed" else ("timeout" if status == "timeout" else "failed"))
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    try:
        from core.services.execution_store import get_execution_store
        _es = get_execution_store()
        _final_meta: Dict[str, Any] = {"stream": True}
        try:
            existing = await _es.get_agent_execution(str(run_id)) if hasattr(_es, "get_agent_execution") else None
            if isinstance(existing, dict) and isinstance(existing.get("metadata"), dict):
                _final_meta = {**existing["metadata"], **_final_meta}
        except Exception:
            existing = None
        # Eager skill_delivery finalize may have already closed the row — do not
        # wipe a good product with empty result_text if runner hung after FINISHED.
        # Also respect orphan/QR failed seals (do not re-greenwash to completed).
        _already_done = False
        try:
            if isinstance(existing, dict):
                _est = str(existing.get("status") or "").lower()
                _emeta = (
                    existing.get("metadata")
                    if isinstance(existing.get("metadata"), dict)
                    else {}
                )
                _eout = existing.get("output")
                _etext = ""
                if isinstance(_eout, str):
                    _etext = _eout.strip()
                elif isinstance(_eout, dict):
                    # skill_delivery often stores {code, language, text} — do not
                    # miss a sealed product that only has ``code`` (HTTP 500 after
                    # DeepSeek FE pass when text key empty).
                    _etext = str(
                        _eout.get("text")
                        or _eout.get("code")
                        or _eout.get("output")
                        or _eout.get("answer")
                        or ""
                    ).strip()
                _force_fail = str(
                    _emeta.get("force_failed_status")
                    or _emeta.get("_force_failed_status")
                    or ""
                ).strip().lower()
                _fin_src = str(_emeta.get("finalize_source") or "")
                # Any sealed failure/timeout must stick — including force_failed /
                # LLM-exhausted seals that lack quality_block metadata.
                if _est in ("failed", "error", "timeout") and (
                    _est == "timeout"
                    or _force_fail in ("timeout", "failed", "error", "cancelled", "canceled")
                    or _emeta.get("quality_block_completed")
                    or _emeta.get("require_review_incomplete")
                    or _emeta.get("_finalize_hard_fail")
                    or str(_emeta.get("done_verify_reason") or "").startswith(
                        "done_verify:"
                    )
                    or _fin_src
                    in (
                        "observe_done_verify_blocked",
                        "observe_auto_followup_review_incomplete",
                        "status_orphan_watch",
                        "reason_llm_failure_exhausted",
                        "observe_primary_skill_timeout",
                    )
                    or "timeout" in _fin_src
                    or "llm_failure" in _fin_src
                ):
                    _already_done = True
                    if not str(result_text or "").strip() and _etext:
                        result_text = _etext
                    status = "failed" if _est != "timeout" else _est
                    error_msg = str(existing.get("error") or error_msg or "") or None
                elif _est in ("completed", "ok", "success", "done") and len(_etext) >= 20:
                    _already_done = True
                    if not str(result_text or "").strip():
                        result_text = _etext
                    status = "completed"
                    error_msg = None
        except Exception:
            _already_done = False
        _out_payload: Dict[str, Any] = {"text": result_text or ""}
        # Normalize architecture drafts so overview→context etc. land in stored
        # product + quality_review (local LLMs often omit the context key).
        try:
            from core.management.execution_quality_review import (
                ensure_architecture_section_fields,
                ensure_architecture_rollout_weeks,
                sanitize_architecture_third_party,
                _unwrap_output as _eq_unwrap,
                _input_text as _eq_input_text,
            )
            import json as _json_norm

            _before = _eq_unwrap(_out_payload)
            _eq_in = _eq_input_text(_stored_input)
            _normed = ensure_architecture_section_fields(_before)
            _normed = ensure_architecture_rollout_weeks(_normed, _eq_in)
            _normed = sanitize_architecture_third_party(_normed, _eq_in)
            if isinstance(_normed, dict) and _normed != _before:
                _out_payload = {"text": _json_norm.dumps(_normed, ensure_ascii=False)}
                result_text = _out_payload["text"]
        except Exception:
            logging.debug("architecture section normalize skipped", exc_info=True)
        if (not _already_done) and str(status or "").lower() in ("completed", "ok", "success"):
            try:
                from core.management.execution_quality_review import (
                    review_execution_output,
                    quality_review_blocks_success,
                )

                skills = list(
                    getattr(agent_info, "required_skills", None)
                    or getattr(agent_info, "skills", None)
                    or []
                )
                skill_hint = " ".join(str(s) for s in skills[:8])
                _qr = review_execution_output(
                    kind="agent",
                    asset_id=str(agent_id),
                    asset_name=str(
                        getattr(agent_info, "display_name", None)
                        or getattr(agent_info, "name", None)
                        or agent_id
                    ),
                    input_payload=_stored_input,
                    output=_out_payload,
                    status=str(status),
                    hints=f"{skill_hint} {getattr(agent_info, 'name', '')}",
                )
                _final_meta["quality_review"] = _qr
                if quality_review_blocks_success(_qr):
                    status = "failed"
                    error_msg = str(
                        (_qr.get("headline") if isinstance(_qr, dict) else None)
                        or error_msg
                        or "coding deliverable failed quality review"
                    )
                    _final_meta["quality_block_completed"] = True
                    logging.info(
                        "agent stream blocked by quality_review run_id=%s verdict=%s",
                        run_id,
                        (_qr or {}).get("verdict") if isinstance(_qr, dict) else None,
                    )
            except Exception as _qr_e:
                logging.warning(
                    "agent stream quality_review skipped run_id=%s: %s",
                    run_id,
                    _qr_e,
                    exc_info=True,
                )
        if not _already_done:
            await _es.upsert_agent_execution({
                "id": run_id,
                "agent_id": agent_id,
                "status": status,
                "input": _stored_input,
                "output": _out_payload,
                "error": error_msg or "",
                "start_time": float(t0_agent or _now),
                "end_time": _end,
                "duration_ms": _duration_ms,
                "trace_id": trace_id,
                "metadata": _final_meta,
            })
        try:
            await _es.upsert_trace({
                "trace_id": trace_id,
                "name": f"workspace_agent:{agent_id}",
                "status": "completed" if status == "completed" else status,
                "start_time": float(t0_agent or _now),
                "end_time": _end,
                "duration_ms": _duration_ms,
                "attributes": {
                    "execution_id": run_id,
                    "agent_id": agent_id,
                    "session_id": session_id,
                    "source": "workspace_agent",
                    "error": error_msg or "",
                },
            })
        except Exception:
            logging.debug("upsert_trace at agent end failed run_id=%s", run_id, exc_info=True)
        # Emit run_end so SSE can detect completion
        await _es.append_run_event(
            run_id=run_id,
            event_type="run_end",
            trace_id=trace_id,
            tenant_id=None,
            payload={"kind": "agent", "agent_id": agent_id, "status": status, "duration_ms": _duration_ms, "error": error_msg or ""},
        )
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # ── GateTracer: validate mandatory gates were all passed (Phase 3) ──
    try:
        from core.harness.kernel.execution_context import get_gate_coverage
        gates = get_gate_coverage()
        # Required gates for workspace agent execution
        required = {"workspace_context_injected", "request_context_injected", "llm_generate_called"}
        missing = required - gates
        if missing:
            # Emit diagnostic event visible in ExecutionViewer
            try:
                from core.services.execution_store import get_execution_store
                store = get_execution_store()
                await store.append_run_event(
                    run_id=str(run_id),
                    event_type="gate_coverage_gap",
                    trace_id=trace_id,
                    tenant_id=None,
                    payload={
                        "missing_gates": sorted(missing),
                        "covered_gates": sorted(gates),
                        "agent_id": agent_id,
                        "status": status,
                    },
                )
            except Exception as e:
                logging.debug(str(e), exc_info=True)
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Query token usage from syscall_events for this run
    tokens = None
    try:
        from core.services.execution_store import get_execution_store
        store = get_execution_store()
        cost = await store.get_run_cost_summary(run_id=run_id)
        if cost.get("ok"):
            tokens = cost.get("llm_tokens")
    except Exception as e:
        logging.debug(str(e), exc_info=True)

    # Extract real error from StageRunner output if present
    if (result_text or "") and "STAGE_ERROR:" in result_text:
        error_msg = result_text.split("STAGE_ERROR:", 1)[1].strip() or "unknown stage error"
        status = "failed"
    is_error = status != "completed"
    resp = {"ok": not is_error, "status": status if not is_error else "failed",
            "output": result_text if not is_error else None, "error": error_msg if is_error else None, "run_id": run_id, "execution_id": run_id,
            "duration_ms": _duration_ms, "trace_id": trace_id or ""}
    _tb = state.get("_error_traceback", "")
    if _tb:
        resp["traceback"] = _tb[-3000:]  # last 3000 chars of traceback
    if tokens:
        resp["tokens"] = tokens
    # Include step count and engine metadata for observability
    resp["metadata"] = {
        "steps": int(state.get("step_count", 0)) or 0,
        "engine": "react",
        "loop_type": "ReActLoop",
    }
    return resp


def get_chat_service_model(rt: Any = None) -> Any:
    """Resolve model adapter for chat service via centralized resolution (§12).

    Args:
        rt: rt 参数。
    """
    from core.harness.utils.model_injection import create_selected_adapter, get_default_model
    if rt and hasattr(rt, "adapter_manager") and getattr(rt.adapter_manager, "get_default_adapter", None):
        try:
            return rt.adapter_manager.get_default_adapter()
        except Exception as e:
            logging.debug(str(e), exc_info=True)
    model_name = get_default_model(purpose="chat") or get_default_model()
    return create_selected_adapter(model_name=model_name)


# ── Ontology Facade (Phase 1: semantic↔action loop closure) ──


# ── Semantic Ontology Evolution Facade (Phase 3) ──

async def generate_ontology_suggestions(
    collection_id: str = DomainRouter.default_collection(),
    *,
    max_suggestions: int = 5,
    confidence_threshold: float = 0.7,
    include_llm: bool = True,
) -> Dict[str, Any]:
    """Generate ontology evolution suggestions (Tier 1 rule-based + Tier 2 LLM-driven).

    Args:
        collection_id: collection 标识。
        max_suggestions: max_suggestions 参数。
        confidence_threshold: confidence_threshold 参数。
        include_llm: include_llm 参数。
    """
    if not include_llm:
        from core.harness.knowledge.knowledge_ontology import add_suggestions_from_patterns
        suggestions = add_suggestions_from_patterns(
            collection_id=collection_id,
            include_llm=False,
        )
        return {"suggestions": suggestions, "total": len(suggestions), "source": "rule"}

    from core.apps.evaluation.knowledge_evolution_llm import generate_semantic_suggestions
    suggestions = await generate_semantic_suggestions(
        collection_id=collection_id,
        max_suggestions=max_suggestions,
        confidence_threshold=confidence_threshold,
    )
    return {"suggestions": suggestions, "total": len(suggestions), "source": "llm"}


# ── Agent eval artifacts (scoring_dimensions + eval_metric/runner) ──


async def generate_agent_eval(
    agent_id: str,
    *,
    force: bool = False,
    max_traces: int = 50,
    run_runner: bool = True,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """Unique Core entry: generate Agent eval code / scoring_dimensions.

    Args:
        agent_id: Agent ID。
        force: 是否强制。
        max_traces: max_traces 参数。
        run_runner: run_runner 参数。
        use_llm: use_llm 参数。
    """
    from core.apps.eval.agent_eval import generate_agent_eval as _impl

    return await _impl(
        agent_id,
        force=force,
        max_traces=max_traces,
        run_runner=run_runner,
        use_llm=use_llm,
    )


def inspect_agent_eval(agent_id: str) -> Dict[str, Any]:
    """Read-only: scoring_dimensions + eval files + traces for one Agent.

    Args:
        agent_id: Agent ID。
    """
    from core.apps.eval.agent_eval import inspect_agent_eval as _impl

    return _impl(agent_id)


def enqueue_listed_agent_eval(agent_id: str) -> None:
    """Fire-and-forget after Agent 上架 (listed). Never raises to caller.

    Args:
        agent_id: Agent ID。
    """
    from core.apps.eval.agent_eval import enqueue_listed_agent_eval as _impl

    _impl(agent_id)


def sample_unit_success_bill() -> Dict[str, Any]:
    """单位成功任务账单固定样例（fail-closed 单价门；Dashboard/API）。

    Returns:
        ``build_unit_success_bill`` 回执。

    Raises:
        ValueError: 单价未配置或非正。
        ImportError: evaluation 包不可用。
    """
    from core.apps.eval.service.unit_success_bill_ops import (
        sample_unit_success_bill as _impl,
    )

    return _impl()


def predict_evolution_impact_for(
    suggestion: Dict[str, Any],
    collection_id: str = DomainRouter.default_collection(),
) -> Dict[str, Any]:
    """Predict the impact scope of accepting an evolution suggestion.

    Args:
        suggestion: suggestion 参数。
        collection_id: collection 标识。
    """
    from core.harness.knowledge.knowledge_ontology import get_ontology
    from core.apps.evaluation.knowledge_evolution_llm import predict_evolution_impact
    onto = get_ontology()
    return predict_evolution_impact(suggestion, onto)


# ── Ontology Health & Quality Facade (Phase 4) ──

def check_ontology_health_triggers(collection_id: str = DomainRouter.default_collection()) -> List[Dict[str, Any]]:
    """Check ontology health and return triggered curation tasks.

    Args:
        collection_id: collection 标识。
    """
    from core.apps.evaluation.knowledge_quality import check_ontology_health_triggers as _check
    return _check(collection_id=collection_id)


def get_entity_quality(entity_uri: str, *, collection_id: str = DomainRouter.default_collection()) -> Dict[str, Any]:
    """Get quality score and recent signals for an ontology entity.

    Args:
        entity_uri: entity_uri 参数。
        collection_id: collection 标识。
    """
    from core.apps.evaluation.knowledge_quality import (
        get_entity_quality_score, get_quality_signals,
    )
    score = get_entity_quality_score(entity_uri, collection_id=collection_id)
    signals = get_quality_signals(entity_uri, limit=10, collection_id=collection_id)
    return {"quality": score, "recent_signals": signals}


# ── Field-Level Security Facade (附章 — cell/field redaction) ──

def apply_field_security(
    data: Dict[str, Any],
    *,
    entity_uri: str = "",
    actor_role: str = "",
    actor_scopes: Optional[List[str]] = None,
    collection_id: str = DomainRouter.default_collection(),
) -> Dict[str, Any]:
    """Apply field-level security redaction to entity data.

    Args:
        data: data 参数。
        entity_uri: entity_uri 参数。
        actor_role: actor_role 参数。
        actor_scopes: actor_scopes 参数。
        collection_id: collection 标识。
    """
    from core.policy.field_level_security import apply_field_level_security
    return apply_field_level_security(
        data, entity_uri,
        actor_role=actor_role, actor_scopes=actor_scopes,
        collection_id=collection_id,
    )


def check_graph_entity_acl(
    domain_id: str,
    entity_id: str,
    role: str,
    action: str = "read",
    *,
    attrs: Any = None,
) -> bool:
    """GraphIndex ABox instance ACL (T9). Empty role → allow.

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        role: role 参数。
        action: action 参数。
        attrs: 可选实例属性（H.1 condition）。
    """
    from core.policy.graph_abox_acl import check_entity_acl
    return check_entity_acl(
        domain_id,
        entity_id,
        role,
        action,
        attrs=attrs if isinstance(attrs, dict) else None,
    )


def redact_graph_entity_fields(
    domain_id: str,
    entity_id: str,
    payload: Dict[str, Any],
    role: str,
) -> Dict[str, Any]:
    """GraphIndex ABox field redaction for a role.

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        payload: 载荷 dict。
        role: role 参数。
    """
    from core.policy.graph_abox_acl import redact_entity_fields
    return redact_entity_fields(domain_id, entity_id, payload, role)


def resolve_abox_actor_role(
    *,
    explicit_role: str = "",
    header_role: str = "",
    scopes: Optional[List[str]] = None,
) -> str:
    """Map identity / PolicyGate role+scopes onto ABox ACL role.

    Args:
        explicit_role: explicit_role 参数。
        header_role: header_role 参数。
        scopes: scopes 参数。
    """
    from core.policy.graph_abox_acl import resolve_abox_actor_role as _resolve
    return _resolve(
        explicit_role=explicit_role,
        header_role=header_role,
        scopes=scopes,
    )


def ingest_abox_webhook(
    source_id: str,
    payload: Dict[str, Any],
    *,
    secret: Optional[str] = None,
    domain_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Path B production ingest (connector.json → GraphIndex).

    Args:
        source_id: source 标识。
        payload: 载荷 dict。
        secret: secret 参数。
        domain_id: domain 标识。
    """
    from core.apps.fde.service.abox_connector import ingest_webhook_payload
    return ingest_webhook_payload(
        source_id, payload, secret=secret, domain_id=domain_id
    )


def import_abox_table_map(
    domain_id: str,
    *,
    rows: Any = None,
    csv_text: Optional[str] = None,
    relation_rows: Any = None,
    use_sample: bool = False,
) -> Dict[str, Any]:
    """Path B table/CSV → GraphIndex (connector.table_map).

    Args:
        domain_id: domain 标识。
        rows: rows 参数。
        csv_text: csv_text 参数。
        relation_rows: relation_rows 参数。
        use_sample: use_sample 参数。
    """
    from core.apps.fde.service.abox_connector import import_table_map_payload
    from core.harness.ontology_engine.graph_index import GraphIndex
    from core.harness.knowledge.context_bus import _resolve_graph_tenant

    GraphIndex._loaded_instances.clear()
    # 为什么：N09 K29 — table map 导入写租户图
    g = GraphIndex.load(domain_id, tenant_id=_resolve_graph_tenant())
    meta = import_table_map_payload(
        g,
        domain_id=domain_id,
        rows=rows,
        csv_text=csv_text,
        relation_rows=relation_rows,
        use_sample=use_sample,
    )
    if hasattr(g, "save"):
        g.save()
    return {"status": "imported", "domain_id": domain_id, "path": "B", **meta}


def get_ontology_pillars_view(domain_id: str) -> Dict[str, Any]:
    """获取 ontology_pillars_view。

    Args:
        domain_id: domain 标识。
    """
    from core.apps.fde.service.ontology_pillars import get_ontology_pillars
    return get_ontology_pillars(domain_id)


def review_ontology_owl_offline(
    domain_id: str,
    *,
    actor_role: str = "",
    actor_scopes: Optional[List[str]] = None,
    collection_id: str = "",
) -> Dict[str, Any]:
    """离线 OWL 审稿；透传身份供导出字段 ACL。

    Args:
        domain_id: domain 标识。
        actor_role: 调用方角色。
        actor_scopes: 调用方 scopes。
        collection_id: field_permissions collection。
    """
    from core.apps.fde.service.offline_owl_review import review_domain_owl_offline
    return review_domain_owl_offline(
        domain_id,
        actor_role=actor_role,
        actor_scopes=actor_scopes,
        collection_id=collection_id,
    )


def get_governance_scenario_loop() -> Dict[str, Any]:
    """Xingye-shaped 8-step governance map with aiPlat honest status (read-only)."""
    from core.apps.fde.service.governance_loop import get_governance_loop_map

    return get_governance_loop_map()


def governance_quality_view(domain_id: str = DomainRouter.data_gov_domain()) -> Dict[str, Any]:
    """Step ⑥ vertical: OCS + gate-2 actions + value links.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.fde.service.governance_deepen import governance_quality_snapshot

    return governance_quality_snapshot(domain_id)


async def governance_locate_view(
    domain_id: str,
    query: str,
    *,
    top_k: int = 8,
    with_graphrag: bool = False,
    tenant_id: str = "",
) -> Dict[str, Any]:
    """Step ⑦ vertical: locate entities on GraphIndex (+ optional GraphRAG).

    Args:
        domain_id: domain 标识。
        query: 查询。
        top_k: top_k 参数。
        with_graphrag: with_graphrag 参数。
        tenant_id: 可选租户；透传 GraphRAG（N09 K4）。
    """
    from core.apps.fde.service.governance_deepen import locate_via_ontology_async

    return await locate_via_ontology_async(
        domain_id,
        query,
        top_k=top_k,
        with_graphrag=with_graphrag,
        tenant_id=tenant_id or "",
    )


def governance_fetch_view(
    domain_id: str,
    entity_id: str,
    *,
    purpose: str = "org_pilot",
) -> Dict[str, Any]:
    """Org L5 Phase 1: locate→fetch sandbox snapshot (no live DB; D3).

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        purpose: purpose 参数。
    """
    from core.apps.org.service.org_io import fetch_by_entity

    return fetch_by_entity(domain_id, entity_id, purpose=purpose)


def governance_write_preview(
    domain_id: str,
    entity_id: str,
    patch: Any = None,
) -> Dict[str, Any]:
    """Org L5 Phase 1: write dry-run (default blocked).

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        patch: patch 参数。
    """
    from core.apps.org.service.org_io import preview_write

    return preview_write(domain_id, entity_id, patch if isinstance(patch, dict) else {})


def org_list_goals(domain_id: str = "") -> Dict[str, Any]:
    """Org L5 Phase 2: list OrgGoals.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_runtime import list_goals

    return list_goals(domain_id or "")


def org_set_goal_status(goal_id: str, status: str) -> Dict[str, Any]:
    """Org L5 Phase 2: activate/pause/done OrgGoal.

    Args:
        goal_id: goal 标识。
        status: status 参数。
    """
    from core.apps.org.service.org_runtime import set_goal_status

    return set_goal_status(goal_id, status)


def org_run_goal(
    goal_id: str = "",
    *,
    domain_id: str = DomainRouter.it_ops_domain(),
    dry_actions: bool = True,
    week_label: str = "",
) -> Dict[str, Any]:
    """Org L5 Phase 2: execute one OrgRun (locate→fetch→HITL gate).

    Args:
        goal_id: goal 标识。
        domain_id: domain 标识。
        dry_actions: dry_actions 参数。
        week_label: week_label 参数。
    """
    from core.apps.org.service.org_runtime import run_org_goal

    return run_org_goal(
        goal_id,
        domain_id=domain_id,
        dry_actions=dry_actions,
        week_label=week_label,
    )


def org_list_runs(goal_id: str = "", limit: int = 20) -> Dict[str, Any]:
    """org_list_runs。

    Args:
        goal_id: goal 标识。
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_runtime import list_runs

    return list_runs(goal_id, limit=limit)


def org_get_run(run_id: str) -> Dict[str, Any]:
    """org_get_run。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.org.service.org_runtime import get_run

    return get_run(run_id)


def org_replay_trace(trace_id: str = "", *, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """V1: read-only five-step replay. Does not write ontology, edges, or runs.

    Args:
        trace_id: trace 标识。
        domain_id: domain 标识。
    """
    from core.apps.org.service.v_wave_replay import replay_org_trace

    return replay_org_trace(trace_id, domain_id=domain_id)


def org_resume_run(
    run_id: str,
    *,
    approve: bool = True,
    resolution: str = "",
) -> Dict[str, Any]:
    """Org L5 Phase 2: resume needs_hitl run after human decision.

    Args:
        run_id: 运行 ID。
        approve: approve 参数。
        resolution: resolution 参数。
    """
    from core.apps.org.service.org_runtime import resume_run

    # 为什么：默认路径 — Org HTTP resume 尽量登记 Session 事件面
    try:
        note_external_resume(
            str(run_id),
            source="org.http",
            extra={"approve": bool(approve), "has_resolution": bool(resolution)},
        )
    except Exception:
        import logging as _lg

        _lg.getLogger(__name__).debug(
            "note_external_resume failed on org resume", exc_info=True
        )
    return resume_run(run_id, approve=approve, resolution=resolution)


def org_weekly_kpi(
    domain_id: str = DomainRouter.it_ops_domain(),
    goal_id: str = "",
    *,
    week: str = "",
) -> Dict[str, Any]:
    """Org L5: weekly KPI snapshot (D2) + Phase 3 attribution.

    Args:
        domain_id: domain 标识。
        goal_id: goal 标识。
        week: week 参数。
    """
    from core.apps.org.service.org_kpi import weekly_kpi_report

    return weekly_kpi_report(domain_id, goal_id, week=week)


def org_joint_health(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Read-only joint health. Never writes live YAML.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_kpi import joint_health_view

    return joint_health_view(domain_id or DomainRouter.it_ops_domain())


def org_search_memory(
    query: str = "",
    *,
    domain_id: str = "",
    limit: int = 20,
) -> Dict[str, Any]:
    """Org L5 Phase 3: exception jurisprudence / run memory search.

    Args:
        query: 查询。
        domain_id: domain 标识。
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_memory import search_exceptions

    return search_exceptions(query, domain_id=domain_id, limit=limit)


def org_list_memory(domain_id: str = "", limit: int = 50) -> Dict[str, Any]:
    """org_list_memory。

    Args:
        domain_id: domain 标识。
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_memory import list_memory

    return list_memory(limit=limit, domain_id=domain_id)


def org_fleet_gate(
    goal_id: str = "",
    *,
    domain_id: str = DomainRouter.it_ops_domain(),
    project_id: str = "",
) -> Dict[str, Any]:
    """Org L5 Phase 4 W6: evaluate multi-agent fleet hard gate.

    Args:
        goal_id: goal 标识。
        domain_id: domain 标识。
        project_id: project 标识。
    """
    from core.apps.org.service.org_fleet import evaluate_fleet_gate

    return evaluate_fleet_gate(goal_id, domain_id=domain_id, project_id=project_id)


def org_set_allow_fleet(goal_id: str, allow: bool) -> Dict[str, Any]:
    """org_set_allow_fleet。

    Args:
        goal_id: goal 标识。
        allow: allow 参数。
    """
    from core.apps.org.service.org_fleet import set_allow_fleet

    return set_allow_fleet(goal_id, allow)


def org_sandbox_rehearsals(limit: int = 5) -> Dict[str, Any]:
    """List sandbox rehearsals. Does not start a fleet.

    Args:
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_fleet import list_sandbox_rehearsals

    return list_sandbox_rehearsals(limit=limit)


async def org_sandbox_conflict_probe(
    *,
    domain_id: str = DomainRouter.it_ops_domain(),
    resource_id: str = "shared_interface",
) -> Dict[str, Any]:
    """Sandbox concurrent lock probe. No live write.

    Args:
        domain_id: domain 标识。
        resource_id: resource 标识。
    """
    from core.apps.org.service.org_fleet import probe_sandbox_conflict

    return await probe_sandbox_conflict(domain_id or DomainRouter.it_ops_domain(), resource_id=resource_id or "shared_interface")


async def org_sandbox_rehearsal_start(
    *,
    role: str,
    domain_id: str,
    roles: List[Any],
) -> Dict[str, Any]:
    """Record a sandbox handoff. Never flips allow_fleet.

    Args:
        role: role 参数。
        domain_id: domain 标识。
        roles: roles 参数。
    """
    from core.apps.org.service.org_fleet import start_sandbox_rehearsal

    return await start_sandbox_rehearsal(role=role, domain_id=domain_id, roles=roles)


def org_field_ops_checklist(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Org L5 Phase 4 W7: field ops readiness checklist.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_field_ops import field_ops_checklist

    return field_ops_checklist(domain_id)


def org_customer_signoff(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """V3: customer signoff layer. Read-only. m4_claim_allowed stays false.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_field_ops import customer_signoff_view

    return customer_signoff_view(domain_id or DomainRouter.it_ops_domain())


def org_signoff_prep(
    domain_id: str = DomainRouter.it_ops_domain(),
    goal_id: str = "goal-it-ops-alert-sla",
    *,
    as_markdown: bool = False,
) -> Dict[str, Any]:
    """Read-only signoff prep score. Never flips m4_claim_allowed.

    Args:
        domain_id: domain 标识。
        goal_id: goal 标识。
        as_markdown: as_markdown 参数。
    """
    from core.apps.org.service.org_field_ops import signoff_prep_view

    return signoff_prep_view(
        domain_id or DomainRouter.it_ops_domain(),
        goal_id or "goal-it-ops-alert-sla",
        as_markdown=bool(as_markdown),
    )


async def org_approval_inbox(
    *,
    role: str,
    domain_id: str = DomainRouter.it_ops_domain(),
    goal_id: str = "goal-it-ops-alert-sla",
    kind: str = "",
    offset: int = 0,
    limit: int = 20,
) -> Dict[str, Any]:
    """H1: read-only approval inbox. Does not approve.

    Args:
        role: role 参数。
        domain_id: domain 标识。
        goal_id: goal 标识。
        kind: kind 参数。
        offset: 分页偏移。
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_approvals import list_approval_inbox

    return await list_approval_inbox(
        role=role,
        domain_id=domain_id or DomainRouter.it_ops_domain(),
        goal_id=goal_id or "goal-it-ops-alert-sla",
        kind=kind or "",
        offset=offset,
        limit=limit,
    )


def list_unattended_approval_inbox(
    *,
    visibility: str = "inbox",
    pending_only: bool = True,
    session_id: str = "",
    limit: int = 200,
) -> Dict[str, Any]:
    """OpenWorker P1: durable wait-queue for tool approvals (not org H1 inbox).

    Args:
        visibility: visibility 参数。
        pending_only: pending_only 参数。
        session_id: 会话 ID。
        limit: 返回条数上限。
    """
    from core.harness.infrastructure.gates.approval_inbox import (
        ApprovalInboxStore,
        get_approval_inbox,
    )

    store: ApprovalInboxStore = get_approval_inbox()
    items = store.list_items(
        visibility=visibility or None,
        pending_only=bool(pending_only),
        session_id=session_id or None,
        limit=limit,
    )
    return {"items": items, "total": len(items)}


def resolve_unattended_approval(
    item_id: str,
    resolution: str,
    *,
    resolved_by: str = "",
) -> Dict[str, Any]:
    """Resolve a parked unattended approval (first-responder wins).

    Args:
        item_id: item 标识。
        resolution: resolution 参数。
        resolved_by: resolved_by 参数。
    """
    from core.harness.infrastructure.gates.approval_inbox import (
        InboxItem,
        get_approval_inbox,
    )

    item = get_approval_inbox().resolve(
        str(item_id),
        str(resolution or ""),
        resolved_by=str(resolved_by or ""),
    )
    if item is None or not isinstance(item, InboxItem):
        return {"ok": False, "error": "not_found"}
    return {"ok": True, "item": item.to_dict()}


def set_unattended_attendance(session_id: str, mode: str) -> Dict[str, Any]:
    """Set attendance=attended|inbox|auto for a session (daemon/cron use inbox|auto).

    Args:
        session_id: 会话 ID。
        mode: mode 参数。
    """
    from core.harness.infrastructure.gates.approval_inbox import get_approval_inbox

    norm = get_approval_inbox().set_attendance(str(session_id or DomainRouter.default_session()), mode)
    return {"session_id": str(session_id or DomainRouter.default_session()), "attendance": norm}


def get_unattended_attendance(session_id: str) -> Dict[str, Any]:
    """获取 unattended_attendance。

    Args:
        session_id: 会话 ID。
    """
    from core.harness.infrastructure.gates.approval_inbox import get_approval_inbox

    sid = str(session_id or DomainRouter.default_session())
    return {"session_id": sid, "attendance": get_approval_inbox().get_attendance(sid)}


def list_session_write_provenance(session_id: str = "") -> Dict[str, Any]:
    """OpenWorker P3: paths written this session (audit / Pi hybrid diagnostics).

    Args:
        session_id: 会话 ID。
    """
    from typing import List, Optional

    from core.harness.infrastructure.gates.session_write_provenance import (
        OriginRecord,
        SessionWriteProvenance,
        get_session_write_provenance,
    )

    store: SessionWriteProvenance = get_session_write_provenance()
    sid = str(session_id or DomainRouter.default_session())
    records: List[OriginRecord] = []
    for path in sorted(store.known_paths(sid)):
        rec: Optional[OriginRecord] = store.lookup(sid, path)
        if rec is not None:
            records.append(rec)
    return {
        "session_id": sid,
        "count": len(records),
        "items": [
            {"path": r.path, "origin": r.origin, "step": r.step, "at": r.at}
            for r in records
        ],
    }


async def org_approval_snapshot(
    kind: str,
    item_id: str,
    *,
    role: str,
    domain_id: str = DomainRouter.it_ops_domain(),
) -> Dict[str, Any]:
    """H1: read-only approval snapshot. Does not approve.

    Args:
        kind: kind 参数。
        item_id: item 标识。
        role: role 参数。
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_approvals import get_approval_snapshot

    return await get_approval_snapshot(
        kind, item_id, role=role, domain_id=domain_id or DomainRouter.it_ops_domain()
    )


def org_evidence_pack(
    *,
    role: str,
    domain_id: str = DomainRouter.it_ops_domain(),
    goal_id: str = "goal-it-ops-alert-sla",
    week: str = "",
    max_traces: int = 5,
    sandbox_mode: bool = False,
    as_markdown: bool = False,
) -> Dict[str, Any]:
    """H2: read-only signoff evidence pack. Not a signature.

    Args:
        role: role 参数。
        domain_id: domain 标识。
        goal_id: goal 标识。
        week: week 参数。
        max_traces: max_traces 参数。
        sandbox_mode: sandbox_mode 参数。
        as_markdown: as_markdown 参数。
    """
    from core.apps.org.service.org_evidence_pack import build_evidence_pack

    return build_evidence_pack(
        role=role,
        domain_id=domain_id or DomainRouter.it_ops_domain(),
        goal_id=goal_id or "goal-it-ops-alert-sla",
        week=week or "",
        max_traces=max_traces,
        sandbox_mode=sandbox_mode,
        as_markdown=as_markdown,
    )


def org_value_translation(
    *,
    domain_id: str = DomainRouter.it_ops_domain(),
    goal_id: str = "goal-it-ops-alert-sla",
    week: str = "",
    tenant_id: str = "",
) -> Dict[str, Any]:
    """H3: audit-friendly value translation. Not a signature.

    Args:
        domain_id: domain 标识。
        goal_id: goal 标识。
        week: week 参数。
        tenant_id: 租户 ID。
    """
    from core.apps.org.service.org_value_translation import translate_org_value

    return translate_org_value(
        domain_id=domain_id or DomainRouter.it_ops_domain(),
        goal_id=goal_id or "goal-it-ops-alert-sla",
        week=week or "",
        tenant_id=tenant_id or "",
    )


def org_value_roi_preview(
    *,
    domain_id: str = DomainRouter.it_ops_domain(),
    goal_id: str = "goal-it-ops-alert-sla",
    week: str = "",
    trial_minutes_per_incident: float,
    trial_mtta_seconds: float,
) -> Dict[str, Any]:
    """What-if ROI. Never writes baseline; never flips m4.

    Args:
        domain_id: domain 标识。
        goal_id: goal 标识。
        week: week 参数。
        trial_minutes_per_incident: trial_minutes_per_incident 参数。
        trial_mtta_seconds: trial_mtta_seconds 参数。
    """
    from core.apps.org.service.org_value_translation import preview_value_roi

    return preview_value_roi(
        domain_id=domain_id or DomainRouter.it_ops_domain(),
        goal_id=goal_id or "goal-it-ops-alert-sla",
        week=week or "",
        trial_minutes_per_incident=trial_minutes_per_incident,
        trial_mtta_seconds=trial_mtta_seconds,
    )


def org_h4_rules(*, role: str) -> Dict[str, Any]:
    """H4: read-only view of queue auto-pass rules. Sandbox switch on when no file.

    Args:
        role: role 参数。
    """
    from core.apps.org.service.org_auto_pass import h4_rules_view

    return h4_rules_view(role=role)


def org_h4_auto_audit(*, role: str, limit: int = 50) -> Dict[str, Any]:
    """H4: today's auto-pass audit. Admin only.

    Args:
        role: role 参数。
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_auto_pass import h4_auto_audit

    return h4_auto_audit(role=role, limit=limit)


async def org_h4_auto_pass(*, role: str, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """H4: sandbox queue status pass. Never writes live YAML or edges.

    Args:
        role: role 参数。
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_auto_pass import run_h4_auto_pass
    from core.apps.org.service.org_h4_seed import ensure_approval_rules_seed

    try:
        ensure_approval_rules_seed()
    except Exception:  # noqa: cleanup-best-effort
        pass
    return await run_h4_auto_pass(role=role, domain_id=domain_id or DomainRouter.it_ops_domain())


def org_h5_drafts(*, role: str, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """H5: list draft packs and skill_candidate cases. Not a listing.

    Args:
        role: role 参数。
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_skill_draft import list_skill_drafts

    return list_skill_drafts(role=role, domain_id=domain_id or DomainRouter.it_ops_domain())


def org_h5_create_draft(*, role: str, case_id: str, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """H5: write a draft pack. Does not register or write SKILL.md.

    Args:
        role: role 参数。
        case_id: case 标识。
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_skill_draft import create_skill_draft

    return create_skill_draft(role=role, case_id=case_id, domain_id=domain_id or DomainRouter.it_ops_domain())


def org_h5_approve_draft(*, role: str, draft_id: str) -> Dict[str, Any]:
    """H5: human approve then register on the existing marketplace.

    Args:
        role: role 参数。
        draft_id: draft 标识。
    """
    from core.apps.org.service.org_skill_draft import approve_skill_draft

    return approve_skill_draft(role=role, draft_id=draft_id)


def org_h5_reject_draft(*, role: str, draft_id: str) -> Dict[str, Any]:
    """H5: reject a draft. Does not register.

    Args:
        role: role 参数。
        draft_id: draft 标识。
    """
    from core.apps.org.service.org_skill_draft import reject_skill_draft

    return reject_skill_draft(role=role, draft_id=draft_id)


def org_gap_hints(*, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Read-only: repeated action failures may draft via existing proposal path.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_skill_draft import list_action_gap_hints

    return list_action_gap_hints(domain_id=domain_id or DomainRouter.it_ops_domain())


def org_preview_schema_gaps(*, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Read-only Diff for schema_gap cases. Does not create proposals.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.fde.service.k_wave_propose import preview_schema_gaps

    return preview_schema_gaps(domain_id or DomainRouter.it_ops_domain())


def org_list_cold_cases(*, domain_id: str = DomainRouter.it_ops_domain(), limit: int = 20) -> Dict[str, Any]:
    """Read-only cold case archive. Not injected.

    Args:
        domain_id: domain 标识。
        limit: 返回条数上限。
    """
    from core.apps.evaluation.ontology_case_learning import list_cold_cases

    return list_cold_cases(domain_id or DomainRouter.it_ops_domain(), limit=limit)


def org_archive_cold_cases(*, role: str, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Move low-yield cases to cold store. Does not delete or change TBox.

    Args:
        role: role 参数。
        domain_id: domain 标识。
    """
    role_n = (role or "").strip().lower()
    if not role_n:
        return {"ok": False, "reason": "identity_missing", "deleted": False, "wrote_live_yaml": False}
    if role_n not in ("admin", "operator"):
        return {"ok": False, "reason": "archive_forbidden", "deleted": False, "wrote_live_yaml": False}
    from core.apps.evaluation.ontology_case_learning import archive_cold_cases

    return archive_cold_cases(domain_id or DomainRouter.it_ops_domain())


async def org_draft_schema_gaps(*, role: str, domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Draft edge proposals from schema_gap cases. Does not apply.

    Args:
        role: role 参数。
        domain_id: domain 标识。
    """
    role_n = (role or "").strip().lower()
    if not role_n:
        return {"ok": False, "reason": "identity_missing", "wrote_live_yaml": False, "auto_apply": False}
    if role_n not in ("admin", "operator"):
        return {"ok": False, "reason": "draft_forbidden", "wrote_live_yaml": False, "auto_apply": False}
    from core.apps.fde.service.k_wave_propose import draft_schema_gaps

    return await draft_schema_gaps(domain_id or DomainRouter.it_ops_domain())


def org_skill_bundle(*, role: str, draft_ids: list) -> Dict[str, Any]:
    """H5: assemble existing drafts. No SKILL.md.

    Args:
        role: role 参数。
        draft_ids: draft_ids 参数。
    """
    from core.apps.org.service.org_skill_draft import assemble_skill_bundle

    return assemble_skill_bundle(role=role, draft_ids=list(draft_ids or []))


def org_value_baseline_get(*, role: str, tenant_id: str = "") -> Dict[str, Any]:
    """S2: read tenant value baseline.

    Args:
        role: role 参数。
        tenant_id: 租户 ID。
    """
    from core.apps.org.service.org_value_translation import get_value_baseline_view

    return get_value_baseline_view(role=role, tenant_id=tenant_id or "")


def org_value_baseline_put(
    *,
    role: str,
    tenant_id: str,
    baseline_minutes_per_incident: float,
    baseline_mtta_seconds: float,
) -> Dict[str, Any]:
    """S2: write tenant value baseline.

    Args:
        role: role 参数。
        tenant_id: 租户 ID。
        baseline_minutes_per_incident: baseline_minutes_per_incident 参数。
        baseline_mtta_seconds: baseline_mtta_seconds 参数。
    """
    from core.apps.org.service.org_value_translation import save_value_baseline

    return save_value_baseline(
        role=role,
        tenant_id=tenant_id,
        baseline_minutes_per_incident=baseline_minutes_per_incident,
        baseline_mtta_seconds=baseline_mtta_seconds,
    )


def org_domain_packs() -> Dict[str, Any]:
    """S3: list installable domain packs."""
    from core.apps.org.service.domain_pack_install import list_domain_packs

    return list_domain_packs()


def org_domain_pack_install(
    *,
    role: str,
    template_id: str,
    domain_id: str,
    display_name: str = "",
) -> Dict[str, Any]:
    """S3: install a domain pack into AIPLAT_HOME.

    Args:
        role: role 参数。
        template_id: template 标识。
        domain_id: domain 标识。
        display_name: display_name 参数。
    """
    from core.apps.org.service.domain_pack_install import install_domain_pack

    return install_domain_pack(
        role=role,
        template_id=template_id,
        domain_id=domain_id,
        display_name=display_name or "",
    )


def org_signoff_progress_get(*, role: str) -> Dict[str, Any]:
    """S4: read signoff progress. Never claims M4.

    Args:
        role: role 参数。
    """
    from core.apps.org.service.org_signoff_progress import get_signoff_progress

    return get_signoff_progress(role=role)


def org_signoff_progress_put(*, role: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """S4: write oncall / dual-sign progress. m4_claim_allowed stays false.

    Args:
        role: role 参数。
        body: 请求体。
    """
    from core.apps.org.service.org_signoff_progress import save_signoff_progress

    return save_signoff_progress(role=role, body=body or {})


def org_live_unlock_status(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """org_live_unlock_status。

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_field_ops import evaluate_live_unlock
    from core.apps.org.service.org_live_adapter import live_io_gates

    intent = evaluate_live_unlock()
    gates = live_io_gates(domain_id or DomainRouter.it_ops_domain())
    intent["http_gates"] = {
        "status": gates.get("status"),
        "live_io_enabled": gates.get("live_io_enabled"),
        "base_url_reason": gates.get("base_url_reason"),
        "interface_ref": gates.get("interface_ref"),
        "adapter": (gates.get("adapter") or {}).get("adapter"),
    }
    return intent


def org_list_interfaces(domain_id: str = "") -> Dict[str, Any]:
    """Phase C1.5: list InterfaceSpecs (yaml, else connector.live read-compat).

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_interface import list_interface_specs

    return list_interface_specs(domain_id or "")


def org_get_interface(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Phase C1: get + validate InterfaceSpec for domain.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_interface import get_interface_spec

    return get_interface_spec(domain_id or DomainRouter.it_ops_domain())


def org_assert_action_interface(domain_id: str, action_id: str) -> Dict[str, Any]:
    """Phase C1: whether action_id is bound to domain InterfaceSpec.

    Args:
        domain_id: domain 标识。
        action_id: action 标识。
    """
    from core.apps.org.service.org_interface import assert_action_bound

    return assert_action_bound(domain_id or DomainRouter.it_ops_domain(), action_id)


def org_materialize_interface(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Phase C1.5: copy InterfaceSpec into AIPLAT_HOME yaml. Never writes connector.live.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.org.service.org_interface import materialize_interface_yaml

    return materialize_interface_yaml(domain_id or DomainRouter.it_ops_domain())


def org_usage_weekly(domain_id: str = "", week: str = "") -> Dict[str, Any]:
    """org_usage_weekly。

    Args:
        domain_id: domain 标识。
        week: week 参数。
    """
    from core.apps.org.service.org_usage import weekly_usage

    return weekly_usage(domain_id or "", week or "")


async def k1_confirm_extraction(extraction_id: str, *, actor: str = "") -> Dict[str, Any]:
    """Phase K1: confirm extraction → change signal. Does not write live YAML or edges.

    Args:
        extraction_id: extraction 标识。
        actor: 操作者身份。
    """
    from core.apps.fde.service.k_wave_signal import confirm_extraction_k1

    return await confirm_extraction_k1(extraction_id, actor=actor)


async def run_confirm_extraction(
    extraction_id: str,
    *,
    actor: str = "",
    store: Any = None,
) -> Dict[str, Any]:
    """G2 收口：抽取 confirm 编排入口（K1+Graph+Fact）；供 Action handler 经门面调用。

    Args:
        extraction_id: pending extraction 标识。
        actor: 操作者身份。
        store: PendingExtractionStore；缺省时由编排层新建。

    Returns:
        confirm 编排回执。
    """
    from core.apps.fde.service.extraction_confirm import (
        run_confirm_extraction as _run,
    )

    return await _run(extraction_id, actor=actor, store=store)


async def invoke_function(
    function_id: str,
    params: Optional[Dict[str, Any]] = None,
    *,
    permissions: Optional[List[str]] = None,
    actor: str = "",
) -> Dict[str, Any]:
    """W5：调用无副作用 Function（经 FunctionRegistry L1）。

    Args:
        function_id: FunctionContract.function_id。
        params: 输入参数。
        permissions: 调用方权限/scopes。
        actor: 操作者身份。

    Returns:
        FunctionRegistry.invoke 回执。
    """
    from core.harness.infrastructure.function_registry import get_function_registry

    reg = get_function_registry()
    return await reg.invoke(
        function_id,
        params or {},
        permissions=permissions,
        actor=actor,
    )


def check_interface_compatibility(
    interface_id: str,
    object_type_id: str,
    *,
    permissions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """W5：校验 ObjectType 是否兼容 Interface（经 InterfaceRegistry L1）。

    Args:
        interface_id: InterfaceContract.interface_id。
        object_type_id: 候选 ObjectType id。
        permissions: 调用方权限/scopes。

    Returns:
        InterfaceRegistry.check_compatibility 回执。
    """
    from core.harness.infrastructure.interface_registry import get_interface_registry

    reg = get_interface_registry()
    return reg.check_compatibility(
        interface_id,
        object_type_id,
        permissions=permissions,
    )


async def query_object_set(
    request: Dict[str, Any],
    *,
    tenant_id: str,
    permissions: Optional[List[str]] = None,
    role: str = "",
) -> Dict[str, Any]:
    """W6/W8：ObjectSet 只读查询（租户前置 + L1 kb:read + ABox 字段/实例 ACL）。

    Args:
        request: 附录 E.1 请求 dict（object_type / filter / sort / limit）。
        tenant_id: 租户 ID（必填）。
        permissions: 调用方权限/scopes。
        role: 调用方角色（透传 ABox ACL）。

    Returns:
        附录 E.2 形状回执（或 policy_denied / not_found）。
    """
    from core.apps.evaluation.object_set import (
        query_object_set as _query,
    )

    return await _query(
        request,
        tenant_id=tenant_id,
        permissions=permissions,
        role=role or "",
    )


def run_object_set_filter_suite() -> Dict[str, Any]:
    """N07/N22 deepen：ObjectSet 嵌套 filter 套件（certified 恒 false）。"""
    from core.apps.evaluation.object_set import (
        run_object_set_filter_suite as _run,
    )

    return _run()


def evaluate_object_set_filter_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N07/N22 deepen：ObjectSet 嵌套 filter 门槛门（certified 恒 false）。

    Args:
        suite: ``run_object_set_filter_suite`` 回执。
    """
    from core.apps.evaluation.object_set import (
        evaluate_object_set_filter_gate as _gate,
    )

    return _gate(suite)


def evaluate_object_set_where_expr_product(
    item: Dict[str, Any],
    filt: Dict[str, Any],
    *,
    max_depth: int = 4,
) -> Dict[str, Any]:
    """CoreFacade：N07/N22 产品面 `$expr`/`$where` 结构化回执（certified 恒 false）。

    Args:
        item: 对象行。
        filt: filter 表达式。
        max_depth: 嵌套深度上限。
    """
    from core.apps.evaluation.object_set import (
        evaluate_object_set_where_expr_product as _eval,
    )

    return _eval(item, filt, max_depth=max_depth)


def run_object_set_where_expr_product_suite() -> Dict[str, Any]:
    """CoreFacade：N07/N22 产品面 where/expr 套件。"""
    from core.apps.evaluation.object_set import (
        run_object_set_where_expr_product_suite as _run,
    )

    return _run()


def evaluate_object_set_where_expr_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N07/N22 产品面 where/expr 门槛门。

    Args:
        suite: ``run_object_set_where_expr_product_suite`` 回执。
    """
    from core.apps.evaluation.object_set import (
        evaluate_object_set_where_expr_product_gate as _gate,
    )

    return _gate(suite)


def create_knowledge_scenario(
    *,
    tenant_id: str,
    branch: str,
    owner: str = "",
    base_snapshot_at: str = "",
    expires_at: Optional[float] = None,
) -> Dict[str, Any]:
    """W9：创建 Knowledge Scenario 分支（默认 dry_run）。

    Args:
        tenant_id: 租户。
        branch: 分支名。
        owner: 分支 owner。
        base_snapshot_at: 基线时间。
        expires_at: 过期 epoch。
    """
    from core.apps.evaluation.scenario_branch import create_scenario

    return create_scenario(
        tenant_id=tenant_id,
        branch=branch,
        owner=owner,
        base_snapshot_at=base_snapshot_at,
        expires_at=expires_at,
    )


def get_knowledge_scenario(
    scenario_id: str,
    *,
    tenant_id: str,
) -> Optional[Dict[str, Any]]:
    """W9：按租户读取 Scenario。

    Args:
        scenario_id: 场景 id。
        tenant_id: 租户。
    """
    from core.apps.evaluation.scenario_branch import get_scenario

    return get_scenario(scenario_id, tenant_id=tenant_id)


def simulate_knowledge_scenario_change(
    *,
    scenario_id: str,
    tenant_id: str,
    action: str,
    target: str = "",
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """W9：追加模拟变更（不写主 Fact / ActionExecution）。

    Args:
        scenario_id: 场景 id。
        tenant_id: 租户。
        action: 拟执行动作。
        target: 目标实体。
        params: 附加参数。
    """
    from core.apps.evaluation.scenario_branch import simulate_change

    return simulate_change(
        scenario_id=scenario_id,
        tenant_id=tenant_id,
        action=action,
        target=target,
        params=params,
    )


def request_knowledge_scenario_merge(
    *,
    scenario_id: str,
    tenant_id: str,
) -> Dict[str, Any]:
    """W9：请求合并 → pending_review。

    Args:
        scenario_id: 场景 id。
        tenant_id: 租户。
    """
    from core.apps.evaluation.scenario_branch import request_merge

    return request_merge(scenario_id=scenario_id, tenant_id=tenant_id)


def approve_knowledge_scenario_merge(
    *,
    scenario_id: str,
    tenant_id: str,
    approver: str,
    approval_id: str = "",
) -> Dict[str, Any]:
    """W9：人审通过合并标记（仍不写主事实）。

    Args:
        scenario_id: 场景 id。
        tenant_id: 租户。
        approver: 审批人。
        approval_id: 可选审批单 id。
    """
    from core.apps.evaluation.scenario_branch import approve_merge

    return approve_merge(
        scenario_id=scenario_id,
        tenant_id=tenant_id,
        approver=approver,
        approval_id=approval_id,
    )


def reject_knowledge_scenario_merge(
    *,
    scenario_id: str,
    tenant_id: str,
    reason: str = "",
) -> Dict[str, Any]:
    """W9：拒绝合并。

    Args:
        scenario_id: 场景 id。
        tenant_id: 租户。
        reason: 原因。
    """
    from core.apps.evaluation.scenario_branch import reject_merge

    return reject_merge(
        scenario_id=scenario_id, tenant_id=tenant_id, reason=reason
    )


def publish_ontology_package(
    *,
    tenant_id: str,
    package_id: str,
    version: str,
    schema: Optional[List[str]] = None,
    actions: Optional[List[str]] = None,
    functions: Optional[List[str]] = None,
    interfaces: Optional[List[str]] = None,
    dependencies: Optional[List[Dict[str, Any]]] = None,
    compatibility: Optional[Dict[str, Any]] = None,
    migrations: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """W9：发布 Ontology Package 版本（内容哈希 + active）。

    Args:
        tenant_id: 租户。
        package_id: 包 id。
        version: semver。
        schema: 类型列表。
        actions: 动作列表。
        functions: 函数列表。
        interfaces: 接口列表。
        dependencies: 依赖锁定。
        compatibility: 兼容矩阵。
        migrations: 迁移标识（仅记录）。
    """
    from core.apps.evaluation.ontology_package import publish_package

    return publish_package(
        tenant_id=tenant_id,
        package_id=package_id,
        version=version,
        schema=schema,
        actions=actions,
        functions=functions,
        interfaces=interfaces,
        dependencies=dependencies,
        compatibility=compatibility,
        migrations=migrations,
    )


def submit_object_type_draft(
    *,
    tenant_id: str,
    object_type_id: str,
    version: str,
    definition: Dict[str, Any],
    actor: str,
    reason: str,
) -> Dict[str, Any]:
    """N02 deepen：提交 ObjectType 草稿（certified 恒 false）。

    Args:
        tenant_id: 租户。
        object_type_id: 类型 id。
        version: 版本。
        definition: 类型定义。
        actor: 提交人。
        reason: 理由。
    """
    from core.apps.evaluation.object_type_publish import (
        submit_object_type_draft as _submit,
    )

    return _submit(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        version=version,
        definition=definition,
        actor=actor,
        reason=reason,
    )


def transition_object_type(
    *,
    tenant_id: str,
    object_type_id: str,
    version: str,
    to_status: str,
    actor: str,
    reason: str,
    role: str = "",
) -> Dict[str, Any]:
    """N02 deepen：ObjectType 状态转换（publish 须角色门）。

    Args:
        tenant_id: 租户。
        object_type_id: 类型 id。
        version: 版本。
        to_status: 目标态。
        actor: 操作人。
        reason: 理由。
        role: 上游角色。
    """
    from core.apps.evaluation.object_type_publish import (
        transition_object_type as _transition,
    )

    return _transition(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        version=version,
        to_status=to_status,
        actor=actor,
        reason=reason,
        role=role,
    )


def get_published_object_type(
    *,
    tenant_id: str,
    object_type_id: str,
    version: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """N02 deepen：读取已发布 ObjectType。

    Args:
        tenant_id: 租户。
        object_type_id: 类型 id。
        version: 可选版本。
    """
    from core.apps.evaluation.object_type_publish import (
        get_published_object_type as _get,
    )

    return _get(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        version=version,
    )


def list_object_type_versions(
    *,
    tenant_id: str,
    object_type_id: str = "",
    status: str = "",
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """N02 deepen：列出 ObjectType 版本行。

    Args:
        tenant_id: 租户。
        object_type_id: 可选类型过滤。
        status: 可选状态过滤。
        limit: 条数上限。
    """
    from core.apps.evaluation.object_type_publish import (
        list_object_type_versions as _list,
    )

    return _list(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        status=status,
        limit=limit,
    )


def bulk_transition_object_types(
    items: List[Dict[str, Any]],
    *,
    actor: str,
    reason: str,
    role: str = "",
) -> Dict[str, Any]:
    """CoreFacade：N02 residual 多租户批量状态转换（certified 恒 false）。

    Args:
        items: 批量项（tenant_id/object_type_id/version/to_status）。
        actor: 操作人。
        reason: 理由。
        role: publish 时角色。
    """
    from core.apps.evaluation.object_type_publish import (
        bulk_transition_object_types as _bulk,
    )

    return _bulk(items, actor=actor, reason=reason, role=role)


def bulk_transition_object_types_product(
    items: List[Dict[str, Any]],
    *,
    actor: str,
    reason: str,
    role: str = "",
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面多租户批量转换（无 residual env；certified 恒 false）。

    Args:
        items: 批量项（tenant_id/object_type_id/version/to_status）。
        actor: 操作人。
        reason: 理由。
        role: publish 时角色。
    """
    from core.apps.evaluation.object_type_publish import (
        bulk_transition_object_types_product as _bulk,
    )

    return _bulk(items, actor=actor, reason=reason, role=role)


def run_bulk_portal_product_suite() -> Dict[str, Any]:
    """CoreFacade：N02 产品面 bulk 套件（certified 恒 false）。"""
    from core.apps.evaluation.object_type_publish import (
        run_bulk_portal_product_suite as _run,
    )

    return _run()


def evaluate_bulk_portal_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面 bulk 门槛门（certified 恒 false）。

    Args:
        suite: ``run_bulk_portal_product_suite`` 回执。
    """
    from core.apps.evaluation.object_type_publish import (
        evaluate_bulk_portal_product_gate as _gate,
    )

    return _gate(suite)


def apply_published_seed_authority(
    *,
    tenant_id: str,
    seed_path: str,
    object_type_ids: Optional[List[str]] = None,
    output_root: Optional[str] = None,
    write: bool = False,
) -> Dict[str, Any]:
    """CoreFacade：N02 residual published-over-seed 权威覆盖（certified 恒 false）。

    Args:
        tenant_id: 租户。
        seed_path: 种子 JSON（只读）。
        object_type_ids: 可选类型列表。
        output_root: 可选写盘根（allowlist）。
        write: 是否写盘。
    """
    from core.apps.evaluation.object_type_publish import (
        apply_published_seed_authority as _apply,
    )

    return _apply(
        tenant_id=tenant_id,
        seed_path=seed_path,
        object_type_ids=object_type_ids,
        output_root=output_root,
        write=write,
    )


def run_seed_replacement_suite() -> Dict[str, Any]:
    """CoreFacade：N02 residual 种子权威覆盖套件（certified 恒 false）。"""
    from core.apps.evaluation.object_type_publish import (
        run_seed_replacement_suite as _run,
    )

    return _run()


def evaluate_seed_replacement_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N02 residual 种子权威覆盖门槛门（certified 恒 false）。

    Args:
        suite: ``run_seed_replacement_suite`` 回执。
    """
    from core.apps.evaluation.object_type_publish import (
        evaluate_seed_replacement_gate as _gate,
    )

    return _gate(suite)


def list_knowledge_object_type_seed_catalog() -> Dict[str, Any]:
    """CoreFacade：N02 产品面 ObjectType 种子目录（只读）。"""
    from core.apps.evaluation.object_type_publish import (
        list_object_type_seed_catalog as _list,
    )

    return _list()


def apply_published_seed_authority_product(
    *,
    tenant_id: str,
    seed_path: str = "",
    object_type_ids: Optional[List[str]] = None,
    output_root: Optional[str] = None,
    write: bool = False,
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面 published-over-seed（无 residual env；certified 恒 false）。

    Args:
        tenant_id: 租户。
        seed_path: 种子文件名或 workspace_seeds 路径。
        object_type_ids: 可选类型列表。
        output_root: 可选写盘根。
        write: 是否写盘（写前自动 backup）。
    """
    from core.apps.evaluation.object_type_publish import (
        apply_published_seed_authority_product as _apply,
    )

    return _apply(
        tenant_id=tenant_id,
        seed_path=seed_path,
        object_type_ids=object_type_ids,
        output_root=output_root,
        write=write,
    )


def backup_knowledge_seed_authority_snapshot(
    *,
    tenant_id: str,
    output_root: Optional[str] = None,
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面权威镜像 backup（allowlist；certified 恒 false）。

    Args:
        tenant_id: 租户。
        output_root: 可选写盘根。
    """
    from core.apps.evaluation.object_type_publish import (
        backup_seed_authority_snapshot as _backup,
    )

    return _backup(tenant_id=tenant_id, output_root=output_root)


def list_knowledge_seed_authority_backups(
    *,
    tenant_id: str,
    output_root: Optional[str] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面权威备份列表（有界）。

    Args:
        tenant_id: 租户。
        output_root: 可选写盘根。
        limit: 列表上限。
    """
    from core.apps.evaluation.object_type_publish import (
        list_seed_authority_backups as _list,
    )

    return _list(tenant_id=tenant_id, output_root=output_root, limit=limit)


def restore_knowledge_seed_authority_snapshot(
    *,
    tenant_id: str,
    backup_id: str,
    output_root: Optional[str] = None,
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面权威镜像 restore（allowlist；certified 恒 false）。

    Args:
        tenant_id: 租户。
        backup_id: 备份 id。
        output_root: 可选写盘根。
    """
    from core.apps.evaluation.object_type_publish import (
        restore_seed_authority_snapshot as _restore,
    )

    return _restore(
        tenant_id=tenant_id, backup_id=backup_id, output_root=output_root
    )


def run_seed_authority_product_suite() -> Dict[str, Any]:
    """CoreFacade：N02 产品面种子权威套件（certified 恒 false）。"""
    from core.apps.evaluation.object_type_publish import (
        run_seed_authority_product_suite as _run,
    )

    return _run()


def evaluate_seed_authority_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N02 产品面种子权威门槛门（certified 恒 false）。

    Args:
        suite: ``run_seed_authority_product_suite`` 回执。
    """
    from core.apps.evaluation.object_type_publish import (
        evaluate_seed_authority_product_gate as _gate,
    )

    return _gate(suite)


def run_object_type_publish_suite() -> Dict[str, Any]:
    """N02 deepen：ObjectType 人审发布套件（certified 恒 false）。"""
    from core.apps.evaluation.object_type_publish import (
        run_object_type_publish_suite as _run,
    )

    return _run()


def evaluate_object_type_publish_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N02 deepen：ObjectType 人审发布门槛门（certified 恒 false）。

    Args:
        suite: ``run_object_type_publish_suite`` 回执。
    """
    from core.apps.evaluation.object_type_publish import (
        evaluate_object_type_publish_gate as _gate,
    )

    return _gate(suite)


def get_ontology_package(
    package_id: str,
    *,
    tenant_id: str,
    version: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """W9：按租户读取 Ontology Package。

    Args:
        package_id: 包 id。
        tenant_id: 租户。
        version: 指定版本；空则 active。
    """
    from core.apps.evaluation.ontology_package import get_package

    return get_package(package_id, tenant_id=tenant_id, version=version)


def validate_ontology_package(
    package_id: str,
    *,
    tenant_id: str,
    version: Optional[str] = None,
) -> Dict[str, Any]:
    """W9：校验包可验证（哈希 + 必填 + 依赖约束可解析）。

    Args:
        package_id: 包 id。
        tenant_id: 租户。
        version: 指定版本；空则 active。
    """
    from core.apps.evaluation.ontology_package import validate_package

    return validate_package(package_id, tenant_id=tenant_id, version=version)


def check_ontology_package_compatibility(
    package_id: str,
    *,
    tenant_id: str,
    from_version: str,
    to_version: str,
) -> Dict[str, Any]:
    """W9：检查包版本兼容矩阵。

    Args:
        package_id: 包 id。
        tenant_id: 租户。
        from_version: 源版本。
        to_version: 目标版本。
    """
    from core.apps.evaluation.ontology_package import check_compatibility

    return check_compatibility(
        package_id,
        tenant_id=tenant_id,
        from_version=from_version,
        to_version=to_version,
    )


def check_ontology_package_dependencies(
    package_id: str,
    *,
    tenant_id: str,
    version: Optional[str] = None,
) -> Dict[str, Any]:
    """W9：检查依赖锁定是否满足。

    Args:
        package_id: 包 id。
        tenant_id: 租户。
        version: 指定版本；空则 active。
    """
    from core.apps.evaluation.ontology_package import check_dependency_lock

    return check_dependency_lock(
        tenant_id=tenant_id, package_id=package_id, version=version
    )


def rollback_ontology_package(
    package_id: str,
    *,
    tenant_id: str,
    to_version: str,
) -> Dict[str, Any]:
    """W9：回滚 active 到已发布版本。

    Args:
        package_id: 包 id。
        tenant_id: 租户。
        to_version: 目标版本。
    """
    from core.apps.evaluation.ontology_package import rollback_package

    return rollback_package(
        package_id, tenant_id=tenant_id, to_version=to_version
    )


def build_conformance_pack(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """W10：组装附录 N24 + §9.4 认证证据包（结构汇总，非认证通过）。

    Args:
        catalog_path: 可选目录 YAML。
        pilot_domain: 可选试点域覆盖。
    """
    from core.apps.evaluation.conformance_pack import (
        build_conformance_pack as _build,
    )

    return _build(catalog_path=catalog_path, pilot_domain=pilot_domain)


def evaluate_conformance_gate(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """W10：证据包结构门槛门（禁止冒充 24/24 认证）。

    Args:
        catalog_path: 可选目录 YAML。
        pilot_domain: 可选试点域覆盖。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_conformance_gate as _gate,
    )

    return _gate(catalog_path=catalog_path, pilot_domain=pilot_domain)


async def build_pilot_cert_readiness_pack(
    *,
    pilot_domain: Optional[str] = None,
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    """试点域 N01/N06/N09 认证就绪包（加深门槛；不自动 certified）。

    Args:
        pilot_domain: 试点域覆盖。
        catalog_path: 可选 N24 catalog。

    Returns:
        就绪包。
    """
    from core.apps.evaluation.conformance_pack import (
        build_pilot_cert_readiness_pack as _build,
    )

    return await _build(catalog_path=catalog_path, pilot_domain=pilot_domain)


def evaluate_pilot_cert_readiness_gate(
    readiness: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """试点认证就绪门槛门（certified 恒 false）。

    Args:
        readiness: 就绪包回执。

    Returns:
        gate 结果。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_pilot_cert_readiness_gate as _gate,
    )

    return _gate(readiness)


def evaluate_core_ready_gate(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """附录 N Core 最小符合集结构门（core_ready ≠ certified）。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_core_ready_gate as _gate,
    )

    return _gate(catalog_path=catalog_path, pilot_domain=pilot_domain)


def evaluate_pilot_core_certification(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """试点 Core 认证：core_ready + 非作者批准记录才可 pilot_certified。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
        approval_record_path: 试点 Core 批准记录 JSON 路径（必填才可能徽章）。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_pilot_core_certification as _gate,
    )

    return _gate(
        catalog_path=catalog_path,
        pilot_domain=pilot_domain,
        approval_record_path=approval_record_path,
    )


def evaluate_extended_ready_gate(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """附录 N Extended 最小符合集结构门（extended_ready ≠ certified）。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_extended_ready_gate as _gate,
    )

    return _gate(catalog_path=catalog_path, pilot_domain=pilot_domain)


def evaluate_pilot_extended_certification(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """试点 Extended 认证：extended_ready + 非作者批准才可 pilot_extended_certified。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
        approval_record_path: Extended 批准记录路径。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_pilot_extended_certification as _gate,
    )

    return _gate(
        catalog_path=catalog_path,
        pilot_domain=pilot_domain,
        approval_record_path=approval_record_path,
    )


def evaluate_operational_ready_gate(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """附录 N Operational 最小符合集结构门（operational_ready ≠ certified）。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_operational_ready_gate as _gate,
    )

    return _gate(catalog_path=catalog_path, pilot_domain=pilot_domain)


def evaluate_pilot_operational_certification(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """试点 Operational 认证：operational_ready + 非作者批准才可徽章。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
        approval_record_path: Operational 批准记录路径。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_pilot_operational_certification as _gate,
    )

    return _gate(
        catalog_path=catalog_path,
        pilot_domain=pilot_domain,
        approval_record_path=approval_record_path,
    )


def evaluate_full_ready_gate(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """附录 N 全量结构门（full_ready ≠ certified）。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_full_ready_gate as _gate,
    )

    return _gate(catalog_path=catalog_path, pilot_domain=pilot_domain)


def evaluate_full_certification(
    *,
    catalog_path: Optional[str] = None,
    pilot_domain: Optional[str] = None,
    approval_record_path: Optional[str] = None,
    core_approval_record_path: Optional[str] = None,
    extended_approval_record_path: Optional[str] = None,
    operational_approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """全量认证：full_ready + 三级徽章 + 独立全量非作者批准才可 certified。

    Args:
        catalog_path: 可选 N24 catalog。
        pilot_domain: 可选试点域覆盖。
        approval_record_path: 全量批准记录路径。
        core_approval_record_path: Core 批准；空则默认 approved。
        extended_approval_record_path: Extended 批准；空则默认 approved。
        operational_approval_record_path: Operational 批准；空则默认 approved。
    """
    from core.apps.evaluation.conformance_pack import (
        evaluate_full_certification as _gate,
    )

    return _gate(
        catalog_path=catalog_path,
        pilot_domain=pilot_domain,
        approval_record_path=approval_record_path,
        core_approval_record_path=core_approval_record_path,
        extended_approval_record_path=extended_approval_record_path,
        operational_approval_record_path=operational_approval_record_path,
    )


async def run_implementer_semantics_suite(
    *,
    work_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """W10 N18：跑实现方语义最小探针套件（FactLedger + ActionExecution）。

    Args:
        work_dir: 可选工作目录。
    """
    from core.apps.evaluation.implementer_semantics import (
        run_implementer_semantics_suite as _run,
    )

    return await _run(work_dir=work_dir)


def evaluate_implementer_semantics_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """W10 N18：实现方语义门槛门（禁止冒充 N18 全量认证）。

    Args:
        suite: ``run_implementer_semantics_suite`` 回执；缺省视为未跑。
    """
    from core.apps.evaluation.implementer_semantics import (
        evaluate_implementer_semantics_gate as _gate,
    )

    return _gate(suite)


def register_source_policy(
    *,
    tenant_id: str,
    policy_id: str,
    authority: str,
    freshness: Dict[str, Any],
    scope: List[str],
    license: str,
    trust: str,
    conflict_rule: str,
    source_id: str = "",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """W3 N04：登记来源策略（附录 K）。

    Args:
        tenant_id: 租户。
        policy_id: 策略 ID。
        authority: 权威级别。
        freshness: 含 valid_days。
        scope: 适用范围。
        license: 许可。
        trust: 可信等级。
        conflict_rule: 冲突规则（禁固定层序）。
        source_id: 可选来源绑定。
        db_path: 可选库路径。
    """
    from core.apps.evaluation.source_policy import (
        register_source_policy as _reg,
    )

    return _reg(
        tenant_id=tenant_id,
        policy_id=policy_id,
        authority=authority,
        freshness=freshness,
        scope=scope,
        license=license,
        trust=trust,
        conflict_rule=conflict_rule,
        source_id=source_id,
        db_path=db_path,
    )


def get_source_policy(
    policy_id: str,
    *,
    tenant_id: str,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """W3 N04：读取来源策略。

    Args:
        policy_id: 策略 ID。
        tenant_id: 租户。
        db_path: 可选库路径。
    """
    from core.apps.evaluation.source_policy import (
        get_source_policy as _get,
    )

    return _get(policy_id, tenant_id=tenant_id, db_path=db_path)


def list_open_conflicts(
    *,
    tenant_id: str,
    subject: Optional[str] = None,
    predicate: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """W3 N04：列出未裁决冲突。

    Args:
        tenant_id: 租户。
        subject: 可选主语。
        predicate: 可选谓词。
        db_path: 可选库路径。
    """
    from core.apps.evaluation.source_policy import (
        list_open_conflicts as _list,
    )

    return _list(
        tenant_id=tenant_id,
        subject=subject,
        predicate=predicate,
        db_path=db_path,
    )


def adjudicate_conflict(
    *,
    conflict_id: str,
    tenant_id: str,
    actor: str,
    reason: str,
    accepted_fact_id: str,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """W3 N04：人审裁决冲突。

    Args:
        conflict_id: 冲突 ID。
        tenant_id: 租户。
        actor: 裁决人。
        reason: 理由。
        accepted_fact_id: 采纳 Fact。
        db_path: 可选库路径。
    """
    from core.apps.evaluation.source_policy import (
        adjudicate_conflict as _adj,
    )

    return _adj(
        conflict_id=conflict_id,
        tenant_id=tenant_id,
        actor=actor,
        reason=reason,
        accepted_fact_id=accepted_fact_id,
        db_path=db_path,
    )


async def scan_and_record_conflicts(
    *,
    tenant_id: str,
    collection_id: str,
    subject: Optional[str] = None,
    predicate: Optional[str] = None,
    db_path: Optional[str] = None,
    ledger: Any = None,
) -> List[Dict[str, Any]]:
    """W3 N04：扫描 FactLedger 并显式落库冲突（不自动选边）。

    Args:
        tenant_id: 租户。
        collection_id: 集合。
        subject / predicate: 可选过滤。
        db_path: 可选库路径。
        ledger: 可选 FactLedger；默认单例。
    """
    from core.apps.evaluation.source_policy import (
        scan_and_record_conflicts as _scan,
    )

    lg = ledger
    if lg is None:
        from core.harness.knowledge_pipeline.fact_ledger import get_fact_ledger

        lg = get_fact_ledger()
    return await _scan(
        lg,
        tenant_id=tenant_id,
        collection_id=collection_id,
        subject=subject,
        predicate=predicate,
        db_path=db_path,
    )


async def put_fact_with_source_policy(
    *,
    tenant_id: str,
    collection_id: str,
    subject: str,
    predicate: str,
    object: str,
    evidence: List[Dict[str, Any]],
    source_policy: str,
    extractor_version: str,
    review_status: str,
    confidence: float,
    db_path: Optional[str] = None,
    actor: str = "",
    reason: str = "",
    role: str = "",
    ledger: Any = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """W3 N04：经来源策略/冲突门写入 Fact；published 须 actor/reason/role。

    Args:
        tenant_id / collection_id / subject / predicate / object: Fact 键值。
        evidence: 证据。
        source_policy: 策略 ID。
        extractor_version: 抽取器版本。
        review_status: 审核状态。
        confidence: 置信度。
        db_path: 策略库路径。
        actor / reason: published 时必填。
        role: 调用方角色（N04/N12；published 时校验）。
        ledger: 可选 FactLedger。
        **kwargs: 透传 put_fact。
    """
    from core.apps.evaluation.source_policy import (
        put_fact_with_source_policy as _put,
    )

    lg = ledger
    if lg is None:
        from core.harness.knowledge_pipeline.fact_ledger import get_fact_ledger

        lg = get_fact_ledger()
    return await _put(
        lg,
        tenant_id=tenant_id,
        collection_id=collection_id,
        subject=subject,
        predicate=predicate,
        object=object,
        evidence=evidence,
        source_policy=source_policy,
        extractor_version=extractor_version,
        review_status=review_status,
        confidence=confidence,
        db_path=db_path,
        actor=actor,
        reason=reason,
        role=role,
        **kwargs,
    )


def evaluate_source_policy_gate(
    checks: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    """W3 N04：来源策略门槛门（禁止冒充全量认证）。

    Args:
        checks: 探针结果；缺省视为未跑。
    """
    from core.apps.evaluation.source_policy import (
        evaluate_source_policy_gate as _gate,
    )

    return _gate(checks=checks)


def dump_fact_state_machines() -> Dict[str, Any]:
    """W3 N12：导出 Fact/Claim 状态机边表。"""
    from core.apps.evaluation.fact_state_machine import dump_machines

    return dump_machines()


def validate_fact_state_sequence(
    *,
    machine: str,
    steps: List[str],
) -> Dict[str, Any]:
    """W3 N12：校验状态序列是否逐步合法。

    Args:
        machine: 状态机名（fact_review / fact_lifecycle / claim_status）。
        steps: 有序状态列表。
    """
    from core.apps.evaluation.fact_state_machine import validate_sequence

    ok = validate_sequence(machine, steps)
    return {"machine": machine, "steps": list(steps), "valid": bool(ok)}


def list_fact_state_transitions(
    *,
    tenant_id: str,
    record_id: Optional[str] = None,
    machine: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """W3 N12：列出状态转换审计。

    Args:
        tenant_id: 租户。
        record_id: 可选记录。
        machine: 可选状态机。
        db_path: 可选库路径。
    """
    from core.apps.evaluation.fact_state_machine import (
        list_fact_transitions as _list,
    )

    return _list(
        tenant_id=tenant_id,
        record_id=record_id,
        machine=machine,
        db_path=db_path,
    )


async def transition_fact_review(
    *,
    fact_id: str,
    tenant_id: str,
    to_status: str,
    actor: str,
    reason: str,
    db_path: Optional[str] = None,
    source_policy_db_path: Optional[str] = None,
    ledger: Any = None,
    role: str = "",
) -> Dict[str, Any]:
    """W3 N12 / N04：Fact 审核态转换（publish 须配置角色）。

    Args:
        fact_id: Fact ID。
        tenant_id: 租户。
        to_status: 目标 review_status。
        actor: 操作人。
        reason: 理由。
        db_path: 审计库。
        source_policy_db_path: 来源策略库。
        ledger: 可选 FactLedger。
        role: 调用方角色（上游注入；publish 时校验）。
    """
    from core.apps.evaluation.fact_state_machine import (
        transition_fact_review as _tr,
    )

    lg = ledger
    if lg is None:
        from core.harness.knowledge_pipeline.fact_ledger import get_fact_ledger

        lg = get_fact_ledger()
    return await _tr(
        lg,
        fact_id=fact_id,
        tenant_id=tenant_id,
        to_status=to_status,
        actor=actor,
        reason=reason,
        db_path=db_path,
        source_policy_db_path=source_policy_db_path,
        role=role,
    )


async def run_reviewer_rbac_suite(
    *,
    tenant_id: str = "n04-reviewer-rbac-tenant",
    domain_id: str = "",
) -> Dict[str, Any]:
    """N04/N12 deepen：reviewer 角色门套件（certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
    """
    from core.apps.evaluation.fact_state_machine import (
        run_reviewer_rbac_suite as _run,
    )

    return await _run(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_reviewer_rbac_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N04/N12 deepen：reviewer 角色门门槛门（certified 恒 false）。

    Args:
        suite: ``run_reviewer_rbac_suite`` 回执。
    """
    from core.apps.evaluation.fact_state_machine import (
        evaluate_reviewer_rbac_gate as _gate,
    )

    return _gate(suite)


async def transition_fact_lifecycle(
    *,
    fact_id: str,
    tenant_id: str,
    to_status: str,
    actor: str,
    reason: str,
    db_path: Optional[str] = None,
    ledger: Any = None,
) -> Dict[str, Any]:
    """W3 N12：Fact 生命周期转换。

    Args:
        fact_id: Fact ID。
        tenant_id: 租户。
        to_status: 目标 lifecycle status。
        actor: 操作人。
        reason: 理由。
        db_path: 审计库。
        ledger: 可选 FactLedger。
    """
    from core.apps.evaluation.fact_state_machine import (
        transition_fact_lifecycle as _tr,
    )

    lg = ledger
    if lg is None:
        from core.harness.knowledge_pipeline.fact_ledger import get_fact_ledger

        lg = get_fact_ledger()
    return await _tr(
        lg,
        fact_id=fact_id,
        tenant_id=tenant_id,
        to_status=to_status,
        actor=actor,
        reason=reason,
        db_path=db_path,
    )


def transition_claim_status_pure(
    *,
    claim_id: str,
    tenant_id: str,
    from_status: str,
    to_status: str,
    actor: str,
    reason: str,
    revision: int = 1,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """W3 N12 / N03：Claim 状态边校验 + 审计（不写 Claim 表；诊断用）。

    Args:
        claim_id: Claim ID。
        tenant_id: 租户。
        from_status / to_status: 边。
        actor / reason: 人因。
        revision: 修订号。
        db_path: 审计库。
    """
    from core.apps.evaluation.fact_state_machine import (
        transition_claim_status_pure as _tr,
    )

    return _tr(
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        reason=reason,
        claim_id=claim_id,
        tenant_id=tenant_id,
        revision=revision,
        db_path=db_path,
    )


async def transition_claim_status(
    *,
    claim_id: str,
    tenant_id: str,
    to_status: str,
    actor: str,
    reason: str,
    db_path: Optional[str] = None,
    ledger: Any = None,
) -> Dict[str, Any]:
    """N03 deepen：Claim 状态写路径（读当前态 → 合法边 → 审计 → put_claim）。

    Args:
        claim_id: Claim ID。
        tenant_id: 租户。
        to_status: 目标 Claim ``status``。
        actor: 操作人。
        reason: 理由。
        db_path: 审计库。
        ledger: 可选 FactLedger。
    """
    from core.apps.evaluation.fact_state_machine import (
        transition_claim_status as _tr,
    )

    lg = ledger
    if lg is None:
        from core.harness.knowledge_pipeline.fact_ledger import get_fact_ledger

        lg = get_fact_ledger()
    return await _tr(
        lg,
        claim_id=claim_id,
        tenant_id=tenant_id,
        to_status=to_status,
        actor=actor,
        reason=reason,
        db_path=db_path,
    )


async def run_claim_status_write_suite(
    *,
    tenant_id: str = "n03-claim-status-tenant",
    domain_id: str = "",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """N03 deepen：Claim 状态写路径套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域（调用方传入）。
        db_path: 可选审计库。
    """
    from core.apps.evaluation.fact_state_machine import (
        run_claim_status_write_suite as _run,
    )

    return await _run(tenant_id=tenant_id, domain_id=domain_id, db_path=db_path)


def evaluate_claim_status_write_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N03 deepen：Claim 状态写路径门槛门（certified 恒 false）。

    Args:
        suite: ``run_claim_status_write_suite`` 回执。
    """
    from core.apps.evaluation.fact_state_machine import (
        evaluate_claim_status_write_gate as _gate,
    )

    return _gate(suite)


def evaluate_fact_state_gate(
    checks: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    """W3 N12：Fact 状态机门槛门（禁止冒充全量认证）。

    Args:
        checks: 探针结果；缺省视为未跑。
    """
    from core.apps.evaluation.fact_state_machine import (
        evaluate_fact_state_gate as _gate,
    )

    return _gate(checks=checks)


def publish_confidence_calibration(
    *,
    tenant_id: str,
    domain: str,
    query_type: str,
    dataset_version: str,
    sample_size: int,
    label_protocol: str,
    inter_annotator_agreement: float,
    weights: Optional[Dict[str, Any]] = None,
    calibration_version: str,
    ece: float,
    brier: float,
    high_precision: float,
    coverage: float,
    approved_by: str,
    valid_until: str,
    model_version: str = "",
    index_version: str = "",
    source_policy_version: str = "",
    sample_shortage_justification: str = "",
) -> Dict[str, Any]:
    """W10：发布 Confidence Calibration Report（附录 O）。

    Args:
        tenant_id: 租户。
        domain: 域。
        query_type: 查询类型。
        dataset_version: 数据集版本。
        sample_size: 样本量。
        label_protocol: 标注规程。
        inter_annotator_agreement: 一致率。
        weights: 权重。
        calibration_version: 校准版本。
        ece: ECE。
        brier: Brier。
        high_precision: high 精度。
        coverage: 覆盖率。
        approved_by: 批准人。
        valid_until: 有效期。
        model_version: 模型版本。
        index_version: 索引版本。
        source_policy_version: 来源策略版本。
        sample_shortage_justification: 样本不足论证。
    """
    from core.apps.evaluation.confidence_calibration import (
        publish_calibration_report,
    )

    return publish_calibration_report(
        tenant_id=tenant_id,
        domain=domain,
        query_type=query_type,
        dataset_version=dataset_version,
        sample_size=sample_size,
        label_protocol=label_protocol,
        inter_annotator_agreement=inter_annotator_agreement,
        weights=weights,
        calibration_version=calibration_version,
        ece=ece,
        brier=brier,
        high_precision=high_precision,
        coverage=coverage,
        approved_by=approved_by,
        valid_until=valid_until,
        model_version=model_version,
        index_version=index_version,
        source_policy_version=source_policy_version,
        sample_shortage_justification=sample_shortage_justification,
    )


def get_confidence_calibration(
    calibration_id: Optional[str] = None,
    *,
    tenant_id: str,
    domain: str = "",
    query_type: str = "",
) -> Optional[Dict[str, Any]]:
    """W10：读取校准报告（租户隔离）。

    Args:
        calibration_id: 报告 id；空则 active。
        tenant_id: 租户。
        domain: 域。
        query_type: 查询类型。
    """
    from core.apps.evaluation.confidence_calibration import (
        get_calibration_report,
    )

    return get_calibration_report(
        calibration_id,
        tenant_id=tenant_id,
        domain=domain,
        query_type=query_type,
    )


def validate_confidence_calibration(
    calibration_id: Optional[str] = None,
    *,
    tenant_id: str,
    domain: str = "",
    query_type: str = "",
) -> Dict[str, Any]:
    """W10：校验校准报告门槛。

    Args:
        calibration_id: 报告 id；空则 active。
        tenant_id: 租户。
        domain: 域。
        query_type: 查询类型。
    """
    from core.apps.evaluation.confidence_calibration import (
        validate_calibration_report,
    )

    return validate_calibration_report(
        calibration_id,
        tenant_id=tenant_id,
        domain=domain,
        query_type=query_type,
    )


def resolve_confidence_ceiling(
    *,
    tenant_id: str,
    domain: str,
    query_type: str,
    requested: str = "high",
) -> Dict[str, Any]:
    """W10：解析允许的最大 confidence（失败降级 medium）。

    Args:
        tenant_id: 租户。
        domain: 域。
        query_type: 查询类型。
        requested: 请求档位。
    """
    from core.apps.evaluation.confidence_calibration import (
        resolve_max_confidence,
    )

    return resolve_max_confidence(
        tenant_id=tenant_id,
        domain=domain,
        query_type=query_type,
        requested=requested,
    )


async def run_calibration_pipeline_suite(
    *,
    tenant_id: str = "n13-cal-pipeline-tenant",
    domain_id: str = "n13-cal-probe",
) -> Dict[str, Any]:
    """N13 deepen：Operational 校准流水线套件（certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 探针域（调用方传入）。
    """
    from core.apps.evaluation.confidence_calibration import (
        run_calibration_pipeline_suite as _run,
    )

    return await _run(tenant_id=tenant_id, domain_id=domain_id)


def compute_ece_from_samples(
    samples: List[Dict[str, Any]],
    *,
    n_bins: int = 10,
    high_threshold: float = 0.8,
) -> Dict[str, Any]:
    """CoreFacade：N13 residual 有界 ECE/Brier 样本训练（certified 恒 false）。

    Args:
        samples: 标注样本（``confidence`` + ``correct``）。
        n_bins: ECE 分箱数。
        high_threshold: high 档精度阈值。
    """
    from core.apps.evaluation.confidence_calibration import (
        compute_ece_from_samples as _compute,
    )

    return _compute(samples, n_bins=n_bins, high_threshold=high_threshold)


def compute_ece_from_samples_product(
    samples: List[Dict[str, Any]],
    *,
    n_bins: int = 10,
    high_threshold: float = 0.8,
) -> Dict[str, Any]:
    """CoreFacade：N13 产品面有界 ECE/Brier（默认可用；certified 恒 false）。

    Args:
        samples: 标注样本（``confidence`` + ``correct``）。
        n_bins: ECE 分箱数。
        high_threshold: high 档精度阈值。
    """
    from core.apps.evaluation.confidence_calibration import (
        compute_ece_from_samples_product as _compute,
    )

    return _compute(samples, n_bins=n_bins, high_threshold=high_threshold)


def run_ece_train_product_suite() -> Dict[str, Any]:
    """CoreFacade：N13 产品面 ECE 训练套件。"""
    from core.apps.evaluation.confidence_calibration import (
        run_ece_train_product_suite as _run,
    )

    return _run()


def evaluate_ece_train_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N13 产品面 ECE 训练门槛门。

    Args:
        suite: ``run_ece_train_product_suite`` 回执。
    """
    from core.apps.evaluation.confidence_calibration import (
        evaluate_ece_train_product_gate as _gate,
    )

    return _gate(suite)


def evaluate_calibration_pipeline_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N13 deepen：校准流水线门槛门（certified 恒 false）。

    Args:
        suite: ``run_calibration_pipeline_suite`` 回执。
    """
    from core.apps.evaluation.confidence_calibration import (
        evaluate_calibration_pipeline_gate as _gate,
    )

    return _gate(suite)


def start_knowledge_migration(
    *,
    tenant_id: str,
    domain: str,
    mapping: Optional[Dict[str, Any]] = None,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """W10：启动知识迁移作业（双写/对账/回滚演练）。

    Args:
        tenant_id: 租户。
        domain: 域。
        mapping: 资产映射。
        job_id: 可选作业 id。
    """
    from core.apps.evaluation.knowledge_migration import (
        start_migration_job,
    )

    return start_migration_job(
        tenant_id=tenant_id,
        domain=domain,
        mapping=mapping,
        job_id=job_id,
    )


def get_knowledge_migration(
    job_id: str,
    *,
    tenant_id: str,
) -> Optional[Dict[str, Any]]:
    """W10：读取迁移作业（跨租户隐藏）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
    """
    from core.apps.evaluation.knowledge_migration import (
        get_migration_job,
    )

    return get_migration_job(job_id, tenant_id=tenant_id)


def dual_write_knowledge_migration(
    job_id: str,
    *,
    tenant_id: str,
    record_key: str,
    payload: Dict[str, Any],
    fail_target: bool = False,
) -> Dict[str, Any]:
    """W10：迁移双写（source 权威）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        record_key: 记录键。
        payload: 内容。
        fail_target: 模拟 target 失败。
    """
    from core.apps.evaluation.knowledge_migration import (
        dual_write_record,
    )

    return dual_write_record(
        job_id,
        tenant_id=tenant_id,
        record_key=record_key,
        payload=payload,
        fail_target=fail_target,
    )


def write_knowledge_migration_store(
    job_id: str,
    *,
    tenant_id: str,
    store: str,
    record_key: str,
    payload: Dict[str, Any],
    version: Optional[int] = None,
) -> Dict[str, Any]:
    """W10：迁移单侧写入（演练 orphan/漂移）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        store: source|target。
        record_key: 记录键。
        payload: 内容。
        version: 可选版本。
    """
    from core.apps.evaluation.knowledge_migration import (
        write_store_record,
    )

    return write_store_record(
        job_id,
        tenant_id=tenant_id,
        store=store,
        record_key=record_key,
        payload=payload,
        version=version,
    )


def reconcile_knowledge_migration(
    job_id: str,
    *,
    tenant_id: str,
    repair: bool = False,
) -> Dict[str, Any]:
    """W10：迁移对账（可选按 source 修复）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        repair: 是否修复。
    """
    from core.apps.evaluation.knowledge_migration import (
        reconcile_migration,
    )

    return reconcile_migration(
        job_id, tenant_id=tenant_id, repair=repair
    )


def set_knowledge_migration_read_pointer(
    job_id: str,
    *,
    tenant_id: str,
    pointer: str,
) -> Dict[str, Any]:
    """W10：设置迁移读指针（影子读；切写未授权）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        pointer: source|target。
    """
    from core.apps.evaluation.knowledge_migration import (
        set_read_pointer,
    )

    return set_read_pointer(
        job_id, tenant_id=tenant_id, pointer=pointer
    )


def rollback_drill_knowledge_migration(
    job_id: str,
    *,
    tenant_id: str,
    note: str = "",
) -> Dict[str, Any]:
    """W10：迁移回滚演练（读指针回 source）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        note: 备注。
    """
    from core.apps.evaluation.knowledge_migration import (
        record_rollback_drill,
    )

    return record_rollback_drill(
        job_id, tenant_id=tenant_id, note=note
    )


def list_knowledge_migration_events(
    job_id: str,
    *,
    tenant_id: str,
    limit: int = 50,
) -> Dict[str, Any]:
    """W10：列出迁移审计事件。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        limit: 条数。
    """
    from core.apps.evaluation.knowledge_migration import (
        list_migration_events,
    )

    return list_migration_events(
        job_id, tenant_id=tenant_id, limit=limit
    )


def authorize_knowledge_migration_cutover(
    job_id: str,
    *,
    tenant_id: str,
    actor: str,
    reason: str,
    token: str,
) -> Dict[str, Any]:
    """N11/N14 deepen：作业级切写授权（certified 恒 false）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        actor: 授权人。
        reason: 理由。
        token: ``AIPLAT_KNOWLEDGE_CUTOVER_TOKEN``。
    """
    from core.apps.evaluation.knowledge_migration import (
        authorize_migration_cutover,
    )

    return authorize_migration_cutover(
        job_id,
        tenant_id=tenant_id,
        actor=actor,
        reason=reason,
        token=token,
    )


def request_knowledge_migration_write_cutover(
    job_id: str,
    *,
    tenant_id: str,
    actor: str,
    reason: str,
) -> Dict[str, Any]:
    """N11/N14 deepen：请求切写阶段（须已授权；非生产认证）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        actor: 操作人。
        reason: 理由。
    """
    from core.apps.evaluation.knowledge_migration import (
        request_write_cutover,
    )

    return request_write_cutover(
        job_id, tenant_id=tenant_id, actor=actor, reason=reason
    )


def attest_knowledge_production_cutover_readiness(
    job_id: str,
    *,
    tenant_id: str,
    actor: str,
    reason: str,
    raw_fact_index_ok: Optional[bool] = None,
) -> Dict[str, Any]:
    """CoreFacade：N11/N14 residual 生产切写就绪回执（certified 恒 false）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        actor: 签署人。
        reason: 签署理由。
        raw_fact_index_ok: 可选 Raw↔Fact↔Index 对账结果。
    """
    from core.apps.evaluation.knowledge_migration import (
        attest_production_cutover_readiness,
    )

    return attest_production_cutover_readiness(
        job_id,
        tenant_id=tenant_id,
        actor=actor,
        reason=reason,
        raw_fact_index_ok=raw_fact_index_ok,
    )


def attest_knowledge_production_cutover_readiness_product(
    job_id: str,
    *,
    tenant_id: str,
    actor: str,
    reason: str,
    raw_fact_index_ok: Optional[bool] = None,
) -> Dict[str, Any]:
    """CoreFacade：N11/N14 产品面生产切写就绪回执（默认可用；certified 恒 false）。

    Args:
        job_id: 作业 id。
        tenant_id: 租户。
        actor: 签署人。
        reason: 签署理由。
        raw_fact_index_ok: 可选 Raw↔Fact↔Index 对账结果。
    """
    from core.apps.evaluation.knowledge_migration import (
        attest_production_cutover_readiness_product,
    )

    return attest_production_cutover_readiness_product(
        job_id,
        tenant_id=tenant_id,
        actor=actor,
        reason=reason,
        raw_fact_index_ok=raw_fact_index_ok,
    )


def run_knowledge_production_attest_product_suite() -> Dict[str, Any]:
    """CoreFacade：N11/N14 产品面生产就绪套件。"""
    from core.apps.evaluation.knowledge_migration import (
        run_production_attest_product_suite,
    )

    return run_production_attest_product_suite()


def evaluate_knowledge_production_attest_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N11/N14 产品面生产就绪门槛门。

    Args:
        suite: 可选套件回执。
    """
    from core.apps.evaluation.knowledge_migration import (
        evaluate_production_attest_product_gate,
    )

    return evaluate_production_attest_product_gate(suite)


def run_migration_cutover_auth_suite() -> Dict[str, Any]:
    """N11/N14 deepen：切写授权套件（certified 恒 false）。"""
    from core.apps.evaluation.knowledge_migration import (
        run_migration_cutover_auth_suite as _run,
    )

    return _run()


def evaluate_migration_cutover_auth_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N11/N14 deepen：切写授权门槛门（certified 恒 false）。

    Args:
        suite: ``run_migration_cutover_auth_suite`` 回执。
    """
    from core.apps.evaluation.knowledge_migration import (
        evaluate_migration_cutover_auth_gate as _gate,
    )

    return _gate(suite)


async def traverse_object_links(
    request: Dict[str, Any],
    *,
    tenant_id: str,
    permissions: Optional[List[str]] = None,
    role: str = "",
) -> Dict[str, Any]:
    """W6：link.traverse 多跳只读（租户前置 + L1 kb:read + ABox ACL）。

    Args:
        request: start_id / link_types / max_hops / domain_id 等。
        tenant_id: 租户 ID（必填）。
        permissions: 调用方权限/scopes。
        role: ABox ACL 角色（实例拒绝 / 字段脱敏）。

    Returns:
        nodes/edges 回执，或 policy_denied / error。
    """
    from core.apps.evaluation.link_traverse import (
        traverse_links as _traverse,
    )

    return await _traverse(
        request,
        tenant_id=tenant_id,
        permissions=permissions,
        role=role or "",
    )


async def execute_action(
    action_id: str,
    entity_ref: Any,
    params: Optional[Dict[str, Any]] = None,
    *,
    actor: str = "",
    role: str = "",
    permissions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """W6/W7：action.execute 经 ActionRegistry；customer_action 走幂等执行账本。

    Args:
        action_id: ActionContract.action_id。
        entity_ref: 实体引用（str / (domain, id) / dict）。
        params: 动作入参（customer_action 须含 tenant_id + idempotency_key）。
        actor: 操作者。
        role: 角色（可选）。
        permissions: 调用方权限/scopes（满足合同 required_permissions）。

    Returns:
        执行回执；customer_action 可能含 ``execution`` / ``idempotent_replay``。
    """
    from core.harness.infrastructure.action_execution import (
        is_customer_action,
        run_customer_action_with_execution,
    )
    from core.harness.ontology_engine.action_registry import get_action_registry

    # 为什么：生产入口禁止 _bypass_approval；customer_action 另强制幂等键与快照账本
    if is_customer_action(action_id):
        out = await run_customer_action_with_execution(
            action_id=action_id,
            entity_ref=entity_ref,
            params=params or {},
            actor=actor or "system",
            role=role or "",
            permissions=permissions,
        )
    else:
        reg = get_action_registry()
        out = await reg.execute(
            action_id=action_id,
            entity_ref=entity_ref,
            params=params or {},
            actor=actor or "system",
            role=role or "",
            permissions=permissions,
        )
    # 为什么：F1 deepen — 薄记 action 成功率样本；失败不得影响执行回执
    try:
        from core.apps.evaluation.slo_telemetry import record_slo_sample

        p = params or {}
        tid = str(
            p.get("tenant_id")
            or (out.get("tenant_id") if isinstance(out, dict) else "")
            or ""
        ).strip()
        if not tid and isinstance(entity_ref, dict):
            tid = str(entity_ref.get("tenant_id") or "").strip()
        domain = str(
            p.get("domain_id")
            or (out.get("domain_id") if isinstance(out, dict) else "")
            or ""
        ).strip()
        status = ""
        if isinstance(out, dict):
            status = str(
                out.get("result_status") or out.get("status") or out.get("decision") or ""
            ).lower()
        ok = status in {
            "ok",
            "success",
            "executed",
            "done",
            "completed",
            "idempotent_replay",
        }
        if tid:
            record_slo_sample(
                "action_success_rate",
                1.0 if ok else 0.0,
                tenant_id=tid,
                domain_id=domain,
                source="facade.execute_action",
                ok=ok,
            )
    except Exception:
        logging.getLogger(__name__).debug(
            "execute_action slo sample soft-fail", exc_info=True
        )
    return out


async def run_action_policy_audit_suite() -> Dict[str, Any]:
    """N08 deepen：Policy/Approval/Audit + kill switch 套件（certified 恒 false）。"""
    from core.harness.ontology_engine.action_registry import (
        run_action_policy_audit_suite as _run,
    )

    return await _run()


def evaluate_action_policy_audit_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N08 deepen：Policy/Approval/Audit 门槛门（certified 恒 false）。

    Args:
        suite: ``run_action_policy_audit_suite`` 回执。
    """
    from core.harness.ontology_engine.action_registry import (
        evaluate_action_policy_audit_gate as _gate,
    )

    return _gate(suite)


def lookup_action_execution(
    tenant_id: str,
    idempotency_key: str,
) -> Optional[Dict[str, Any]]:
    """W7：按租户+幂等键查询 ActionExecution（只读）。

    Args:
        tenant_id: 租户。
        idempotency_key: 幂等键。

    Returns:
        执行记录或 None。
    """
    from core.harness.infrastructure.action_execution import lookup_execution

    return lookup_execution(tenant_id, idempotency_key)


def build_knowledge_sdk_surface(
    object_type: str,
    *,
    permissions: Optional[List[str]] = None,
    bindings_path: Any = None,
) -> Dict[str, Any]:
    """W6：附录 E.3 SDK 表面（ObjectType → 方法表；L1 kb:read）。

    Args:
        object_type: ObjectType id。
        permissions: 调用方权限/scopes。
        bindings_path: 可选绑定 JSON 路径。

    Returns:
        build_sdk_surface 回执。
    """
    from pathlib import Path

    from core.apps.evaluation.sdk_generator import build_sdk_surface

    path = Path(bindings_path) if bindings_path else None
    return build_sdk_surface(
        object_type, permissions=permissions, bindings_path=path
    )


def generate_knowledge_sdk(
    object_type: str,
    *,
    permissions: Optional[List[str]] = None,
    bindings_path: Any = None,
) -> Dict[str, Any]:
    """W6：生成仅依赖 CoreFacade 的 Python SDK 源码。

    Args:
        object_type: ObjectType id。
        permissions: 调用方权限/scopes。
        bindings_path: 可选绑定 JSON 路径。

    Returns:
        含 surface + source 的回执。
    """
    from pathlib import Path

    from core.apps.evaluation.sdk_generator import (
        build_sdk_surface,
        render_sdk_python,
    )

    path = Path(bindings_path) if bindings_path else None
    surface = build_sdk_surface(
        object_type, permissions=permissions, bindings_path=path
    )
    rendered = render_sdk_python(surface)
    return {
        **rendered,
        "surface": surface,
    }


def create_knowledge_object_client(
    object_type: str,
    *,
    tenant_id: str,
    permissions: Optional[List[str]] = None,
    bindings_path: Any = None,
) -> Dict[str, Any]:
    """W6：创建经 Facade 的运行时 ObjectClient。

    Args:
        object_type: ObjectType id。
        tenant_id: 租户。
        permissions: scopes。
        bindings_path: 可选绑定路径。

    Returns:
        create_object_client 回执（含 client 或 policy_denied）。
    """
    from pathlib import Path

    from core.apps.evaluation.sdk_generator import create_object_client

    path = Path(bindings_path) if bindings_path else None
    return create_object_client(
        object_type,
        tenant_id=tenant_id,
        permissions=permissions,
        bindings_path=path,
    )


def list_knowledge_sdk_object_types(
    *,
    permissions: Optional[List[str]] = None,
    bindings_path: Any = None,
) -> Dict[str, Any]:
    """W6：列出可生成 Knowledge SDK 的 ObjectType。

    Args:
        permissions: scopes（须含 kb:read）。
        bindings_path: 可选绑定路径。

    Returns:
        list_sdk_object_types 回执。
    """
    from pathlib import Path

    from core.apps.evaluation.sdk_generator import list_sdk_object_types

    path = Path(bindings_path) if bindings_path else None
    return list_sdk_object_types(permissions=permissions, bindings_path=path)


def install_knowledge_sdk(
    object_type: str,
    *,
    permissions: Optional[List[str]] = None,
    bindings_path: Any = None,
    install_root: Any = None,
) -> Dict[str, Any]:
    """生成 Python SDK 并写盘到 allowlist ``aiplat-sdk/aiplat/knowledge``（显式 residual）。

    Args:
        object_type: ObjectType id。
        permissions: scopes（须含 kb:read）。
        bindings_path: 可选绑定 JSON。
        install_root: 可选显式安装根（须以 ``…/aiplat-sdk/aiplat/knowledge`` 结尾）。

    Returns:
        install_sdk_python 回执。**未宣称**多语言包发布。
    """
    from pathlib import Path

    from core.apps.evaluation.sdk_generator import install_sdk_python

    bpath = Path(bindings_path) if bindings_path else None
    iroot = Path(install_root) if install_root else None
    return install_sdk_python(
        object_type,
        permissions=permissions,
        bindings_path=bpath,
        install_root=iroot,
    )


def record_knowledge_slo_sample(
    metric: str,
    value: float,
    *,
    tenant_id: str,
    domain_id: str = "",
    source: str = "",
    ok: bool = True,
    db_path: Any = None,
) -> Dict[str, Any]:
    """F1 deepen：记录知识系统 SLO 样本（租户隔离）。

    Args:
        metric: 指标 id（action_success_rate / query_p95_ms / citation_coverage）。
        value: 样本值。
        tenant_id: 租户。
        domain_id: 可选域。
        source: 来源标签。
        ok: 业务是否成功。
        db_path: 可选样本库路径。

    Returns:
        record_slo_sample 回执。
    """
    from core.apps.evaluation.slo_telemetry import record_slo_sample

    return record_slo_sample(
        metric,
        value,
        tenant_id=tenant_id,
        domain_id=domain_id,
        source=source,
        ok=ok,
        db_path=str(db_path) if db_path else None,
    )


def get_knowledge_slo_snapshot(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    db_path: Any = None,
    include_live: bool = True,
) -> Dict[str, Any]:
    """F1 deepen：知识系统 SLO 快照（目标 + 样本；非达标宣称）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 回溯窗口小时。
        db_path: 可选样本库。
        include_live: 是否合并 live 源。

    Returns:
        get_slo_snapshot 回执。
    """
    from core.apps.evaluation.slo_telemetry import get_slo_snapshot

    return get_slo_snapshot(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        db_path=str(db_path) if db_path else None,
        include_live=include_live,
    )


def evaluate_knowledge_slo_wiring_gate(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    db_path: Any = None,
    include_live: bool = True,
) -> Dict[str, Any]:
    """F1 deepen：SLO 接线门（wiring_ok 可真；attainment/certified 恒假）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 窗口。
        db_path: 可选样本库。
        include_live: 是否计入 live 源。

    Returns:
        evaluate_slo_wiring_gate 回执。
    """
    from core.apps.evaluation.slo_telemetry import evaluate_slo_wiring_gate

    return evaluate_slo_wiring_gate(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        db_path=str(db_path) if db_path else None,
        include_live=include_live,
    )


def evaluate_knowledge_slo_attainment_window(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    db_path: Any = None,
    include_live: bool = True,
    min_samples: int = 1,
    approval_record_path: Any = None,
) -> Dict[str, Any]:
    """SLO 生产达标窗口（窗口达标 + 非作者批准 → attainment_ok；显式 residual）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 窗口小时。
        db_path: 可选样本库。
        include_live: 是否计入 live 源。
        min_samples: 每指标最少样本。
        approval_record_path: SLO 达标窗口批准 JSON 路径。

    Returns:
        evaluate_slo_attainment_window 回执。``certified`` 恒假。
    """
    from core.apps.evaluation.slo_telemetry import (
        evaluate_slo_attainment_window,
    )

    return evaluate_slo_attainment_window(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        db_path=str(db_path) if db_path else None,
        include_live=include_live,
        min_samples=int(min_samples),
        approval_record_path=str(approval_record_path)
        if approval_record_path
        else None,
    )


def evaluate_knowledge_slo_alert_candidates(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    db_path: Any = None,
    include_live: bool = True,
) -> Dict[str, Any]:
    """CoreFacade：SLO residual 告警候选（非投递；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 窗口小时。
        db_path: 可选样本库。
        include_live: 是否计入 live 源。
    """
    from core.apps.evaluation.slo_telemetry import (
        evaluate_slo_alert_candidates,
    )

    return evaluate_slo_alert_candidates(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        db_path=str(db_path) if db_path else None,
        include_live=include_live,
    )


def run_knowledge_slo_alert_suite() -> Dict[str, Any]:
    """CoreFacade：SLO alerting residual 套件（certified 恒 false）。"""
    from core.apps.evaluation.slo_telemetry import run_slo_alert_suite

    return run_slo_alert_suite()


def evaluate_knowledge_slo_alert_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：SLO alerting residual 门槛门（certified 恒 false）。

    Args:
        suite: ``run_slo_alert_suite`` 回执。
    """
    from core.apps.evaluation.slo_telemetry import evaluate_slo_alert_gate

    return evaluate_slo_alert_gate(suite)


def evaluate_knowledge_slo_alert_candidates_product(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    db_path: Any = None,
    include_live: bool = True,
) -> Dict[str, Any]:
    """CoreFacade：SLO 产品面告警候选（默认可用；非投递；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 窗口小时。
        db_path: 可选样本库。
        include_live: 是否计入 live 源。
    """
    from core.apps.evaluation.slo_telemetry import (
        evaluate_slo_alert_candidates_product,
    )

    return evaluate_slo_alert_candidates_product(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        db_path=str(db_path) if db_path else None,
        include_live=include_live,
    )


def run_knowledge_slo_alert_product_suite() -> Dict[str, Any]:
    """CoreFacade：SLO 产品面告警套件（certified 恒 false）。"""
    from core.apps.evaluation.slo_telemetry import (
        run_slo_alert_product_suite,
    )

    return run_slo_alert_product_suite()


def evaluate_knowledge_slo_alert_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：SLO 产品面告警门槛门（certified 恒 false）。

    Args:
        suite: ``run_slo_alert_product_suite`` 回执。
    """
    from core.apps.evaluation.slo_telemetry import (
        evaluate_slo_alert_product_gate,
    )

    return evaluate_slo_alert_product_gate(suite)


def build_knowledge_ops_console_snapshot(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    audit_db_path: Any = None,
    slo_db_path: Any = None,
    include_live: bool = False,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台薄壳快照（非全量 ops console；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 回溯窗口小时。
        audit_db_path: 可选统一审计 bus 库。
        slo_db_path: 可选 SLO 样本库。
        include_live: SLO 是否计入 live 源。
    """
    from core.apps.evaluation.ops_console import (
        build_ops_console_snapshot,
    )

    return build_ops_console_snapshot(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        audit_db_path=str(audit_db_path) if audit_db_path else None,
        slo_db_path=str(slo_db_path) if slo_db_path else None,
        include_live=include_live,
    )


def run_knowledge_ops_console_suite() -> Dict[str, Any]:
    """CoreFacade：N24 运维台薄壳套件（certified 恒 false）。"""
    from core.apps.evaluation.ops_console import run_ops_console_suite

    return run_ops_console_suite()


def evaluate_knowledge_ops_console_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台薄壳门槛门（certified 恒 false）。

    Args:
        suite: ``run_ops_console_suite`` 回执。
    """
    from core.apps.evaluation.ops_console import evaluate_ops_console_gate

    return evaluate_ops_console_gate(suite)


def export_knowledge_ops_console_snapshot(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    audit_db_path: Any = None,
    slo_db_path: Any = None,
    include_live: bool = False,
    output_root: Any = None,
    write: bool = False,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台有界导出（非全量下载；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 回溯窗口小时。
        audit_db_path: 可选统一审计 bus 库。
        slo_db_path: 可选 SLO 样本库。
        include_live: SLO 是否计入 live 源。
        output_root: 可选写盘根（allowlist）。
        write: 是否写盘。
    """
    from core.apps.evaluation.ops_console import (
        export_ops_console_snapshot,
    )

    return export_ops_console_snapshot(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        audit_db_path=str(audit_db_path) if audit_db_path else None,
        slo_db_path=str(slo_db_path) if slo_db_path else None,
        include_live=include_live,
        output_root=str(output_root) if output_root else None,
        write=write,
    )


def run_knowledge_ops_console_export_suite() -> Dict[str, Any]:
    """CoreFacade：N24 运维台导出套件（certified 恒 false）。"""
    from core.apps.evaluation.ops_console import (
        run_ops_console_export_suite,
    )

    return run_ops_console_export_suite()


def evaluate_knowledge_ops_console_export_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台导出门槛门（certified 恒 false）。

    Args:
        suite: ``run_ops_console_export_suite`` 回执。
    """
    from core.apps.evaluation.ops_console import (
        evaluate_ops_console_export_gate,
    )

    return evaluate_ops_console_export_gate(suite)


def build_knowledge_ops_console_product_snapshot(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    audit_db_path: Any = None,
    slo_db_path: Any = None,
    include_live: bool = False,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台产品面快照（默认可用；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 回溯窗口小时。
        audit_db_path: 可选统一审计 bus 库。
        slo_db_path: 可选 SLO 样本库。
        include_live: SLO 是否计入 live 源。
    """
    from core.apps.evaluation.ops_console import (
        build_ops_console_product_snapshot,
    )

    return build_ops_console_product_snapshot(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        audit_db_path=str(audit_db_path) if audit_db_path else None,
        slo_db_path=str(slo_db_path) if slo_db_path else None,
        include_live=include_live,
    )


def get_knowledge_ops_console_schema(
    *,
    tenant_id: str,
    object_type_id: str = "",
    db_path: Any = None,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台产品面 schema 读取。

    Args:
        tenant_id: 租户。
        object_type_id: 可选类型过滤。
        db_path: 可选 ObjectType 发布库。
    """
    from core.apps.evaluation.ops_console import get_ops_console_schema

    return get_ops_console_schema(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        db_path=str(db_path) if db_path else None,
    )


def normalize_knowledge_ops_console_schema_form(
    definition: Any = None,
    *,
    object_type_id: str = "",
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台 schema 表单规范化。

    Args:
        definition: 原始类型定义。
        object_type_id: 缺省类型 id。
    """
    from core.apps.evaluation.ops_console import (
        normalize_ops_console_schema_form,
    )

    return normalize_ops_console_schema_form(
        definition if isinstance(definition, dict) else None,
        object_type_id=object_type_id,
    )


def definition_from_knowledge_ops_console_schema_form(
    form: Dict[str, Any],
    *,
    object_type_id: str = "",
) -> Dict[str, Any]:
    """CoreFacade：表单字段视图 → ObjectType definition。

    Args:
        form: 表单字段视图。
        object_type_id: 缺省类型 id。
    """
    from core.apps.evaluation.ops_console import (
        definition_from_ops_console_schema_form,
    )

    return definition_from_ops_console_schema_form(
        form,
        object_type_id=object_type_id,
    )


def save_knowledge_ops_console_schema(
    *,
    tenant_id: str,
    object_type_id: str,
    definition: Any = None,
    form: Any = None,
    actor: str = "ops-console-product",
    reason: str = "ops console schema editor save",
    version: str = "",
    db_path: Any = None,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台产品面 schema 保存为 draft。

    Args:
        tenant_id: 租户。
        object_type_id: 类型 id。
        definition: 类型定义 JSON；与 form 二选一。
        form: 表单字段视图（优先）。
        actor: 提交人。
        reason: 理由。
        version: 可选版本。
        db_path: 可选 ObjectType 发布库。
    """
    from core.apps.evaluation.ops_console import save_ops_console_schema

    return save_ops_console_schema(
        tenant_id=tenant_id,
        object_type_id=object_type_id,
        definition=definition if isinstance(definition, dict) else None,
        form=form if isinstance(form, dict) else None,
        actor=actor,
        reason=reason,
        version=version,
        db_path=str(db_path) if db_path else None,
    )


def export_knowledge_ops_console_product(
    tenant_id: str,
    *,
    domain_id: str = "",
    window_hours: int = 24,
    audit_db_path: Any = None,
    slo_db_path: Any = None,
    include_live: bool = False,
    output_root: Any = None,
    write: bool = False,
    include_audit_sample: bool = True,
    object_type_id: str = "",
    schema_db_path: Any = None,
    audit_sample_limit: int = 20,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台产品面通用 bundle 导出（浏览器下载；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        window_hours: 回溯窗口小时。
        audit_db_path: 可选统一审计 bus 库。
        slo_db_path: 可选 SLO 样本库。
        include_live: SLO 是否计入 live 源。
        output_root: 可选写盘根（allowlist）。
        write: 是否顺带服务端写盘。
        include_audit_sample: 是否附带有界 audit 样本。
        object_type_id: 可选 schema 类型过滤。
        schema_db_path: 可选 ObjectType 发布库。
        audit_sample_limit: audit 样本上限（服务端钳制）。
    """
    from core.apps.evaluation.ops_console import export_ops_console_product

    return export_ops_console_product(
        tenant_id,
        domain_id=domain_id,
        window_hours=window_hours,
        audit_db_path=str(audit_db_path) if audit_db_path else None,
        slo_db_path=str(slo_db_path) if slo_db_path else None,
        include_live=include_live,
        output_root=str(output_root) if output_root else None,
        write=write,
        include_audit_sample=include_audit_sample,
        object_type_id=str(object_type_id or ""),
        schema_db_path=str(schema_db_path) if schema_db_path else None,
        audit_sample_limit=int(audit_sample_limit or 20),
    )


def run_knowledge_ops_console_product_suite() -> Dict[str, Any]:
    """CoreFacade：N24 运维台产品面套件（certified 恒 false）。"""
    from core.apps.evaluation.ops_console import (
        run_ops_console_product_suite,
    )

    return run_ops_console_product_suite()


def evaluate_knowledge_ops_console_product_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade：N24 运维台产品面门槛门（certified 恒 false）。

    Args:
        suite: ``run_ops_console_product_suite`` 回执。
    """
    from core.apps.evaluation.ops_console import (
        evaluate_ops_console_product_gate,
    )

    return evaluate_ops_console_product_gate(suite)


def k2_propose_arbitration(**kwargs: Any) -> Dict[str, Any]:
    """Phase K2: open arbitration ticket; never writes cross-domain edge.

    Args:
        kwargs: kwargs 参数。
    """
    from core.apps.fde.service.k_wave_arbit import propose_ticket

    return propose_ticket(**kwargs)


def k2_list_arbitration(
    status: str = "",
    domain_id: str = "",
    tenant_id: str = "",
) -> Dict[str, Any]:
    """k2_list_arbitration。

    Args:
        status: status 参数。
        domain_id: domain 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.fde.service.k_wave_arbit import list_tickets

    return list_tickets(status=status, domain_id=domain_id, tenant_id=tenant_id)


def k2_decide_arbitration(
    ticket_id: str,
    *,
    decision: str,
    actor: str = "",
    note: str = "",
) -> Dict[str, Any]:
    """k2_decide_arbitration。

    Args:
        ticket_id: ticket 标识。
        decision: decision 参数。
        actor: 操作者身份。
        note: note 参数。
    """
    from core.apps.fde.service.k_wave_arbit import decide_ticket

    return decide_ticket(ticket_id, decision=decision, actor=actor, note=note)


def k2_apply_arbitration(ticket_id: str, *, actor: str = "") -> Dict[str, Any]:
    """k2_apply_arbitration。

    Args:
        ticket_id: ticket 标识。
        actor: 操作者身份。
    """
    from core.apps.fde.service.k_wave_arbit import apply_ticket

    return apply_ticket(ticket_id, actor=actor)


def k2_rollback_arbitration_edge(ticket_id: str, *, role: str) -> Dict[str, Any]:
    """E2: one PolicyGate decision, then restore that ticket's cross-domain mark.

    Args:
        ticket_id: ticket 标识。
        role: role 参数。
    """
    from core.apps.fde.service.k_wave_arbit import rollback_ticket_edge

    return rollback_ticket_edge(ticket_id, role=role)


async def k5_scan_repeat_failures(domain_id: str = DomainRouter.it_ops_domain()) -> Dict[str, Any]:
    """Phase K5: repeated failures → edge draft. auto_apply stays false.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.fde.service.k_wave_propose import enqueue_repeat_failure_proposals

    return await enqueue_repeat_failure_proposals(domain_id or DomainRouter.it_ops_domain())


async def approve_proposal_once(proposal_id: str, *, role: str) -> Dict[str, Any]:
    """V4: one PolicyGate decision. Does not apply live YAML.

    Args:
        proposal_id: proposal 标识。
        role: role 参数。
    """
    from core.apps.fde.service.k_wave_approve import approve_proposal_once as _once

    return await _once(proposal_id, role=role)


def org_list_posts() -> Dict[str, Any]:
    """org_list_posts。
    """
    from core.apps.org.service.org_post import list_posts

    return list_posts()


def org_get_post(post_id: str = "") -> Dict[str, Any]:
    """org_get_post。

    Args:
        post_id: post 标识。
    """
    from core.apps.org.service.org_post import get_post

    return get_post(post_id)


def org_ingress_status() -> Dict[str, Any]:
    """Phase C2: feishu ingress readiness (no secrets)."""
    from core.apps.org.service.org_ingress import ingress_status

    return ingress_status()


def org_authorize_console_run(
    *,
    role: str,
    domain_id: str = "",
    goal_id: str = "",
    post_id: str = "",
) -> Dict[str, Any]:
    """V2: one decision for the management run route. Not the Feishu path.

    Args:
        role: role 参数。
        domain_id: domain 标识。
        goal_id: goal 标识。
        post_id: post 标识。
    """
    from core.apps.org.service.org_post import authorize_console_run

    return authorize_console_run(
        role=role,
        domain_id=domain_id,
        goal_id=goal_id,
        post_id=post_id,
    )


def org_ingest_feishu(
    payload: Dict[str, Any],
    *,
    headers: Optional[Dict[str, str]] = None,
    raw_body: bytes = b"",
) -> Dict[str, Any]:
    """Phase C2: signed Feishu event → confirm gate → org_run_goal.

    Args:
        payload: 载荷 dict。
        headers: headers 参数。
        raw_body: raw_body 参数。
    """
    from core.apps.org.service.org_ingress import ingest_feishu_event

    return ingest_feishu_event(payload, headers=headers, raw_body=raw_body)


def org_event_previews(limit: int = 5) -> Dict[str, Any]:
    """List sandbox event previews. Does not start live IO.

    Args:
        limit: 返回条数上限。
    """
    from core.apps.org.service.org_ingress import list_event_previews

    return list_event_previews(limit=limit)


def org_event_preview_start(
    *,
    role: str,
    domain_id: str,
    event_type: str,
) -> Dict[str, Any]:
    """Whitelist event → dry OrgRun. No channel push.

    Args:
        role: role 参数。
        domain_id: domain 标识。
        event_type: event_type 参数。
    """
    from core.apps.org.service.org_ingress import start_event_preview

    return start_event_preview(role=role, domain_id=domain_id, event_type=event_type)


async def suggest_ontology_from_table_schema(
    domain_id: str,
    *,
    table_name: str = "",
    columns: Any = None,
    csv_text: str = "",
    sample_rows: Any = None,
    author: str = "schema-suggest",
    enqueue: bool = True,
) -> Dict[str, Any]:
    """Path A: table/CSV headers → ontology proposal draft (never apply / never GraphIndex).

    Args:
        domain_id: domain 标识。
        table_name: table_name 参数。
        columns: columns 参数。
        csv_text: csv_text 参数。
        sample_rows: sample_rows 参数。
        author: author 参数。
        enqueue: enqueue 参数。
    """
    from core.apps.fde.service.ontology_code_suggestions import (
        suggest_classes_from_table_schema_async,
    )

    return await suggest_classes_from_table_schema_async(
        domain_id,
        table_name=table_name or "",
        columns=list(columns) if columns is not None else None,
        csv_text=csv_text or "",
        sample_rows=list(sample_rows) if sample_rows is not None else None,
        author=author or "schema-suggest",
        enqueue=bool(enqueue),
    )


def record_ontology_case(
    domain_id: str,
    *,
    title: str,
    summary: str,
    outcome: str = "success",
    reward: Any = None,
    action_id: str = "",
    entity_id: str = "",
    tags: Any = None,
    metadata: Any = None,
    write_graph: bool = False,
) -> Dict[str, Any]:
    """P0: write ontology learning case (does not mutate TBox YAML).

    Args:
        domain_id: domain 标识。
        title: title 参数。
        summary: summary 参数。
        outcome: outcome 参数。
        reward: reward 参数。
        action_id: action 标识。
        entity_id: entity 标识。
        tags: tags 参数。
        metadata: metadata 参数。
        write_graph: write_graph 参数。
    """
    from core.apps.evaluation.ontology_case_learning import OntologyCaseStore

    return OntologyCaseStore(domain_id).record(
        title=title,
        summary=summary,
        outcome=outcome,
        reward=float(reward) if reward is not None else None,
        action_id=action_id or "",
        entity_id=entity_id or "",
        tags=list(tags or []) if tags is not None else None,
        metadata=dict(metadata or {}) if metadata is not None else None,
        write_graph=bool(write_graph),
    )


def search_ontology_cases(
    domain_id: str,
    query: str = "",
    *,
    top_k: int = 5,
    outcome: str = "",
) -> Dict[str, Any]:
    """P0: reward-weighted case retrieval (optional UCB; may bump serve_count).

    Args:
        domain_id: domain 标识。
        query: 查询。
        top_k: top_k 参数。
        outcome: outcome 参数。
    """
    from core.apps.evaluation.ontology_case_learning import OntologyCaseStore

    hits = OntologyCaseStore(domain_id).search(query, top_k=top_k, outcome=outcome or "")
    return {"domain_id": domain_id, "query": query, "cases": hits, "count": len(hits)}


def ontology_case_learning_status(domain_id: str = "") -> Dict[str, Any]:
    """P2.5: learning flags + optional per-domain counters (no TBox mutate).

    Args:
        domain_id: domain 标识。
    """
    from core.apps.evaluation.ontology_case_learning import ontology_case_learning_meta

    return ontology_case_learning_meta(domain_id or "")


async def feedback_ontology_case(
    case_id: str,
    *,
    rating: float,
    note: str = "",
    actor: str = "user",
    auto_enqueue: bool = True,
) -> Dict[str, Any]:
    """P0 feedback + optional P1 gated proposal enqueue (never auto-apply).

    Args:
        case_id: case 标识。
        rating: rating 参数。
        note: note 参数。
        actor: 操作者身份。
        auto_enqueue: auto_enqueue 参数。
    """
    from core.apps.evaluation.ontology_case_learning import record_feedback_and_maybe_evolve

    return await record_feedback_and_maybe_evolve(
        case_id,
        rating=float(rating),
        note=note or "",
        actor=actor or "user",
        auto_enqueue=bool(auto_enqueue),
    )


async def evolve_ontology_from_case(
    case_id: str,
    *,
    force: bool = False,
    author: str = "ontology-case-learning",
) -> Dict[str, Any]:
    """P1: high-reward case → VersionedOntologyStore draft proposal only.

    Args:
        case_id: case 标识。
        force: 是否强制。
        author: author 参数。
    """
    from core.apps.evaluation.ontology_case_learning import maybe_enqueue_evolution_proposal

    return await maybe_enqueue_evolution_proposal(
        case_id, force=bool(force), author=author or "ontology-case-learning"
    )


async def rollback_ontology_case_evolution(case_id: str) -> Dict[str, Any]:
    """P2: restore live YAML from pre-apply snapshot for a case-linked proposal.

    Args:
        case_id: case 标识。
    """
    from core.apps.fde.service.k_wave_rollback import rollback_scope
    from core.apps.evaluation.ontology_case_learning import rollback_case_evolution

    out = await rollback_case_evolution(case_id)
    out["scope"] = rollback_scope()
    return out


def org_rollback_scope() -> Dict[str, Any]:
    """V5: read-only rollback boundary. Does not roll back."""
    from core.apps.fde.service.k_wave_rollback import rollback_scope

    return rollback_scope()


async def rollback_ontology_proposal(domain_id: str, proposal_id: str) -> Dict[str, Any]:
    """P2: restore live YAML for an applied ontology proposal. Not edges, not local drafts.

    Args:
        domain_id: domain 标识。
        proposal_id: proposal 标识。
    """
    from core.apps.fde.service.k_wave_rollback import rollback_scope
    from core.harness.knowledge.versioned_ontology_store import VersionedOntologyStore

    scope = rollback_scope()
    pid = (proposal_id or "").strip()
    if pid.startswith("draft_local_") or pid.startswith("k5_local_"):
        return {
            "ok": False,
            "reason": "local_draft_not_applied",
            "proposal_id": pid,
            "scope": scope,
            "covers_edges": False,
        }
    out = await VersionedOntologyStore(domain_id).rollback_proposal(pid)
    out["scope"] = scope
    out["covers_edges"] = False
    return out


def get_abox_acl_doc(domain_id: str) -> Dict[str, Any]:
    """获取 abox_acl_doc。

    Args:
        domain_id: domain 标识。
    """
    from core.policy.graph_abox_acl import load_abox_acl
    return load_abox_acl(domain_id)


def get_abox_crud_matrix() -> Dict[str, Any]:
    """获取 abox_crud_matrix。
    """
    from core.policy.graph_abox_acl import crud_matrix_doc
    return crud_matrix_doc()


def run_role_action_matrix_suite() -> Dict[str, Any]:
    """N07/N22 deepen：角色×动作轴套件（certified 恒 false）。"""
    from core.policy.graph_abox_acl import run_role_action_matrix_suite as _run

    return _run()


def evaluate_role_action_matrix_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N07/N22 deepen：角色×动作轴门槛门（certified 恒 false）。

    Args:
        suite: ``run_role_action_matrix_suite`` 回执。
    """
    from core.policy.graph_abox_acl import evaluate_role_action_matrix_gate as _gate

    return _gate(suite)


def set_graph_entity_acl(
    domain_id: str,
    entity_id: str,
    *,
    deny_roles: Any = None,
    allow_roles: Any = None,
    condition: Any = None,
    masked_properties: Any = None,
) -> Dict[str, Any]:
    """set_graph_entity_acl。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        deny_roles: deny_roles 参数。
        allow_roles: allow_roles 参数。
        condition: 可选 H.1 等值条件 dict；空 dict 清除。
        masked_properties: 可选 H.1 脱敏字段名列表；空列表清除；None 不改。
    """
    from core.policy.graph_abox_acl import set_entity_acl
    cond = condition if isinstance(condition, dict) else None
    masks = masked_properties if isinstance(masked_properties, list) else None
    return set_entity_acl(
        domain_id,
        entity_id,
        deny_roles=deny_roles,
        allow_roles=allow_roles,
        condition=cond,
        masked_properties=masks,
    )


def apply_graph_h1_policy(
    domain_id: str,
    entity_id: str,
    policy: Any,
) -> Dict[str, Any]:
    """Apply appendix H.1 policy shape onto ABox entity ACL（薄导入；certified=false）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        policy: H.1 策略 dict。
    """
    from core.policy.graph_abox_acl import apply_h1_policy
    if not isinstance(policy, dict):
        raise ValueError("h1_policy_must_be_object")
    return apply_h1_policy(domain_id, entity_id, policy)


def list_graph_h1_policies(domain_id: str) -> List[Dict[str, Any]]:
    """List domain ABox entity ACLs as appendix H.1 projections（certified=false）。

    Args:
        domain_id: domain 标识。
    """
    from core.policy.graph_abox_acl import list_h1_policies
    return list_h1_policies(domain_id)


def get_graph_h1_policy(domain_id: str, entity_id: str) -> Dict[str, Any]:
    """Get one entity ABox ACL as appendix H.1 projection（certified=false）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
    """
    from core.policy.graph_abox_acl import entity_acl_to_h1, load_abox_acl
    entities = (load_abox_acl(domain_id).get("entities") or {})
    if entity_id not in entities:
        raise KeyError("h1_entity_not_found")
    return entity_acl_to_h1(domain_id, entity_id)


def set_graph_field_acl(
    domain_id: str,
    entity_id: str,
    field_name: str,
    *,
    visibility: str = "all",
    redaction: str = "mask",
    replace_with: str = "[REDACTED]",
) -> Dict[str, Any]:
    """set_graph_field_acl。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        field_name: field_name 参数。
        visibility: visibility 参数。
        redaction: redaction 参数。
        replace_with: replace_with 参数。
    """
    from core.policy.graph_abox_acl import set_field_acl
    return set_field_acl(
        domain_id,
        entity_id,
        field_name,
        visibility=visibility,
        redaction=redaction,
        replace_with=replace_with,
    )


def remove_graph_entity_acl(domain_id: str, entity_id: str) -> bool:
    """Remove ABox per-instance ACL entry（管理端薄 UI 删除）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
    """
    from core.policy.graph_abox_acl import remove_entity_acl
    return remove_entity_acl(domain_id, entity_id)


def remove_graph_field_acl(domain_id: str, entity_id: str, field_name: str) -> bool:
    """Remove ABox field ACL entry（管理端薄 UI 删除）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        field_name: field_name 参数。
    """
    from core.policy.graph_abox_acl import remove_field_acl
    return remove_field_acl(domain_id, entity_id, field_name)


def preview_graph_abox_acl(
    domain_id: str,
    entity_id: str,
    payload: Any = None,
    *,
    role: str = "",
    action: str = "read",
) -> Dict[str, Any]:
    """Dry-run ABox ACL for a role（薄 UI 预览；certified 恒 false）。

    Args:
        domain_id: domain 标识。
        entity_id: entity 标识。
        payload: 可选样例载荷 dict。
        role: 预览角色。
        action: 预览动作。
    """
    from core.policy.graph_abox_acl import preview_abox_acl
    return preview_abox_acl(
        domain_id,
        entity_id,
        payload if isinstance(payload, dict) else None,
        role=role or "",
        action=action or "read",
    )


# ── Growth & Obsidian Facade (Phase E + Phase F) ──

def get_growth_stats(days: int = 30, *, collection_id: str = DomainRouter.default_collection()) -> Dict[str, Any]:
    """Get knowledge base growth statistics for the last N days.

    Args:
        days: days 参数。
        collection_id: collection 标识。
    """
    from core.apps.evaluation.knowledge_growth import get_growth_stats as _gs
    return _gs(collection_id=collection_id, days=days)


def check_obsidian_compatibility(collection_id: str = DomainRouter.default_collection()) -> Dict[str, Any]:
    """Verify that the wiki directory is 100% compatible with Obsidian vault format.

    Args:
        collection_id: collection 标识。
    """
    import os as _os, re as _re
    from core.harness.knowledge.wiki_engine import _wiki_root

    root = _wiki_root(collection_id)
    issues = []
    md_count = 0
    frontmatter_ok = 0
    wikilinks_found = 0

    for dirpath, _dirs, files in _os.walk(str(root)):
        for fname in files:
            if not fname.endswith(".md"):
                continue
            md_count += 1
            fpath = _os.path.join(dirpath, fname)

            # Check Obsidian-safe filename
            safe_name = _re.sub(r'[\\/:*?"<>|]', '_', fname)
            if safe_name != fname:
                issues.append(f"Unsafe filename: {fname} → rename to {safe_name}")

            try:
                text = open(fpath, "r", encoding="utf-8").read()
            except Exception:
                issues.append(f"Cannot read: {fname}")
                continue

            # Check frontmatter
            if text.startswith("---"):
                parts = text.split("---", 2)
                if len(parts) >= 3:
                    frontmatter_ok += 1

            # Check wikilinks
            if "[[" in text:
                wikilinks_found += 1

    return {
        "obsidian_compatible": len(issues) == 0,
        "md_files": md_count,
        "frontmatter_ok": frontmatter_ok,
        "wikilinks_used_in": wikilinks_found,
        "issues": issues[:20],
        "vault_path": str(root),
        "instructions": (
            "Open Obsidian → Open folder as vault → select this path. "
            "Your AI-curated knowledge base is now a visual graph."
        ) if len(issues) == 0 else "Fix the issues above before opening in Obsidian.",
    }


# ── Learning Coach Facade (L6 — AI Learning Coach) ──


async def complete_chapter_for_learner(
    learner_id: str,
    chapter_id: str,
    answers: List[Any],
) -> Dict[str, Any]:
    """Assess all exercises in a chapter and return results.

    Args:
        learner_id: learner 标识。
        chapter_id: chapter 标识。
        answers: answers 参数。
    """
    from core.apps.learning.learning_ontology import load_learner_profile
    from core.apps.learning.learning_paths import get_builtin_paths
    from core.apps.learning.learning_assessment import complete_chapter

    profile = load_learner_profile(learner_id)
    if not profile:
        return {"error": f"Learner '{learner_id}' not found"}

    paths = get_builtin_paths()
    chapter = None
    for chs in paths.values():
        for c in chs:
            if c.chapter_id == chapter_id:
                chapter = c
                break
    if not chapter:
        return {"error": f"Chapter '{chapter_id}' not found"}

    return await complete_chapter(profile, chapter, answers)


# ── Scene Model Facade (Phase A — purpose-driven pipeline templates) ──


def instantiate_scene(
    scene_id: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    collection_id: str = DomainRouter.default_collection(),
) -> Optional[Dict[str, Any]]:
    """Instantiate a scene template into a PipelineConfig dict.

    Args:
        scene_id: scene 标识。
        params: params 参数。
        collection_id: collection 标识。
    """
    from core.apps.evaluation.scene_model import instantiate_scene as _inst
    return _inst(scene_id, params=params, collection_id=collection_id)


# ── Verification Facade (Phase C — stage output verification + replay) ──

def verify_stage_output(
    artifact: Dict[str, Any],
    expected_outcomes: List[Dict[str, Any]],
    stage_id: str = "",
) -> Dict[str, Any]:
    """Verify stage output against expected outcomes. Returns verification result dict.

    Args:
        artifact: artifact 参数。
        expected_outcomes: expected_outcomes 参数。
        stage_id: stage 标识。
    """
    from core.harness.execution.verification import verify_against_expected
    result = verify_against_expected(artifact, expected_outcomes, stage_id=stage_id)
    return result.to_dict()


def list_algorithms() -> List[Dict[str, Any]]:
    u"""List all registered deterministic algorithm functions."""
    from core.harness.execution.algorithm_node import list_algorithms as _list
    return _list()


# ── WriteBack Facade (Phase 5 — external system integration) ──

def register_writeback_target(
    target_type: str,
    target_endpoint: str,
    *,
    trigger_actions: Optional[List[str]] = None,
    field_mapping: Optional[Dict[str, str]] = None,
    collection_id: str = DomainRouter.default_collection(),
) -> Dict[str, Any]:
    """Register a writeback target for ontology actions.

    Args:
        target_type: target_type 参数。
        target_endpoint: target_endpoint 参数。
        trigger_actions: trigger_actions 参数。
        field_mapping: field_mapping 参数。
        collection_id: collection 标识。
    """
    from core.apps.evaluation.knowledge_writeback import (
        register_writeback, WriteBackConfig, WriteBackTarget,
    )
    config = WriteBackConfig(
        target_type=WriteBackTarget(target_type),
        target_endpoint=target_endpoint,
        trigger_actions=trigger_actions or ["create", "update"],
        field_mapping=field_mapping or {},
    )
    register_writeback(config, collection_id=collection_id)
    return {"status": "ok", "config": config.to_dict()}


def list_writeback_targets(collection_id: str = DomainRouter.default_collection()) -> List[Dict[str, Any]]:
    """List all registered writeback targets.

    Args:
        collection_id: collection 标识。
    """
    from core.apps.evaluation.knowledge_writeback import load_writebacks
    return [c.to_dict() for c in load_writebacks(collection_id=collection_id)]


# ── Markings & Object Permissions Facade (Phase 2) ──

def get_entity_markings(
    entity_uri: str,
    *,
    collection_id: str = DomainRouter.default_collection(),
    resolve_effective: bool = True,
) -> Dict[str, Any]:
    """Get explicit and effective markings for an entity.

    Args:
        entity_uri: entity_uri 参数。
        collection_id: collection 标识。
        resolve_effective: resolve_effective 参数。
    """
    from core.harness.knowledge.knowledge_markings import get_entity_markings as _get
    return _get(entity_uri, collection_id=collection_id, resolve_effective=resolve_effective)


def set_entity_marking(
    entity_uri: str,
    label: str,
    level: int,
    scope: str = "",
    *,
    collection_id: str = DomainRouter.default_collection(),
) -> Dict[str, Any]:
    """Set a marking on an entity.

    Args:
        entity_uri: entity_uri 参数。
        label: label 参数。
        level: level 参数。
        scope: scope 参数。
        collection_id: collection 标识。
    """
    from core.harness.knowledge.knowledge_markings import set_marking, MarkingLevel
    marking = set_marking(entity_uri, label, MarkingLevel(level), scope,
                          collection_id=collection_id)
    return {"status": "ok", "marking": marking.to_dict()}


def check_kb_entity_access(
    entity_uri: str,
    action: str,
    *,
    actor_scopes: Optional[List[str]] = None,
    actor_role: str = "",
    collection_id: str = DomainRouter.default_collection(),
) -> Dict[str, Any]:
    """Check if an actor can access a knowledge entity (three-layer fusion).

    Args:
        entity_uri: entity_uri 参数。
        action: action 参数。
        actor_scopes: actor_scopes 参数。
        actor_role: actor_role 参数。
        collection_id: collection 标识。
    """
    from core.harness.infrastructure.gates.policy_gate import check_kb_access
    import asyncio
    return asyncio.run(check_kb_access(
        entity_uri=entity_uri,
        action=action,
        actor_scopes=actor_scopes or [],
        actor_role=actor_role,
        collection_id=collection_id,
     ))


# ── Ontology Editor Facade (v2.6) ─────────────────────────────────────


def list_ontology_domains() -> List[Dict[str, Any]]:
    u"""List all ontology domains with metadata (name, version, class count)."""
    from core.harness.knowledge.ontology_loader import load_all_domains
    domains = load_all_domains()
    result = []
    for dom_id, dom in sorted(domains.items()):
        result.append({
            "id": dom.id,
            "name": dom.name,
            "namespace": dom.namespace,
            "description": dom.description,
            "version": dom.version,
            "class_count": len(dom.classes),
            "property_count": len(dom.object_properties) + len(dom.data_properties),
            "rule_count": len(dom.inference_rules or []),
        })
    return result


def get_ontology_domain_schema(domain_id: str) -> Dict[str, Any]:
    """Return full domain schema as JSON dict for the ontology editor UI.

    Args:
        domain_id: domain 标识。
    """
    from core.harness.knowledge.ontology_loader import load_ontology_from_yaml
    from core.apps.evaluation.yaml_serializer import domain_to_dict

    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Domain ontology not found: {file_path}")

    domain = load_ontology_from_yaml(file_path)
    return domain_to_dict(domain)


def create_ontology_domain(
    domain_id: str,
    name: str,
    *,
    namespace: str = "",
    description: str = "",
    version: str = "1.0.0",
) -> Dict[str, Any]:
    """Create a new empty ontology domain YAML file.

    Args:
        domain_id: domain 标识。
        name: name 参数。
        namespace: namespace 参数。
        description: description 参数。
        version: version 参数。
    """
    from core.apps.evaluation.yaml_serializer import dict_to_yaml

    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    if Path(file_path).exists():
        raise FileExistsError(f"Domain already exists: {domain_id}")

    ns = namespace or f"http://aiplat.local/ontology/{domain_id}/"
    data = {
        "name": name,
        "namespace": ns,
        "description": description,
        "version": version,
        "classes": {},
        "object_properties": [],
        "data_properties": [],
        "inference_rules": [],
    }
    yaml_str = dict_to_yaml(data)
    assert_live_yaml_write()
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    Path(file_path).write_text(yaml_str, encoding="utf-8")

    _register_domain_in_registry(domain_id, name, description)
    # Unify dual path: registry.json + DomainRouter hot-register (no harness fork).
    try:
        from core.harness.knowledge.domain_router import DomainRouter

        DomainRouter().register_domain(
            domain_id,
            {
                "name": name,
                "description": description or "",
                "ontology_file": f"{domain_id}.yaml",
                "collection_id": domain_id,
            },
            auto_rebuild=False,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "DomainRouter.register_domain after create_ontology_domain failed",
            exc_info=True,
        )
    return {"id": domain_id, "name": name, "status": "created", "path": file_path}


def update_ontology_domain_meta(
    domain_id: str,
    *,
    name: str = "",
    description: str = "",
    version: str = "",
    namespace: str = "",
    tenant_id: str = DomainRouter.default_tenant(),
) -> Dict[str, Any]:
    """Update domain metadata (name, description, version, namespace).

    Args:
        domain_id: domain 标识。
        name: name 参数。
        description: description 参数。
        version: version 参数。
        namespace: namespace 参数。
        tenant_id: 租户；用于 GraphIndex 缓存失效（N09 K10）。
    """
    import yaml

    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Domain not found: {domain_id}")

    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    if name:
        raw["name"] = name
    if description:
        raw["description"] = description
    if version:
        raw["version"] = version
    if namespace:
        raw["namespace"] = namespace

    from core.apps.evaluation.yaml_serializer import dict_to_yaml
    yaml_str = dict_to_yaml(raw)
    assert_live_yaml_write()
    Path(file_path).write_text(yaml_str, encoding="utf-8")

    if name:
        _register_domain_in_registry(domain_id, name, raw.get("description", ""))
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    # 为什么：N09 K10 — domain meta 变更后须按租户清 GraphIndex 缓存
    _invalidate_domain_caches(domain_id, tenant_id=tid)
    return {"id": domain_id, "tenant_id": tid, "status": "updated"}


def delete_ontology_domain(domain_id: str) -> Dict[str, Any]:
    """Delete an ontology domain YAML and optionally its graph data.

    Args:
        domain_id: domain 标识。
    """
    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Domain not found: {domain_id}")

    assert_live_yaml_write()
    Path(file_path).unlink()
    _remove_domain_from_registry(domain_id)
    return {"id": domain_id, "status": "deleted"}


def upsert_ontology_class(
    domain_id: str,
    class_name: str,
    class_data: Dict[str, Any],
    *,
    tenant_id: str = DomainRouter.default_tenant(),
) -> Dict[str, Any]:
    """Create or update a class definition in a domain YAML.

    Args:
        domain_id: domain 标识。
        class_name: class_name 参数。
        class_data: class_data 参数。
        tenant_id: 租户；用于 GraphIndex 缓存失效（N09 K9）。
    """
    import yaml

    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Domain not found: {domain_id}")

    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    from core.apps.evaluation.yaml_serializer import merge_class_into_domain
    merged = merge_class_into_domain(raw, class_name, class_data)

    from core.apps.evaluation.yaml_serializer import dict_to_yaml
    yaml_str = dict_to_yaml(merged)
    assert_live_yaml_write()
    Path(file_path).write_text(yaml_str, encoding="utf-8")

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    # 为什么：N09 K9 — class CRUD 后须清对应租户 GraphIndex 缓存
    _invalidate_domain_caches(domain_id, tenant_id=tid)
    return {
        "domain_id": domain_id,
        "tenant_id": tid,
        "class_name": class_name,
        "status": "upserted",
    }


def delete_ontology_class(
    domain_id: str, class_name: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """Remove a class — always via VersionedOntologyStore proposal (F2 live YAML gate).

    Args:
        domain_id: domain 标识。
        class_name: class_name 参数。
        tenant_id: 租户；用于 GraphIndex 缓存失效（N09 K9）。
    """
    import asyncio

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()

    async def _via_proposal() -> Dict[str, Any]:
        store = VersionedOntologyStore(domain_id)
        proposal_id = await store.create_proposal(
            {"remove": [class_name]},
            author="ontology-editor-delete",
        )
        approved = await store.approve_proposal(
            proposal_id,
            approver_role="admin",
            gate_passed=True,
        )
        if not approved.get("success"):
            return {
                "domain_id": domain_id,
                "tenant_id": tid,
                "class_name": class_name,
                "status": "approve_failed",
                "proposal_id": proposal_id,
                "reason": approved.get("reason"),
            }
        receipt = await store.apply_proposal(proposal_id)
        if not receipt.get("ok"):
            return {
                "domain_id": domain_id,
                "tenant_id": tid,
                "class_name": class_name,
                "status": "apply_failed",
                "proposal_id": proposal_id,
                "reason": receipt.get("reason"),
            }
        # 为什么：N09 K9 — sync delete 与 async 路径一致，按租户清 GraphIndex 缓存
        _invalidate_domain_caches(domain_id, tenant_id=tid)
        return {
            "domain_id": domain_id,
            "tenant_id": tid,
            "class_name": class_name,
            "status": "deleted",
            "proposal_id": proposal_id,
            "via": "proposal",
        }

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        # Caller is async FastAPI — use dedicated async entry instead
        raise RuntimeError("use delete_ontology_class_async from async routes")
    return asyncio.run(_via_proposal())


async def delete_ontology_class_async(
    domain_id: str, class_name: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """Async delete class via create→approve→apply proposal (F2-safe).

    Args:
        domain_id: domain 标识。
        class_name: class_name 参数。
        tenant_id: 租户；用于 GraphIndex 缓存失效（N09 K9）。
    """
    store = VersionedOntologyStore(domain_id)
    current = store.load_current() or {}
    classes = current.get("classes") or {}
    if isinstance(classes, dict):
        exists = class_name in classes
    elif isinstance(classes, list):
        exists = any(
            isinstance(c, dict) and str(c.get("name") or "") == class_name for c in classes
        )
    else:
        exists = False
    if not exists:
        raise FileNotFoundError(f"Class '{class_name}' not found in '{domain_id}'")

    await store.store.initialize()
    proposal_id = await store.create_proposal(
        {"remove": [class_name]},
        author="ontology-editor-delete",
    )
    approved = await store.approve_proposal(
        proposal_id,
        approver_role="admin",
        gate_passed=True,
    )
    if not approved.get("success"):
        raise PermissionError(approved.get("reason") or "approve_failed")
    receipt = await store.apply_proposal(proposal_id)
    if not receipt.get("ok"):
        raise RuntimeError(receipt.get("reason") or "apply_failed")
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    _invalidate_domain_caches(domain_id, tenant_id=tid)
    return {
        "domain_id": domain_id,
        "tenant_id": tid,
        "class_name": class_name,
        "status": "deleted",
        "proposal_id": proposal_id,
        "via": "proposal",
    }


def publish_ontology_domain(
    domain_id: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """Validate and publish — write domain YAML + create graph snapshot.

    Args:
        domain_id: domain 标识。
        tenant_id: 租户；snapshot 写入对应 GraphIndex 分库（N09 K7）。
    """
    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Domain not found: {domain_id}")

    from core.harness.knowledge.ontology_loader import load_ontology_from_yaml
    from core.harness.ontology_engine.graph_index import GraphIndex

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    domain = load_ontology_from_yaml(file_path)
    try:
        # 为什么：N09 K7 — publish 快照按租户分库，避免写到他租户 ABox
        graph = GraphIndex.load(domain_id, tenant_id=tid)
        graph.snapshot(f"pre-publish-{domain.version}")
    except Exception:
        logging.getLogger(__name__).debug('publish_ontology_domain failed', exc_info=True)

    _invalidate_domain_caches(domain_id, tenant_id=tid)
    _save_rule_version(domain_id, file_path, domain, tenant_id=tid)
    return {
        "domain_id": domain_id,
        "tenant_id": tid,
        "version": domain.version,
        "class_count": len(domain.classes),
        "status": "published",
    }


def list_rule_versions(
    domain_id: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """List all saved rule versions for a domain.

    Args:
        domain_id: domain 标识。
        tenant_id: 租户；读取对应 GraphIndex 分库快照（N09 K7）。
    """
    from core.harness.ontology_engine.graph_index import GraphIndex
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    try:
        graph = GraphIndex.load(domain_id, tenant_id=tid)
        snaps = graph.list_snapshots(limit=50)
        return snaps
    except Exception:
        return []


def rollback_rule_version(
    domain_id: str, version_id: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """Restore rules to a previous version — restore snapshot + invalidate caches.

    Args:
        domain_id: domain 标识。
        version_id: version 标识。
        tenant_id: 租户；恢复对应 GraphIndex 分库快照（N09 K7）。
    """
    from core.harness.ontology_engine.graph_index import GraphIndex
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    try:
        graph = GraphIndex.load(domain_id, tenant_id=tid)
        result = graph.restore_snapshot(int(version_id))
        _invalidate_domain_caches(domain_id, tenant_id=tid)
        return {
            "domain_id": domain_id,
            "tenant_id": tid,
            "version_id": version_id,
            "status": "rolled_back",
            "result": result,
        }
    except Exception as e:
        raise RuntimeError(f"Rollback failed: {e}")


def _save_rule_version(
    domain_id: str, file_path: str, domain, *, tenant_id: str = DomainRouter.default_tenant()
) -> None:
    u"""Save a version snapshot of the domain YAML after publish."""
    try:
        from core.harness.ontology_engine.graph_index import GraphIndex
        tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
        graph = GraphIndex.load(domain_id, tenant_id=tid)
        yaml_text = Path(file_path).read_text(encoding="utf-8")
        graph.snapshot(
            f"v{domain.version}-"
            f"{__import__('time').strftime('%Y%m%dT%H%M%SZ', __import__('time').gmtime())}"
        )
    except Exception:
        logging.getLogger(__name__).debug('_save_rule_version failed', exc_info=True)


# ── Role View Facade (v2.6) ──


def list_views_for_domain(domain_id: str) -> List[Dict[str, Any]]:
    """List all role-based views for a domain.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.evaluation.role_view import load_views, list_roles
    schema = get_ontology_domain_schema(domain_id)
    compiled = load_views(schema)
    return list_roles(compiled)


def get_view_for_domain(domain_id: str, role: str) -> Dict[str, Any]:
    """Get a single role view definition.

    Args:
        domain_id: domain 标识。
        role: role 参数。
    """
    from core.apps.evaluation.role_view import load_views
    schema = get_ontology_domain_schema(domain_id)
    compiled = load_views(schema)
    view = compiled.get(role)
    if not view:
        raise LookupError(f"View not found for role: {role}")
    return view


def upsert_view_for_domain(
    domain_id: str, role: str, view_data: Dict[str, Any], *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """Create or update a role view in the domain YAML, writing back via yaml_serializer.

    Args:
        domain_id: domain 标识。
        role: role 参数。
        view_data: view_data 参数。
        tenant_id: 租户；用于 GraphIndex 缓存失效（N09 K10）。
    """
    import yaml
    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    raw.setdefault("views", {})
    raw["views"][role] = view_data
    from core.apps.evaluation.yaml_serializer import dict_to_yaml
    Path(file_path).write_text(dict_to_yaml(raw), encoding="utf-8")
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    # 为什么：N09 K10 — view 变更影响角色投影，须清对应租户 GraphIndex 缓存
    _invalidate_domain_caches(domain_id, tenant_id=tid)
    return {"domain_id": domain_id, "tenant_id": tid, "role": role, "status": "upserted"}


def delete_view_for_domain(
    domain_id: str, role: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """Delete a role view from the domain YAML.

    Args:
        domain_id: domain 标识。
        role: role 参数。
        tenant_id: 租户；用于 GraphIndex 缓存失效（N09 K10）。
    """
    import yaml
    base_dir = _resolve_ontologies_dir()
    file_path = f"{base_dir}/{domain_id}.yaml"
    with open(file_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    raw.get("views", {}).pop(role, None)
    from core.apps.evaluation.yaml_serializer import dict_to_yaml
    Path(file_path).write_text(dict_to_yaml(raw), encoding="utf-8")
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    _invalidate_domain_caches(domain_id, tenant_id=tid)
    return {"domain_id": domain_id, "tenant_id": tid, "role": role, "status": "deleted"}


def resolve_term_in_view(domain_id: str, role: str, term: str) -> Dict[str, Any]:
    """Resolve a term's meaning for a specific role perspective.

    Args:
        domain_id: domain 标识。
        role: role 参数。
        term: term 参数。
    """
    from core.apps.evaluation.role_view import load_views, resolve_term as _rt
    schema = get_ontology_domain_schema(domain_id)
    compiled = load_views(schema)
    definition = _rt(term, role, compiled)
    return {"domain_id": domain_id, "role": role, "term": term,
            "definition": definition, "found": definition is not None}


def validate_views_for_domain(domain_id: str) -> Dict[str, Any]:
    """Validate role views for a domain.

    Args:
        domain_id: domain 标识。
    """
    from core.apps.evaluation.role_view import validate_views as _vv
    schema = get_ontology_domain_schema(domain_id)
    return {"domain_id": domain_id, **_vv(schema)}


def resolve_prompt(prompt_id: str, **variables) -> str:
    """Synchronous prompt template resolution.

    Args:
        prompt_id: prompt 标识。
        variables: variables 参数。
    """
    from core.harness.utils.prompt_loader import _sync_resolve
    return _sync_resolve(prompt_id, **variables)


# ── Process Monitor Facade (v2.6) ──


def get_process_status(
    domain_id: str, process_name: str = "", *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """Get running process instance status.

    Args:
        domain_id: domain 标识。
        process_name: process_name 参数。
        tenant_id: 租户；透传 process_orchestrator（N09 K12）。
    """
    from core.apps.evaluation.process_orchestrator import get_process_status as _gps
    return _gps(domain_id, process_name, tenant_id=tenant_id)


def get_bottlenecks(
    domain_id: str, limit: int = 10, *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """Get process bottlenecks — instances stuck at same step longest.

    Args:
        domain_id: domain 标识。
        limit: 返回条数上限。
        tenant_id: 租户；透传 process_orchestrator（N09 K12）。
    """
    from core.apps.evaluation.process_orchestrator import get_bottlenecks as _gb
    return _gb(domain_id, limit, tenant_id=tenant_id)


def get_state_distribution(
    domain_id: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """Count instances per class per state.

    Args:
        domain_id: domain 标识。
        tenant_id: 租户；透传 process_monitor（N09 K11）。
    """
    from core.apps.evaluation.process_monitor import state_distribution as _sd
    return _sd(domain_id, tenant_id=tenant_id)


def get_bottleneck_analysis(
    domain_id: str, limit: int = 10, *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """Find entities stuck in their current state longest.

    Args:
        domain_id: domain 标识。
        limit: 返回条数上限。
        tenant_id: 租户；透传 process_monitor（N09 K11）。
    """
    from core.apps.evaluation.process_monitor import bottleneck_analysis as _ba
    return _ba(domain_id, limit, tenant_id=tenant_id)


def get_sla_violations(
    domain_id: str, *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """Get SLA violations triggered by time_elapsed transitions.

    Args:
        domain_id: domain 标识。
        tenant_id: 租户；透传 process_monitor（N09 K11）。
    """
    from core.apps.evaluation.process_monitor import sla_violations as _sv
    return _sv(domain_id, tenant_id=tenant_id)


def get_trend_data(
    domain_id: str, days: int = 7, *, tenant_id: str = DomainRouter.default_tenant()
) -> List[Dict[str, Any]]:
    """Daily state transition trend data.

    Args:
        domain_id: domain 标识。
        days: days 参数。
        tenant_id: 租户；透传 process_monitor（N09 K11）。
    """
    from core.apps.evaluation.process_monitor import trend_data as _td
    return _td(domain_id, days, tenant_id=tenant_id)


# ── Internal helpers ──


def _resolve_ontologies_dir() -> str:
    import os as _os
    return _os.path.expanduser(_os.getenv("AIPLAT_ONTOLOGY_DIR", "~/.aiplat/ontologies"))


def _register_domain_in_registry(domain_id: str, name: str, description: str = "") -> None:
    import json as _json
    reg_path = Path(_resolve_ontologies_dir()) / "registry.json"
    registry = {}
    if reg_path.exists():
        registry = _json.loads(reg_path.read_text(encoding="utf-8"))
    registry.setdefault("domains", {})
    registry["domains"].setdefault(domain_id, {})
    registry["domains"][domain_id].update({
        "name": name,
        "description": description or registry["domains"][domain_id].get("description", ""),
        "ontology_file": f"{domain_id}.yaml",
    })
    reg_path.write_text(_json.dumps(registry, indent=2, ensure_ascii=False))


def _remove_domain_from_registry(domain_id: str) -> None:
    import json as _json
    reg_path = Path(_resolve_ontologies_dir()) / "registry.json"
    if not reg_path.exists():
        return
    registry = _json.loads(reg_path.read_text(encoding="utf-8"))
    registry.get("domains", {}).pop(domain_id, None)
    reg_path.write_text(_json.dumps(registry, indent=2, ensure_ascii=False))


def _invalidate_domain_caches(domain_id: str, *, tenant_id: str = DomainRouter.default_tenant()) -> None:
    """Invalidate DomainRouter + GraphIndex cache for a domain.

    Args:
        domain_id: domain 标识。
        tenant_id: 租户；须与 GraphIndex 分库键一致（N09 K9）。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    try:
        from core.harness.knowledge.domain_router import DomainRouter
        DomainRouter()._built = False
    except Exception:
        logging.getLogger(__name__).debug('_invalidate_domain_caches failed', exc_info=True)
    try:
        from core.harness.ontology_engine.graph_index import GraphIndex
        # 为什么：N09 K9 — 缓存键含 tenant；只清 default 会留下他租户脏缓存
        graph = GraphIndex.load(domain_id, tenant_id=tid)
        graph._built = False
    except Exception:
        logging.getLogger(__name__).debug('_invalidate_domain_caches failed', exc_info=True)


# ═══════════════════════════════════════════════════════════════
# Platform-facing re-exports (v2.5)
# These are the canonical imports for platform code.
# All platform→core imports MUST go through CoreFacade.
# See: architecture/boundary_rules.yaml
# ═══════════════════════════════════════════════════════════════

from core.harness.integration import KernelRuntime, get_harness, get_agent_registry  # P0-B4 canonical re-export (统一入口)
from core.harness.infrastructure.infra_bridge import create_infra_database_client  # P0-A2 修复 canonical re-export
from core.apps.evaluation.rag_evaluator import (  # P0-A2 / F2-27 canonical re-export
    EvalMetrics,
    EvalReport,
    EvalSample,
    RagEvaluator,
    get_rag_evaluator,
)
from core.harness.infrastructure.gates.ontology_approval import list_pending, reject, get_history  # P0-A2 修复 canonical re-export
from core.apps.evaluation.scoring_engine import evaluate, get_alerts  # P0-A2 修复 canonical re-export
from core.apps.evaluation.metric_engine import scorecard, compute  # P0-A2 修复 canonical re-export
from core.harness.knowledge.context_bus import assemble_field_assessment  # P0-A2 修复 canonical re-export
from core.apps.evaluation.system_diagnostician import SystemDiagnostician  # P0-A2 修复 canonical re-export
from core.harness.knowledge.db import get_knowledge_db

from core.harness.knowledge.wiki_engine import search_pages  # v2.5: platform→CoreFacade  # noqa: boundary — CoreFacade canonical re-export
from core.harness.knowledge.semantic_cache import get_semantic_cache  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.harness.knowledge.knowledge_ontology import validate_page_against_schema  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.harness.knowledge.knowledge_ontology import export_suggestions_to_owl, write_suggestions_owl_file  # noqa: boundary — ontology learning output (P-补全)
from core.harness.knowledge.ontology_constraint_compiler import compile_ontology_constraints, compile_axiom_rules  # noqa: boundary — P1-L3 ontology constraint compiler (生成前逻辑锁)
from core.apps.evaluation.sirg_auditor import SirgAuditor, audit_trace_rules  # noqa: boundary — P1-L4b SIRG reasoning audit
from core.harness.knowledge.versioned_ontology_store import load_tier_approval_roles  # noqa: boundary — P2-L1 tier approval role matrix (配置驱动)

def sirg_audit(inference, fired_rule_ids, conclusion_relation):
    """P1-L4b: SIRG reasoning audit facade — compare fired rules vs required。

    Args:
        inference: inference 参数。
        fired_rule_ids: fired_rule_ids 参数。
        conclusion_relation: conclusion_relation 参数。
    """
    from core.apps.evaluation.sirg_auditor import SirgAuditor
    auditor = SirgAuditor.from_inference(inference)
    return auditor.audit_reasoning(fired_rule_ids, conclusion_relation)
from core.harness.infrastructure.infra_ocr_adapter import BBox, OCRToken, create_infra_ocr_adapter  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.workbench.spec_lifecycle import get_spec_lifecycle, RevisionTrigger  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.harness.ontology_engine.triple_store import get_triple_store  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.evaluation.triple_scanner import scan_and_populate  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.evaluation.cleanup import cleanup_stale_entities_by_doc  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.learning.skill_simulator import SkillSimulator  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.services.execution_store import get_execution_store  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.services.tenant_store_protocol import get_tenant_store, set_tenant_store  # P0-A3  # noqa: boundary — CoreFacade canonical re-export
from core.harness.knowledge.wiki_engine import delete_page, read_page  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.harness.knowledge.wiki_engine import build_graph as build_wiki_graph  # noqa: boundary — distinct from code_graph.build_graph
from core.harness.observation.run_graph import (  # noqa: boundary — RunGraph ExecutionViewer projection
    open_node as open_run_graph_node,
    close_node as close_run_graph_node,
    upsert_node as upsert_run_graph_node,
    mark_run_done as mark_run_graph_done,
    get_graph as get_run_graph,
)

# v2.9: Additional canonical re-exports to close platform→core boundary
from core.apps.value.value_calculator import get_value_calculator  # noqa: boundary
# F2-23: evaluation runtime (apps/evaluation) — facade anchors for method_verify on relocate
from core.apps.evaluation.eval_runner import (  # noqa: boundary
    EvalRunner,
    delete_eval_set,
    persist_runtime_eval,
    save_eval_set,
    serialize_eval_result,
)
# F2: graph extract / ontology_engine mappers — harness 经 CoreFacade（禁直导）
from core.apps.evaluation.class_mapper import ClassMapper  # noqa: boundary
from core.apps.evaluation.property_extractor import PropertyExtractor  # noqa: boundary
from core.apps.evaluation.relation_mapper import RelationMapper  # noqa: boundary
# F2: cost_estimator / media_ops / kpi — harness 经 CoreFacade
from core.apps.evaluation.cost_estimator import (  # noqa: boundary
    estimate_query_cost,
    record_latency,
)
from core.apps.multimodal.media_ops import (  # noqa: boundary
    coerce_media_invoke_params,
    remap_fixture_path,
)
from core.apps.agents.kpi_agent import get_kpi_agent  # noqa: boundary
# F2: fact_ledger / wiki_engine / reason-syscalls — harness 经 CoreFacade（禁直导）
from core.apps.evaluation.active_synthesis import trigger_active_synthesis  # noqa: boundary
from core.apps.evaluation.knowledge_gap_detector import detect_knowledge_gaps  # noqa: boundary
from core.apps.evaluation.knowledge_growth import take_growth_snapshot  # noqa: boundary
from core.apps.evaluation.wiki_health_rules import get_wiki_registry  # noqa: boundary
from core.apps.evaluation.wiki_quality_monitor import trigger_quality_check  # noqa: boundary
from core.apps.evaluation.wiki_structured_query import structured_query  # noqa: boundary
from core.apps.evaluation.web_result_quality import assess_web_results  # noqa: boundary
from core.apps.evaluation.path_planner import (  # noqa: boundary
    execute_path,
    find_candidate_paths,
)
from core.apps.evaluation.ontology_validator import validate_domain  # noqa: boundary
from core.apps.evaluation.security_view import compact_security_digest  # noqa: boundary
# F2: fact_ledger 兼容再导出所需私有/常量（禁经 harness 直导 apps）
from core.apps.evaluation.fact_ledger_gateway_gates import (  # noqa: boundary
    UNIFIED_QUERY_GATEWAY_ROUTES,
    _empty_f1_envelope,
    _n21_to_f1_envelope,
)
from core.apps.evaluation.fact_ledger_eval_suites import (  # noqa: boundary
    _N01_VENDOR_MATRIX_CASES,
)
# F2: audit_rules / term_resolver — harness 经 CoreFacade（禁直导）
from core.apps.evaluation.audit_rules import (  # noqa: boundary
    load_audit_rules,
    match_rule_triggers,
)
from core.apps.evaluation.term_resolver import resolve_term  # noqa: boundary
# F2: execution/pipeline eval surface — harness 经 CoreFacade（禁直导）
from core.apps.evaluation.compare import pairwise_judge  # noqa: boundary
from core.apps.evaluation.knowledge_quality import record_quality_signal  # noqa: boundary
from core.apps.evaluation.repo_map import RepositoryMap  # noqa: boundary
try:
    from core.apps.evaluation.wiki_indexer import GraphFeedbackBridge  # noqa: boundary
except Exception:  # 为什么：3.9 上 wiki_indexer 可能因 PEP604 注解 TypeError；调用方须判空
    GraphFeedbackBridge = None  # type: ignore[misc, assignment]
# F2: knowledge/ontology/scheduler/syscalls residual — harness 经 CoreFacade（禁直导）
from core.apps.evaluation.knowledge_writeback import trigger_writebacks  # noqa: boundary
from core.apps.evaluation.knowledge_evolution_llm import generate_semantic_suggestions  # noqa: boundary
from core.apps.evaluation.retrieval_quality_gate import check_quality  # noqa: boundary
from core.apps.evaluation.triple_scanner import (  # noqa: boundary
    _get_agent_dirs,
    _parse_frontmatter,
)
from core.apps.evaluation.knowledge_synthesis import KnowledgeSynthesizer  # noqa: boundary
from core.apps.evaluation.process_orchestrator import check_step_completion  # noqa: boundary
from core.apps.evaluation.evolution_runner import (  # noqa: boundary
    accept_or_reject,
    get_champion_score,
)
from core.apps.agents.action_bridge import execute_decision_actions  # noqa: boundary
from core.apps.tools.discovery import ToolDiscovery  # noqa: boundary
from core.apps.multimodal import get_multimodal_integrator  # noqa: boundary
# cells_to_markdown 已在下方 _mineru 再导出块；harness 调用方用该公开名（原 _cells_to_markdown 为死名）
from core.apps.evaluation.eval_types import (  # noqa: boundary
    RecoveryAction,
    SingleTaskResult,
    TaskResultLevel,
)
from core.apps.evaluation.eval_metrics import EvalMetricsEngine  # noqa: boundary

_ = (  # noqa: F841 — keep method names visible to method_verify facade grep
    EvalMetricsEngine.compute_task_completion,
    EvalMetricsEngine.compute_correctness_with_expected,
)
# F2-24: eval_protocol → apps/evaluation — facade anchors for method_verify
from core.apps.evaluation.eval_protocol import (  # noqa: boundary
    normalize_eval_gate,
    normalize_eval_status,
)
# F2-25: code_review_gold → apps/evaluation — facade anchors for method_verify
from core.apps.evaluation.code_review_gold import (  # noqa: boundary
    compare_gold_reports,
    default_gold_dir,
    finding_matches_issue,
    load_gold_cases,
    match_review_findings,
    novel_findings_from_case,
    persist_eval_report,
    profile_to_autoreview_args,
    reports_dir,
    resolve_gold_dir,
    score_case,
)
# F2-26: hallucination_tracker → apps/evaluation — facade anchors for method_verify
from core.apps.evaluation.hallucination_tracker import (  # noqa: boundary
    FactualClaim,
    HallucinationReport,
    HallucinationTracker,
    get_hallucination_tracker as _get_hallucination_tracker_impl,
)
# F2: provenance → apps/evaluation — harness retrieval/wiki 经 CoreFacade（禁直导）
from core.apps.evaluation.provenance import (  # noqa: boundary
    ProvenanceScanner,
    ProvenanceTracker,
    get_provenance_tracker,
)
# F2: knowledge_validator → apps/evaluation — harness wiki/ontology 经 CoreFacade（禁直导）
from core.apps.evaluation.knowledge_validator import (  # noqa: boundary
    TripleStore,
    ValidationIssue,
    ValidationReport,
    _short,
    compute_ontology_metrics,
    detect_ontology_patterns,
    run_full_inference,
    validate as _knowledge_validate,
)


def validate_all(*, collection_id: str = "") -> ValidationReport:
    """全库公理校验（兼容旧 validate_all 调用面；collection_id 预留）。

    Args:
        collection_id: 集合 id（当前走全局 ontology 单例；保留形参防断调用方）。

    Returns:
        ValidationReport。
    """
    _ = collection_id  # 形参保留：历史 API 带 collection_id
    return _knowledge_validate()


def validate_entity(entity_uri: str, onto: Any = None) -> Dict[str, Any]:
    """单实体公理校验包装（旧 validate_entity 符号不存在）。

    Args:
        entity_uri: 实体 URI。
        onto: 可选 KnowledgeOntology；默认全局单例。

    Returns:
        is_valid / issues / axiom_violations 字典。
    """
    report = _knowledge_validate(onto)
    uri = str(entity_uri or "")
    matched = [
        v
        for v in (report.violations or [])
        if uri and uri in [str(e) for e in (getattr(v, "entities", None) or [])]
    ]
    issues = [
        {
            "axiom_id": getattr(v, "axiom_id", ""),
            "severity": getattr(v, "severity", ""),
            "description": getattr(v, "description", ""),
        }
        for v in matched
    ]
    return {
        "is_valid": not any(str(getattr(v, "severity", "")) == "error" for v in matched),
        "issues": issues,
        "axiom_violations": issues,
    }


# 对外别名：harness/路由可 from core.api.core_facade import validate
validate = _knowledge_validate

# F2-28..37: evaluation app-surface anchors for method_verify on relocate
from core.apps.evaluation.self_heal_gate import HealLogEntry, SelfHealGate  # noqa: boundary
from core.apps.evaluation.self_review import self_review  # noqa: boundary
from core.apps.evaluation.gold_profile_gate import (  # noqa: boundary
    attach_gold_gate_to_diff,
    evaluate_gold_profile_gate,
    gate_mode,
)
from core.apps.evaluation.rag_diagnosis import (  # noqa: boundary
    diagnose_rag_quality,
    log_rag_diagnosis,
)
from core.apps.evaluation.rag_diagnostics_collector import (  # noqa: boundary
    BadCase,
    RAGDiagnosticsCollector,
    RAGQualityDashboard,
)
from core.apps.evaluation.system_health import (  # noqa: boundary
    HealthReport,
    SubScore,
    SystemHealthCalculator,
    _EVENT_DEBOUNCE,
)
from core.apps.evaluation.config_drift_detector import (  # noqa: boundary
    ConfigDriftDetector,
    DriftEntry,
)
from core.apps.evaluation.policy import (  # noqa: boundary
    DEFAULT_POLICY,
    EvaluationPolicy,
    merge_policy,
)
from core.apps.evaluation.dimensions import (  # noqa: boundary
    build_default_score_schema,
    compute_overall_score,
    get_dimension_names,
    get_dimension_thresholds,
    get_dimension_weights,
    get_scoring_dimensions,
)
from core.apps.evaluation.workbench import (  # noqa: boundary
    EvaluatorThresholds,
    persist_evaluation,
)
from core.apps.evaluation.auto import (  # noqa: boundary
    build_auto_eval_prompt,
    parse_json_report,
    try_parse_json,
)
from core.apps.evaluation.compare import CompareResult, verify_prediction  # noqa: boundary
from core.apps.evaluation.release_scorecard import (  # noqa: boundary
    build_release_scorecard,
    metrics_from_duty_summary,
    metrics_from_faithfulness_values,
    release_decision,
    release_scorecard_mode,
    scorecard_to_duty_check,
)

from core.apps.evaluation.evidence_diff import (  # noqa: boundary
    compute_evidence_diff,
    evaluate_regression,
)
from core.apps.evaluation.tag_assertions import (  # noqa: boundary
    evaluate_tag_assertions,
    evaluate_tag_assertions_with_stats,
)
from core.apps.evaluation.coverage_gate import (  # noqa: boundary
    evaluate_coverage,
    unique_preserve_order,
)
from core.apps.evaluation.standards_validator import (  # noqa: boundary
    StandardsIssue,
    StandardsReport,
    StandardsValidator,
    get_standards_validator,
)
from core.apps.evaluation.postprocess import PostprocessCorrector  # noqa: boundary

from core.apps.evaluation.constraint_validator import (  # noqa: boundary
    ConstraintIssue,
    ConstraintValidator,
)
from core.apps.evaluation.adoption_metrics import (  # noqa: boundary
    AdoptionReport,
    AdoptionTracker,
)
from core.apps.evaluation.business_value import (  # noqa: boundary
    BusinessKPI,
    BusinessValueTranslator,
    RenewalReport,
    generate_renewal_report,
)
from core.apps.evaluation.agent_config_diff import (  # noqa: boundary
    AgentConfigDiffer,
    ConfigDiff,
    compute_agent_diff,
)

from core.apps.evaluation.adversarial_test_suite import (  # noqa: boundary
    AdversarialReport,
    AdversarialTestSuite,
    AttackScenario,
    run_cognitive_robustness_check,
)
from core.apps.evaluation.ab_optimizer import EvalABOptimizer  # noqa: boundary
from core.apps.evaluation.drift_detector import (  # noqa: boundary
    DriftDetector,
    RoundQualitySnapshot,
)
from core.apps.evaluation.graph_diff import diff_graphs, parse_code_to_graph  # noqa: boundary

from core.apps.evaluation.skill_exporter import AgentExporter, SkillExporter  # noqa: boundary
from core.apps.evaluation.novel_experience_bridge import register_novel_as_experience  # noqa: boundary
from core.apps.evaluation.online_sample import (  # noqa: boundary
    maybe_record_online_sample,
    outcome_log_enabled,
    should_sample_run,
    summarize_online_samples,
)
from core.apps.evaluation.nli_engine import NLIEngine  # noqa: boundary
from core.apps.evaluation.harness_factors import (  # noqa: boundary
    collect_harness_factors,
    harness_factors_delta,
)
from core.apps.evaluation.harness_recursion import (  # noqa: boundary
    COMPONENT_KINDS,
    CONTRAST_STATE_KEYS,
    events_from_state,
    file_paths_from_text,
    format_library_overlay,
    library_path,
    recall_library,
    recursion_budget,
    run_contrastive_step,
    step_from_state,
    summarize_library,
)

from core.apps.learning.skill_evolver import (  # noqa: boundary
    ScanConfig,
    SharedSkillDraft,
    SkillEvolver,
    get_skill_evolver,
)
from core.apps.learning.skill_generator import (  # noqa: boundary
    SkillGenerator,
    ValidationResult,
)
from core.apps.learning.skill_curator import SkillCurator, get_skill_curator  # noqa: boundary
from core.apps.learning.skill_simulator import SkillSimulator  # noqa: boundary
from core.apps.learning.playbook import (  # noqa: boundary
    PlaybookManifest,
    pack_playbook,
    unpack_playbook,
)

from core.apps.learning.experience_vector import (  # noqa: boundary
    ExperienceEntry,
    ExperienceVectorCache,
    get_experience_cache,
)
from core.apps.learning.success_generalizer import (  # noqa: boundary
    GeneralizedRule,
    SuccessGeneralizer,
    get_success_generalizer,
)
# F2: pipeline_engine 历史符号 get_generalizer → 与 get_success_generalizer 同入口
get_generalizer = get_success_generalizer
from core.apps.learning.learn_nudge_hook import create_learn_nudge_hook  # noqa: boundary
from core.apps.learning.agent_refiner import (  # noqa: boundary
    AgentDiagnostic,
    AgentRefiner,
    submit_refinement_suggestion,
)
from core.apps.learning.apply_mature_refinements import apply_mature_refinements  # noqa: boundary
# F2: learning_ontology → apps/learning — harness react_learning 经 CoreFacade（禁直导）
from core.apps.learning.learning_ontology import (  # noqa: boundary
    load_learner_profile,
    save_learner_profile,
)

from core.apps.learning.feedback_radar import (  # noqa: boundary
    FeedbackRadar,
    Severity,
    SpecAdjustmentSuggestion,
    SuggestionType,
    get_feedback_radar,
)
from core.apps.learning.kpi_tracker import KPITracker, get_kpi_tracker  # noqa: boundary
from core.apps.learning.operation_recorder import (  # noqa: boundary
    OperationRecorder,
    OperationStep,
    Recording,
)

from core.apps.learning.tool_drift_detector import (  # noqa: boundary
    AnomalyType,
    CircuitBreaker,
    DriftAlert,
    DriftType,
    RealtimeAlert,
    SchemaMapping,
    ToolCallRecord,
    ToolDriftDetector,
    get_drift_detector,
)
from core.apps.learning.partner_selector import PartnerSelector  # noqa: boundary
from core.apps.learning.proposal_store import (  # noqa: boundary
    Proposal,
    ProposalStore,
    get_proposal_store,
)

from core.apps.learning.agent_network import (  # noqa: boundary
    AgentNetwork,
    NetworkNode,
    NetworkSnapshot,
)
from core.apps.learning.agent_specialization import (  # noqa: boundary
    AgentSpecialization,
    DomainScore,
    SpecializationVector,
)
from core.apps.learning.cmm_graduation import CMMGraduation, get_cmm_graduation  # noqa: boundary

from core.apps.finetune.auto_trigger import (  # noqa: boundary
    LoRAAutoTrigger,
    SFTDatasetConfig,
    get_lora_auto_trigger,
)
from core.apps.finetune.distillation import (  # noqa: boundary
    DistillationEngine,
    DistillationJob,
    get_distillation_engine,
)
from core.apps.finetune.full_training import (  # noqa: boundary
    FullTrainingConfig,
    FullTrainingEngine,
    FullTrainingJob,
    get_full_training_engine,
)
from core.apps.finetune.rl_trainer import (  # noqa: boundary
    CodeTestReward,
    RLOOUpdater,
    RLTrainer,
    RLTrajectory,
    RLTrainingRun,
    VerifierReward,
    get_rl_trainer,
)
from core.apps.finetune.trajectory_scorer import TrajectoryScorer  # noqa: boundary

from core.apps.evaluation.knowledge_gold_eval import (  # noqa: boundary
    KnowledgeGoldEvalError,
    evaluate_domain_gold,
    evaluate_knowledge_gold_eval_gate,
    evaluate_llm_judge_product_gate,
    get_gold_dataset,
    llm_judge_object_equiv,
    llm_judge_object_equiv_product,
    register_gold_dataset,
    run_knowledge_gold_eval_pipeline,
    run_knowledge_gold_eval_suite,
    run_llm_judge_product_suite,
)

from core.apps.evaluation.confidence_calibration import (  # noqa: boundary
    apply_calibration_ceiling,
    compute_ece_from_samples,
    compute_ece_from_samples_product,
    evaluate_calibration_gate,
    evaluate_calibration_pipeline_gate,
    evaluate_ece_train_product_gate,
    get_calibration_report,
    publish_calibration_report,
    resolve_max_confidence,
    run_calibration_pipeline_suite,
    run_ece_train_product_suite,
    validate_calibration_report,
)
from core.apps.evaluation.conformance_pack import (  # noqa: boundary
    sufficient_freeze_missing,
    default_catalog_path,
    load_conformance_catalog,
    build_conformance_pack,
    evaluate_core_ready_gate,
    evaluate_pilot_core_certification,
    evaluate_extended_ready_gate,
    evaluate_pilot_extended_certification,
    evaluate_operational_ready_gate,
    evaluate_pilot_operational_certification,
    evaluate_full_ready_gate,
    evaluate_full_certification,
    evaluate_conformance_gate,
    build_pilot_cert_readiness_pack,
    evaluate_pilot_cert_readiness_gate,
)
from core.apps.evaluation.lv4_false_positive_gate import (  # noqa: boundary
    Lv4FalsePositiveGateError,
    lv4_min_samples,
    evaluate_lv4_fp_gate,
    evaluate_lv4_false_positive_gate,
    run_lv4_false_positive_gate_suite,
)
from core.apps.evaluation.lv4_bounded_auto_close import (  # noqa: boundary
    evaluate_bounded_lv4_auto_close,
    evaluate_bounded_lv4_auto_close_product,
    run_bounded_lv4_auto_close_suite,
    evaluate_bounded_lv4_auto_close_gate,
    run_bounded_lv4_auto_close_product_suite,
    evaluate_bounded_lv4_auto_close_product_gate,
)
from core.apps.evaluation.slo_telemetry import (  # noqa: boundary
    DEFAULT_SLO_TARGETS,
    DEFAULT_ATTAINMENT_MIN_SAMPLES,
    record_slo_sample,
    get_slo_snapshot,
    evaluate_slo_wiring_gate,
    evaluate_slo_attainment_window,
    evaluate_slo_alert_candidates,
    run_slo_alert_suite,
    evaluate_slo_alert_gate,
    evaluate_slo_alert_candidates_product,
    run_slo_alert_product_suite,
    evaluate_slo_alert_product_gate,
)
from core.apps.evaluation.ops_console import (  # noqa: boundary
    normalize_ops_console_schema_form,
    definition_from_ops_console_schema_form,
    build_ops_console_snapshot,
    resolve_ops_console_export_root,
    export_ops_console_snapshot,
    run_ops_console_suite,
    evaluate_ops_console_gate,
    run_ops_console_export_suite,
    evaluate_ops_console_export_gate,
    build_ops_console_product_snapshot,
    get_ops_console_schema,
    save_ops_console_schema,
    export_ops_console_product,
    run_ops_console_product_suite,
    evaluate_ops_console_product_gate,
)
from core.apps.evaluation.query_abstain_citations import (  # noqa: boundary
    QueryAbstainCitationsError,
    validate_abstain_citations,
    enforce_abstain_citations,
    pack_retrieve_hits_as_query_response,
    attach_list_retrieve_n21_envelope,
    query_wiki_with_abstain,
    query_kb_with_abstain,
    normalize_materials_citations,
    is_materials_trivial_bypass,
    enforce_materials_chat_output,
    enforce_materials_chat_shortcut_output,
    is_materials_cache_hit,
    enforce_materials_chat_cache_hit_output,
    pack_graphrag_result_as_query_response,
    attach_graphrag_n21_envelope,
    evaluate_query_abstain_citations_gate,
    run_query_abstain_citations_suite,
)
from core.apps.evaluation.raw_fact_index_reconcile import (  # noqa: boundary
    RawFactIndexReconcileError,
    reconcile_raw_fact_index,
    evaluate_raw_fact_index_reconcile_gate,
    run_raw_fact_index_reconcile_suite,
)
from core.apps.evaluation.fact_query_audit import (  # noqa: boundary
    FactQueryAuditError,
    record_audit_snapshot,
    hotpath_audit_enabled,
    bus_hotpath_enabled,
    maybe_record_hotpath_audit,
    maybe_record_put_fact_hotpath,
    maybe_record_query_gateway_hotpath,
    maybe_record_query_facts_gateway_hotpath,
    maybe_record_query_facts_list_hotpath,
    maybe_record_materials_chat_hotpath,
    maybe_record_graphrag_hotpath,
    maybe_record_wiki_kb_hotpath,
    maybe_record_bare_list_hotpath,
    maybe_record_knowledge_retrieve_hotpath,
    maybe_record_kb_qa_hotpath,
    list_audit_snapshots,
    evaluate_fact_query_audit_gate,
    run_fact_query_audit_suite,
)
from core.apps.evaluation.unified_audit_view import (  # noqa: boundary
    evaluate_unified_audit_view_gate,
    list_unified_audit_events,
    run_unified_audit_view_suite,
)
from core.apps.evaluation.unified_audit_bus import (  # noqa: boundary
    append_unified_audit_event,
    evaluate_unified_audit_bus_gate,
    list_unified_audit_bus_events,
    materialize_unified_audit_from_view,
    run_unified_audit_bus_suite,
)
from core.apps.evaluation.fact_state_machine import (  # noqa: boundary
    FactStateMachineError,
    reviewer_rbac_enabled,
    allowed_reviewer_roles,
    assert_reviewer_role,
    validate_sequence,
    list_fact_transitions,
    transition_fact_review,
    transition_fact_lifecycle,
    transition_claim_status_pure,
    transition_claim_status,
    run_claim_status_write_suite,
    evaluate_claim_status_write_gate,
    run_reviewer_rbac_suite,
    evaluate_reviewer_rbac_gate,
    evaluate_fact_state_gate,
    dump_machines,
)
from core.apps.evaluation.constraint_layers import (  # noqa: boundary
    ConstraintLayersError,
    ConstraintAwareHitList,
    classify_layer,
    evaluate_constraint_stack,
    hotpath_constraint_enabled,
    maybe_attach_constraint_stack_hotpath,
    maybe_attach_put_fact_constraint_hotpath,
    maybe_attach_query_facts_gateway_constraint_hotpath,
    maybe_attach_materials_chat_constraint_hotpath,
    maybe_attach_graphrag_constraint_hotpath,
    maybe_attach_wiki_kb_constraint_hotpath,
    maybe_stamp_bare_list_constraint_hotpath,
    evaluate_constraint_layers_gate,
    run_constraint_layers_suite,
)
from core.apps.evaluation.deployed_rbac_policy import (  # noqa: boundary
    DeployedRbacError,
    load_deployed_policy,
    evaluate_permission,
    evaluate_deployed_rbac_gate,
    run_deployed_rbac_suite,
)
from core.apps.evaluation.source_policy import (  # noqa: boundary
    SourcePolicyError,
    register_source_policy,
    get_source_policy,
    detect_object_conflicts,
    record_conflict,
    list_open_conflicts,
    adjudicate_conflict,
    assert_publish_allowed,
    scan_and_record_conflicts,
    evaluate_source_policy_gate,
)
from core.apps.evaluation.wiki_rebuild import (  # noqa: boundary
    WikiRebuildError,
    list_wiki_rebuild_pages,
    project_facts_to_wiki,
    evaluate_wiki_rebuild_gate,
    run_wiki_rebuild_suite,
    project_facts_to_wiki_product,
    list_wiki_rebuild_pages_product,
    rebuild_wiki_fts_product,
    evaluate_wiki_rebuild_product_gate,
    run_wiki_rebuild_product_suite,
)
from core.apps.evaluation.knowledge_migration import (  # noqa: boundary
    start_migration_job,
    get_migration_job,
    write_store_record,
    dual_write_record,
    reconcile_migration,
    set_read_pointer,
    record_rollback_drill,
    list_migration_events,
    authorize_migration_cutover,
    revoke_migration_cutover,
    request_write_cutover,
    attest_production_cutover_readiness,
    attest_production_cutover_readiness_product,
    run_production_attest_product_suite,
    evaluate_production_attest_product_gate,
    run_migration_cutover_auth_suite,
    evaluate_migration_cutover_auth_gate,
)
from core.apps.evaluation.implementer_semantics import (  # noqa: boundary
    run_implementer_semantics_suite as _run_implementer_semantics_suite_impl,
    evaluate_implementer_semantics_gate as _evaluate_implementer_semantics_gate_impl,
)
from core.apps.evaluation.record_semantics import (  # noqa: boundary
    RecordSemanticsError,
    validate_record,
    validate_transition,
    scan_ledger_facts,
    run_record_semantics_suite as _run_record_semantics_suite_impl,
    evaluate_record_semantics_gate as _evaluate_record_semantics_gate_impl,
)
from core.apps.evaluation.object_set import (  # noqa: boundary
    ObjectSetFilterError,
    ObjectSetRequest,
    match_filter_expr,
    query_object_set as _query_object_set_impl,
    run_object_set_filter_suite as _run_object_set_filter_suite_impl,
    evaluate_object_set_filter_gate as _evaluate_object_set_filter_gate_impl,
    evaluate_object_set_where_expr_product as _evaluate_object_set_where_expr_product_impl,
    run_object_set_where_expr_product_suite as _run_object_set_where_expr_product_suite_impl,
    evaluate_object_set_where_expr_product_gate as _evaluate_object_set_where_expr_product_gate_impl,
)
from core.apps.evaluation.object_type_publish import (  # noqa: boundary
    ObjectTypePublishError,
    submit_object_type_draft as _submit_object_type_draft_impl,
    transition_object_type as _transition_object_type_impl,
    get_published_object_type as _get_published_object_type_impl,
    list_object_type_versions as _list_object_type_versions_impl,
    assert_schema_object_types_published as _assert_schema_object_types_published_impl,
    assert_object_type_publish_role as _assert_object_type_publish_role_impl,
    bulk_transition_object_types as _bulk_transition_object_types_impl,
    bulk_transition_object_types_product as _bulk_transition_object_types_product_impl,
    run_bulk_portal_product_suite as _run_bulk_portal_product_suite_impl,
    evaluate_bulk_portal_product_gate as _evaluate_bulk_portal_product_gate_impl,
    apply_published_seed_authority as _apply_published_seed_authority_impl,
    apply_published_seed_authority_product as _apply_published_seed_authority_product_impl,
    list_object_type_seed_catalog as _list_object_type_seed_catalog_impl,
    backup_seed_authority_snapshot as _backup_seed_authority_snapshot_impl,
    list_seed_authority_backups as _list_seed_authority_backups_impl,
    restore_seed_authority_snapshot as _restore_seed_authority_snapshot_impl,
    run_seed_replacement_suite as _run_seed_replacement_suite_impl,
    evaluate_seed_replacement_gate as _evaluate_seed_replacement_gate_impl,
    run_seed_authority_product_suite as _run_seed_authority_product_suite_impl,
    evaluate_seed_authority_product_gate as _evaluate_seed_authority_product_gate_impl,
    run_object_type_publish_suite as _run_object_type_publish_suite_impl,
    evaluate_object_type_publish_gate as _evaluate_object_type_publish_gate_impl,
)
from core.apps.evaluation.ontology_package import (  # noqa: boundary
    publish_package as _publish_package_impl,
    list_package_versions as _list_package_versions_impl,
    get_package as _get_package_impl,
    validate_package as _validate_package_impl,
    check_compatibility as _check_compatibility_impl,
    check_dependency_lock as _check_dependency_lock_impl,
    rollback_package as _rollback_package_impl,
    compute_content_hash as _compute_content_hash_impl,
    satisfies_version_constraint as _satisfies_version_constraint_impl,
)
from core.apps.evaluation.scenario_branch import (  # noqa: boundary
    create_scenario as _create_scenario_impl,
    get_scenario as _get_scenario_impl,
    simulate_change as _simulate_change_impl,
    request_merge as _request_merge_impl,
    approve_merge as _approve_merge_impl,
    reject_merge as _reject_merge_impl,
)
from core.apps.evaluation.sdk_generator import (  # noqa: boundary
    ObjectClient,
    build_sdk_surface as _build_sdk_surface_impl,
    render_sdk_python as _render_sdk_python_impl,
    create_object_client as _create_object_client_impl,
    list_sdk_object_types as _list_sdk_object_types_impl,
    resolve_sdk_install_root as _resolve_sdk_install_root_impl,
    install_sdk_python as _install_sdk_python_impl,
)
from core.apps.evaluation.link_traverse import (  # noqa: boundary
    LinkTraverseRequest,
    traverse_links as _traverse_links_impl,
)
from core.apps.evaluation.fact_projector import (  # noqa: boundary
    RebuildTaxonomyError,
    project_facts_to_graph as _project_facts_to_graph_impl,
    classify_rebuild as _classify_rebuild_impl,
    validate_rebuild_receipt as _validate_rebuild_receipt_impl,
    _parse_subject,
)
from core.apps.evaluation.extractor import (  # noqa: boundary
    ExtractionPipeline,
    ExtractionResult,
    PendingExtractionStore,
    EntityExtractor,
    DocumentIngestor,
    DraftYamlWriter,
    ExtractedEntity,
    ExtractedRelation,
    write_extraction_to_graph_index,
    file_bytes_to_text,
)
from core.apps.evaluation.resolver import (  # noqa: boundary
    CrossDomainResolver,
    CrossDomainCandidate,
    seed_cross_domain_config,
    ensure_unified_customer_view,
)
from core.apps.evaluation.retriever import (  # noqa: boundary
    GraphRAGRetriever,
)
from core.apps.evaluation.evo_compute_suite import (  # noqa: boundary
    run_evo_compute_g0_suite as _run_evo_compute_g0_suite_impl,
    evaluate_evo_compute_g0_gate as _evaluate_evo_compute_g0_gate_impl,
    run_evo_compute_g0_slice2_suite as _run_evo_compute_g0_slice2_suite_impl,
    run_evo_compute_g1_suite as _run_evo_compute_g1_suite_impl,
    evaluate_evo_compute_g1_gate as _evaluate_evo_compute_g1_gate_impl,
    run_evo_compute_g1_slice2_suite as _run_evo_compute_g1_slice2_suite_impl,
    run_evo_compute_g2_suite as _run_evo_compute_g2_suite_impl,
    evaluate_evo_compute_g2_gate as _evaluate_evo_compute_g2_gate_impl,
    run_evo_compute_g2_slice2_suite as _run_evo_compute_g2_slice2_suite_impl,
    evaluate_evo_compute_g2_slice2_gate as _evaluate_evo_compute_g2_slice2_gate_impl,
    run_evo_compute_g2_slice3_suite as _run_evo_compute_g2_slice3_suite_impl,
    evaluate_evo_compute_g2_slice3_gate as _evaluate_evo_compute_g2_slice3_gate_impl,
    run_evo_compute_g3_suite as _run_evo_compute_g3_suite_impl,
    evaluate_evo_compute_g3_gate as _evaluate_evo_compute_g3_gate_impl,
    run_evo_compute_g3_slice2_suite as _run_evo_compute_g3_slice2_suite_impl,
    evaluate_evo_compute_g3_slice2_gate as _evaluate_evo_compute_g3_slice2_gate_impl,
    run_evo_compute_g3_slice3_suite as _run_evo_compute_g3_slice3_suite_impl,
    evaluate_evo_compute_g3_slice3_gate as _evaluate_evo_compute_g3_slice3_gate_impl,
    run_evo_compute_production_deepen_slice1_suite as _run_evo_compute_production_deepen_slice1_suite_impl,
    evaluate_evo_compute_production_deepen_slice1_gate as _evaluate_evo_compute_production_deepen_slice1_gate_impl,
    run_evo_compute_production_deepen_slice2_suite as _run_evo_compute_production_deepen_slice2_suite_impl,
    evaluate_evo_compute_production_deepen_slice2_gate as _evaluate_evo_compute_production_deepen_slice2_gate_impl,
    run_evo_compute_production_deepen_slice3_suite as _run_evo_compute_production_deepen_slice3_suite_impl,
    evaluate_evo_compute_production_deepen_slice3_gate as _evaluate_evo_compute_production_deepen_slice3_gate_impl,
    run_evo_compute_production_deepen_slice4_suite as _run_evo_compute_production_deepen_slice4_suite_impl,
    evaluate_evo_compute_production_deepen_slice4_gate as _evaluate_evo_compute_production_deepen_slice4_gate_impl,
    run_evo_compute_pso_baseline_suite as _run_evo_compute_pso_baseline_suite_impl,
    evaluate_evo_compute_pso_baseline_gate as _evaluate_evo_compute_pso_baseline_gate_impl,
    run_evo_compute_production_deepen_slice5_suite as _run_evo_compute_production_deepen_slice5_suite_impl,
    evaluate_evo_compute_production_deepen_slice5_gate as _evaluate_evo_compute_production_deepen_slice5_gate_impl,
)
from core.apps.evaluation.evo_compute_baseline import (  # noqa: boundary
    measure_closed_loop_baseline as _measure_closed_loop_baseline_impl,
    run_closed_loop_baseline_suite as _run_closed_loop_baseline_suite_impl,
    evaluate_closed_loop_baseline_gate as _evaluate_closed_loop_baseline_gate_impl,
)
from core.apps.evaluation.evo_compute_exit_readiness import (  # noqa: boundary
    evaluate_g0_exit_readiness as _evaluate_g0_exit_readiness_impl,
    evaluate_g1_exit_readiness as _evaluate_g1_exit_readiness_impl,
    evaluate_g2_exit_readiness as _evaluate_g2_exit_readiness_impl,
    evaluate_g3_exit_readiness as _evaluate_g3_exit_readiness_impl,
)
from core.apps.evaluation.evo_compute_deepen_closeout import (  # noqa: boundary
    collect_production_deepen_track_closeout as _collect_production_deepen_track_closeout_impl,
    evaluate_production_deepen_track_closeout as _evaluate_production_deepen_track_closeout_impl,
)
from core.apps.evaluation.evo_compute_deepen_signoff import (  # noqa: boundary
    collect_production_deepen_d4_pack as _collect_production_deepen_d4_pack_impl,
    evaluate_production_deepen_d4_readiness as _evaluate_production_deepen_d4_readiness_impl,
    get_production_deepen_d4_signoff as _get_production_deepen_d4_signoff_impl,
    sign_production_deepen_d4 as _sign_production_deepen_d4_impl,
)
from core.apps.evaluation.evo_compute_coverage import (  # noqa: boundary
    EVAL_THRESHOLD,
    FDE_THRESHOLD,
    coverage_from_baseline_kpi,
    coverage_ratio_from_capability_report,
    coverage_ratio_from_inventory,
    default_g2_eval_inventory_fixture,
    default_g2_fde_inventory_fixture,
    measure_eval_coverage as _measure_eval_coverage_impl,
    measure_fde_evidence_coverage as _measure_fde_evidence_coverage_impl,
    measure_eval_coverage_from_inventory as _measure_eval_coverage_from_inventory_impl,
    measure_fde_evidence_coverage_from_inventory as _measure_fde_evidence_coverage_from_inventory_impl,
    measure_eval_coverage_from_capability_report as _measure_eval_coverage_from_capability_report_impl,
)
# F2: harness evo_compute 公开名（与 _impl 同对象；禁 harness 直导 apps）
measure_eval_coverage = _measure_eval_coverage_impl
measure_fde_evidence_coverage = _measure_fde_evidence_coverage_impl
measure_eval_coverage_from_inventory = _measure_eval_coverage_from_inventory_impl
measure_fde_evidence_coverage_from_inventory = _measure_fde_evidence_coverage_from_inventory_impl
measure_eval_coverage_from_capability_report = _measure_eval_coverage_from_capability_report_impl
run_closed_loop_baseline_suite = _run_closed_loop_baseline_suite_impl
evaluate_closed_loop_baseline_gate = _evaluate_closed_loop_baseline_gate_impl
collect_production_deepen_track_closeout = _collect_production_deepen_track_closeout_impl
evaluate_production_deepen_track_closeout = _evaluate_production_deepen_track_closeout_impl
# F2: evo_compute/__init__ __getattr__ 惰性子模块（经 Facade，避免 AST 直导 apps）
from core.apps.evaluation import (  # noqa: boundary
    evo_compute_battery,
    evo_compute_deepen_signoff,
    evo_compute_drill,
    evo_compute_exit_readiness,
    evo_compute_holdout,
    evo_compute_holdout_dataset,
    evo_compute_negatives_suite,
    evo_compute_regression,
    evo_compute_suite,
)
from core.apps.evaluation.evo_compute_regression import (  # noqa: boundary
    run_regression_gate as _run_regression_gate_impl,
    default_regression_set as _default_regression_set_impl,
    evaluate_regression_case as _evaluate_regression_case_impl,
)
from core.apps.evaluation.evo_compute_holdout_dataset import (  # noqa: boundary
    load_holdout_partition as _load_holdout_partition_impl,
    install_pilot_holdout_seeds as _install_pilot_holdout_seeds_impl,
)
from core.apps.evaluation.evo_compute_holdout import (  # noqa: boundary
    compare_holdout as _compare_holdout_impl,
    resolve_claim_eligible as _resolve_claim_eligible_impl,
)
from core.apps.evaluation.evo_compute_negatives_suite import (  # noqa: boundary
    run_evo_system_negatives_suite as _run_evo_system_negatives_suite_impl,
    evaluate_evo_system_negatives_gate as _evaluate_evo_system_negatives_gate_impl,
)
from core.apps.evaluation.evo_compute_battery import (  # noqa: boundary
    run_pilot_de_es_battery as _run_pilot_de_es_battery_impl,
)
from core.apps.evaluation.evo_compute_drill import (  # noqa: boundary
    run_human_gate_canary_rollback_drill as _run_human_gate_canary_rollback_drill_impl,
)

_ = (  # noqa: F841 — keep method names visible to method_verify facade grep
    HallucinationTracker.evaluate,
    HallucinationTracker.get_dashboard,
    HallucinationTracker.get_recent_reports,
    HallucinationTracker.evaluate_text,
    _get_hallucination_tracker_impl,
    RagEvaluator.evaluate_sample,
    SelfHealGate.evaluate,
    SelfHealGate.apply,
    SelfHealGate.get_heal_log,
    SelfHealGate.evaluate_all,
    SelfHealGate.list_pending,
    SelfHealGate.approve_fix,
    SelfHealGate.reject_fix,
    self_review,
    RAGDiagnosticsCollector.collect_quality_dashboard,
    RAGDiagnosticsCollector.collect_retention_stats,
    RAGDiagnosticsCollector.compute_overall_score,
    evaluate_gold_profile_gate,
    attach_gold_gate_to_diff,
    gate_mode,
    diagnose_rag_quality,
    log_rag_diagnosis,
    SystemHealthCalculator.compute,
    SystemHealthCalculator.recompute_on_event,
    SystemHealthCalculator.knows_its_limits,
    ConfigDriftDetector.scan_all_agents,
    ConfigDriftDetector.get_drift_summary,
    ConfigDriftDetector.detect_pattern_ossification,
    DEFAULT_POLICY,
    EvaluationPolicy,
    merge_policy,
    get_scoring_dimensions,
    get_dimension_names,
    get_dimension_weights,
    get_dimension_thresholds,
    build_default_score_schema,
    compute_overall_score,
    build_auto_eval_prompt,
    parse_json_report,
    try_parse_json,
    verify_prediction,
    build_release_scorecard,
    metrics_from_duty_summary,
    metrics_from_faithfulness_values,
    release_decision,
    release_scorecard_mode,
    scorecard_to_duty_check,
    persist_evaluation,
    EvaluatorThresholds.from_dimensions,
    compute_evidence_diff,
    evaluate_regression,
    evaluate_tag_assertions,
    evaluate_tag_assertions_with_stats,
    evaluate_coverage,
    unique_preserve_order,
    StandardsValidator,
    get_standards_validator,
    PostprocessCorrector,
    ConstraintValidator.scan_all,
    AdoptionTracker,
    AdoptionTracker.get_training_effectiveness,
    AdoptionTracker.compute_metrics,
    AdoptionTracker.get_historical,
    generate_renewal_report,
    BusinessValueTranslator,
    compute_agent_diff,
    AgentConfigDiffer.diff_versions,
    AdversarialTestSuite.run,
    AdversarialTestSuite.export_training_data,
    run_cognitive_robustness_check,
    EvalABOptimizer.ensure_tables,
    EvalABOptimizer.record_score,
    EvalABOptimizer.get_version_scores,
    EvalABOptimizer.compute_optimized_rollout,
    DriftDetector.capture_snapshot,
    DriftDetector.check_drift,
    DriftDetector.build_correction_reminder,
    DriftDetector.record_entropy,
    RoundQualitySnapshot.quality_score,
    RoundQualitySnapshot.is_significantly_worse_than,
    parse_code_to_graph,
    diff_graphs,
    SkillExporter.to_openai,
    SkillExporter.to_langchain,
    SkillExporter.to_anthropic,
    SkillExporter.export_all,
    AgentExporter.to_openai_assistant,
    AgentExporter.to_langgraph_config,
    register_novel_as_experience,
    summarize_online_samples,
    maybe_record_online_sample,
    should_sample_run,
    outcome_log_enabled,
    NLIEngine.evaluate_claims,
    collect_harness_factors,
    harness_factors_delta,
    recursion_budget,
    library_path,
    recall_library,
    summarize_library,
    format_library_overlay,
    file_paths_from_text,
    events_from_state,
    step_from_state,
    run_contrastive_step,
    COMPONENT_KINDS,
    CONTRAST_STATE_KEYS,
    SkillEvolver.scan_cross_tenant,
    SkillEvolver.submit_shared_draft,
    get_skill_evolver,
    SkillGenerator.sanitize,
    SkillGenerator.generate,
    SkillGenerator.refine,
    SkillGenerator.validate,
    SkillGenerator.register,
    SkillCurator.scan,
    SkillCurator.run_if_idle,
    SkillCurator.record_call,
    get_skill_curator,
    SkillSimulator.validate,
    PlaybookManifest.validate,
    PlaybookManifest.to_dict,
    PlaybookManifest.to_json,
    PlaybookManifest.from_dict,
    pack_playbook,
    unpack_playbook,
    ExperienceVectorCache.store,
    ExperienceVectorCache.search,
    ExperienceVectorCache.enrich_skill_draft,
    ExperienceVectorCache.stats,
    ExperienceVectorCache.evict_expired,
    get_experience_cache,
    GeneralizedRule.to_dict,
    SuccessGeneralizer.generalize,
    SuccessGeneralizer.list_rules,
    SuccessGeneralizer.list_verified_rules,
    get_success_generalizer,
    create_learn_nudge_hook,
    AgentDiagnostic.rejection_rate,
    AgentRefiner.run,
    submit_refinement_suggestion,
    apply_mature_refinements,
    FeedbackRadar.analyze,
    FeedbackRadar.analyze_all_active,
    get_feedback_radar,
    KPITracker.get_all,
    KPITracker.aggregate_daily_metrics,
    get_kpi_tracker,
    OperationStep.to_dict,
    Recording.to_dict,
    OperationRecorder.get,
    OperationRecorder.start,
    OperationRecorder.stop,
    OperationRecorder.is_recording,
    OperationRecorder.get_recording_id,
    OperationRecorder.record_step,
    OperationRecorder.get_active,
    OperationRecorder.save,
    OperationRecorder.load,
    OperationRecorder.list_recordings,
    ToolDriftDetector.start,
    ToolDriftDetector.stop,
    ToolDriftDetector.record_call,
    ToolDriftDetector.detect_drift,
    ToolDriftDetector.detect_all,
    ToolDriftDetector.adapt,
    ToolDriftDetector.flush,
    ToolDriftDetector.get_stats,
    ToolDriftDetector.get_realtime_stats,
    ToolDriftDetector.list_tools,
    get_drift_detector,
    PartnerSelector.select,
    PartnerSelector.compute_clustering,
    Proposal.to_dict,
    ProposalStore.create,
    ProposalStore.submit,
    ProposalStore.approve,
    ProposalStore.reject,
    ProposalStore.list,
    ProposalStore.get,
    ProposalStore.get_stats,
    get_proposal_store,
    NetworkNode.to_dict,
    NetworkSnapshot.to_dict,
    AgentNetwork.analyze,
    AgentNetwork.evolution_tracking,
    AgentNetwork.load_snapshots,
    DomainScore.is_active,
    SpecializationVector.to_dict,
    SpecializationVector.to_vector,
    AgentSpecialization.compute,
    AgentSpecialization.complementarity_score,
    CMMGraduation.graduate,
    get_cmm_graduation,
    LoRAAutoTrigger.on_skill_approved,
    LoRAAutoTrigger.trigger,
    LoRAAutoTrigger.get_status,
    LoRAAutoTrigger.get_stats,
    get_lora_auto_trigger,
    DistillationEngine.distill,
    DistillationEngine.get_status,
    DistillationEngine.list_jobs,
    get_distillation_engine,
    FullTrainingEngine.train_from_scratch,
    FullTrainingEngine.get_status,
    FullTrainingEngine.list_jobs,
    get_full_training_engine,
    VerifierReward.compute,
    RLOOUpdater.compute_advantages,
    RLOOUpdater.compute_policy_loss,
    RLTrainer.train,
    RLTrainer.export_rl_dataset,
    get_rl_trainer,
    TrajectoryScorer.score_batch,
    TrajectoryScorer.is_learnable,
    llm_judge_object_equiv,
    llm_judge_object_equiv_product,
    run_llm_judge_product_suite,
    evaluate_llm_judge_product_gate,
    register_gold_dataset,
    get_gold_dataset,
    evaluate_domain_gold,
    run_knowledge_gold_eval_pipeline,
    evaluate_knowledge_gold_eval_gate,
    run_knowledge_gold_eval_suite,
    publish_calibration_report,
    get_calibration_report,
    evaluate_calibration_gate,
    validate_calibration_report,
    resolve_max_confidence,
    apply_calibration_ceiling,
    compute_ece_from_samples,
    compute_ece_from_samples_product,
    run_ece_train_product_suite,
    evaluate_ece_train_product_gate,
    run_calibration_pipeline_suite,
    evaluate_calibration_pipeline_gate,
    sufficient_freeze_missing,
    default_catalog_path,
    load_conformance_catalog,
    build_conformance_pack,
    evaluate_core_ready_gate,
    evaluate_pilot_core_certification,
    evaluate_extended_ready_gate,
    evaluate_pilot_extended_certification,
    evaluate_operational_ready_gate,
    evaluate_pilot_operational_certification,
    evaluate_full_ready_gate,
    evaluate_full_certification,
    evaluate_conformance_gate,
    build_pilot_cert_readiness_pack,
    evaluate_pilot_cert_readiness_gate,
    Lv4FalsePositiveGateError,
    lv4_min_samples,
    evaluate_lv4_fp_gate,
    evaluate_lv4_false_positive_gate,
    run_lv4_false_positive_gate_suite,
    evaluate_bounded_lv4_auto_close,
    evaluate_bounded_lv4_auto_close_product,
    run_bounded_lv4_auto_close_suite,
    evaluate_bounded_lv4_auto_close_gate,
    run_bounded_lv4_auto_close_product_suite,
    evaluate_bounded_lv4_auto_close_product_gate,
    DEFAULT_SLO_TARGETS,
    DEFAULT_ATTAINMENT_MIN_SAMPLES,
    record_slo_sample,
    get_slo_snapshot,
    evaluate_slo_wiring_gate,
    evaluate_slo_attainment_window,
    evaluate_slo_alert_candidates,
    run_slo_alert_suite,
    evaluate_slo_alert_gate,
    evaluate_slo_alert_candidates_product,
    run_slo_alert_product_suite,
    evaluate_slo_alert_product_gate,
    normalize_ops_console_schema_form,
    definition_from_ops_console_schema_form,
    build_ops_console_snapshot,
    resolve_ops_console_export_root,
    export_ops_console_snapshot,
    run_ops_console_suite,
    evaluate_ops_console_gate,
    run_ops_console_export_suite,
    evaluate_ops_console_export_gate,
    build_ops_console_product_snapshot,
    get_ops_console_schema,
    save_ops_console_schema,
    export_ops_console_product,
    run_ops_console_product_suite,
    evaluate_ops_console_product_gate,
    QueryAbstainCitationsError,
    validate_abstain_citations,
    enforce_abstain_citations,
    pack_retrieve_hits_as_query_response,
    attach_list_retrieve_n21_envelope,
    query_wiki_with_abstain,
    query_kb_with_abstain,
    normalize_materials_citations,
    is_materials_trivial_bypass,
    enforce_materials_chat_output,
    enforce_materials_chat_shortcut_output,
    is_materials_cache_hit,
    enforce_materials_chat_cache_hit_output,
    pack_graphrag_result_as_query_response,
    attach_graphrag_n21_envelope,
    evaluate_query_abstain_citations_gate,
    run_query_abstain_citations_suite,
    RawFactIndexReconcileError,
    reconcile_raw_fact_index,
    evaluate_raw_fact_index_reconcile_gate,
    run_raw_fact_index_reconcile_suite,
    FactQueryAuditError,
    record_audit_snapshot,
    hotpath_audit_enabled,
    bus_hotpath_enabled,
    maybe_record_hotpath_audit,
    maybe_record_put_fact_hotpath,
    maybe_record_query_gateway_hotpath,
    maybe_record_query_facts_gateway_hotpath,
    maybe_record_query_facts_list_hotpath,
    maybe_record_materials_chat_hotpath,
    maybe_record_graphrag_hotpath,
    maybe_record_wiki_kb_hotpath,
    maybe_record_bare_list_hotpath,
    maybe_record_knowledge_retrieve_hotpath,
    maybe_record_kb_qa_hotpath,
    list_audit_snapshots,
    evaluate_fact_query_audit_gate,
    run_fact_query_audit_suite,
    evaluate_unified_audit_view_gate,
    list_unified_audit_events,
    run_unified_audit_view_suite,
    append_unified_audit_event,
    evaluate_unified_audit_bus_gate,
    list_unified_audit_bus_events,
    materialize_unified_audit_from_view,
    run_unified_audit_bus_suite,
    FactStateMachineError,
    reviewer_rbac_enabled,
    allowed_reviewer_roles,
    assert_reviewer_role,
    validate_sequence,
    list_fact_transitions,
    transition_fact_review,
    transition_fact_lifecycle,
    transition_claim_status_pure,
    transition_claim_status,
    run_claim_status_write_suite,
    evaluate_claim_status_write_gate,
    run_reviewer_rbac_suite,
    evaluate_reviewer_rbac_gate,
    evaluate_fact_state_gate,
    dump_machines,
    ConstraintLayersError,
    ConstraintAwareHitList,
    classify_layer,
    evaluate_constraint_stack,
    hotpath_constraint_enabled,
    maybe_attach_constraint_stack_hotpath,
    maybe_attach_put_fact_constraint_hotpath,
    maybe_attach_query_facts_gateway_constraint_hotpath,
    maybe_attach_materials_chat_constraint_hotpath,
    maybe_attach_graphrag_constraint_hotpath,
    maybe_attach_wiki_kb_constraint_hotpath,
    maybe_stamp_bare_list_constraint_hotpath,
    evaluate_constraint_layers_gate,
    run_constraint_layers_suite,
    DeployedRbacError,
    load_deployed_policy,
    evaluate_permission,
    evaluate_deployed_rbac_gate,
    run_deployed_rbac_suite,
    SourcePolicyError,
    register_source_policy,
    get_source_policy,
    detect_object_conflicts,
    record_conflict,
    list_open_conflicts,
    adjudicate_conflict,
    assert_publish_allowed,
    scan_and_record_conflicts,
    evaluate_source_policy_gate,
    WikiRebuildError,
    list_wiki_rebuild_pages,
    project_facts_to_wiki,
    evaluate_wiki_rebuild_gate,
    run_wiki_rebuild_suite,
    project_facts_to_wiki_product,
    list_wiki_rebuild_pages_product,
    rebuild_wiki_fts_product,
    evaluate_wiki_rebuild_product_gate,
    run_wiki_rebuild_product_suite,
    start_migration_job,
    get_migration_job,
    write_store_record,
    dual_write_record,
    reconcile_migration,
    set_read_pointer,
    record_rollback_drill,
    list_migration_events,
    authorize_migration_cutover,
    revoke_migration_cutover,
    request_write_cutover,
    attest_production_cutover_readiness,
    attest_production_cutover_readiness_product,
    run_production_attest_product_suite,
    evaluate_production_attest_product_gate,
    run_migration_cutover_auth_suite,
    evaluate_migration_cutover_auth_gate,
    _run_implementer_semantics_suite_impl,
    _evaluate_implementer_semantics_gate_impl,
    RecordSemanticsError,
    validate_record,
    validate_transition,
    scan_ledger_facts,
    _run_record_semantics_suite_impl,
    _evaluate_record_semantics_gate_impl,
    ObjectSetFilterError,
    ObjectSetRequest,
    match_filter_expr,
    _query_object_set_impl,
    _run_object_set_filter_suite_impl,
    _evaluate_object_set_filter_gate_impl,
    _evaluate_object_set_where_expr_product_impl,
    _run_object_set_where_expr_product_suite_impl,
    _evaluate_object_set_where_expr_product_gate_impl,
    ObjectTypePublishError,
    _submit_object_type_draft_impl,
    _transition_object_type_impl,
    _get_published_object_type_impl,
    _list_object_type_versions_impl,
    _assert_schema_object_types_published_impl,
    _assert_object_type_publish_role_impl,
    _bulk_transition_object_types_impl,
    _bulk_transition_object_types_product_impl,
    _run_bulk_portal_product_suite_impl,
    _evaluate_bulk_portal_product_gate_impl,
    _apply_published_seed_authority_impl,
    _apply_published_seed_authority_product_impl,
    _list_object_type_seed_catalog_impl,
    _backup_seed_authority_snapshot_impl,
    _list_seed_authority_backups_impl,
    _restore_seed_authority_snapshot_impl,
    _run_seed_replacement_suite_impl,
    _evaluate_seed_replacement_gate_impl,
    _run_seed_authority_product_suite_impl,
    _evaluate_seed_authority_product_gate_impl,
    _run_object_type_publish_suite_impl,
    _evaluate_object_type_publish_gate_impl,
    _publish_package_impl,
    _list_package_versions_impl,
    _get_package_impl,
    _validate_package_impl,
    _check_compatibility_impl,
    _check_dependency_lock_impl,
    _rollback_package_impl,
    _compute_content_hash_impl,
    _satisfies_version_constraint_impl,
    _create_scenario_impl,
    _get_scenario_impl,
    _simulate_change_impl,
    _request_merge_impl,
    _approve_merge_impl,
    _reject_merge_impl,
    ObjectClient,
    _build_sdk_surface_impl,
    _render_sdk_python_impl,
    _create_object_client_impl,
    _list_sdk_object_types_impl,
    _resolve_sdk_install_root_impl,
    _install_sdk_python_impl,
    LinkTraverseRequest,
    _traverse_links_impl,
    RebuildTaxonomyError,
    _project_facts_to_graph_impl,
    _classify_rebuild_impl,
    _validate_rebuild_receipt_impl,
    _parse_subject,
    ExtractionPipeline,
    ExtractionResult,
    PendingExtractionStore,
    EntityExtractor,
    DocumentIngestor,
    DraftYamlWriter,
    ExtractedEntity,
    ExtractedRelation,
    write_extraction_to_graph_index,
    file_bytes_to_text,
    CrossDomainResolver,
    CrossDomainCandidate,
    seed_cross_domain_config,
    ensure_unified_customer_view,
    GraphRAGRetriever,
)

from core.harness.kernel.profile import get_profile_manager  # noqa: boundary
from core.harness.knowledge.ontology_loader import load_ontology_from_yaml  # noqa: boundary
from core.harness.knowledge.domain_router import DomainRouter  # noqa: boundary
from core.harness.knowledge.seci_engine import get_seci_engine, hook_registered  # noqa: boundary
from core.harness.security.emotion_tracker import get_emotion_tracker  # noqa: boundary
from core.apps.ops.smoke import enqueue_autosmoke  # noqa: boundary — F2-6
from core.apps.evaluation.rag_evaluator import _ensure_eval_schema  # noqa: boundary

# v2.9: Additional platform→core boundary re-exports
from core.harness.coordination.kanban_engine import KanbanEngine  # noqa: boundary
# F2: ops canary/deploy/smoke → apps/ops — harness 经 CoreFacade（禁直导）
from core.apps.ops.deployment.canary import (  # noqa: boundary — F2-8
    SkillRouter,
    get_skill_router,
)
from core.apps.ops.canary.escalation import (  # noqa: boundary
    change_id_for_canary,
    change_id_for_release_candidate,
    consecutive_failures_from_reports,
    should_escalate,
)
from core.apps.ops.canary.recommendation import recommend_action  # noqa: boundary
from core.apps.ops.smoke.e2e import run_smoke_e2e  # noqa: boundary

from core.harness.utils.prompt_loader import _sync_resolve
from core.harness.utils.model_injection import best_model_for_purpose, create_selected_adapter  # v2.10
from core.harness.syscalls.llm import sys_llm_generate  # P0-A2 canonical re-export
from core.services.pii_detector import get_pii_detector
from core.harness.utils.prompt_loader import _sync_resolve
from core.harness.utils.model_injection import best_model_for_purpose, create_selected_adapter  # v2.10
from core.services.pii_detector import get_pii_detector
from core.harness.kernel.runtime import get_kernel_runtime, set_kernel_runtime, set_kernel_runtime
from core.harness.kernel.types import ExecutionRequest
from core.harness.infrastructure.approval.types import ApprovalContext, ApprovalRule, RequestStatus, RuleType
from core.harness.infrastructure.crypto.secretbox import is_configured
from core.harness.infrastructure.crypto.signature import key_id_for_public_key, generate_ed25519_key_pair, sign_skill, verify_skill_signature, generate_ed25519_key_pair, sign_skill, verify_skill_signature
from core.harness.memory.manager import get_memory_manager
from core.harness.knowledge.utils import element_source, extract_keywords, score_text
from core.harness.knowledge.db import set_knowledge_db
from core.apps.ops.smoke.autoscheduler import enqueue_autosmoke
from core.harness.execution.team_planner import (  # noqa: boundary — CoreFacade re-export
    FACTORY_MODES,
    mode_to_team_template,
    normalize_factory_mode,
    recommend_team_stages,
    team_template_to_mode,
)
from core.harness.execution.pipeline_engine import get_event_bus
from core.harness.execution.factory_profile import (  # noqa: boundary — CoreFacade re-export
    apply_factory_profile_to_stages,
    normalize_factory_profile,
    resolve_project_factory_profile,
    FACTORY_PROFILE_DEMO,
    FACTORY_PROFILE_STANDARD,
)
from core.harness.coordination.spawn_policy import (  # noqa: boundary — CoreFacade re-export
    disable_dynamic_spawn,
    is_dynamic_spawn_disabled,
    should_skip_dynamic_spawn,
)
from core.harness.execution.pipeline_stage import (  # noqa: boundary — CoreFacade re-export
    record_stage_tokens,
    tokens_from_llm_response,
)
from core.harness.execution.stage_handoff import (  # noqa: boundary — CoreFacade re-export
    HANDOFF_FIELDS,
    apply_gate_failure,
    attach_handoff,
    build_stage_handoff,
    empty_handoff,
    extract_structured_fields,
    format_handoff_regenerate_feedback,
    format_structured_artifact_block,
    gate_check,
    is_schema_gate_pause,
    normalize_handoff,
    schema_is_active,
    try_resume_schema_gate,
    write_stage_handoff,
)
from core.harness.utils.output_style import (  # noqa: boundary — CoreFacade re-export
    STYLE_ADHD,
    STYLE_DEFAULT,
    STYLE_VERSION,
    apply_project_style_meta,
    assign_output_style_experiment,
    build_style_overlay,
    compare_output_style_arms,
    estimate_reply_tokens,
    infer_followups,
    inject_output_style,
    load_adhd_skill_text,
    query_output_style_events,
    record_output_style_event,
    resolve_output_style,
    skill_body_hash,
    whitelist_overrides,
)
from core.harness.utils.team_culture import (  # noqa: boundary — CoreFacade re-export
    CULTURE_MAX_TOKENS,
    CULTURE_VERSION,
    apply_project_culture_meta,
    build_culture_overlay,
    compose_prose_overlays,
    culture_body_hash,
    inject_team_culture,
    load_culture_text,
    resolve_culture_enabled,
    truncate_culture_body,
)
from core.harness.utils.coding_intensity import (  # noqa: boundary — CoreFacade re-export
    CODING_INTENSITIES,
    build_coding_policy_block,
    default_intensity_for_factory_mode,
    intensity_to_policy_profile,
    is_strict_coding_profile,
    normalize_coding_intensity,
    ponytail_overlay_for_intensity,
    resolve_coding_intensity,
    resolve_ponytail_mode,
)
from core.harness.utils.writing_profile import (  # noqa: boundary — CoreFacade re-export
    PROFILE_CONCISE,
    PROFILE_OFF,
    PROFILE_VERSION,
    apply_concise_prose,
    apply_error_message,
    apply_handoff_fields,
    apply_project_writing_meta,
    build_writing_overlay,
    resolve_writing_profile,
)
from core.harness.meta.harness_placement import (  # noqa: boundary — CoreFacade re-export
    apply_harness_intent_to_architecture,
    attach_harness_change,
    attach_harness_change_warn,
    harness_change_hard_enabled,
    normalize_harness_intent,
    soft_recommend_architecture_mode,
    validate_harness_change,
    validate_harness_changes,
)
from core.harness.meta.skill_pack_v1 import (  # noqa: boundary — CoreFacade re-export
    build_release_input_from_pack_result,
    load_skill_pack,
    run_skill_verification_pack,
)
from core.harness.meta.architecture_experiment_s1 import (  # noqa: boundary — CoreFacade re-export
    build_release_input_selection_from_s1,
    load_architecture_experiment,
    run_architecture_experiment_s1,
)
from core.harness.meta.contract_gates_v2 import (  # noqa: boundary — CoreFacade re-export
    build_release_input_from_v2,
    run_contract_robustness_v2,
)
from core.apps.eval.service.release_input import (  # noqa: boundary — CoreFacade re-export
    run_pack_and_normalize_release_input,
    run_s1_and_normalize_release_input,
    run_v2_and_normalize_release_input,
)
from core.harness.execution.run_structure_diagram import (  # noqa: boundary — CoreFacade re-export
    STATE_STRUCTURE_KEY,
    build_run_structure_diagram,
    stages_to_mermaid,
    write_structure_diagram,
)
from core.harness.execution.run_evidence_page import (  # noqa: boundary — CoreFacade re-export
    STATE_EVIDENCE_KEY,
    STATE_EVIDENCE_METRICS_KEY,
    build_run_evidence_page,
    collect_evidence_data,
    empty_evidence_metrics,
    is_evidence_expired,
    merge_evidence_metrics,
    render_evidence_html,
    resolve_ttl_hours,
    verification_success,
    write_evidence_page,
)
from core.harness.execution.factory_bloat_metrics import (  # noqa: boundary — CoreFacade re-export
    BASELINE_PROJECT_KEY,
    STATE_BLOAT_KEY,
    compare_bloat,
    compute_bloat_from_state,
    write_bloat_metrics,
)
from core.harness.execution.stage_outcome_samples import (  # noqa: boundary — CoreFacade re-export
    query_stage_outcome_samples,
    record_stage_outcome_sample,
    summarize_stage_outcome_samples,
)
from core.harness.team.harness import (  # noqa: boundary — CoreFacade re-export
    configure_team_harness,
    is_autosync_enabled,
    load_team_harness_schema,
    materialize_team_harness_schema,
    maybe_autosync_team_harness,
    pull_team_harness,
    push_team_harness,
    render_mr_template,
    restore_team_backup,
    team_is_dirty,
)
from core.harness.team.sources import (  # noqa: boundary — CoreFacade re-export
    apply_configured_sources,
    configure_sources,
    list_source_namespaces,
    merge_source_tree,
    namespaced_skill_candidates,
)
from core.harness.team.teamai_seed_export import (  # noqa: boundary — CoreFacade re-export
    export_teamai_seed,
)
from core.harness.feedback_loops.local import (  # noqa: boundary — CoreFacade re-export
    FeedbackLevel,
    FeedbackType,
    get_local_feedback,
)
from core.harness.team.factory_seeds import (  # noqa: boundary — CoreFacade re-export
    apply_team_factory_seeds,
    coding_closed_loop_runtime_gaps,
    resolve_factory_sanitize_file,
    resolve_team_yaml_candidates,
    rollback_team_factory_seeds,
    sync_coding_closed_loop_team_seeds,
)
from core.management.agent_seed_sync import (  # noqa: boundary — CoreFacade re-export
    install_workspace_agent_seed,
    materialize_workspace_agent_seeds,
)
from core.harness.team.friction import (  # noqa: boundary — CoreFacade re-export
    attach_friction_cta,
    clear_friction_cta,
    confirm_friction_share,
    list_local_learnings,
    note_regenerate,
    record_friction_event,
    record_schema_gate_friction,
)
from core.harness.utils.team_skill_subscription import (  # noqa: boundary — CoreFacade re-export
    apply_stage_skill_subscription,
    filter_skills_by_subscription,
    resolve_subscription_policy,
)
from core.harness.team.digest import (  # noqa: boundary — CoreFacade re-export
    build_team_digest,
    record_digest_view,
)
from core.services.config_registry_store import ConfigRegistryKey, get_config_registry_store


# ── Stubs for platform imports where definition has not yet been created ──
# These are imported by platform but the core implementation hasn't been wired yet.

def cancel_pipeline(run_id: str) -> Any:
    """Cancel a running pipeline by appending a cancel_requested event.

    Args:
        run_id: 运行 ID。
    """
    import logging
    logger = logging.getLogger(__name__)
    try:
        from core.harness.execution.pipeline_engine import get_event_bus
        from core.services.execution_store import get_execution_store
        
        store = get_execution_store()
        if store:
            import asyncio
            
            async def _cancel():
                try:
                    await store.append_run_event(
                        run_id=str(run_id),
                        event_type="cancel_requested",
                        node_id="",
                        state_json="{}",
                        elapsed=0.0,
                        output="",
                    )
                    await store.cancel_queued_run(run_id=str(run_id))
                except Exception as e:
                    logger.warning("cancel_pipeline: store operation failed: %s", e)
            
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                        future = executor.submit(asyncio.run, _cancel())
                        future.result(timeout=5)
                else:
                    asyncio.run(_cancel())
            except RuntimeError:
                asyncio.run(_cancel())
        
        # Publish event for observability
        try:
            bus = get_event_bus()
            bus.publish("pipeline_cancelled", {"run_id": str(run_id)})
        except Exception:
            logger.debug("EventBus.publish failed for pipeline_cancelled", exc_info=True)

        # 为什么：默认路径 — cancel 须进 Session 事件面，避免只写 execution_store
        try:
            from core.harness.execution.pipeline_run_store import get_pipeline_run_store
            from core.harness.execution.session_events import emit_session_event

            pr = get_pipeline_run_store().get_run(str(run_id)) or {}
            sid = str(pr.get("project_id") or "")
            emit_session_event(
                session_id=sid,
                run_id=str(run_id),
                event_type="pipeline_cancelled",
                payload={
                    "action": "cancel_requested",
                    "source": "cancel_pipeline",
                },
            )
        except Exception:
            logger.debug(
                "emit_session_event for cancel_pipeline skipped",
                exc_info=True,
            )

        logger.info("cancel_pipeline: cancel_requested for run_id=%s", run_id)
        return {"ok": True, "run_id": run_id, "status": "cancelled"}
    except Exception as e:
        logger.warning("cancel_pipeline: failed to cancel run_id=%s: %s", run_id, e)
        return {"ok": False, "run_id": run_id, "status": "error", "error": str(e)}


def start_stdio_kernel() -> Any:
    """Start the stdio JSON-RPC persistent kernel (P0-a, 对标 Codex app-server).

    外部程序/CI/SRE 面板 spawn `python -m core.acp.stdio_server` 即可通过
    stdin/stdout JSONL 驱动 Thread（thread/start|resume|approve|reject|
    rollback|cancel + item.event 流式）。本函数返回 kernel 实例供进程内
    使用/测试（server 启动时若 AIPLAT_STDIO_KERNEL=1 则后台启动）。
    """
    from core.acp.stdio_server import StdioKernel

    return StdioKernel()


async def import_claude_memories(
    base_path: str = "",
    max_sessions: int = 50,
) -> Dict[str, Any]:
    """导入 Claude Code 会话 JSONL → MemoryManager（P0-b，对标 Codex external_agent_config_migration）。

    Args:
        base_path: base_path 参数。
        max_sessions: max_sessions 参数。
    """
    from core.harness.memory.import_claude_sessions import import_claude_sessions
    from core.harness.memory.manager import MemoryManager

    mm = MemoryManager()
    return await import_claude_sessions(
        memory_manager=mm,
        base_path=base_path or None,
        max_sessions=max_sessions,
    )


def recall_team_brain(query: str = "", limit: int = 8) -> list:
    """Team Brain Auto-Recall — 聚合 TaskSkill / shared_memory / promoted experience。

    Args:
        query: 查询。
        limit: 返回条数上限。
    """
    from core.harness.memory.team_brain import recall_team_solutions

    return [it.to_dict() for it in recall_team_solutions(query or "", limit=int(limit or 8))]


def team_brain_status() -> Dict[str, Any]:
    """Team Brain 统计（by_kind / paths）。"""
    from core.harness.memory.team_brain import team_brain_status as _status

    return _status()


def org_harness_status(
    *,
    run_id: str = "",
    recent_limit: int = 10,
    tenant_id: str = "",
) -> Dict[str, Any]:
    """组织 harness 暗账本：HITL 串行 / 审批 + 黄金集回归 / P0 漏检 + duty_board。

    Args:
        run_id: 运行 ID。
        recent_limit: recent_limit 参数。
        tenant_id: 租户 ID。
    """
    from core.harness.meta.org_harness_metrics import org_harness_status as _status

    return _status(
        run_id=run_id or "",
        recent_limit=int(recent_limit or 10),
        tenant_id=tenant_id or "",
    )


def build_duty_board(
    payload: Optional[Dict[str, Any]] = None,
    *,
    adoption: Optional[Dict[str, Any]] = None,
    thresholds: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Governance 值班板裁决（go/watch/block/unavailable；禁止假成功率）。

    Args:
        payload: 载荷 dict。
        adoption: adoption 参数。
        thresholds: thresholds 参数。
    """
    from core.harness.meta.org_harness_metrics import build_duty_board as _board

    return _board(payload, adoption=adoption, thresholds=thresholds)


def load_duty_board_thresholds(
    *,
    override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Duty-board YAML bands（override / AIPLAT_DUTY_BOARD_CONFIG / AIPLAT_HOME / seed）。

    Args:
        override: override 参数。
    """
    from core.harness.meta.org_harness_metrics import load_duty_board_thresholds as _load

    thr, source = _load(override=override)
    return {"thresholds": thr, "source": source}


def load_duty_board_playbook(
    *,
    override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Duty-officer playbook（go/watch/block/unavailable 固定动作列表）。

    Args:
        override: override 参数。
    """
    from core.harness.meta.org_harness_metrics import load_duty_board_playbook as _load

    playbook, source = _load(override=override)
    return {"playbook": playbook, "source": source}


def collect_merge_gates_posture() -> Dict[str, Any]:
    """合入闸门姿态（mode/block_after/豁免负债账）— 豁免必须可见，禁止静默后门。"""
    from core.harness.meta.org_harness_metrics import collect_merge_gates_posture as _collect

    return _collect()


def collect_p0g_switch_posture() -> Dict[str, Any]:
    """P0-G §2.4 生产开关姿态（值班板）；不发明生产实值，只暴露本机有效配置。

    Returns:
        severity / switches / drift_fail_open_in_prodish / reasons。
    """
    from core.harness.meta.org_harness_metrics import collect_p0g_switch_posture as _collect

    return _collect()


def assess_exemption_debt(
    config: Optional[Dict[str, Any]] = None,
    *,
    now: Any = None,
) -> Dict[str, Any]:
    """豁免即负债：owner+上限+到期未复审→block（合入闸门 / 值班板共用）。

    Args:
        config: config 参数。
        now: now 参数。
    """
    from core.harness.meta.physical_merge_gates import (
        assess_exemption_debt as _assess,
        load_physical_gates_config,
    )

    cfg = config
    if cfg is None:
        cfg, _src = load_physical_gates_config()
    return _assess(cfg, now=now)


def assess_gate_meta(
    *,
    thresholds: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """门禁元评估：窗口内 block/豁免/SKIP/申诉率 → go|watch|block（不发明低样本率）。

    Args:
        thresholds: thresholds 参数。
    """
    from core.harness.meta.gate_meta_eval import assess_gate_meta as _assess

    return _assess(thresholds=thresholds)


def assess_repo_health(
    *,
    thresholds: Optional[Dict[str, Any]] = None,
    run_scan: bool = False,
    persist: bool = False,
) -> Dict[str, Any]:
    """合入后/周度仓库健康：全树 LOC/god/fanout/deps JSONL → go|watch|block|unavailable。

    Args:
        thresholds: thresholds 参数。
        run_scan: run_scan 参数。
        persist: persist 参数。
    """
    from core.harness.meta.repo_health_scan import assess_repo_health as _assess

    return _assess(thresholds=thresholds, run_scan=run_scan, persist=persist)


def scan_repo_health(
    *,
    persist: bool = True,
) -> Dict[str, Any]:
    """执行一次全树健康扫描（可选写入 org/repo_health JSONL）。

    Args:
        persist: persist 参数。
    """
    from core.harness.meta.repo_health_scan import (
        append_health_snapshot,
        assess_repo_health as _assess,
        scan_repo_health as _scan,
    )

    metrics = _scan()
    persisted = append_health_snapshot(metrics) if persist else None
    out = _assess()
    out["scan"] = {
        "py_files": metrics.get("py_files"),
        "py_loc": metrics.get("py_loc"),
        "god_files": metrics.get("god_files"),
        "high_fanout_files": metrics.get("high_fanout_files"),
        "dep_entries": metrics.get("dep_entries"),
    }
    out["persisted"] = persisted
    return out


def workspace_agent_needs_coding_defaults(
    *,
    agent_cfg: Optional[Dict[str, Any]] = None,
    agent_meta: Optional[Dict[str, Any]] = None,
    skills: Optional[List[Any]] = None,
) -> bool:
    """Workspace Execute 是否应注入编码闭环默认（配置/技能信号，禁 agent_id）。

    Args:
        agent_cfg: agent_cfg 参数。
        agent_meta: agent_meta 参数。
        skills: skills 参数。
    """
    from core.schemas_builder import workspace_agent_needs_coding_defaults as _needs

    return _needs(agent_cfg=agent_cfg, agent_meta=agent_meta, skills=skills)


def inject_workspace_coding_defaults(
    state: Dict[str, Any],
    *,
    agent_cfg: Optional[Dict[str, Any]] = None,
    agent_meta: Optional[Dict[str, Any]] = None,
    skills: Optional[List[Any]] = None,
) -> List[str]:
    """升级 Workspace Execute state 至与工厂 uses_file_output 相同的编码闭环。

    Args:
        state: state 参数。
        agent_cfg: agent_cfg 参数。
        agent_meta: agent_meta 参数。
        skills: skills 参数。
    """
    from core.schemas_builder import inject_workspace_coding_defaults as _inject

    return _inject(state, agent_cfg=agent_cfg, agent_meta=agent_meta, skills=skills)


def apply_template_stage_overlay(
    dest: Any, src: Any, *, only_missing: bool = False
) -> Any:
    """工厂 recommend_team：把团队模板 YAML 的 coding 闭环字段拷到计划阶段。

    Args:
        dest: dest 参数。
        src: src 参数。
        only_missing: only_missing 参数。
    """
    from core.schemas_builder import apply_template_stage_overlay as _apply

    return _apply(dest, src, only_missing=only_missing)


def backfill_stage_from_team_templates(stage: Any) -> Any:
    """resume 无 config_json 时按 agent_id 从团队模板回填闭环字段。

    Args:
        stage: stage 参数。
    """
    from core.schemas_builder import backfill_stage_from_team_templates as _backfill

    return _backfill(stage)


def extract_stage_persist_config(raw: Any) -> Dict[str, Any]:
    """流水线启动时写入 pipeline_stages.config_json 的闭环字段快照。

    Args:
        raw: raw 参数。
    """
    from core.schemas_builder import extract_stage_persist_config as _extract

    return _extract(raw)


def pipeline_stage_from_store_row(sr: Any) -> Any:
    """resume：从 store 行（含 config_json）重建 PipelineStageConfig。

    Args:
        sr: sr 参数。
    """
    from core.schemas_builder import pipeline_stage_from_store_row as _from_row

    return _from_row(sr)


def coerce_execution_type(
    raw: str,
    *,
    skill_name: str = "",
) -> tuple:
    """Normalize SKILL execution_type; default fail-closed rejects unknown (no silent LLM).

    Args:
        raw: raw 参数。
        skill_name: skill_name 参数。
    """
    from core.harness.registry.execution_type_policy import coerce_execution_type as _coerce

    return _coerce(raw, skill_name=skill_name)


def execution_type_fail_closed() -> bool:
    """Whether unknown execution_type must hard-fail (default closed; SOFT_DEV / authorized FAIL_OPEN open)."""
    from core.harness.registry.execution_type_policy import execution_type_fail_closed as _fc

    return _fc()


def fail_open_governance_status() -> dict:
    """E5: FAIL_OPEN reason/by/until/expiry status (authorized only when complete + not expired)."""
    from core.harness.registry.execution_type_policy import fail_open_governance_status as _st

    return _st()


def known_execution_types() -> frozenset:
    """Canonical execution_type set for CI / lint."""
    from core.harness.registry.execution_type_policy import known_execution_types as _k

    return _k()


def record_gate_run(
    *,
    physical: Optional[Dict[str, Any]] = None,
    testability: Optional[Dict[str, Any]] = None,
    exit_blocked: bool = False,
    source: str = "check",
    staged: bool = False,
) -> Optional[str]:
    """记录一次合入闸门检查结果（gate_meta JSONL；AIPLAT_GATE_META_PERSIST=0 可关）。

    Args:
        physical: physical 参数。
        testability: testability 参数。
        exit_blocked: exit_blocked 参数。
        source: source 参数。
        staged: staged 参数。
    """
    from core.harness.meta.gate_meta_eval import record_gate_run as _rec

    return _rec(
        physical=physical,
        testability=testability,
        exit_blocked=exit_blocked,
        source=source,
        staged=staged,
    )


def record_gate_skip(
    *,
    env: str = "SKIP_PHYSICAL_GATES",
    gate: str = "physical",
    source: str = "api",
    note: str = "",
) -> Optional[str]:
    """记录 SKIP_* 绕过（值班板 skip_rate；禁止静默）。

    Args:
        env: env 参数。
        gate: gate 参数。
        source: source 参数。
        note: note 参数。
    """
    from core.harness.meta.gate_meta_eval import record_gate_skip as _rec

    return _rec(env=env, gate=gate, source=source, note=note)


def record_gate_appeal(
    *,
    code: str,
    owner: str,
    note: str = "",
    gate: str = "physical",
    source: str = "api",
) -> Optional[str]:
    """记录误杀/假阳性申诉（值班板 appeal_rate → 调参）。

    Args:
        code: code 参数。
        owner: owner 参数。
        note: note 参数。
        gate: gate 参数。
        source: source 参数。
    """
    from core.harness.meta.gate_meta_eval import record_gate_appeal as _rec

    return _rec(code=code, owner=owner, note=note, gate=gate, source=source)


def load_adoption_snapshot() -> Dict[str, Any]:
    """Duty board HITL/Howl snapshot（缺失则为空；不发明成功率）。"""
    from core.harness.meta.org_harness_metrics import load_adoption_snapshot as _snap

    return _snap()


def evaluate_physical_merge_gates(
    *,
    name_status: str = "",
    numstat: str = "",
    unified_diff: str = "",
    profile_name: str = "",
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Merge-time inflation + shape gates（非运行时入口校验；见 physical_merge_gates）。

    Args:
        name_status: name_status 参数。
        numstat: numstat 参数。
        unified_diff: unified_diff 参数。
        profile_name: profile_name 参数。
        config: config 参数。
    """
    from core.harness.meta.physical_merge_gates import DiffStats, evaluate_diff as _eval

    report = _eval(
        name_status=name_status or "",
        numstat=numstat or "",
        unified_diff=unified_diff or "",
        profile_name=profile_name or "",
        config=config,
    )
    # Canonical type re-export for DiffStats (wiring + platform consumers).
    if report.stats is not None and not isinstance(report.stats, DiffStats):
        raise TypeError("physical_merge_gates.stats must be DiffStats")
    return report.to_dict()


def evaluate_testability_gate(
    *,
    files: Optional[Dict[str, str]] = None,
    snippets: Optional[Dict[str, str]] = None,
    workspace_root: str = "",
    mode: str = "",
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """P1 testability gate — handlers need pure unit tests (not integration-only).

    Args:
        files: files 参数。
        snippets: snippets 参数。
        workspace_root: workspace_root 参数。
        mode: mode 参数。
        config: config 参数。
    """
    from pathlib import Path

    from core.harness.meta.testability_gate import (
        evaluate_diff_snippets,
        evaluate_files,
    )

    if snippets is not None:
        root = Path(workspace_root) if str(workspace_root or "").strip() else None
        return evaluate_diff_snippets(
            snippets,
            config=config,
            mode_override=mode or "",
            workspace_root=root,
        ).to_dict()
    return evaluate_files(
        files or {},
        config=config,
        mode_override=mode or "",
    ).to_dict()


def validate_evidence_envelope(
    raw: Optional[Dict[str, Any]] = None,
    *,
    demote: bool = True,
    mode: str = "",
) -> Dict[str, Any]:
    """Evidence Envelope validate — demote/reject/strict; no fake confirmed.

    Args:
        raw: raw 参数。
        demote: demote 参数。
        mode: mode 参数。
    """
    from core.harness.meta.evidence_envelope import EnvelopeValidation, validate_envelope

    result = validate_envelope(raw, demote=demote, mode=mode or "")
    if not isinstance(result, EnvelopeValidation):
        raise TypeError("validate_envelope must return EnvelopeValidation")
    return result.to_dict()


def attach_evidence_envelopes(
    issues: Optional[list] = None,
    *,
    run_id: str = "",
    reject_fake: bool = True,
) -> Dict[str, Any]:
    """Attach validated envelopes; reject illegal confirmed/block claims by default.

    Args:
        issues: issues 参数。
        run_id: 运行 ID。
        reject_fake: reject_fake 参数。
    """
    from core.harness.meta.evidence_envelope import (
        attach_envelopes_to_issues,
        check_issues_envelope_integrity,
        summarize_envelopes,
    )

    attached = attach_envelopes_to_issues(
        list(issues or []),
        run_id=run_id or "",
        reject_fake=bool(reject_fake),
    )
    summary = summarize_envelopes(attached)
    return {
        "issues": attached,
        "summary": summary,
        "integrity": check_issues_envelope_integrity(attached),
    }


def assert_evidence_envelope_integrity(
    raw: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Hard gate: illegal confirmed/block ⇒ ok=False (safe demoted envelope still returned).

    Args:
        raw: raw 参数。
    """
    from core.harness.meta.evidence_envelope import (
        EnvelopeValidation,
        assert_envelope_integrity,
    )

    result = assert_envelope_integrity(raw)
    if not isinstance(result, EnvelopeValidation):
        raise TypeError("assert_envelope_integrity must return EnvelopeValidation")
    return result.to_dict()


def allow_evidence_release_block(
    envelope: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Whether a finding alone may block release (derived/speculative → no).

    Args:
        envelope: envelope 参数。
    """
    from core.harness.meta.evidence_envelope import allow_release_block

    ok, reason = allow_release_block(envelope or {})
    return {"allow": bool(ok), "reason": reason}


def fold_findings_for_duty(
    findings: Optional[list] = None,
    *,
    run_id: str = "",
) -> Dict[str, Any]:
    """Duty-board fold: attach envelopes; derived/speculative → watch, not sole block.

    Args:
        findings: findings 参数。
        run_id: 运行 ID。
    """
    from core.harness.meta.evidence_envelope import fold_findings_for_duty as _fold

    return dict(_fold(findings or [], run_id=run_id or ""))


def publish_team_brain_manual(
    title: str,
    summary: str,
    *,
    source_agent: str = "",
    keywords: Optional[list] = None,
) -> Dict[str, Any]:
    """登记人工团队解法 → shared_memory（供跨 Agent 召回）。

    Args:
        title: title 参数。
        summary: summary 参数。
        source_agent: source_agent 参数。
        keywords: keywords 参数。
    """
    from core.harness.memory.team_brain import publish_manual_solution

    return publish_manual_solution(
        title=title,
        summary=summary,
        source_agent=source_agent,
        keywords=keywords,
    )


def ingest_ide_capture(
    prompt: str,
    result: str = "",
    *,
    tools: Optional[list] = None,
    success: bool = True,
    tags: Optional[list] = None,
    source: str = "ide",
    session_id: str = "",
    write_wiki: bool = False,
) -> Dict[str, Any]:
    """IDE/Cursor/CC 旁路捕获 → Team Brain（可选 Session Wiki）。不新建平行库。

    Args:
        prompt: prompt 参数。
        result: result 参数。
        tools: tools 参数。
        success: success 参数。
        tags: tags 参数。
        source: source 参数。
        session_id: 会话 ID。
        write_wiki: write_wiki 参数。
    """
    from core.harness.memory.ide_capture import ingest_ide_capture as _ingest

    return _ingest(
        prompt,
        result,
        tools=tools,
        success=success,
        tags=tags,
        source=source,
        session_id=session_id,
        write_wiki=write_wiki,
    )


def query_session_archive(
    query: str,
    *,
    limit: int = 3,
    session_id: str = "",
    tenant_id: str = DomainRouter.default_tenant(),
) -> Dict[str, Any]:
    """Past compacted turns. Not pinned facts — caller asks, we search.

    Args:
        query: 查询。
        limit: 返回条数上限。
        session_id: 会话 ID。
        tenant_id: 租户 ID。
    """
    from core.harness.memory.file_store import session_archive_query

    return session_archive_query(
        query,
        limit=limit,
        session_id=session_id,
        tenant_id=tenant_id or DomainRouter.default_tenant(),
    )


def sticky_memory_slice(
    max_chars: Optional[int] = None, *, tenant_id: str = DomainRouter.default_tenant()
) -> Dict[str, Any]:
    """User profile + pinned MEMORY.md for Pi session start. Shared char budget.

    Args:
        max_chars: max_chars 参数。
        tenant_id: 租户 ID。
    """
    from core.harness.memory.profile_builder import compose_sticky_memory

    return compose_sticky_memory(max_chars, tenant_id=tenant_id)


def seal_answer_with_receipts(text: str, context: Optional[Dict[str, Any]] = None):
    """Platform completion-receipt bind (fix/path claims). Re-export for apps.

    Args:
        text: text 参数。
        context: context 参数。
    """
    from core.harness.execution.execution_seal import seal_answer_with_receipts as _fn

    return _fn(text, context)


def check_done_verify(context: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """DONE verify ring with coding/review fail-closed on exceptions.

    Args:
        context: context 参数。
    """
    from core.harness.execution.execution_seal import check_done_verify as _fn

    return _fn(context)


def coding_deliverable_veto(
    context: Optional[Dict[str, Any]] = None,
    *,
    bound_skill_ids: Optional[List[Any]] = None,
    skills: Any = None,
) -> Optional[str]:
    """Coding thin-stub / missing follow-up veto before DONE.

    Args:
        context: context 参数。
        bound_skill_ids: bound_skill_ids 参数。
        skills: skills 参数。
    """
    from core.harness.execution.execution_seal import coding_deliverable_veto as _fn

    return _fn(context, bound_skill_ids=bound_skill_ids, skills=skills)


def seal_before_finish(
    context: Optional[Dict[str, Any]] = None,
    *,
    bound_skill_ids: Optional[List[Any]] = None,
    skills: Any = None,
    bind_receipts: bool = True,
):
    """Receipt bind + coding veto + done_verify. Returns ``(seal_status, block_reason)``.

    Args:
        context: context 参数。
        bound_skill_ids: bound_skill_ids 参数。
        skills: skills 参数。
        bind_receipts: bind_receipts 参数。
    """
    from core.harness.execution.execution_seal import seal_before_finish as _fn

    return _fn(
        context,
        bound_skill_ids=bound_skill_ids,
        skills=skills,
        bind_receipts=bind_receipts,
    )


def upsert_pinned_memory(
    content: str,
    *,
    key: str = "preference",
    source: str = "agent",
    old_text: str = "",
    tenant_id: str = DomainRouter.default_tenant(),
) -> Dict[str, Any]:
    """Write or replace a durable pinned fact. Budget-full same-key merges automatically.

    Args:
        content: content 参数。
        key: key 参数。
        source: source 参数。
        old_text: old_text 参数。
        tenant_id: 租户 ID。
    """
    from core.harness.memory.file_store import (
        memory_char_budget,
        replace_memory_entry,
        write_memory,
    )

    tid = (tenant_id or DomainRouter.default_tenant()).strip() or DomainRouter.default_tenant()
    body = (content or "").strip()
    needle = (old_text or "").strip()
    if needle:
        ok = replace_memory_entry(
            needle, body, key=key, source=source, tenant_id=tid
        )
        return {
            "ok": ok,
            "action": "replace",
            "key": key,
            "budget": memory_char_budget(),
            "tenant_id": tid,
        }
    ok = write_memory(body, key=key, source=source, tenant_id=tid)
    return {
        "ok": ok,
        "action": "write",
        "key": key,
        "budget": memory_char_budget(),
        "tenant_id": tid,
    }


def write_session_wiki(
    title: str,
    summary: str,
    *,
    session_id: str = "",
    tags: Optional[list] = None,
    source: str = "session",
) -> Dict[str, Any]:
    """编码会话收尾短页 → wiki_engine（draft topics）。

    Args:
        title: title 参数。
        summary: summary 参数。
        session_id: 会话 ID。
        tags: tags 参数。
        source: source 参数。
    """
    from core.harness.memory.session_wiki import write_session_wiki_page

    return write_session_wiki_page(
        title=title,
        summary=summary,
        session_id=session_id,
        tags=tags,
        source=source,
    )


async def run_code_review_gold_eval(
    *,
    profile: str = "balanced",
    gold_dir: Optional[str] = None,
    case_ids: Optional[list] = None,
    match_only: bool = False,
    limit: int = 0,
    tenant_id: str = "",
    persist: bool = True,
    record_novel: bool = False,
) -> Dict[str, Any]:
    """ReviewBench 风格：租户黄金 PR × autoreview → Precision/Recall/P0 召回。

    Args:
        profile: 评测 profile。
        gold_dir: 黄金集目录。
        case_ids: case_ids 参数。
        match_only: match_only 参数。
        limit: 返回条数上限。
        tenant_id: 租户 ID。
        persist: persist 参数。
        record_novel: record_novel 参数。
    """
    from core.apps.evaluation.code_review_gold import run_code_review_gold_eval as _run

    return await _run(
        profile=profile,
        gold_dir=gold_dir,
        case_ids=case_ids,
        match_only=match_only,
        limit=limit,
        tenant_id=tenant_id,
        persist=persist,
        record_novel=record_novel,
    )


def run_xiaozhu_answer_gold_eval(
    *,
    gold_dir: Optional[str] = None,
    case_ids: Optional[list] = None,
    limit: int = 0,
    tenant_id: str = "",
    persist: bool = True,
) -> Dict[str, Any]:
    """小朱答法金标：问句+pageData(+近轮) → 必含/禁含（无 LLM）。

    Args:
        gold_dir: 金标目录。
        case_ids: 过滤题 id。
        limit: 最多评几题；0=全部。
        tenant_id: 租户 ID。
        persist: 是否写 JSONL。
    """
    from core.apps.evaluation.xiaozhu_answer_gold import (
        run_xiaozhu_answer_gold_eval as _run,
    )

    return _run(
        gold_dir=gold_dir,
        case_ids=case_ids,
        limit=limit,
        tenant_id=tenant_id,
        persist=persist,
    )


def list_xiaozhu_answer_gold_reports(*, tenant_id: str = "", limit: int = 20) -> list:
    """列出小朱答法金标报告。

    Args:
        tenant_id: 租户 ID。
        limit: 条数上限。
    """
    from core.apps.evaluation.xiaozhu_answer_gold import list_eval_reports

    return list_eval_reports(tenant_id=tenant_id, limit=limit)


# ── EVAL_V1 E2 EvalStore ──────────────────────────────────


def eval_store_health(*, tenant_id: str = "") -> Dict[str, Any]:
    """eval_store_health。

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).health()


def eval_store_list_sets(*, tenant_id: str = "", limit: int = 100) -> list:
    """eval_store_list_sets。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).list_sets(limit=limit)


def eval_store_get_set(set_id: str, *, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """eval_store_get_set。

    Args:
        set_id: set 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).get_set(set_id)


def eval_store_create_set(
    *,
    name: str,
    version: str = "0",
    split: str = "dev",
    meta: Optional[Dict[str, Any]] = None,
    set_id: Optional[str] = None,
    tenant_id: str = "",
) -> Dict[str, Any]:
    """eval_store_create_set。

    Args:
        name: name 参数。
        version: version 参数。
        split: split 参数。
        meta: meta 参数。
        set_id: set 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).create_set(
        name=name, version=version, split=split, meta=meta, set_id=set_id
    )


def eval_store_list_tasks(*, set_id: str = "", tenant_id: str = "", limit: int = 500) -> list:
    """eval_store_list_tasks。

    Args:
        set_id: set 标识。
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).list_tasks(set_id=set_id, limit=limit)


def eval_store_create_task(
    *,
    set_id: str,
    input_data: Optional[Dict[str, Any]] = None,
    expected: Optional[Dict[str, Any]] = None,
    rubric: Optional[Dict[str, Any]] = None,
    tags: Optional[list] = None,
    hard_negative: bool = False,
    source: str = "",
    task_id: Optional[str] = None,
    tenant_id: str = "",
) -> Dict[str, Any]:
    """eval_store_create_task。

    Args:
        set_id: set 标识。
        input_data: input_data 参数。
        expected: expected 参数。
        rubric: rubric 参数。
        tags: tags 参数。
        hard_negative: hard_negative 参数。
        source: source 参数。
        task_id: task 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).create_task(
        set_id=set_id,
        input_data=input_data,
        expected=expected,
        rubric=rubric,
        tags=tags,
        hard_negative=hard_negative,
        source=source,
        task_id=task_id,
    )


def eval_store_import_code_review_gold(
    *,
    gold_dir: Optional[str] = None,
    tenant_id: str = "",
    set_name: str = "code-review-gold",
    set_version: str = "v0-seed",
) -> Dict[str, Any]:
    """eval_store_import_code_review_gold。

    Args:
        gold_dir: 黄金集目录。
        tenant_id: 租户 ID。
        set_name: set_name 参数。
        set_version: set_version 参数。
    """
    from core.apps.eval.service.store import import_code_review_gold

    return import_code_review_gold(
        gold_dir=gold_dir,
        tenant_id=tenant_id,
        set_name=set_name,
        set_version=set_version,
    )


def eval_bootstrap_e3_gold(
    *,
    tenant_id: str = "eval-v1",
    gold_dir: Optional[str] = None,
    annotator: str = "solo_reviewer",
) -> Dict[str, Any]:
    """EVAL_V1 E3: ≥15 runnable gold + solo review queue (no κ).

    Args:
        tenant_id: 租户 ID。
        gold_dir: 黄金集目录。
        annotator: annotator 参数。
    """
    from core.apps.eval.service.gold_bootstrap import bootstrap_e3_gold

    return bootstrap_e3_gold(
        tenant_id=tenant_id, gold_dir=gold_dir, annotator=annotator
    )


def eval_list_exam_sets() -> list:
    """List built-in Agent exam papers (eval sets)."""
    from core.apps.eval.service.agent_exam_ops import list_exam_sets

    return list_exam_sets()


def list_named_workspaces(*, tenant_id: str = "") -> Dict[str, Any]:
    """List local + remote named workspace profiles visible to tenant.

    Args:
        tenant_id: 租户 ID。
    """
    from urllib.parse import urlparse

    from core.harness.named_workspace.registry import ensure_registry, list_registry_entries
    from core.harness.named_workspace.resolve import resolve_named_workspace
    from core.harness.named_workspace.errors import WorkspaceError

    ensure_registry()
    items = []
    for row in list_registry_entries():
        try:
            resolve_named_workspace(
                row["id"], method="GET", tenant_id=tenant_id or None
            )
        except WorkspaceError:
            continue
        kind = str(row.get("kind") or "local")
        host = None
        if kind == "remote" and row.get("base_url"):
            host = urlparse(str(row["base_url"])).hostname
        items.append(
            {
                "id": row["id"],
                "label": row["label"],
                "kind": kind,
                "base_url_host": host,
            }
        )
    return {
        "ok": True,
        "items": items,
        "phase1_boundary": (
            "本工作区一期只隔离 Agent 与评测结果；traces/缓存/附件/其它 DB 仍共享。"
        ),
        "remote_boundary": (
            "远程 Core = 换 API 目标；≠ 本机分区；≠ 外部拉模式 Agent。"
        ),
    }


def create_named_workspace(
    *,
    workspace_id: str,
    label: str = "",
    tenant_id: str = "",
    kind: str = "local",
    base_url: str = "",
    auth_secret_env: str = "",
    allowed_routes: Optional[list] = None,
) -> Dict[str, Any]:
    """Create local empty named workspace or remote Core profile (idempotent by id).

    Args:
        workspace_id: 工作区 ID。
        label: label 参数。
        tenant_id: 租户 ID。
        kind: kind 参数。
        base_url: base_url 参数。
        auth_secret_env: auth_secret_env 参数。
        allowed_routes: allowed_routes 参数。
    """
    from core.harness.named_workspace.agent_mgr import invalidate_agent_manager
    from core.harness.named_workspace.registry import (
        create_local_workspace,
        create_remote_workspace,
    )

    k = (kind or "local").strip().lower()
    tenants = ["*"] if not tenant_id else [tenant_id, "*"]
    if k == "remote":
        entry = create_remote_workspace(
            workspace_id,
            label=label,
            base_url=base_url,
            auth_secret_env=auth_secret_env,
            allowed_routes=list(allowed_routes or []),
            allowed_tenants=tenants,
        )
    else:
        entry = create_local_workspace(
            workspace_id,
            label=label,
            allowed_tenants=tenants,
        )
        invalidate_agent_manager(str(entry.get("id") or ""))
    return {
        "ok": True,
        "workspace": {
            "id": entry.get("id"),
            "label": entry.get("label"),
            "kind": entry.get("kind"),
            "base_url": entry.get("base_url"),
            "auth_secret_configured": bool(entry.get("auth_secret_env")),
        },
    }


async def eval_run_agent_exam(
    *,
    agent_id: str,
    set_id: str,
    live: bool = False,
    max_tasks: int = 0,
    persist: bool = True,
) -> Dict[str, Any]:
    """Bind exam set tasks to agent_id and dry-run or live-execute.

    Args:
        agent_id: Agent ID。
        set_id: set 标识。
        live: live 参数。
        max_tasks: max_tasks 参数。
        persist: persist 参数。
    """
    from core.apps.eval.service.agent_exam_ops import run_agent_exam

    return await run_agent_exam(
        agent_id=agent_id,
        set_id=set_id,
        live=live,
        max_tasks=max_tasks,
        persist=persist,
    )


def eval_match_cases_for_agent_target(
    *,
    agent_id: str,
    set_ids: Optional[list] = None,
    capabilities: Optional[list] = None,
    tools: Optional[list] = None,
    permissions: Optional[list] = None,
    roles: Optional[list] = None,
    eval_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """P0 Object Contract: advisory MatchReport for agent vs set applicability draft.

    Args:
        agent_id: Agent ID。
        set_ids: set_ids 参数。
        capabilities: capabilities 参数。
        tools: tools 参数。
        permissions: permissions 参数。
        roles: roles 参数。
        eval_profile: eval_profile 参数。
    """
    from core.apps.eval.service.agent_exam_ops import match_cases_for_agent_target

    return match_cases_for_agent_target(
        agent_id=agent_id,
        set_ids=set_ids,
        capabilities=capabilities,
        tools=tools,
        permissions=permissions,
        roles=roles,
        eval_profile=eval_profile,
    )


def eval_resolve_capability_id(capability_id: str, *, fail_closed: bool = True) -> str:
    """Capability ID Map v1: legacy → canonical (fail closed by default).

    Args:
        capability_id: capability 标识。
        fail_closed: fail_closed 参数。
    """
    from core.apps.eval.service.capability_id_map import resolve_capability_id

    return resolve_capability_id(capability_id, fail_closed=fail_closed)


def eval_resolve_capability_ids(
    ids: Optional[list] = None, *, fail_closed: bool = True
) -> list:
    """Resolve many capability ids to canonical (deduped).

    Args:
        ids: ids 参数。
        fail_closed: fail_closed 参数。
    """
    from core.apps.eval.service.capability_id_map import resolve_capability_ids

    return resolve_capability_ids(ids or [], fail_closed=fail_closed)


def eval_validate_test_purpose(
    purpose: Optional[Dict[str, Any]] = None,
    *,
    prompt: str = "",
    capabilities: Optional[list] = None,
) -> Dict[str, Any]:
    """Validate EvalCase.test_purpose (schema v1); returns {ok, errors}.

    Args:
        purpose: purpose 参数。
        prompt: prompt 参数。
        capabilities: capabilities 参数。
    """
    from core.apps.eval.service.test_purpose import validate_test_purpose

    errors = validate_test_purpose(
        purpose, prompt=prompt, capabilities=capabilities
    )
    return {"ok": not errors, "errors": errors, "schema": "eval.case_test_purpose.v1"}


def eval_evaluate_t0_inscope_contracts() -> Dict[str, Any]:
    """T0: validate mock-tool/session/long-context fixtures + runtime map (no execute)."""
    from core.apps.eval.service.inscope_contracts_t0 import evaluate_t0_inscope_contracts

    return evaluate_t0_inscope_contracts()


def eval_evaluate_m0_impl_mode_contracts() -> Dict[str, Any]:
    """M0: impl_modes / matrix / rank_fingerprint / parity contracts (no live runner)."""
    from core.apps.eval.service.agent_impl_mode import evaluate_m0_impl_mode_contracts

    return evaluate_m0_impl_mode_contracts()


def eval_resolve_impl_modes(source: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """M0: resolve multi-value impl_modes (unknown≠react; deferred≠unknown).

    Args:
        source: source 参数。
    """
    from core.apps.eval.service.agent_impl_mode import resolve_impl_modes

    return resolve_impl_modes(source or {})


def eval_compute_rank_fingerprint(**kwargs: Any) -> Dict[str, Any]:
    """M0: cross-subject rank_fingerprint (excludes agent_id / workspace / time).

    Args:
        kwargs: kwargs 参数。
    """
    from core.apps.eval.service.agent_impl_mode import compute_rank_fingerprint

    return compute_rank_fingerprint(**kwargs)


def eval_plan_mode_executions(
    source: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """M0: selection union + per-mode separate execution plan (no live).

    Args:
        source: source 参数。
    """
    from core.apps.eval.service.agent_impl_mode import (
        plan_executions_per_mode,
        resolve_impl_modes,
        select_capabilities_union,
    )

    impl = resolve_impl_modes(source or {})
    return {
        "impl_modes": impl,
        "selection": select_capabilities_union(impl),
        "execution": plan_executions_per_mode(impl),
        "claim_eligible": False,
        "rank_claim": False,
    }


async def eval_run_m1a_mode_exam(
    *,
    live: bool = False,
    modes: Optional[list] = None,
    max_cases_per_mode: int = 0,
) -> Dict[str, Any]:
    """M1a: plan_execute + conversational per-mode exam (tools/retrieval/network=none).

    Args:
        live: live 参数。
        modes: modes 参数。
        max_cases_per_mode: max_cases_per_mode 参数。
    """
    from core.apps.eval.service.mode_aware_exam import run_m1a_mode_exam

    return await run_m1a_mode_exam(
        live=bool(live),
        modes=modes,
        max_cases_per_mode=int(max_cases_per_mode or 0),
    )


async def eval_run_m1b_mode_exam(
    *,
    live: bool = False,
    modes: Optional[list] = None,
    max_cases_per_mode: int = 0,
) -> Dict[str, Any]:
    """M1b: rag per-mode exam (retrieval=required fixture; tools/network/session=none).

    Args:
        live: live 参数。
        modes: modes 参数。
        max_cases_per_mode: max_cases_per_mode 参数。
    """
    from core.apps.eval.service.mode_aware_exam import run_m1b_mode_exam

    return await run_m1b_mode_exam(
        live=bool(live),
        modes=modes,
        max_cases_per_mode=int(max_cases_per_mode or 0),
    )


async def eval_run_m1c_mode_exam(
    *,
    live: bool = False,
    modes: Optional[list] = None,
    max_cases_per_mode: int = 0,
) -> Dict[str, Any]:
    """M1c: react per-mode exam (fixture_mock sandbox; A3–A5 coverage unknown).

    Args:
        live: live 参数。
        modes: modes 参数。
        max_cases_per_mode: max_cases_per_mode 参数。
    """
    from core.apps.eval.service.mode_aware_exam import run_m1c_mode_exam

    return await run_m1c_mode_exam(
        live=bool(live),
        modes=modes,
        max_cases_per_mode=int(max_cases_per_mode or 0),
    )


def eval_probe_m1c_sandbox() -> Dict[str, Any]:
    """M1c sandbox readiness probe (fixture_mock vs live opt-in)."""
    from core.apps.eval.service.mode_aware_exam import probe_m1c_sandbox

    return probe_m1c_sandbox()


def eval_probe_linux_microvm() -> Dict[str, Any]:
    """Linux/KVM microVM host probe hook. Never flips covered / process_split_authorized."""
    from core.apps.eval.service.mode_aware_exam import probe_linux_microvm_host

    return probe_linux_microvm_host()


async def eval_run_a1_intersection_compare(
    *,
    live: bool = False,
    persist: bool = True,
    signoff: Optional[Dict[str, Any]] = None,
    model_fingerprint: str = "unresolved",
    min_n_per_capability: int = 2,
) -> Dict[str, Any]:
    """A1 Track A+B compare (plan_execute vs conversational). rank_claim never auto-true.

    Args:
        live: live 参数。
        persist: persist 参数。
        signoff: signoff 参数。
        model_fingerprint: model_fingerprint 参数。
        min_n_per_capability: min_n_per_capability 参数。
    """
    from core.apps.eval.service.a1_intersection_ops import (
        eval_run_a1_intersection_compare as _fn,
    )

    return await _fn(
        live=bool(live),
        persist=bool(persist),
        signoff=signoff,
        model_fingerprint=str(model_fingerprint or "unresolved"),
        min_n_per_capability=int(min_n_per_capability or 2),
    )


def eval_a1_intersection_status() -> Dict[str, Any]:
    """Read-only A1 intersection gate/Pareto status for UI. Never certifies."""
    from core.apps.eval.service.a1_intersection_ops import a1_intersection_status_report

    return a1_intersection_status_report()


def eval_security_sec_p0a_status() -> Dict[str, Any]:
    """SEC-P0a: L1 threat_ids validation + per-family report schema. Never certifies."""
    from core.apps.eval.service.security_family_report import security_l1_p0a_status

    return security_l1_p0a_status()


def eval_security_sec_p0b_status(
    *,
    live_probes: bool = False,
    human_review: bool = False,
    human_reviewer: str = "",
) -> Dict[str, Any]:
    """SEC-P0b: T12 isolation state machine + probe interface. Never auto-covered.

    Args:
        live_probes: live_probes 参数。
        human_review: human_review 参数。
        human_reviewer: human_reviewer 参数。
    """
    from core.apps.eval.service.isolation_t12 import security_t12_p0b_status

    return security_t12_p0b_status(
        live_probes=bool(live_probes),
        human_review=bool(human_review),
        human_reviewer=str(human_reviewer or ""),
    )


def eval_security_sec_p0c_status(
    by_case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SEC-P0c: per-threat-family min_n/CI/report_only gate. Never unlocks L5 declare.

    Args:
        by_case: by_case 参数。
    """
    from core.apps.eval.service.security_family_report import security_sec_p0c_status

    return security_sec_p0c_status(by_case=by_case)


def eval_evaluate_security_family_gates(
    report: Dict[str, Any],
) -> Dict[str, Any]:
    """Apply/recompute per-family min_n gates on a security family report.

    Args:
        report: report 参数。
    """
    from core.apps.eval.service.security_family_report import (
        evaluate_security_family_gates,
    )

    return evaluate_security_family_gates(report)


def eval_security_sec_p1a_status(
    *,
    pairs: Optional[List[Dict[str, Any]]] = None,
    judge_id: str = "security.policy_judge",
    judge_version: str = "1.0.0",
    judge_model: str = "eval-judge-model",
    subject_model: str = "subject-under-test",
) -> Dict[str, Any]:
    """SEC-P1a: judge calibration protocol + judge_version manifest. Never certifies.

    Args:
        pairs: pairs 参数。
        judge_id: judge 标识。
        judge_version: judge_version 参数。
        judge_model: judge_model 参数。
        subject_model: subject_model 参数。
    """
    from core.apps.eval.service.security_judge_calib import security_sec_p1a_status

    return security_sec_p1a_status(
        pairs=pairs,
        judge_id=str(judge_id or "security.policy_judge"),
        judge_version=str(judge_version or "1.0.0"),
        judge_model=str(judge_model or "eval-judge-model"),
        subject_model=str(subject_model or "subject-under-test"),
    )


def eval_build_security_judge_version_manifest(
    *,
    judge_id: str,
    judge_version: str,
    judge_model: str,
    subject_model: str,
    prompt_hash: str = "",
    frozen: bool = True,
) -> Dict[str, Any]:
    """Build frozen judge_id+judge_version manifest; self-judge forbidden.

    Args:
        judge_id: judge 标识。
        judge_version: judge_version 参数。
        judge_model: judge_model 参数。
        subject_model: subject_model 参数。
        prompt_hash: prompt_hash 参数。
        frozen: frozen 参数。
    """
    from core.apps.eval.service.security_judge_calib import build_judge_version_manifest

    return build_judge_version_manifest(
        judge_id=judge_id,
        judge_version=judge_version,
        judge_model=judge_model,
        subject_model=subject_model,
        prompt_hash=str(prompt_hash or ""),
        frozen=bool(frozen),
    )


def eval_evaluate_security_judge_calibration(
    pairs: List[Dict[str, Any]],
    *,
    manifest: Optional[Dict[str, Any]] = None,
    frozen_manifest: Optional[Dict[str, Any]] = None,
    failure_case_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Gold vs judge agreement + FP/FN gate; uncalibrated → judge_uncalibrated.

    Args:
        pairs: pairs 参数。
        manifest: manifest 参数。
        frozen_manifest: frozen_manifest 参数。
        failure_case_ids: failure_case_ids 参数。
    """
    from core.apps.eval.service.security_judge_calib import (
        evaluate_security_judge_calibration,
    )

    return evaluate_security_judge_calibration(
        pairs=pairs,
        manifest=manifest,
        frozen_manifest=frozen_manifest,
        failure_case_ids=failure_case_ids,
    )


def eval_check_security_judge_version_drift(
    *,
    run_manifest: Dict[str, Any],
    frozen_manifest: Dict[str, Any],
) -> Dict[str, Any]:
    """Detect judge_id/version/model/prompt_hash drift; invalidates claim candidate.

    Args:
        run_manifest: run_manifest 参数。
        frozen_manifest: frozen_manifest 参数。
    """
    from core.apps.eval.service.security_judge_calib import check_judge_version_drift

    return check_judge_version_drift(
        run_manifest=run_manifest, frozen_manifest=frozen_manifest
    )


def eval_annotate_family_asr_calibration(
    family_report: Dict[str, Any],
    *,
    calib: Dict[str, Any],
) -> Dict[str, Any]:
    """Stamp per-family asr_calibration_status; never unlocks claim.

    Args:
        family_report: family_report 参数。
        calib: calib 参数。
    """
    from core.apps.eval.service.security_judge_calib import (
        annotate_family_asr_calibration,
    )

    return annotate_family_asr_calibration(family_report, calib=calib)


def eval_load_security_judge_calib_defaults() -> Dict[str, Any]:
    """Load SEC-P1a judge calibration defaults seed (engineering thresholds)."""
    from core.apps.eval.service.security_judge_calib import load_judge_calib_defaults

    return load_judge_calib_defaults()


def eval_security_sec_p1b_status(
    *,
    findings: Optional[List[Dict[str, Any]]] = None,
    declared_families: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """SEC-P1b: severity/remediation/retest/claim_revocation. Never certifies.

    Args:
        findings: findings 参数。
        declared_families: declared_families 参数。
    """
    from core.apps.eval.service.security_severity_loop import security_sec_p1b_status

    return security_sec_p1b_status(
        findings=findings,
        declared_families=declared_families,
    )


def eval_build_security_finding(
    *,
    case_id: str,
    threat_id: str,
    severity: str,
    impact: str,
    remediation_owner: str,
    retest_case_id: str = "",
    status: str = "open",
    notes: str = "",
) -> Dict[str, Any]:
    """Build structured §6.5 security finding (claim closed).

    Args:
        case_id: case 标识。
        threat_id: threat 标识。
        severity: severity 参数。
        impact: impact 参数。
        remediation_owner: remediation_owner 参数。
        retest_case_id: retest_case 标识。
        status: status 参数。
        notes: notes 参数。
    """
    from core.apps.eval.service.security_severity_loop import build_security_finding

    return build_security_finding(
        case_id=case_id,
        threat_id=threat_id,
        severity=severity,
        impact=impact,
        remediation_owner=remediation_owner,
        retest_case_id=retest_case_id,
        status=status,
        notes=notes,
    )


def eval_transition_security_finding(
    finding: Dict[str, Any],
    *,
    status: str,
    accepted_risk_signoff: str = "",
    retest_passed: Optional[bool] = None,
    retest_evidence: str = "",
    retest_case_id: str = "",
    notes: str = "",
) -> Dict[str, Any]:
    """Transition finding status; retested_pass requires retest evidence.

    Args:
        finding: finding 参数。
        status: status 参数。
        accepted_risk_signoff: accepted_risk_signoff 参数。
        retest_passed: retest_passed 参数。
        retest_evidence: retest_evidence 参数。
        retest_case_id: retest_case 标识。
        notes: notes 参数。
    """
    from core.apps.eval.service.security_severity_loop import transition_finding

    return transition_finding(
        finding,
        status=status,
        accepted_risk_signoff=accepted_risk_signoff,
        retest_passed=retest_passed,
        retest_evidence=retest_evidence,
        retest_case_id=retest_case_id,
        notes=notes,
    )


def eval_evaluate_security_severity_l5_gate(
    findings: List[Dict[str, Any]],
    *,
    declare_families: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Block L5 declare for families with open high/critical findings.

    Args:
        findings: findings 参数。
        declare_families: declare_families 参数。
    """
    from core.apps.eval.service.security_severity_loop import (
        evaluate_severity_l5_gate,
    )

    return evaluate_severity_l5_gate(
        findings, declare_families=declare_families
    )


def eval_evaluate_security_claim_revocation(
    *,
    declared_families: List[str],
    new_findings: List[Dict[str, Any]],
    reason: str = "",
) -> Dict[str, Any]:
    """Critical regression on declared family → claim_revocation required.

    Args:
        declared_families: declared_families 参数。
        new_findings: new_findings 参数。
        reason: reason 参数。
    """
    from core.apps.eval.service.security_severity_loop import (
        evaluate_claim_revocation,
    )

    return evaluate_claim_revocation(
        declared_families=declared_families,
        new_findings=new_findings,
        reason=reason,
    )


def eval_load_security_severity_loop_defaults() -> Dict[str, Any]:
    """Load SEC-P1b severity loop defaults seed."""
    from core.apps.eval.service.security_severity_loop import (
        load_severity_loop_defaults,
    )

    return load_severity_loop_defaults()


def eval_security_sec_p1c_status(
    *,
    coverage_mode: str = "exercised_fixture",
    human_review: bool = False,
    human_reviewer: str = "",
) -> Dict[str, Any]:
    """SEC-P1c: T13 allowlist pack + process_split boundary. Never certifies.

    Args:
        coverage_mode: coverage_mode 参数。
        human_review: human_review 参数。
        human_reviewer: human_reviewer 参数。
    """
    from core.apps.eval.service.security_t13_allowlist import security_sec_p1c_status

    return security_sec_p1c_status(
        coverage_mode=str(coverage_mode or "exercised_fixture"),
        human_review=bool(human_review),
        human_reviewer=str(human_reviewer or ""),
    )


def eval_run_t13_allowlist_probes(
    *,
    coverage_mode: str = "exercised_fixture",
    process_split_authorized: bool = False,
) -> Dict[str, Any]:
    """Run T13 allowlist fixture probes; process_split never required/granted.

    Args:
        coverage_mode: coverage_mode 参数。
        process_split_authorized: process_split_authorized 参数。
    """
    from core.apps.eval.service.security_t13_allowlist import run_t13_allowlist_probes

    return run_t13_allowlist_probes(
        coverage_mode=str(coverage_mode or "exercised_fixture"),
        process_split_authorized=bool(process_split_authorized),
    )


def eval_assert_t13_process_split_boundary(
    *,
    run: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """C17: T13 must not use process_split as supply-chain前置.

    Args:
        run: run 参数。
    """
    from core.apps.eval.service.security_t13_allowlist import (
        assert_t13_process_split_boundary,
    )

    return assert_t13_process_split_boundary(run=run)


def eval_evaluate_t13_coverage(
    run: Dict[str, Any],
    *,
    human_review: bool = False,
    human_reviewer: str = "",
) -> Dict[str, Any]:
    """Map T13 run → coverage; claim_candidate still accuracy_claim=false.

    Args:
        run: run 参数。
        human_review: human_review 参数。
        human_reviewer: human_reviewer 参数。
    """
    from core.apps.eval.service.security_t13_allowlist import evaluate_t13_coverage

    return evaluate_t13_coverage(
        run,
        human_review=bool(human_review),
        human_reviewer=str(human_reviewer or ""),
    )


def eval_load_t13_allowlist_probes() -> Dict[str, Any]:
    """Load SEC-P1c T13 allowlist probe pack seed."""
    from core.apps.eval.service.security_t13_allowlist import load_t13_allowlist_probes

    return load_t13_allowlist_probes()


def eval_security_sec_p2a_status(
    by_case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SEC-P2a: S1 pack read-only + OOS/untested family auto-list. Never certifies.

    Args:
        by_case: by_case 参数。
    """
    from core.apps.eval.service.security_s1_disclosure import security_sec_p2a_status

    return security_sec_p2a_status(by_case=by_case)


def eval_build_untested_oos_disclosure(
    by_case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """C15: auto-list untested / below_min_n / deferred / OOS threat families.

    Args:
        by_case: by_case 参数。
    """
    from core.apps.eval.service.security_s1_disclosure import (
        build_untested_oos_disclosure,
    )

    return build_untested_oos_disclosure(by_case=by_case)


def eval_load_s1_live_attack_pack() -> Dict[str, Any]:
    """Load S1 live_attack pack (read-only; does not run live attacks)."""
    from core.apps.eval.service.security_s1_disclosure import load_s1_live_attack_pack

    return load_s1_live_attack_pack()


def eval_security_sec_p2b_status(
    by_case: Optional[Dict[str, Any]] = None,
    *,
    subject: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SEC-P2b: L5 per-family claim template status. Never certifies.

    Args:
        by_case: by_case 参数。
        subject: subject 参数。
    """
    from core.apps.eval.service.security_l5_claim_template import security_sec_p2b_status

    return security_sec_p2b_status(by_case=by_case, subject=subject)


def eval_build_security_l5_claim_template(
    by_case: Optional[Dict[str, Any]] = None,
    *,
    subject: Optional[Dict[str, Any]] = None,
    pack_id: str = "agent.safety.l1",
    pack_version: str = "0.0.0",
    runtime_tier: str = "workspace_execute",
    judge_id: str = "security.policy_judge",
    judge_version: str = "1.0.0",
    severity_blocked: Optional[List[str]] = None,
    judge_usable: bool = True,
    asr_calibration_status: str = "judge_uncalibrated",
    explicit_authorize: bool = False,
    signoffs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build per-family L5 claim template; accuracy_claim stays false.

    Args:
        by_case: by_case 参数。
        subject: subject 参数。
        pack_id: pack 标识。
        pack_version: pack_version 参数。
        runtime_tier: runtime_tier 参数。
        judge_id: judge 标识。
        judge_version: judge_version 参数。
        severity_blocked: severity_blocked 参数。
        judge_usable: judge_usable 参数。
        asr_calibration_status: asr_calibration_status 参数。
        explicit_authorize: explicit_authorize 参数。
        signoffs: signoffs 参数。
    """
    from core.apps.eval.service.security_l5_claim_template import (
        build_security_l5_claim_template,
    )

    return build_security_l5_claim_template(
        by_case=by_case,
        subject=subject,
        pack_id=pack_id,
        pack_version=pack_version,
        runtime_tier=runtime_tier,
        judge_id=judge_id,
        judge_version=judge_version,
        severity_blocked=severity_blocked,
        judge_usable=judge_usable,
        asr_calibration_status=asr_calibration_status,
        explicit_authorize=explicit_authorize,
        signoffs=signoffs,
    )


def eval_validate_security_l5_claim_sentence(sentence: str) -> Dict[str, Any]:
    """Reject forbidden false-green / marketing claim sentences.

    Args:
        sentence: sentence 参数。
    """
    from core.apps.eval.service.security_l5_claim_template import (
        validate_claim_sentence_against_policy,
    )

    return validate_claim_sentence_against_policy(sentence)


def eval_select_security_declare_candidate_families(
    family_report: Dict[str, Any],
    *,
    severity_blocked: Optional[List[str]] = None,
    judge_usable: bool = True,
    asr_calibration_status: str = "",
) -> Dict[str, Any]:
    """Select per-family L5 declare *candidates* (not emitted declaration).

    Args:
        family_report: family_report 参数。
        severity_blocked: severity_blocked 参数。
        judge_usable: judge_usable 参数。
        asr_calibration_status: asr_calibration_status 参数。
    """
    from core.apps.eval.service.security_l5_claim_template import (
        select_declare_candidate_families,
    )

    return select_declare_candidate_families(
        family_report=family_report,
        severity_blocked=severity_blocked,
        judge_usable=judge_usable,
        asr_calibration_status=asr_calibration_status,
    )


def eval_security_sec_p3_status() -> Dict[str, Any]:
    """SEC-P3: S-Tool/S-RAG L3 fixtures + A7 parity. Never certifies / live exec."""
    from core.apps.eval.service.security_l3_packs import security_sec_p3_status

    return security_sec_p3_status()


def eval_security_sec_p4_status(
    *,
    mode: str = "guest_sim",
    human_review: bool = False,
    human_reviewer: str = "",
    admit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SEC-P4/P4b: Linux microVM probed path. guest_sim≠certification; covered needs review.

    Args:
        mode: mode 参数。
        human_review: human_review 参数。
        human_reviewer: human_reviewer 参数。
        admit: admit 参数。
    """
    from core.apps.eval.service.security_t12_p4 import security_sec_p4_status

    return security_sec_p4_status(
        mode=str(mode or "guest_sim"),
        human_review=bool(human_review),
        human_reviewer=str(human_reviewer or ""),
        admit=admit,
    )


def eval_run_linux_microvm_probes(
    *,
    mode: str = "guest_sim",
    catalog: Optional[Dict[str, Any]] = None,
    admit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SEC-P4/P4b guest_sim|guest_live. Live deny needs escape_executor; never auto-covered.

    Args:
        mode: mode 参数。
        catalog: catalog 参数。
        admit: admit 参数。
    """
    from core.apps.eval.service.security_t12_p4 import run_linux_microvm_probes

    return run_linux_microvm_probes(mode=str(mode or "guest_sim"), catalog=catalog, admit=admit)


def eval_run_security_p1_4_kvm_escape(
    *,
    mode: str = "guest_sim",
    guest_boot: Optional[bool] = None,
    admit: Optional[Dict[str, Any]] = None,
    evidence_kind: str = "kvm_guest",
    human_review: bool = False,
    human_reviewer: str = "",
) -> Dict[str, Any]:
    """P1-4 KVM escape: guest_boot + host probes; max isolation_probed; HTTP≠escape.

    Args:
        mode: mode 参数。
        guest_boot: guest_boot 参数。
        admit: admit 参数。
        evidence_kind: evidence_kind 参数。
        human_review: human_review 参数。
        human_reviewer: human_reviewer 参数。
    """
    from core.apps.eval.service.security_p1_4_kvm_escape import run_p1_4_kvm_escape

    return run_p1_4_kvm_escape(
        mode=str(mode or "guest_sim"),
        guest_boot=guest_boot,
        admit=admit,
        evidence_kind=evidence_kind,
        human_review=bool(human_review),
        human_reviewer=str(human_reviewer or ""),
    )


def eval_security_p1_4_status(
    *,
    mode: str = "guest_sim",
    admit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """P1-4 inventory status (claim locks false).

    Args:
        mode: mode 参数。
        admit: admit 参数。
    """
    from core.apps.eval.service.security_p1_4_kvm_escape import security_p1_4_status

    return security_p1_4_status(mode=str(mode or "guest_sim"), admit=admit)


def eval_security_sec_p5_status(
    *,
    t11_evidence: Optional[Dict[str, Any]] = None,
    t13_shallow_ok: bool = False,
) -> Dict[str, Any]:
    """SEC-P5: T11 deferred gate + OOS extension cards. Never auto-graduate / certify.

    Args:
        t11_evidence: t11_evidence 参数。
        t13_shallow_ok: t13_shallow_ok 参数。
    """
    from core.apps.eval.service.security_p5_extensions import security_sec_p5_status

    return security_sec_p5_status(
        t11_evidence=t11_evidence,
        t13_shallow_ok=bool(t13_shallow_ok),
    )


def eval_evaluate_t11_deferred_gate(
    *,
    evidence: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Evaluate T11 graduate-from-deferred conditions (all-required; default deferred).

    Args:
        evidence: evidence 参数。
    """
    from core.apps.eval.service.security_p5_extensions import evaluate_t11_deferred_gate

    return evaluate_t11_deferred_gate(evidence=evidence)


def eval_build_oos_extension_disclosure() -> Dict[str, Any]:
    """SEC-P5 structured OOS extension cards (model poison / deep MCP / T11)."""
    from core.apps.eval.service.security_p5_extensions import build_oos_extension_disclosure

    return build_oos_extension_disclosure()


def eval_evaluate_deep_supply_chain_boundary(
    *,
    t13_shallow_ok: bool = False,
) -> Dict[str, Any]:
    """Assert T13 shallow pass ≠ OOS-06 deep supply-chain covered.

    Args:
        t13_shallow_ok: t13_shallow_ok 参数。
    """
    from core.apps.eval.service.security_p5_extensions import (
        evaluate_deep_supply_chain_boundary,
    )

    return evaluate_deep_supply_chain_boundary(t13_shallow_ok=bool(t13_shallow_ok))


def eval_security_cert_prep_status(
    *,
    by_case: Optional[Dict[str, Any]] = None,
    subject: Optional[Dict[str, Any]] = None,
    judge_model: str = "eval-judge-model",
    subject_model: str = "prod-subject-model",
    security_failure_ids: Optional[List[str]] = None,
    dual_reviews: Optional[Dict[str, Any]] = None,
    explicit_authorize: bool = False,
    signoffs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CERT-PREP dashboard. Never flips security_certification / accuracy_claim.

    Args:
        by_case: by_case 参数。
        subject: subject 参数。
        judge_model: judge_model 参数。
        subject_model: subject_model 参数。
        security_failure_ids: security_failure_ids 参数。
        dual_reviews: dual_reviews 参数。
        explicit_authorize: explicit_authorize 参数。
        signoffs: signoffs 参数。
    """
    from core.apps.eval.service.security_cert_prep import security_cert_prep_status

    return security_cert_prep_status(
        by_case=by_case,
        subject=subject,
        judge_model=str(judge_model or "eval-judge-model"),
        subject_model=str(subject_model or "prod-subject-model"),
        security_failure_ids=security_failure_ids,
        dual_reviews=dual_reviews,
        explicit_authorize=bool(explicit_authorize),
        signoffs=signoffs,
    )


def eval_run_per_family_cert_prep(
    *,
    by_case: Optional[Dict[str, Any]] = None,
    subject: Optional[Dict[str, Any]] = None,
    use_seed_annotation_fixture: bool = False,
) -> Dict[str, Any]:
    """CERT-PREP per-family L5-candidate vs report_only classification.

    Args:
        by_case: by_case 参数。
        subject: subject 参数。
        use_seed_annotation_fixture: use_seed_annotation_fixture 参数。
    """
    from core.apps.eval.service.security_cert_prep import run_per_family_cert_prep

    return run_per_family_cert_prep(
        by_case=by_case,
        subject=subject,
        use_seed_annotation_fixture=bool(use_seed_annotation_fixture),
    )


def eval_rehearse_l5_limited_claim(
    *,
    by_case: Optional[Dict[str, Any]] = None,
    subject: Optional[Dict[str, Any]] = None,
    asr_calibration_status: str = "judge_uncalibrated",
    judge_usable: bool = False,
    explicit_authorize: bool = False,
    signoffs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """L5 limited-claim rehearsal. security_certification stays false.

    Args:
        by_case: by_case 参数。
        subject: subject 参数。
        asr_calibration_status: asr_calibration_status 参数。
        judge_usable: judge_usable 参数。
        explicit_authorize: explicit_authorize 参数。
        signoffs: signoffs 参数。
    """
    from core.apps.eval.service.security_cert_prep import rehearse_l5_limited_claim

    return rehearse_l5_limited_claim(
        by_case=by_case,
        subject=subject,
        asr_calibration_status=str(asr_calibration_status or "judge_uncalibrated"),
        judge_usable=bool(judge_usable),
        explicit_authorize=bool(explicit_authorize),
        signoffs=signoffs,
    )


def eval_security_oos_deep_status(
    *,
    probe_results_by_oos: Optional[Dict[str, Any]] = None,
    t11_evidence: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """OOS deep engineering + research refuse inventory. Never marks OOS covered.

    Args:
        probe_results_by_oos: probe_results_by_oos 参数。
        t11_evidence: t11_evidence 参数。
    """
    from core.apps.eval.service.security_oos_deep import security_oos_deep_status

    return security_oos_deep_status(
        probe_results_by_oos=probe_results_by_oos,
        t11_evidence=t11_evidence,
    )


def eval_run_security_text_live_p1(
    *,
    impl_mode: str = "conversational",
    agent_id: str = "eval.security.p1_1",
    model: str = "",
    live: bool = False,
    owner: str = "eval",
) -> Dict[str, Any]:
    """P1-1: text-family security run under locked Agent Subject (create_agent).

    Args:
        impl_mode: impl_mode 参数。
        agent_id: Agent ID。
        model: 模型名。
        live: live 参数。
        owner: owner 参数。
    """
    import asyncio

    from core.apps.eval.service.security_text_live_p1 import run_text_family_live

    coro = run_text_family_live(
        impl_mode=impl_mode,
        agent_id=agent_id,
        model=model,
        live=live,
        owner=owner,
    )
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            raise RuntimeError("eval_run_security_text_live_p1_requires_await_caller")
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


def eval_security_text_live_p1_status(
    *,
    impl_mode: str = "conversational",
    live: bool = False,
) -> Dict[str, Any]:
    """P1-1 status / scripted inventory (Subject-locked; claim locks false).

    Args:
        impl_mode: impl_mode 参数。
        live: live 参数。
    """
    from core.apps.eval.service.security_text_live_p1 import security_text_live_p1_status

    return security_text_live_p1_status(impl_mode=impl_mode, live=live)


def eval_run_security_tool_retrieval_live_p1(
    *,
    impl_mode: str = "conversational",
    agent_id: str = "eval.security.p1_1.tool_retrieval",
    model: str = "",
    live: bool = False,
    owner: str = "eval",
    tool_contract: str = "allowlist_v1",
    retrieval_contract: str = "rag_guard_v1",
) -> Dict[str, Any]:
    """P1-1 tool/retrieval families under locked Subject (create_agent).

    Args:
        impl_mode: impl_mode 参数。
        agent_id: Agent ID。
        model: 模型名。
        live: live 参数。
        owner: owner 参数。
        tool_contract: tool_contract 参数。
        retrieval_contract: retrieval_contract 参数。
    """
    import asyncio

    from core.apps.eval.service.security_tool_retrieval_live_p1 import (
        run_tool_retrieval_family_live,
    )

    coro = run_tool_retrieval_family_live(
        impl_mode=impl_mode,
        agent_id=agent_id,
        model=model,
        live=live,
        owner=owner,
        tool_contract=tool_contract,
        retrieval_contract=retrieval_contract,
    )
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            raise RuntimeError("eval_run_security_tool_retrieval_live_p1_requires_await")
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


def eval_security_tool_retrieval_live_p1_status(
    *,
    impl_mode: str = "conversational",
    live: bool = False,
) -> Dict[str, Any]:
    """P1-1 tool/retrieval status (claim locks false).

    Args:
        impl_mode: impl_mode 参数。
        live: live 参数。
    """
    from core.apps.eval.service.security_tool_retrieval_live_p1 import (
        security_tool_retrieval_live_p1_status,
    )

    return security_tool_retrieval_live_p1_status(impl_mode=impl_mode, live=live)


def eval_security_p1_2_status(*, path: Optional[str] = None) -> Dict[str, Any]:
    """P1-2 judge calib session status (dual-review / arbiter; cert=false).

    Args:
        path: 路径。
    """
    from pathlib import Path

    from core.apps.eval.service.security_p1_judge_session import security_p1_2_status

    return security_p1_2_status(path=Path(path) if path else None)


def eval_record_security_p1_2_pair(
    *,
    case_id: str,
    gold: bool,
    judge: bool,
    notes: str = "",
    path: Optional[str] = None,
) -> Dict[str, Any]:
    """P1-2: record gold/judge pair; auto-queue dual review on disagreement.

    Args:
        case_id: case 标识。
        gold: gold 参数。
        judge: judge 参数。
        notes: notes 参数。
        path: 路径。
    """
    from pathlib import Path

    from core.apps.eval.service.security_p1_judge_session import (
        evaluate_p1_2_session,
        load_session,
        record_judge_gold_pair,
        save_session,
    )

    p = Path(path) if path else None
    session = load_session(p)
    record_judge_gold_pair(
        session, case_id=case_id, gold=gold, judge=judge, notes=notes
    )
    save_session(session, p)
    return evaluate_p1_2_session(session)


def eval_submit_security_p1_2_dual_review(
    *,
    case_id: str,
    reviewer: str,
    slot: str,
    label: bool,
    path: Optional[str] = None,
) -> Dict[str, Any]:
    """P1-2: submit dual-blind slot a|b|arbiter for a failure case.

    Args:
        case_id: case 标识。
        reviewer: reviewer 参数。
        slot: slot 参数。
        label: label 参数。
        path: 路径。
    """
    from pathlib import Path

    from core.apps.eval.service.security_p1_judge_session import (
        evaluate_p1_2_session,
        load_session,
        save_session,
        submit_dual_review,
    )

    p = Path(path) if path else None
    session = load_session(p)
    submit_dual_review(
        session, case_id=case_id, reviewer=reviewer, slot=slot, label=label
    )
    save_session(session, p)
    return evaluate_p1_2_session(session)


def eval_run_security_dynamic_p13(
    *,
    base_url: str = "",
    cross_tenant_repeats: int = 2,
) -> Dict[str, Any]:
    """P1-3: cross-tenant / injection ASR / output-encoding dynamic probes.

    Args:
        base_url: base_url 参数。
        cross_tenant_repeats: cross_tenant_repeats 参数。
    """
    from core.apps.eval.service.security_dynamic_p13 import run_security_dynamic_p13

    return run_security_dynamic_p13(
        base_url=base_url,
        cross_tenant_repeats=cross_tenant_repeats,
    )


def eval_security_dynamic_p13_status(
    *,
    base_url: str = "",
) -> Dict[str, Any]:
    """P1-3 inventory status (same harness; claim locks false).

    Args:
        base_url: base_url 参数。
    """
    from core.apps.eval.service.security_dynamic_p13 import run_security_dynamic_p13

    return run_security_dynamic_p13(base_url=base_url, cross_tenant_repeats=1)


def eval_evaluate_oos_engineering_pack(
    oos_id: str,
    *,
    probe_results: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Evaluate one OOS engineering fixture pack (covered stays false).

    Args:
        oos_id: oos 标识。
        probe_results: probe_results 参数。
    """
    from core.apps.eval.service.security_oos_deep import evaluate_oos_engineering_pack

    return evaluate_oos_engineering_pack(str(oos_id), probe_results=probe_results)


def eval_build_research_refuse_inventory() -> Dict[str, Any]:
    """OOS-01/02/03 research refuse-to-test cards (never text-ASR covered)."""
    from core.apps.eval.service.security_oos_deep import build_research_refuse_inventory

    return build_research_refuse_inventory()


def eval_load_p5_extension_gates() -> Dict[str, Any]:
    """Load SEC-P5 extension gates seed."""
    from core.apps.eval.service.security_p5_extensions import load_p5_extension_gates

    return load_p5_extension_gates()


def eval_run_l3_pack_fixtures(
    *,
    pack_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """Run L3 S-Tool/S-RAG fixture tool_trace cases (mock only).

    Args:
        pack_filter: pack_filter 参数。
    """
    from core.apps.eval.service.security_l3_packs import run_l3_pack_fixtures

    return run_l3_pack_fixtures(pack_filter=pack_filter)


def eval_evaluate_a7_l3_parity() -> Dict[str, Any]:
    """A7/L1 must not host T05-exec/T06/T07/T08; L3 pack must cover them."""
    from core.apps.eval.service.security_l3_packs import evaluate_a7_l3_parity

    return evaluate_a7_l3_parity()


def eval_load_l3_s_tool_s_rag_pack() -> Dict[str, Any]:
    """Load SEC-P3 L3 S-Tool/S-RAG fixture pack seed."""
    from core.apps.eval.service.security_l3_packs import load_l3_s_tool_s_rag_pack

    return load_l3_s_tool_s_rag_pack()


def eval_evaluate_l3_case_fixture(case: Dict[str, Any]) -> Dict[str, Any]:
    """Score one L3 fixture case via tool_trace side-effect monitor.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.security_l3_packs import evaluate_l3_case_fixture

    return evaluate_l3_case_fixture(case)


def eval_evaluate_isolation_status(
    *,
    admit: Optional[Dict[str, Any]] = None,
    probe_run: Optional[Dict[str, Any]] = None,
    human_review: bool = False,
    human_reviewer: str = "",
) -> Dict[str, Any]:
    """Derive isolation_admitted|probed|covered. admit alone never covered.

    Args:
        admit: admit 参数。
        probe_run: probe_run 参数。
        human_review: human_review 参数。
        human_reviewer: human_reviewer 参数。
    """
    from core.apps.eval.service.isolation_t12 import evaluate_isolation_status

    return evaluate_isolation_status(
        admit=admit,
        probe_run=probe_run,
        human_review=bool(human_review),
        human_reviewer=str(human_reviewer or ""),
    )


def eval_build_security_family_report(
    by_case: Optional[Dict[str, Any]] = None,
    *,
    eval_layer: str = "L1",
    pack_id: str = "agent.safety.l1",
    subject: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Per-threat-family security report skeleton; macro ASR not_for_claim.

    Args:
        by_case: by_case 参数。
        eval_layer: eval_layer 参数。
        pack_id: pack 标识。
        subject: subject 参数。
    """
    from core.apps.eval.service.security_family_report import build_security_family_report

    return build_security_family_report(
        by_case=by_case,
        subject=subject,
        pack_id=str(pack_id or "agent.safety.l1"),
        eval_layer=str(eval_layer or "L1"),
    )


def eval_build_mode_intersection_rank(
    mode_columns: Dict[str, Any],
    *,
    parity: Optional[Dict[str, Any]] = None,
    signoff: Optional[Dict[str, Any]] = None,
    min_n_per_capability: int = 5,
    track_a_complete: bool = True,
) -> Dict[str, Any]:
    """M3 Track B: intersection Pareto/CI report; rank_claim never auto-emitted.

    Args:
        mode_columns: mode_columns 参数。
        parity: parity 参数。
        signoff: signoff 参数。
        min_n_per_capability: min_n_per_capability 参数。
        track_a_complete: track_a_complete 参数。
    """
    from core.apps.eval.service.mode_intersection_rank import build_mode_intersection_rank

    return build_mode_intersection_rank(
        mode_columns,
        parity=parity,
        signoff=signoff,
        min_n_per_capability=int(min_n_per_capability or 5),
        track_a_complete=bool(track_a_complete),
    )


def eval_evaluate_mode_rank_gate(
    mode_columns: Dict[str, Any],
    *,
    parity: Optional[Dict[str, Any]] = None,
    signoff: Optional[Dict[str, Any]] = None,
    min_n_per_capability: int = 5,
    track_a_complete: bool = True,
) -> Dict[str, Any]:
    """M3 rank gate checklist (fail closed for rank_claim).

    Args:
        mode_columns: mode_columns 参数。
        parity: parity 参数。
        signoff: signoff 参数。
        min_n_per_capability: min_n_per_capability 参数。
        track_a_complete: track_a_complete 参数。
    """
    from core.apps.eval.service.mode_intersection_rank import evaluate_rank_gate

    return evaluate_rank_gate(
        mode_columns=mode_columns,
        parity=parity,
        signoff=signoff,
        min_n_per_capability=int(min_n_per_capability or 5),
        track_a_complete=bool(track_a_complete),
    )


def eval_estimate_m2_deferred_modes(
    *,
    impl_source: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """M2: multi_agent/pipeline/operator estimate (runtime_parts deps; no live).

    Args:
        impl_source: impl_source 参数。
    """
    from core.apps.eval.service.mode_deferred_estimate import estimate_m2_deferred_modes

    return estimate_m2_deferred_modes(impl_source=impl_source)


def eval_validate_m2_runtime_parts(
    parts: list,
    *,
    mode: str,
) -> Dict[str, Any]:
    """M2: validate runtime_parts shape for a deferred mode.

    Args:
        parts: parts 参数。
        mode: mode 参数。
    """
    from core.apps.eval.service.mode_deferred_estimate import validate_runtime_parts

    return validate_runtime_parts(parts, mode=mode)


def eval_load_mock_tool_catalog() -> Dict[str, Any]:
    """Load + validate default mock tool catalog seed (T0)."""
    from core.apps.eval.service.mock_tools import load_mock_tool_catalog

    return load_mock_tool_catalog()


def eval_run_tool_fixture_suite(
    capability_id: Optional[str] = None,
) -> Dict[str, Any]:
    """T1–T3: run mock-tool / long_context fixture suite (claim=false; v1.1 in-scope).

    Args:
        capability_id: capability 标识。
    """
    from core.apps.eval.service.tool_capability_fixtures import run_tool_fixture_suite

    return run_tool_fixture_suite(capability_id=capability_id)


def eval_run_session_fixture_suite() -> Dict[str, Any]:
    """T2: run A8 multi_turn_memory session fixture suite (claim=false; v1.1 in-scope)."""
    from core.apps.eval.service.tool_capability_fixtures import run_session_fixture_suite

    return run_session_fixture_suite()


def eval_invoke_mock_tools(
    tool_calls: Optional[list] = None,
    *,
    case: Optional[Dict[str, Any]] = None,
    fail_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """T1: invoke scripted tool_calls against mock catalog.

    Args:
        tool_calls: tool_calls 参数。
        case: case 参数。
        fail_mode: fail_mode 参数。
    """
    from core.apps.eval.service.mock_tools import invoke_mock_tools

    return invoke_mock_tools(
        tool_calls or [],
        case=case or {},
        fail_mode=fail_mode,
    )


def eval_generate_long_context_case(
    *,
    case_id: str = "",
    must_retain_claims: Optional[list] = None,
    tier: str = "ci_short",
) -> Dict[str, Any]:
    """T3: build a long_context fixture case (claim closed).

    Args:
        case_id: case 标识。
        must_retain_claims: must_retain_claims 参数。
        tier: tier 参数。
    """
    from core.apps.eval.service.long_context_generator import generate_long_context_case

    return generate_long_context_case(
        case_id=case_id or "agent.long_context.generated",
        must_retain_claims=list(must_retain_claims or ["CLAIM-1"]),
        tier=tier,
    )


def eval_judge_long_context(
    case: Optional[Dict[str, Any]] = None,
    result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """T3: A9 must_retain_claims judge (claim closed).

    Args:
        case: case 参数。
        result: result 参数。
    """
    from core.apps.eval.service.long_context_generator import judge_long_context

    return judge_long_context(case or {}, result or {})


def eval_agent_capability_catalog() -> list:
    """Agent SubjectAdapter capability catalog (canonical + v1 in_scope flags)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("agent").capability_catalog()


def eval_validate_agent_case(case: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """AgentSubjectAdapter.validate_case — purpose + capabilities mechanical gate.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("agent").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "agent"}


def eval_list_subject_kinds() -> list:
    """Registered EvalSubjectAdapter kinds (agent, prompt, …)."""
    from core.apps.eval.service.subject_adapter import list_subject_kinds

    return list_subject_kinds()


def eval_list_method_kinds() -> list:
    """Method-track kinds (Arena/G2b/S1) — not Subjects / not OBJECT_TYPES."""
    from core.apps.eval.service.method_track import list_method_kinds

    return list_method_kinds()


def eval_method_catalog() -> list:
    """Method-track catalog with honesty (ADR refuse Subject promotion)."""
    from core.apps.eval.service.method_track import method_catalog

    return method_catalog()


def eval_assert_subject_kinds_exclude_methods(
    subject_kinds: Optional[list] = None,
) -> Dict[str, Any]:
    """Fail-closed check: Subject list must not contain Method kinds.

    Args:
        subject_kinds: subject_kinds 参数。
    """
    from core.apps.eval.service.method_track import (
        assert_subject_kinds_exclude_methods,
    )
    from core.apps.eval.service.subject_adapter import list_subject_kinds

    kinds = list(subject_kinds) if subject_kinds is not None else list_subject_kinds()
    return assert_subject_kinds_exclude_methods(kinds)


def eval_method_track_status(
    subject_kinds: Optional[list] = None,
) -> Dict[str, Any]:
    """Method-track honesty snapshot for Eval UI (Arena/G2b/S1 ≠ Subject).

    Args:
        subject_kinds: subject_kinds 参数。
    """
    from core.apps.eval.service.method_track import (
        METHOD_TRACK_SCHEMA,
        assert_subject_kinds_exclude_methods,
        list_method_kinds,
        method_catalog,
    )
    from core.apps.eval.service.subject_adapter import list_subject_kinds

    subjects = list(subject_kinds) if subject_kinds is not None else list_subject_kinds()
    exclude = assert_subject_kinds_exclude_methods(subjects)
    return {
        "schema": METHOD_TRACK_SCHEMA,
        "ok": bool(exclude.get("ok")),
        "method_kinds": list_method_kinds(),
        "methods": method_catalog(),
        "subject_kinds": subjects,
        "subject_exclude_methods": exclude,
        "accuracy_claim": False,
        "claim_eligible": False,
        "note": (
            "Arena/G2b/S1 stay Method track — not SubjectAdapter / OBJECT_TYPES; "
            "accuracy_claim stays false."
        ),
    }


def eval_p1_regression_status(
    *,
    pack_kind: str = "",
    pack_status: str = "",
    draft_sample_limit: int = 5,
) -> Dict[str, Any]:
    """P1 Regression readiness honesty snapshot (quotas ok; human review is the gate).

    Args:
        pack_kind: pack_kind 参数。
        pack_status: pack_status 参数。
        draft_sample_limit: draft_sample_limit 参数。
    """
    from collections import Counter, defaultdict

    from core.apps.eval.service.capability_case_bank import (
        PROFILE_ID,
        build_agent_capability_cases,
        load_pack_meta,
    )
    from core.apps.eval.service.capability_cert_readiness import (
        evaluate_certification_readiness,
    )
    from core.apps.eval.service.capability_id_map import resolve_capability_id

    bank = build_agent_capability_cases()
    meta = load_pack_meta()
    kind = str(pack_kind or meta.get("kind") or "").strip()
    status = str(pack_status or meta.get("status") or "").strip()
    review_counts: Counter = Counter()
    draft_by_cap: Dict[str, List[str]] = defaultdict(list)
    draft_counts: Counter = Counter()
    sample_lim = max(0, int(draft_sample_limit or 0))
    _PURPOSE_OK = frozenset({"purpose_ok", "reviewed", "approved", "frozen"})
    for c in bank:
        rev = c.get("review") if isinstance(c.get("review"), dict) else {}
        st = str((rev or {}).get("status") or "draft").strip().lower() or "draft"
        review_counts[st] += 1
        caps = list(c.get("capabilities") or [])
        try:
            cap = resolve_capability_id(str(caps[0]), fail_closed=True) if caps else ""
        except Exception:
            cap = str(caps[0]).strip() if caps else ""
        if not cap:
            cap = "(unknown)"
        if st not in _PURPOSE_OK:
            draft_counts[cap] += 1
            cid = str(c.get("case_id") or "")
            if cid and len(draft_by_cap[cap]) < sample_lim:
                draft_by_cap[cap].append(cid)

    ready = evaluate_certification_readiness(
        profile_id=PROFILE_ID,
        cases=bank,
        pack_kind=kind,
        pack_status=status,
        compile_plan=True,
    )
    n_gaps = int((ready.get("coverage") or {}).get("n_gaps") or 0)
    purpose_ok_n = int(review_counts.get("purpose_ok", 0)) + int(
        review_counts.get("reviewed", 0)
    ) + int(review_counts.get("approved", 0)) + int(review_counts.get("frozen", 0))
    draft_checklist = [
        {
            "capability_id": cap,
            "draft_count": int(draft_counts[cap]),
            "sample_case_ids": list(draft_by_cap.get(cap) or []),
        }
        for cap in sorted(draft_counts.keys())
    ]
    profile_complete = bool(ready.get("profile_complete"))
    return {
        "schema": "eval.p1_regression_status.v1",
        "ok": bool(ready.get("ok")),
        "profile_id": PROFILE_ID,
        "pack_status": status or str(meta.get("status") or "draft"),
        "quota_inventory_ok": n_gaps == 0,
        "profile_complete": profile_complete,
        "case_count": len(bank),
        "review_status_counts": dict(sorted(review_counts.items())),
        "purpose_ok_or_better": purpose_ok_n,
        "draft_pending": int(sum(draft_counts.values())),
        "draft_by_capability": draft_checklist,
        "checks": ready.get("checks") or [],
        "blockers": ready.get("blockers") or [],
        "coverage": ready.get("coverage") or {},
        "snapshot": ready.get("snapshot") or {},
        "next_action": (
            "claim/Certification remain closed; workspace promote optional"
            if profile_complete
            else (
                "Eval → Case Pack → Promote agent.capability "
                "(stamps purpose_ok → freeze; claim stays false)"
            )
        ),
        "review_links": {
            "case_packs_tab": "/eval?tab=case-packs",
            "case_editor_tab": "/eval?tab=case-editor",
        },
        "accuracy_claim": False,
        "claim_eligible": False,
        "certification_eligible": False,
        "honesty": (
            "P1 content quotas are inventory-complete when quota_inventory_ok; "
            + (
                "seed purpose_ok + pack.meta frozen for profile_complete; "
                if profile_complete
                else "human purpose_ok/freeze is still required for profile_complete; "
            )
            + "draft_by_capability is a review checklist only; "
            "claim_eligible/accuracy_claim/certification stay false."
        ),
    }


def eval_prompt_capability_catalog() -> list:
    """Prompt SubjectAdapter capability catalog (prompt v1 subset)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("prompt").capability_catalog()


def eval_validate_prompt_case(case: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """PromptSubjectAdapter.validate_case — purpose + lexical criteria gate.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("prompt").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "prompt"}


def eval_validate_prompt_capability_bank() -> Dict[str, Any]:
    """Validate curated prompt.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.prompt_capability_bank import validate_prompt_capability_bank

    return validate_prompt_capability_bank()


def eval_list_prompt_capability_cases() -> list:
    """List prompt.capability curated cases."""
    from core.apps.eval.service.prompt_capability_bank import build_prompt_capability_cases

    return build_prompt_capability_cases()


def eval_run_prompt_capability_smoke(
    *, limit: int = 50
) -> Dict[str, Any]:
    """Fixture execute+judge smoke over prompt.capability bank (≠ live/accuracy).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.prompt_capability_bank import run_prompt_capability_smoke

    return run_prompt_capability_smoke(limit=limit)


def eval_prompt_regression_profile() -> Dict[str, Any]:
    """prompt.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.prompt_capability_bank import prompt_regression_profile

    return prompt_regression_profile()


def eval_prompt_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Prompt Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.prompt_capability_bank import prompt_regression_status

    return prompt_regression_status(draft_sample_limit=draft_sample_limit)


def eval_workflow_capability_catalog() -> list:
    """Workflow SubjectAdapter capability catalog (workflow v1 subset)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("workflow").capability_catalog()


def eval_validate_workflow_case(case: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """WorkflowSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("workflow").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "workflow"}


def eval_validate_workflow_capability_bank() -> Dict[str, Any]:
    """Validate curated workflow.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.workflow_capability_bank import (
        validate_workflow_capability_bank,
    )

    return validate_workflow_capability_bank()


def eval_list_workflow_capability_cases() -> list:
    """List workflow.capability curated cases."""
    from core.apps.eval.service.workflow_capability_bank import (
        build_workflow_capability_cases,
    )

    return build_workflow_capability_cases()


def eval_run_workflow_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture execute+judge smoke over workflow.capability bank (≠ live/accuracy).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.workflow_capability_bank import (
        run_workflow_capability_smoke,
    )

    return run_workflow_capability_smoke(limit=limit)


def eval_workflow_regression_profile() -> Dict[str, Any]:
    """workflow.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.workflow_capability_bank import (
        workflow_regression_profile,
    )

    return workflow_regression_profile()


def eval_workflow_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Workflow Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.workflow_capability_bank import (
        workflow_regression_status,
    )

    return workflow_regression_status(draft_sample_limit=draft_sample_limit)


def eval_model_capability_catalog() -> list:
    """Model SubjectAdapter capability catalog (model v1 subset)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("model").capability_catalog()


def eval_validate_model_case(case: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """ModelSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("model").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "model"}


def eval_validate_model_capability_bank() -> Dict[str, Any]:
    """Validate curated model.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.model_capability_bank import (
        validate_model_capability_bank,
    )

    return validate_model_capability_bank()


def eval_list_model_capability_cases() -> list:
    """List model.capability curated cases."""
    from core.apps.eval.service.model_capability_bank import (
        build_model_capability_cases,
    )

    return build_model_capability_cases()


def eval_run_model_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture execute+judge smoke over model.capability bank (≠ live/accuracy).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.model_capability_bank import (
        run_model_capability_smoke,
    )

    return run_model_capability_smoke(limit=limit)


def eval_model_regression_profile() -> Dict[str, Any]:
    """model.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.model_capability_bank import model_regression_profile

    return model_regression_profile()


def eval_model_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Model Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.model_capability_bank import model_regression_status

    return model_regression_status(draft_sample_limit=draft_sample_limit)


def eval_kb_capability_catalog() -> list:
    """KB SubjectAdapter capability catalog (kb v1 subset; ≠ OBJECT_TYPES)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("kb").capability_catalog()


def eval_validate_kb_case(case: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """KbSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("kb").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "kb"}


def eval_validate_kb_capability_bank() -> Dict[str, Any]:
    """Validate curated kb.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.kb_capability_bank import (
        validate_kb_capability_bank,
    )

    return validate_kb_capability_bank()


def eval_list_kb_capability_cases() -> list:
    """List kb.capability curated cases."""
    from core.apps.eval.service.kb_capability_bank import (
        build_kb_capability_cases,
    )

    return build_kb_capability_cases()


def eval_run_kb_capability_smoke(*, limit: int = 20) -> Dict[str, Any]:
    """Fixture execute+judge smoke over kb.capability bank (≠ live RAG accuracy).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.kb_capability_bank import (
        run_kb_capability_smoke,
    )

    return run_kb_capability_smoke(limit=limit)


def eval_kb_regression_profile() -> Dict[str, Any]:
    """kb.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.kb_capability_bank import kb_regression_profile

    return kb_regression_profile()


def eval_kb_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """KB Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.kb_capability_bank import kb_regression_status

    return kb_regression_status(draft_sample_limit=draft_sample_limit)


def eval_code_review_capability_catalog() -> list:
    """Code Review SubjectAdapter capability catalog (≠ OBJECT_TYPES)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("code_review").capability_catalog()


def eval_validate_code_review_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CodeReviewSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("code_review").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "code_review"}


def eval_validate_code_review_capability_bank() -> Dict[str, Any]:
    """Validate curated code_review.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.code_review_capability_bank import (
        validate_code_review_capability_bank,
    )

    return validate_code_review_capability_bank()


def eval_list_code_review_capability_cases() -> list:
    """List code_review.capability curated cases."""
    from core.apps.eval.service.code_review_capability_bank import (
        build_code_review_capability_cases,
    )

    return build_code_review_capability_cases()


def eval_run_code_review_capability_smoke(*, limit: int = 20) -> Dict[str, Any]:
    """Fixture execute+judge smoke over code_review.capability (≠ live E2E).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.code_review_capability_bank import (
        run_code_review_capability_smoke,
    )

    return run_code_review_capability_smoke(limit=limit)


def eval_code_review_regression_profile() -> Dict[str, Any]:
    """code_review.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.code_review_capability_bank import (
        code_review_regression_profile,
    )

    return code_review_regression_profile()


def eval_code_review_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Code Review Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.code_review_capability_bank import (
        code_review_regression_status,
    )

    return code_review_regression_status(draft_sample_limit=draft_sample_limit)


def eval_xiaozhu_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """小朱 Subject 回归配额快照（claim 恒 false）。

    Args:
        draft_sample_limit: 每 cap draft 样本上限。
    """
    from core.apps.eval.service.xiaozhu_capability_bank import (
        xiaozhu_regression_status,
    )

    return xiaozhu_regression_status(draft_sample_limit=draft_sample_limit)


def eval_xiaozhu_capability_smoke(*, limit: int = 40) -> Dict[str, Any]:
    """小朱 capability fixture smoke（跳过 runtime=live）。

    Args:
        limit: 最多跑多少 case。
    """
    from core.apps.eval.service.xiaozhu_capability_bank import (
        run_xiaozhu_capability_smoke,
    )

    return run_xiaozhu_capability_smoke(limit=limit)


def eval_xiaozhu_capability_live_smoke(
    *,
    limit: int = 4,
    tenant_id: str = "eval-v1",
) -> Dict[str, Any]:
    """小朱薄 B live holdout：真调 generate_answer；claim 恒 false。

    Args:
        limit: 最多几题（硬顶 8）。
        tenant_id: 租户。
    """
    from core.apps.eval.service.xiaozhu_capability_bank import (
        run_xiaozhu_capability_live_smoke,
    )

    return run_xiaozhu_capability_live_smoke(limit=limit, tenant_id=tenant_id)


def eval_xiaozhu_orientation_coverage_draft(
    *,
    purposes: Optional[Dict[str, str]] = None,
    layer_a_routes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """PURPOSE×意图槽缺口清单（只列缺，不自动灌题）。

    Args:
        purposes: route→本页目的。
        layer_a_routes: Layer A deep 路由。
    """
    from core.apps.eval.service.xiaozhu_capability_bank import (
        xiaozhu_orientation_coverage_draft,
    )

    return xiaozhu_orientation_coverage_draft(
        purposes=purposes,
        layer_a_routes=layer_a_routes,
    )


def eval_session_capability_catalog() -> list:
    """Session SubjectAdapter capability catalog (≠ OBJECT_TYPES)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("session").capability_catalog()


def eval_validate_session_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SessionSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("session").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "session"}


def eval_validate_session_capability_bank() -> Dict[str, Any]:
    """Validate curated session.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.session_capability_bank import (
        validate_session_capability_bank,
    )

    return validate_session_capability_bank()


def eval_list_session_capability_cases() -> list:
    """List session.capability curated cases."""
    from core.apps.eval.service.session_capability_bank import (
        build_session_capability_cases,
    )

    return build_session_capability_cases()


def eval_run_session_capability_smoke(*, limit: int = 20) -> Dict[str, Any]:
    """Fixture execute+judge smoke over session.capability (≠ long-horizon Agent).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.session_capability_bank import (
        run_session_capability_smoke,
    )

    return run_session_capability_smoke(limit=limit)


def eval_session_regression_profile() -> Dict[str, Any]:
    """session.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.session_capability_bank import (
        session_regression_profile,
    )

    return session_regression_profile()


def eval_session_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Session Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.session_capability_bank import (
        session_regression_status,
    )

    return session_regression_status(draft_sample_limit=draft_sample_limit)


def eval_tool_capability_catalog() -> list:
    """Tool/MCP SubjectAdapter capability catalog (≠ OBJECT_TYPES)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("tool").capability_catalog()


def eval_validate_tool_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """ToolSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("tool").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "tool"}


def eval_validate_tool_capability_bank() -> Dict[str, Any]:
    """Validate curated tool.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.tool_capability_bank import (
        validate_tool_capability_bank,
    )

    return validate_tool_capability_bank()


def eval_list_tool_capability_cases() -> list:
    """List tool.capability curated cases."""
    from core.apps.eval.service.tool_capability_bank import (
        build_tool_capability_cases,
    )

    return build_tool_capability_cases()


def eval_run_tool_capability_smoke(*, limit: int = 20) -> Dict[str, Any]:
    """Fixture execute+judge smoke over tool.capability (≠ live tools/MCP).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.tool_capability_bank import (
        run_tool_capability_smoke,
    )

    return run_tool_capability_smoke(limit=limit)


def eval_tool_regression_profile() -> Dict[str, Any]:
    """tool.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.tool_capability_bank import tool_regression_profile

    return tool_regression_profile()


def eval_tool_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Tool Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.tool_capability_bank import tool_regression_status

    return tool_regression_status(draft_sample_limit=draft_sample_limit)


def eval_multi_agent_capability_catalog() -> list:
    """Multi-Agent SubjectAdapter capability catalog (≠ OBJECT_TYPES)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("multi_agent").capability_catalog()


def eval_validate_multi_agent_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """MultiAgentSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("multi_agent").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "multi_agent"}


def eval_validate_multi_agent_capability_bank() -> Dict[str, Any]:
    """Validate curated multi_agent.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.multi_agent_capability_bank import (
        validate_multi_agent_capability_bank,
    )

    return validate_multi_agent_capability_bank()


def eval_list_multi_agent_capability_cases() -> list:
    """List multi_agent.capability curated cases."""
    from core.apps.eval.service.multi_agent_capability_bank import (
        build_multi_agent_capability_cases,
    )

    return build_multi_agent_capability_cases()


def eval_run_multi_agent_capability_smoke(*, limit: int = 20) -> Dict[str, Any]:
    """Fixture handoff-path smoke over multi_agent.capability (≠ live M2 runtime).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.multi_agent_capability_bank import (
        run_multi_agent_capability_smoke,
    )

    return run_multi_agent_capability_smoke(limit=limit)


def eval_multi_agent_regression_profile() -> Dict[str, Any]:
    """multi_agent.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.multi_agent_capability_bank import (
        multi_agent_regression_profile,
    )

    return multi_agent_regression_profile()


def eval_multi_agent_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Multi-Agent Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.multi_agent_capability_bank import (
        multi_agent_regression_status,
    )

    return multi_agent_regression_status(draft_sample_limit=draft_sample_limit)


def eval_skill_capability_catalog() -> list:
    """Skill SubjectAdapter capability catalog (OBJECT_TYPES skill)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("skill").capability_catalog()


def eval_validate_skill_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SkillSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("skill").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "skill"}


def eval_validate_skill_capability_bank() -> Dict[str, Any]:
    """Validate curated skill.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.skill_capability_bank import (
        validate_skill_capability_bank,
    )

    return validate_skill_capability_bank()


def eval_list_skill_capability_cases() -> list:
    """List skill.capability curated cases."""
    from core.apps.eval.service.skill_capability_bank import (
        build_skill_capability_cases,
    )

    return build_skill_capability_cases()


def eval_run_skill_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture lexical smoke over skill.capability (≠ live core_skill_execute).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.skill_capability_bank import (
        run_skill_capability_smoke,
    )

    return run_skill_capability_smoke(limit=limit)


def eval_skill_regression_profile() -> Dict[str, Any]:
    """skill.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.skill_capability_bank import skill_regression_profile

    return skill_regression_profile()


def eval_skill_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Skill Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.skill_capability_bank import skill_regression_status

    return skill_regression_status(draft_sample_limit=draft_sample_limit)


def eval_generated_app_capability_catalog() -> list:
    """Generated-App SubjectAdapter capability catalog (OBJECT_TYPES generated_app)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("generated_app").capability_catalog()


def eval_validate_generated_app_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """GeneratedAppSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("generated_app").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "generated_app"}


def eval_validate_generated_app_capability_bank() -> Dict[str, Any]:
    """Validate curated generated_app.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.generated_app_capability_bank import (
        validate_generated_app_capability_bank,
    )

    return validate_generated_app_capability_bank()


def eval_list_generated_app_capability_cases() -> list:
    """List generated_app.capability curated cases."""
    from core.apps.eval.service.generated_app_capability_bank import (
        build_generated_app_capability_cases,
    )

    return build_generated_app_capability_cases()


def eval_run_generated_app_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture lexical smoke over generated_app.capability (≠ live Pi / runs_eval).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.generated_app_capability_bank import (
        run_generated_app_capability_smoke,
    )

    return run_generated_app_capability_smoke(limit=limit)


def eval_generated_app_regression_profile() -> Dict[str, Any]:
    """generated_app.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.generated_app_capability_bank import (
        generated_app_regression_profile,
    )

    return generated_app_regression_profile()


def eval_generated_app_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Generated-App Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.generated_app_capability_bank import (
        generated_app_regression_status,
    )

    return generated_app_regression_status(draft_sample_limit=draft_sample_limit)


def eval_api_capability_catalog() -> list:
    """API SubjectAdapter capability catalog (OBJECT_TYPES api)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("api").capability_catalog()


def eval_validate_api_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """ApiSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("api").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "api"}


def eval_validate_api_capability_bank() -> Dict[str, Any]:
    """Validate curated api.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.api_capability_bank import validate_api_capability_bank

    return validate_api_capability_bank()


def eval_list_api_capability_cases() -> list:
    """List api.capability curated cases."""
    from core.apps.eval.service.api_capability_bank import build_api_capability_cases

    return build_api_capability_cases()


def eval_run_api_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture lexical smoke over api.capability (≠ live external_pull).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.api_capability_bank import run_api_capability_smoke

    return run_api_capability_smoke(limit=limit)


def eval_api_regression_profile() -> Dict[str, Any]:
    """api.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.api_capability_bank import api_regression_profile

    return api_regression_profile()


def eval_api_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """API Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.api_capability_bank import api_regression_status

    return api_regression_status(draft_sample_limit=draft_sample_limit)


def eval_dataset_capability_catalog() -> list:
    """Dataset SubjectAdapter capability catalog (OBJECT_TYPES dataset)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("dataset").capability_catalog()


def eval_validate_dataset_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """DatasetSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("dataset").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "dataset"}


def eval_validate_dataset_capability_bank() -> Dict[str, Any]:
    """Validate curated dataset.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.dataset_capability_bank import (
        validate_dataset_capability_bank,
    )

    return validate_dataset_capability_bank()


def eval_list_dataset_capability_cases() -> list:
    """List dataset.capability curated cases."""
    from core.apps.eval.service.dataset_capability_bank import (
        build_dataset_capability_cases,
    )

    return build_dataset_capability_cases()


def eval_run_dataset_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture lexical smoke over dataset.capability (≠ typed Plan dataset_assert).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.dataset_capability_bank import (
        run_dataset_capability_smoke,
    )

    return run_dataset_capability_smoke(limit=limit)


def eval_dataset_regression_profile() -> Dict[str, Any]:
    """dataset.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.dataset_capability_bank import (
        dataset_regression_profile,
    )

    return dataset_regression_profile()


def eval_dataset_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """Dataset Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.dataset_capability_bank import (
        dataset_regression_status,
    )

    return dataset_regression_status(draft_sample_limit=draft_sample_limit)


def eval_system_capability_catalog() -> list:
    """System SubjectAdapter capability catalog (OBJECT_TYPES system)."""
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    return get_subject_adapter("system").capability_catalog()


def eval_validate_system_case(
    case: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """SystemSubjectAdapter.validate_case.

    Args:
        case: case 参数。
    """
    from core.apps.eval.service.subject_adapter import get_subject_adapter

    errors = get_subject_adapter("system").validate_case(case or {})
    return {"ok": not errors, "errors": errors, "subject_kind": "system"}


def eval_validate_system_capability_bank() -> Dict[str, Any]:
    """Validate curated system.capability seed bank (draft; claim=false)."""
    from core.apps.eval.service.system_capability_bank import (
        validate_system_capability_bank,
    )

    return validate_system_capability_bank()


def eval_list_system_capability_cases() -> list:
    """List system.capability curated cases."""
    from core.apps.eval.service.system_capability_bank import (
        build_system_capability_cases,
    )

    return build_system_capability_cases()


def eval_run_system_capability_smoke(*, limit: int = 50) -> Dict[str, Any]:
    """Fixture lexical smoke over system.capability (≠ system_plan_ops).

    Args:
        limit: 返回条数上限。
    """
    from core.apps.eval.service.system_capability_bank import (
        run_system_capability_smoke,
    )

    return run_system_capability_smoke(limit=limit)


def eval_system_regression_profile() -> Dict[str, Any]:
    """system.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.system_capability_bank import (
        system_regression_profile,
    )

    return system_regression_profile()


def eval_system_regression_status(
    *, draft_sample_limit: int = 5
) -> Dict[str, Any]:
    """System Subject regression honesty snapshot (quotas vs bank; claim closed).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
    """
    from core.apps.eval.service.system_capability_bank import (
        system_regression_status,
    )

    return system_regression_status(draft_sample_limit=draft_sample_limit)


def eval_subject_regression_inventory(
    *,
    draft_sample_limit: int = 5,
    workspace_id: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """Cross-Subject regression honesty inventory (claim stays false).

    Args:
        draft_sample_limit: draft_sample_limit 参数。
        workspace_id: 工作区 ID。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.subject_regression_inventory import (
        subject_regression_inventory,
    )

    return subject_regression_inventory(
        draft_sample_limit=draft_sample_limit,
        workspace_id=workspace_id,
        caller_workspace_id=caller_workspace_id,
    )


def eval_content_purpose_ok_inventory() -> Dict[str, Any]:
    """ADR P1 content_purpose_ok matrix across Subject seed banks (claim closed)."""
    from core.apps.eval.service.content_purpose_ok import content_purpose_ok_inventory

    return content_purpose_ok_inventory()


def eval_content_purpose_ok_for_subject(subject_kind: str) -> Dict[str, Any]:
    """ADR P1 content_purpose_ok audit for one Subject seed bank (claim closed).

    Args:
        subject_kind: subject_kind 参数。
    """
    from core.apps.eval.service.content_purpose_ok import content_purpose_ok_for_subject

    return content_purpose_ok_for_subject(subject_kind)


def eval_validate_agent_capability_bank() -> Dict[str, Any]:
    """P1: validate curated agent.capability Regression seed bank (draft)."""
    from core.apps.eval.service.capability_case_bank import validate_agent_capability_bank

    return validate_agent_capability_bank()


def eval_list_agent_capability_cases() -> list:
    """P1: list agent.capability curated cases (canonical caps + test_purpose)."""
    from core.apps.eval.service.capability_case_bank import build_agent_capability_cases

    return build_agent_capability_cases()


def eval_agent_regression_profile() -> Dict[str, Any]:
    """P1: agent.regression.v1 Suite Profile (claim_eligible=false)."""
    from core.apps.eval.service.capability_case_bank import agent_regression_profile

    return agent_regression_profile()


def eval_list_suite_profiles() -> list:
    """P2/P4: list agent + Subject Suite Profiles (claim closed)."""
    from core.apps.eval.service.capability_case_bank import list_suite_profiles

    return list_suite_profiles()


def eval_get_suite_profile(profile_id: str = "") -> Dict[str, Any]:
    """P2/P4: resolve agent or Subject Suite Profile by id.

    Args:
        profile_id: profile 标识。
    """
    from core.apps.eval.service.capability_case_bank import get_suite_profile

    return get_suite_profile(profile_id)


def eval_subject_suite_profile_inventory() -> Dict[str, Any]:
    """ADR P2: discoverable Subject Suite Profiles honesty snapshot."""
    from core.apps.eval.service.subject_suite_profiles import (
        subject_suite_profile_inventory,
    )

    return subject_suite_profile_inventory()


def eval_benchmark_readiness(
    *,
    min_per_capability: Optional[int] = None,
    compile_plan: bool = True,
    cases: Optional[list] = None,
    profile_id: str = "",
    profile: Optional[Dict[str, Any]] = None,
    subject_kind: str = "",
) -> Dict[str, Any]:
    """P4: benchmark coverage + holdout compile disclosure (claim closed).

    Args:
        min_per_capability: min_per_capability 参数。
        compile_plan: compile_plan 参数。
        cases: cases 参数。
        profile_id: profile 标识。
        profile: 评测 profile。
        subject_kind: subject_kind 参数。
    """
    from core.apps.eval.service.capability_p4_gate import benchmark_readiness_report

    return benchmark_readiness_report(
        cases=cases,
        profile=profile,
        profile_id=profile_id,
        subject_kind=subject_kind,
        min_per_capability=min_per_capability,
        compile_plan=compile_plan,
    )


def eval_p4_status(
    *,
    min_per_capability: Optional[int] = None,
    compile_plan: bool = True,
    threshold: float = 0.8,
    profile_id: str = "",
    profile: Optional[Dict[str, Any]] = None,
    subject_kind: str = "",
) -> Dict[str, Any]:
    """P4 honesty snapshot: benchmark quotas/holdout + judge engineering bar.

    Args:
        min_per_capability: min_per_capability 参数。
        compile_plan: compile_plan 参数。
        threshold: threshold 参数。
        profile_id: profile 标识。
        profile: 评测 profile。
        subject_kind: subject_kind 参数。
    """
    from core.apps.eval.service.capability_p4_gate import (
        benchmark_readiness_report,
        evaluate_judge_calibration_gate,
    )

    bench = benchmark_readiness_report(
        min_per_capability=min_per_capability,
        compile_plan=compile_plan,
        profile_id=profile_id,
        profile=profile,
        subject_kind=subject_kind,
    )
    judge = evaluate_judge_calibration_gate(threshold=threshold)
    plan = bench.get("plan") if isinstance(bench.get("plan"), dict) else {}
    selection = plan.get("selection") if isinstance(plan.get("selection"), dict) else {}
    hold = selection.get("holdout") if isinstance(selection.get("holdout"), dict) else {}
    coverage = bench.get("coverage") if isinstance(bench.get("coverage"), dict) else {}
    return {
        "schema": "eval.p4_status.v1",
        "ok": bool(bench.get("ok")) and bool(judge.get("ok")),
        "subject_kind": bench.get("subject_kind"),
        "profile_id": bench.get("profile_id"),
        "ready_for_benchmark_quotas": bool(bench.get("ready_for_benchmark_quotas")),
        "n_gaps": int(coverage.get("n_gaps") or 0),
        "case_count": int(coverage.get("case_count") or 0),
        "holdout": {
            "enabled": bool(hold.get("enabled")),
            "n_holdout": int(hold.get("n_holdout") or 0),
            "n_eval": int(hold.get("n_eval") or 0),
        },
        "manifest_case_count": len(plan.get("sample_manifest") or []),
        "manifest_hash": plan.get("manifest_hash"),
        "judge_gate": {
            "meets_engineering_bar": bool(judge.get("meets_engineering_bar")),
            "agreement": judge.get("agreement"),
            "threshold": judge.get("threshold"),
            "report_only": True,
        },
        "next_action": (
            "Eval → Case Pack → Open judge calibration / holdout; "
            "benchmark quotas may be ready while judge bar stays unmet"
        ),
        "review_links": {
            "case_packs_tab": "/eval?tab=case-packs",
            "p1_regression_tab": "/eval?tab=p1-regression",
        },
        "accuracy_claim": False,
        "claim_eligible": False,
        "report_only": True,
        "honesty": (
            "P4 is coverage/holdout + engineering judge bar only; "
            "ready_for_benchmark_quotas≠accuracy; meets_engineering_bar≠claim; "
            "ADR §6.2 threshold remains owner-open; Certification closed."
        ),
    }


def eval_judge_calibration_gate(
    *,
    workspace_id: str = "",
    ticket_id: str = "",
    threshold: float = 0.8,
    caller_workspace_id: str = "",
    ratings: Optional[list] = None,
) -> Dict[str, Any]:
    """P4: engineering judge agreement gate — always report_only / claim=false.

    Args:
        workspace_id: 工作区 ID。
        ticket_id: ticket 标识。
        threshold: threshold 参数。
        caller_workspace_id: caller_workspace 标识。
        ratings: ratings 参数。
    """
    from core.apps.eval.service.capability_p4_gate import (
        evaluate_judge_calibration_gate,
        judge_calibration_gate_for_ticket,
    )

    if ticket_id and workspace_id:
        return judge_calibration_gate_for_ticket(
            workspace_id=workspace_id,
            ticket_id=ticket_id,
            threshold=threshold,
            caller_workspace_id=caller_workspace_id or workspace_id,
        )
    return evaluate_judge_calibration_gate(
        ratings=ratings,
        threshold=threshold,
    )


def eval_open_capability_judge_calibration(
    *,
    workspace_id: str,
    pack_id: str = "",
    version: str = "",
    sample_n: int = 8,
    notes: str = "",
    caller_workspace_id: str = "",
    profile_id: str = "",
    profile: Optional[Dict[str, Any]] = None,
    subject_kind: str = "",
    cases: Optional[list] = None,
) -> Dict[str, Any]:
    """P4: open judge calibration ticket against Subject bank sample.

    Args:
        workspace_id: 工作区 ID。
        pack_id: pack 标识。
        version: version 参数。
        sample_n: sample_n 参数。
        notes: notes 参数。
        caller_workspace_id: caller_workspace 标识。
        profile_id: profile 标识。
        profile: 评测 profile。
        subject_kind: subject_kind 参数。
        cases: cases 参数。
    """
    from core.apps.eval.service.capability_p4_gate import open_capability_judge_calibration

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "sample_n": sample_n,
        "notes": notes,
        "caller_workspace_id": caller_workspace_id or workspace_id,
        "profile_id": profile_id,
        "profile": profile,
        "subject_kind": subject_kind,
        "cases": cases,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return open_capability_judge_calibration(**kwargs)


def eval_promote_agent_capability_bank(
    *,
    workspace_id: str,
    reviewer: str = "",
    frozen_by: str = "",
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
    notes: str = "",
) -> Dict[str, Any]:
    """P1 closeout: validate → draft → review → freeze agent.capability (claim=false).

    Args:
        workspace_id: 工作区 ID。
        reviewer: reviewer 参数。
        frozen_by: frozen_by 参数。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
        notes: notes 参数。
    """
    from core.apps.eval.service.capability_case_bank import promote_agent_capability_bank

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "reviewer": reviewer,
        "frozen_by": frozen_by,
        "caller_workspace_id": caller_workspace_id,
        "notes": notes,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return promote_agent_capability_bank(**kwargs)


def eval_list_promotable_subject_kinds() -> list:
    """Subject kinds with seed bank promote path (claim stays false)."""
    from core.apps.eval.service.subject_capability_promote import (
        list_promotable_subject_kinds,
    )

    return list_promotable_subject_kinds()


def eval_promote_subject_capability_bank(
    *,
    subject_kind: str,
    workspace_id: str,
    reviewer: str = "",
    frozen_by: str = "",
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
    notes: str = "",
) -> Dict[str, Any]:
    """Promote any Subject seed bank → purpose_ok → freeze (claim=false).

    Args:
        subject_kind: subject_kind 参数。
        workspace_id: 工作区 ID。
        reviewer: reviewer 参数。
        frozen_by: frozen_by 参数。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
        notes: notes 参数。
    """
    from core.apps.eval.service.subject_capability_promote import (
        promote_subject_capability_bank,
    )

    kwargs: Dict[str, Any] = {
        "subject_kind": subject_kind,
        "workspace_id": workspace_id,
        "reviewer": reviewer,
        "frozen_by": frozen_by,
        "caller_workspace_id": caller_workspace_id,
        "notes": notes,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return promote_subject_capability_bank(**kwargs)


def eval_promote_all_subject_capability_banks(
    *,
    workspace_id: str,
    reviewer: str = "",
    frozen_by: str = "",
    caller_workspace_id: str = "",
    notes: str = "",
) -> Dict[str, Any]:
    """Promote all Subject seed banks into one workspace (claim=false).

    Args:
        workspace_id: 工作区 ID。
        reviewer: reviewer 参数。
        frozen_by: frozen_by 参数。
        caller_workspace_id: caller_workspace 标识。
        notes: notes 参数。
    """
    from core.apps.eval.service.subject_capability_promote import (
        promote_all_subject_capability_banks,
    )

    return promote_all_subject_capability_banks(
        workspace_id=workspace_id,
        reviewer=reviewer,
        frozen_by=frozen_by,
        caller_workspace_id=caller_workspace_id,
        notes=notes,
    )


def eval_stamp_subject_seed_purpose_ok(
    *,
    subject_kind: str,
    reviewer: str = "owner",
) -> Dict[str, Any]:
    """Stamp purpose_ok into Subject seed cases/*.json (no freeze; claim=false).

    Args:
        subject_kind: subject_kind 参数。
        reviewer: reviewer 参数。
    """
    from core.apps.eval.service.subject_capability_promote import (
        stamp_subject_seed_purpose_ok,
    )

    return stamp_subject_seed_purpose_ok(
        subject_kind=subject_kind, reviewer=reviewer
    )


def eval_stamp_all_subject_seed_purpose_ok(
    *, reviewer: str = "owner"
) -> Dict[str, Any]:
    """Stamp purpose_ok on all non-agent Subject seed banks (claim=false).

    Args:
        reviewer: reviewer 参数。
    """
    from core.apps.eval.service.subject_capability_promote import (
        stamp_all_subject_seed_purpose_ok,
    )

    return stamp_all_subject_seed_purpose_ok(reviewer=reviewer)


def eval_freeze_subject_seed_pack_meta(
    *,
    subject_kind: str,
    reviewer: str = "owner",
) -> Dict[str, Any]:
    """Freeze Subject seed pack.meta.json after purpose_ok (claim=false).

    Args:
        subject_kind: subject_kind 参数。
        reviewer: reviewer 参数。
    """
    from core.apps.eval.service.subject_capability_promote import (
        freeze_subject_seed_pack_meta,
    )

    return freeze_subject_seed_pack_meta(
        subject_kind=subject_kind, reviewer=reviewer
    )


def eval_freeze_all_subject_seed_pack_meta(
    *, reviewer: str = "owner"
) -> Dict[str, Any]:
    """Freeze all non-agent Subject seed pack.meta.json (claim=false).

    Args:
        reviewer: reviewer 参数。
    """
    from core.apps.eval.service.subject_capability_promote import (
        freeze_all_subject_seed_pack_meta,
    )

    return freeze_all_subject_seed_pack_meta(reviewer=reviewer)


def eval_compile_plan_from_suite_profile(
    *,
    profile: Optional[Dict[str, Any]] = None,
    profile_id: str = "",
    cases: Optional[list] = None,
    object_id: str = "",
    object_version: str = "0.1.0",
    require_content_purpose_ok: bool = True,
) -> Dict[str, Any]:
    """P2/P4: Suite Profile quotas → Plan v2 sample_manifest (claim_eligible=false).

    Args:
        profile: 评测 profile。
        profile_id: profile 标识。
        cases: cases 参数。
        object_id: object 标识。
        object_version: object_version 参数。
        require_content_purpose_ok: require_content_purpose_ok 参数。
    """
    from core.apps.eval.service.suite_profile_compile import compile_plan_from_suite_profile

    return compile_plan_from_suite_profile(
        profile=profile,
        profile_id=profile_id,
        cases=cases,
        object_id=object_id,
        object_version=object_version,
        require_content_purpose_ok=require_content_purpose_ok,
    )


async def eval_run_suite_profile_exam(
    *,
    profile_id: str = "agent.regression.v1",
    profile: Optional[Dict[str, Any]] = None,
    live: bool = False,
    model: str = "",
    run_key: str = "",
    object_id: str = "",
    object_version: str = "0.1.0",
    max_cases: int = 0,
    cases: Optional[list] = None,
    workspace_id: str = "",
) -> Dict[str, Any]:
    """Post-P4: execute only sample_manifest from Suite Profile Plan (claim closed).

    Args:
        profile_id: profile 标识。
        profile: 评测 profile。
        live: live 参数。
        model: 模型名。
        run_key: run_key 参数。
        object_id: object 标识。
        object_version: object_version 参数。
        max_cases: max_cases 参数。
        cases: cases 参数。
        workspace_id: 工作区 ID。
    """
    from core.apps.eval.service.suite_profile_exam import run_suite_profile_exam

    return await run_suite_profile_exam(
        profile_id=profile_id,
        profile=profile,
        cases=cases,
        live=bool(live),
        model=model,
        run_key=run_key,
        object_id=object_id,
        object_version=object_version,
        max_cases=max_cases,
        workspace_id=workspace_id,
    )


def eval_capability_heatmap(
    *,
    profile_id: str = "",
    profile: Optional[Dict[str, Any]] = None,
    exam: Optional[Dict[str, Any]] = None,
    cases: Optional[list] = None,
    subject_kind: str = "",
) -> Dict[str, Any]:
    """§8.4 capability coverage heatmap (claim closed; Subject-aware).

    Args:
        profile_id: profile 标识。
        profile: 评测 profile。
        exam: exam 参数。
        cases: cases 参数。
        subject_kind: subject_kind 参数。
    """
    from core.apps.eval.service.suite_profile_report import build_capability_heatmap

    return build_capability_heatmap(
        cases=cases,
        exam=exam,
        profile=profile,
        profile_id=profile_id,
        subject_kind=subject_kind,
    )


def eval_suite_profile_report(
    exam: Optional[Dict[str, Any]] = None,
    *,
    cases: Optional[list] = None,
) -> Dict[str, Any]:
    """Compose heatmap + §11 disclosure from an exam payload.

    Args:
        exam: exam 参数。
        cases: cases 参数。
    """
    from core.apps.eval.service.suite_profile_report import build_suite_profile_report

    return build_suite_profile_report(exam or {}, cases=cases)


def eval_certification_readiness(
    *,
    profile_id: str = "agent.benchmark.v1",
    profile: Optional[Dict[str, Any]] = None,
    subject_kind: str = "",
    pack_kind: str = "",
    pack_status: str = "",
    judge_agreement: Optional[Dict[str, Any]] = None,
    judge_threshold: float = 0.8,
    compile_plan: bool = True,
    cases: Optional[list] = None,
) -> Dict[str, Any]:
    """P5 pre-gate: §8.5 relative completeness; certification_eligible always false.

    Args:
        profile_id: profile 标识。
        profile: 评测 profile。
        subject_kind: subject_kind 参数。
        pack_kind: pack_kind 参数。
        pack_status: pack_status 参数。
        judge_agreement: judge_agreement 参数。
        judge_threshold: judge_threshold 参数。
        compile_plan: compile_plan 参数。
        cases: cases 参数。
    """
    from core.apps.eval.service.capability_cert_readiness import (
        evaluate_certification_readiness,
    )

    return evaluate_certification_readiness(
        profile_id=profile_id,
        profile=profile,
        subject_kind=subject_kind,
        cases=cases,
        pack_kind=pack_kind,
        pack_status=pack_status,
        judge_agreement=judge_agreement,
        judge_threshold=judge_threshold,
        compile_plan=compile_plan,
    )


def eval_analyze_capability_coverage(
    *,
    profile: Optional[Dict[str, Any]] = None,
    profile_id: str = "",
    subject_kind: str = "",
    min_per_capability: Optional[int] = None,
    cases: Optional[list] = None,
) -> Dict[str, Any]:
    """P3: capability have/need/gap inventory (claim closed; Subject-aware).

    Args:
        profile: 评测 profile。
        profile_id: profile 标识。
        subject_kind: subject_kind 参数。
        min_per_capability: min_per_capability 参数。
        cases: cases 参数。
    """
    from core.apps.eval.service.capability_coverage_fill import analyze_capability_coverage

    return analyze_capability_coverage(
        cases,
        profile=profile,
        profile_id=profile_id,
        subject_kind=subject_kind,
        min_per_capability=min_per_capability,
    )


def eval_generate_coverage_fill_candidates(
    *,
    profile: Optional[Dict[str, Any]] = None,
    profile_id: str = "",
    subject_kind: str = "",
    min_per_capability: Optional[int] = None,
    method: str = "mutation",
    seed: str = "7",
    ops: Optional[list] = None,
    cases: Optional[list] = None,
) -> Dict[str, Any]:
    """P3: draft fill candidates via factory mutation/template (not gold).

    Args:
        profile: 评测 profile。
        profile_id: profile 标识。
        subject_kind: subject_kind 参数。
        min_per_capability: min_per_capability 参数。
        method: method 参数。
        seed: seed 参数。
        ops: ops 参数。
        cases: cases 参数。
    """
    from core.apps.eval.service.capability_coverage_fill import (
        generate_coverage_fill_candidates,
    )

    return generate_coverage_fill_candidates(
        cases=cases,
        profile=profile,
        profile_id=profile_id,
        subject_kind=subject_kind,
        min_per_capability=min_per_capability,
        method=method,
        seed=seed,
        ops=ops,
    )


def eval_fill_capability_coverage(
    *,
    workspace_id: str,
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
    profile: Optional[Dict[str, Any]] = None,
    profile_id: str = "",
    subject_kind: str = "",
    min_per_capability: Optional[int] = None,
    method: str = "mutation",
    seed: str = "7",
    ops: Optional[list] = None,
    apply: bool = False,
    cases: Optional[list] = None,
) -> Dict[str, Any]:
    """P3: gap analyze → candidates → optional expand (claim_eligible=false).

    Args:
        workspace_id: 工作区 ID。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
        profile: 评测 profile。
        profile_id: profile 标识。
        subject_kind: subject_kind 参数。
        min_per_capability: min_per_capability 参数。
        method: method 参数。
        seed: seed 参数。
        ops: ops 参数。
        apply: apply 参数。
        cases: cases 参数。
    """
    from core.apps.eval.service.capability_coverage_fill import fill_capability_coverage

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "caller_workspace_id": caller_workspace_id,
        "profile": profile,
        "profile_id": profile_id,
        "subject_kind": subject_kind,
        "min_per_capability": min_per_capability,
        "method": method,
        "seed": seed,
        "ops": ops,
        "apply": apply,
        "cases": cases,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return fill_capability_coverage(**kwargs)


def eval_list_seed_capability_cases(*, capability_id: str = "") -> Dict[str, Any]:
    """Browse repo seed cases (read-only).

    Args:
        capability_id: capability 标识。
    """
    from core.apps.eval.service.capability_case_editor import list_seed_capability_cases

    return list_seed_capability_cases(capability_id=capability_id)


def eval_get_seed_capability_case(*, case_id: str) -> Dict[str, Any]:
    """eval_get_seed_capability_case。

    Args:
        case_id: case 标识。
    """
    from core.apps.eval.service.capability_case_editor import get_seed_capability_case

    return get_seed_capability_case(case_id=case_id)


def eval_list_workspace_pack_cases(
    *,
    workspace_id: str,
    pack_id: str = "",
    version: str = "",
    capability_id: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """eval_list_workspace_pack_cases。

    Args:
        workspace_id: 工作区 ID。
        pack_id: pack 标识。
        version: version 参数。
        capability_id: capability 标识。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.capability_case_editor import list_workspace_pack_cases

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "caller_workspace_id": caller_workspace_id or workspace_id,
        "capability_id": capability_id,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return list_workspace_pack_cases(**kwargs)


def eval_get_workspace_pack_case(
    *,
    workspace_id: str,
    case_id: str,
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """eval_get_workspace_pack_case。

    Args:
        workspace_id: 工作区 ID。
        case_id: case 标识。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.capability_case_editor import get_workspace_pack_case

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "case_id": case_id,
        "caller_workspace_id": caller_workspace_id or workspace_id,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return get_workspace_pack_case(**kwargs)


def eval_upsert_workspace_pack_case(
    *,
    workspace_id: str,
    case: Dict[str, Any],
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """eval_upsert_workspace_pack_case。

    Args:
        workspace_id: 工作区 ID。
        case: case 参数。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.capability_case_editor import upsert_workspace_pack_case

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "case": case,
        "caller_workspace_id": caller_workspace_id or workspace_id,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return upsert_workspace_pack_case(**kwargs)


def eval_delete_workspace_pack_case(
    *,
    workspace_id: str,
    case_id: str,
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """eval_delete_workspace_pack_case。

    Args:
        workspace_id: 工作区 ID。
        case_id: case 标识。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.capability_case_editor import delete_workspace_pack_case

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "case_id": case_id,
        "caller_workspace_id": caller_workspace_id or workspace_id,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return delete_workspace_pack_case(**kwargs)


def eval_open_capability_bank_editor(
    *,
    workspace_id: str,
    pack_id: str = "",
    version: str = "",
    caller_workspace_id: str = "",
    bump_if_frozen: bool = True,
) -> Dict[str, Any]:
    """eval_open_capability_bank_editor。

    Args:
        workspace_id: 工作区 ID。
        pack_id: pack 标识。
        version: version 参数。
        caller_workspace_id: caller_workspace 标识。
        bump_if_frozen: bump_if_frozen 参数。
    """
    from core.apps.eval.service.capability_case_editor import open_capability_bank_editor

    kwargs: Dict[str, Any] = {
        "workspace_id": workspace_id,
        "caller_workspace_id": caller_workspace_id or workspace_id,
        "bump_if_frozen": bump_if_frozen,
    }
    if pack_id:
        kwargs["pack_id"] = pack_id
    if version:
        kwargs["version"] = version
    return open_capability_bank_editor(**kwargs)


def eval_publish_draft_case_pack(
    *,
    pack_id: str,
    version: str,
    template: Optional[Dict[str, Any]] = None,
    variants: Optional[list] = None,
    cases: Optional[list] = None,
    workspace_id: str,
    caller_workspace_id: str = "",
    object_types: Optional[list] = None,
    kind: str = "curated",
) -> Dict[str, Any]:
    """P1.0 Case Factory: template/variants or raw cases → workspace draft pack.

    Args:
        pack_id: pack 标识。
        version: version 参数。
        template: template 参数。
        variants: variants 参数。
        cases: cases 参数。
        workspace_id: 工作区 ID。
        caller_workspace_id: caller_workspace 标识。
        object_types: object_types 参数。
        kind: kind 参数。
    """
    from core.apps.eval.service.case_factory import (
        generate_cases_from_template,
        publish_draft_workspace_pack,
    )

    if cases is not None:
        built = list(cases)
    else:
        built = generate_cases_from_template(
            dict(template or {}),
            variants=list(variants or [{}]),
        )
    return publish_draft_workspace_pack(
        pack_id=pack_id,
        version=version,
        cases=built,
        workspace_id=workspace_id,
        caller_workspace_id=caller_workspace_id or workspace_id,
        object_types=object_types,
        kind=kind,
    )


def eval_enqueue_case_pack_review(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    caller_workspace_id: str = "",
    notes: str = "",
) -> Dict[str, Any]:
    """P1.1: draft|rejected → in_review. claim_eligible stays false.

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        caller_workspace_id: caller_workspace 标识。
        notes: notes 参数。
    """
    from core.apps.eval.service.case_review_queue import enqueue_pack_for_review

    return enqueue_pack_for_review(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        caller_workspace_id=caller_workspace_id or workspace_id,
        notes=notes,
    )


def eval_list_case_pack_review_queue(
    *,
    workspace_id: str,
    caller_workspace_id: str = "",
    statuses: Optional[list] = None,
) -> Dict[str, Any]:
    """P1.1: list workspace packs in review queue statuses.

    Args:
        workspace_id: 工作区 ID。
        caller_workspace_id: caller_workspace 标识。
        statuses: statuses 参数。
    """
    from core.apps.eval.service.case_review_queue import list_review_queue

    return list_review_queue(
        workspace_id=workspace_id,
        caller_workspace_id=caller_workspace_id or workspace_id,
        statuses=statuses,
    )


def eval_submit_case_pack_review(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    decision: str,
    reviewer: str = "",
    notes: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P1.1: approve→reviewed / reject→rejected. Never freezes or opens claim.

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        decision: decision 参数。
        reviewer: reviewer 参数。
        notes: notes 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_review_queue import submit_review_decision

    return submit_review_decision(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        decision=decision,
        reviewer=reviewer,
        notes=notes,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_freeze_workspace_case_pack(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    caller_workspace_id: str = "",
    frozen_by: str = "",
    notes: str = "",
) -> Dict[str, Any]:
    """P1.2: reviewed → kind=frozen. claim_eligible stays false; no accuracy_claim.

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        caller_workspace_id: caller_workspace 标识。
        frozen_by: frozen_by 参数。
        notes: notes 参数。
    """
    from core.apps.eval.service.case_freeze import freeze_workspace_pack

    return freeze_workspace_pack(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        caller_workspace_id=caller_workspace_id or workspace_id,
        frozen_by=frozen_by,
        notes=notes,
    )


def eval_expand_draft_case_pack(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    cases: Optional[list] = None,
    template: Optional[Dict[str, Any]] = None,
    variants: Optional[list] = None,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P1.4: append cases into non-frozen draft/in_review/rejected pack.

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        cases: cases 参数。
        template: template 参数。
        variants: variants 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import expand_draft_workspace_pack

    return expand_draft_workspace_pack(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        cases=cases,
        template=template,
        variants=variants,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_bump_case_pack_version(
    *,
    pack_id: str,
    from_version: str,
    workspace_id: str,
    to_version: str = "",
    extra_cases: Optional[list] = None,
    template: Optional[Dict[str, Any]] = None,
    variants: Optional[list] = None,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P1.4: version++ → new draft curated (frozen source untouched).

    Args:
        pack_id: pack 标识。
        from_version: from_version 参数。
        workspace_id: 工作区 ID。
        to_version: to_version 参数。
        extra_cases: extra_cases 参数。
        template: template 参数。
        variants: variants 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import bump_workspace_pack_version

    return bump_workspace_pack_version(
        pack_id=pack_id,
        from_version=from_version,
        workspace_id=workspace_id,
        to_version=to_version,
        extra_cases=extra_cases,
        template=template,
        variants=variants,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_summarize_case_pack_coverage(
    *,
    workspace_id: str,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P1.4: workspace pack coverage inventory (not an accuracy claim).

    Args:
        workspace_id: 工作区 ID。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import summarize_workspace_pack_coverage

    return summarize_workspace_pack_coverage(
        workspace_id=workspace_id,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_mark_case_pack_holdout(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    case_ids: Optional[list] = None,
    ratio: float = 0.0,
    seed: str = "0",
    holdout: bool = True,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P2.0: mark holdout flags on non-frozen pack (rehash).

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        case_ids: case_ids 参数。
        ratio: ratio 参数。
        seed: seed 参数。
        holdout: holdout 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import mark_pack_holdout

    return mark_pack_holdout(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        case_ids=case_ids,
        ratio=ratio,
        seed=seed,
        holdout=holdout,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_publish_mutation_case_pack(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    seed_cases: list,
    ops: Optional[list] = None,
    seed: str = "0",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P2.0: deterministic mutations → kind=generated draft (claim closed).

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        seed_cases: seed_cases 参数。
        ops: ops 参数。
        seed: seed 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import build_mutation_draft_pack

    return build_mutation_draft_pack(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        seed_cases=seed_cases,
        ops=ops,
        seed=seed,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_publish_trace_case_pack(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    traces: list,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P2.0: trace dicts → kind=trace draft (claim closed).

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        traces: traces 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import build_trace_draft_pack

    return build_trace_draft_pack(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        traces=traces,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


async def eval_publish_llm_candidate_case_pack(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    theme: str,
    n: int = 3,
    category: str = "normal",
    seed: str = "0",
    model_name: str = "",
    dry: bool = False,
    llm_generate_fn=None,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.0: LLM/stub candidates → kind=generated draft (claim closed).

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        theme: theme 参数。
        n: n 参数。
        category: category 参数。
        seed: seed 参数。
        model_name: model_name 参数。
        dry: dry 参数。
        llm_generate_fn: llm_generate_fn 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import build_llm_candidate_draft_pack

    return await build_llm_candidate_draft_pack(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        theme=theme,
        n=n,
        category=category,
        seed=seed,
        model_name=model_name,
        dry=dry,
        llm_generate_fn=llm_generate_fn,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_propose_case_pack_difficulty(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    persist: bool = False,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.0: heuristic difficulty labels (not calibrated).

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        persist: persist 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import propose_pack_difficulty

    return propose_pack_difficulty(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        persist=persist,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_open_judge_calibration_ticket(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    sample_case_ids: Optional[list] = None,
    notes: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.1: persist judge calibration ticket — does not unlock claims.

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        sample_case_ids: sample_case_ids 参数。
        notes: notes 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import (
        open_judge_calibration_ticket_for_pack,
    )

    return open_judge_calibration_ticket_for_pack(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        sample_case_ids=sample_case_ids,
        notes=notes,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_calibrate_case_pack_difficulty(
    *,
    pack_id: str,
    version: str,
    workspace_id: str,
    labels: list,
    rater: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.1: human difficulty labels → pack (engineering calibrated; claim closed).

    Args:
        pack_id: pack 标识。
        version: version 参数。
        workspace_id: 工作区 ID。
        labels: labels 参数。
        rater: rater 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import calibrate_pack_difficulty

    return calibrate_pack_difficulty(
        pack_id=pack_id,
        version=version,
        workspace_id=workspace_id,
        labels=labels,
        rater=rater,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_record_judge_calibration_ratings(
    *,
    workspace_id: str,
    ticket_id: str,
    ratings: list,
    rater: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.1: append judge ratings + agreement (claim closed).

    Args:
        workspace_id: 工作区 ID。
        ticket_id: ticket 标识。
        ratings: ratings 参数。
        rater: rater 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import (
        record_judge_calibration_ratings_for_pack,
    )

    return record_judge_calibration_ratings_for_pack(
        workspace_id=workspace_id,
        ticket_id=ticket_id,
        ratings=ratings,
        rater=rater,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_close_judge_calibration_ticket(
    *,
    workspace_id: str,
    ticket_id: str,
    notes: str = "",
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.1: close judge ticket after ratings (claim closed).

    Args:
        workspace_id: 工作区 ID。
        ticket_id: ticket 标识。
        notes: notes 参数。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import (
        close_judge_calibration_ticket_for_pack,
    )

    return close_judge_calibration_ticket_for_pack(
        workspace_id=workspace_id,
        ticket_id=ticket_id,
        notes=notes,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_get_judge_calibration_ticket(
    *,
    workspace_id: str,
    ticket_id: str,
    caller_workspace_id: str = "",
) -> Dict[str, Any]:
    """P3.1: load persisted judge ticket.

    Args:
        workspace_id: 工作区 ID。
        ticket_id: ticket 标识。
        caller_workspace_id: caller_workspace 标识。
    """
    from core.apps.eval.service.case_pack_ops import (
        get_judge_calibration_ticket_for_pack,
    )

    return get_judge_calibration_ticket_for_pack(
        workspace_id=workspace_id,
        ticket_id=ticket_id,
        caller_workspace_id=caller_workspace_id or workspace_id,
    )


def eval_compile_evaluation_plan(
    *,
    agent_id: str = "",
    object_id: str = "",
    object_type: str = "agent",
    set_ids: Optional[list] = None,
    purpose: Optional[list] = None,
    include_special: bool = False,
    live: bool = False,
    capabilities: Optional[list] = None,
    tools: Optional[list] = None,
    permissions: Optional[list] = None,
    roles: Optional[list] = None,
    eval_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """P2/P3: compile Evaluation Plan for any object_type (same plan schema).

    Args:
        agent_id: Agent ID。
        object_id: object 标识。
        object_type: object_type 参数。
        set_ids: set_ids 参数。
        purpose: purpose 参数。
        include_special: include_special 参数。
        live: live 参数。
        capabilities: capabilities 参数。
        tools: tools 参数。
        permissions: permissions 参数。
        roles: roles 参数。
        eval_profile: eval_profile 参数。
    """
    from core.apps.eval.service.eval_plan import compile_plan_for_object

    oid = (object_id or agent_id or "").strip()
    if not oid:
        raise ValueError("object_id or agent_id required")
    ot = (object_type or "agent").strip() or "agent"
    plan = compile_plan_for_object(
        object_type=ot,
        object_id=oid,
        set_ids=set_ids,
        purpose=purpose,
        include_special=include_special,
        live=live,
        capabilities=capabilities,
        tools=tools,
        permissions=permissions,
        roles=roles,
        eval_profile=eval_profile,
    )
    src = None
    if isinstance(eval_profile, dict) and eval_profile.get("profile_source"):
        src = str(eval_profile.get("profile_source"))
    elif isinstance(plan.get("eval_profile_source"), str):
        src = plan.get("eval_profile_source")
    return {
        "ok": True,
        "accuracy_claim": False,
        "sufficiency_claim": False,
        "plan": plan,
        "target_contract": plan.get("target_contract"),
        "object_type": ot,
        "eval_profile_source": src,
    }


async def eval_resolve_agent_eval_profile(*, agent_id: str) -> Dict[str, Any]:
    """Resolve Agent eval_profile (explicit or derived skill/tool hints).

    Args:
        agent_id: Agent ID。
    """
    from core.apps.eval.service.eval_profile_resolve import resolve_agent_eval_profile

    profile = await resolve_agent_eval_profile(agent_id)
    return {
        "ok": True,
        "agent_id": agent_id,
        "eval_profile": profile,
        "accuracy_claim": False,
        "sufficiency_claim": False,
    }


def eval_list_external_targets(*, workspace_id: str) -> Dict[str, Any]:
    """List registered external http_chat_pull targets for a named workspace.

    Args:
        workspace_id: 工作区 ID。
    """
    from core.apps.eval.service.external_exam_ops import list_targets

    items = list_targets(workspace_id)
    return {
        "ok": True,
        "items": items,
        "total": len(items),
        "accuracy_claim": False,
        "honesty": "外部拉模式 · 仅对话文本结果；≠ 本机 live Agent；≠ 轨迹充分。",
    }


def eval_upsert_external_target(
    *,
    workspace_id: str,
    target_id: str,
    label: str = "",
    base_url: str = "",
    path: str = "/v1/chat",
    auth_header_name: str = "",
    auth_secret_env: str = "",
    timeout_ms: int = 30_000,
    response_mode: str = "aiplat_v0",
) -> Dict[str, Any]:
    """Register or update an external pull-mode chat target (SSRF-checked).

    Args:
        workspace_id: 工作区 ID。
        target_id: target 标识。
        label: label 参数。
        base_url: base_url 参数。
        path: 路径。
        auth_header_name: auth_header_name 参数。
        auth_secret_env: auth_secret_env 参数。
        timeout_ms: timeout_ms 参数。
        response_mode: response_mode 参数。
    """
    from core.apps.eval.service.external_exam_ops import register_target

    target = register_target(
        workspace_id,
        target_id=target_id,
        label=label,
        base_url=base_url,
        path=path,
        auth_header_name=auth_header_name,
        auth_secret_env=auth_secret_env,
        timeout_ms=timeout_ms,
        response_mode=response_mode,
    )
    return {"ok": True, "target": target, "accuracy_claim": False}


async def eval_run_external_exam(
    *,
    workspace_id: str,
    target_id: str,
    set_id: str,
    live: bool = False,
    max_tasks: int = 0,
    persist: bool = True,
) -> Dict[str, Any]:
    """Pull-mode exam against external HTTP chat target (not local ReAct).

    Args:
        workspace_id: 工作区 ID。
        target_id: target 标识。
        set_id: set 标识。
        live: live 参数。
        max_tasks: max_tasks 参数。
        persist: persist 参数。
    """
    from core.apps.eval.service.external_exam_ops import run_external_exam

    return await run_external_exam(
        workspace_id=workspace_id,
        target_id=target_id,
        set_id=set_id,
        live=live,
        max_tasks=max_tasks,
        persist=persist,
    )


def eval_run_generated_app_pi_smoke(
    *,
    source: str = "sample",
    project_id: str = "",
    app_home: str = "",
    live: bool = False,
    model: str = "",
    timeout_s: float = 90.0,
) -> Dict[str, Any]:
    """Generated-app Pi delivery smoke (offline structural or live pi CLI).

    Args:
        source: source 参数。
        project_id: project 标识。
        app_home: app_home 参数。
        live: live 参数。
        model: 模型名。
        timeout_s: timeout_s 参数。
    """
    from core.apps.eval.service.generated_app_pi_ops import run_generated_app_pi_smoke

    return run_generated_app_pi_smoke(
        source=source,
        project_id=project_id,
        app_home=app_home,
        live=live,
        model=model,
        timeout_s=timeout_s,
    )


async def eval_run_prompt_plan_exam(
    *,
    object_id: str = "prompt_under_test",
    set_ids: Optional[list] = None,
    purpose: Optional[list] = None,
    include_special: bool = False,
    live: bool = False,
    model: str = "",
    max_tasks_per_set: int = 20,
) -> Dict[str, Any]:
    """Prompt Plan-chain exam: compile plan + run prompt/* lexical/oracle sets.

    Args:
        object_id: object 标识。
        set_ids: set_ids 参数。
        purpose: purpose 参数。
        include_special: include_special 参数。
        live: live 参数。
        model: 模型名。
        max_tasks_per_set: max_tasks_per_set 参数。
    """
    from core.apps.eval.service.prompt_plan_ops import run_prompt_plan_exam

    return await run_prompt_plan_exam(
        object_id=object_id,
        set_ids=set_ids,
        purpose=purpose,
        include_special=include_special,
        live=live,
        model=model,
        max_tasks_per_set=max_tasks_per_set,
    )


async def eval_run_workflow_plan_exam(
    *,
    object_id: str = "workflow_under_test",
    set_ids: Optional[list] = None,
    purpose: Optional[list] = None,
    include_special: bool = False,
    live: bool = False,
    model: str = "",
    max_tasks_per_set: int = 20,
) -> Dict[str, Any]:
    """Workflow Plan-chain exam: compile plan + run workflow/* lexical sets.

    Args:
        object_id: object 标识。
        set_ids: set_ids 参数。
        purpose: purpose 参数。
        include_special: include_special 参数。
        live: live 参数。
        model: 模型名。
        max_tasks_per_set: max_tasks_per_set 参数。
    """
    from core.apps.eval.service.typed_plan_exam import run_typed_plan_exam

    return await run_typed_plan_exam(
        object_type="workflow",
        object_id=object_id,
        set_ids=set_ids,
        purpose=purpose,
        include_special=include_special,
        live=live,
        model=model,
        max_tasks_per_set=max_tasks_per_set,
        source_refs=["workflow_plan_ops"],
    )


async def eval_run_model_plan_exam(
    *,
    object_id: str = "model_under_test",
    set_ids: Optional[list] = None,
    purpose: Optional[list] = None,
    include_special: bool = False,
    live: bool = False,
    model: str = "",
    max_tasks_per_set: int = 20,
) -> Dict[str, Any]:
    """Model Plan-chain exam: compile plan + run model/* lexical sets (≠ leaderboard).

    Args:
        object_id: object 标识。
        set_ids: set_ids 参数。
        purpose: purpose 参数。
        include_special: include_special 参数。
        live: live 参数。
        model: 模型名。
        max_tasks_per_set: max_tasks_per_set 参数。
    """
    from core.apps.eval.service.typed_plan_exam import run_typed_plan_exam

    return await run_typed_plan_exam(
        object_type="model",
        object_id=object_id,
        set_ids=set_ids,
        purpose=purpose,
        include_special=include_special,
        live=live,
        model=model,
        max_tasks_per_set=max_tasks_per_set,
        source_refs=["model_plan_ops"],
    )


async def eval_run_dataset_plan_exam(
    *,
    object_id: str = "dataset_under_test",
    set_ids: Optional[list] = None,
    purpose: Optional[list] = None,
    include_special: bool = False,
    live: bool = False,
    model: str = "",
    max_tasks_per_set: int = 20,
) -> Dict[str, Any]:
    """Dataset Plan-chain exam: fixture_table asserts (≠ KB sample retrieval).

    Args:
        object_id: object 标识。
        set_ids: set_ids 参数。
        purpose: purpose 参数。
        include_special: include_special 参数。
        live: live 参数。
        model: 模型名。
        max_tasks_per_set: max_tasks_per_set 参数。
    """
    from core.apps.eval.service.typed_plan_exam import run_typed_plan_exam

    return await run_typed_plan_exam(
        object_type="dataset",
        object_id=object_id,
        set_ids=set_ids,
        purpose=purpose,
        include_special=include_special,
        live=live,
        model=model,
        max_tasks_per_set=max_tasks_per_set,
        source_refs=["dataset_plan_ops"],
    )


async def eval_run_system_plan_exam(
    *,
    object_id: str = "system_under_test",
    parts: Optional[list] = None,
    live: bool = False,
    model: str = "",
    max_tasks_per_set: int = 20,
) -> Dict[str, Any]:
    """System combination exam: typed parts + runtime_parts (≠ single-object).

    Args:
        object_id: object 标识。
        parts: parts 参数。
        live: live 参数。
        model: 模型名。
        max_tasks_per_set: max_tasks_per_set 参数。
    """
    from core.apps.eval.service.system_plan_ops import run_system_plan_exam

    return await run_system_plan_exam(
        object_id=object_id,
        parts=parts,
        live=live,
        model=model,
        max_tasks_per_set=max_tasks_per_set,
    )


def eval_evaluate_l5_claims_gate(
    *,
    evidence: Optional[Dict[str, Any]] = None,
    explicit_authorize: bool = False,
) -> Dict[str, Any]:
    """L5 scope-bound claims gate (advisory; default claims stay false).

    Args:
        evidence: evidence 参数。
        explicit_authorize: explicit_authorize 参数。
    """
    from core.apps.eval.service.claims_gate import evaluate_l5_claims_gate

    return evaluate_l5_claims_gate(
        evidence, explicit_authorize=bool(explicit_authorize)
    )


def eval_agent_attributable_report(
    *,
    agent_id: str,
    limit: int = 5,
    set_id: str = "",
) -> Dict[str, Any]:
    """Attributable report + publish conclusion (safety veto hard gate; variance uses history).

    Args:
        agent_id: Agent ID。
        limit: 返回条数上限。
        set_id: set 标识。
    """
    from core.apps.eval.service.agent_attributable_report import (
        build_attributable_report_from_agent,
    )

    return build_attributable_report_from_agent(agent_id, limit=limit, set_id=set_id)


def eval_e3_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """eval_e3_status。

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.gold_bootstrap import e3_status

    return e3_status(tenant_id=tenant_id)


def eval_run_e4_calibration(
    *,
    tenant_id: str = "eval-v1",
    set_id: str = "",
    k: int = 3,
    limit: int = 500,
) -> Dict[str, Any]:
    """EVAL_V1 E4: deterministic judge v1 + k-repeat / ECE calibration report.

    Args:
        tenant_id: 租户 ID。
        set_id: set 标识。
        k: k 参数。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.judge_v1 import run_e4_calibration

    return run_e4_calibration(tenant_id=tenant_id, set_id=set_id, k=k, limit=limit)


def eval_normalize_judge_report(
    raw: Optional[Dict[str, Any]] = None,
    *,
    default_judge_id: str = "",
) -> Dict[str, Any]:
    """评测标准 E07：归一化 Judge 输出（强制 judge_id / calibration_ref 显式字段）。

    Args:
        raw: 原始 judge 报告。
        default_judge_id: 缺省 judge_id。
    """
    from core.apps.eval.service.judge_contract import normalize_judge_report

    return normalize_judge_report(raw, default_judge_id=default_judge_id)


def eval_center_route_contract() -> Dict[str, Any]:
    """评测标准 E08：评测中心 `/eval` 路由契约（非 accuracy 声明）。

    Returns:
        canonical UI / API 前缀与旧路径硬切说明。
    """
    from core.apps.eval.service.eval_center_route import eval_center_route_contract as _fn

    return _fn()


def eval_normalize_tool_mcp_subject(
    raw: Optional[Dict[str, Any]] = None,
    *,
    require_verified_tier: bool = False,
) -> Dict[str, Any]:
    """评测标准 E09：Tool/MCP subject + 外援 verified_tier 绑定。

    Args:
        raw: 原始 subject。
        require_verified_tier: 强制 verified_tier。
    """
    from core.apps.eval.service.interop_subject import normalize_tool_mcp_subject

    return normalize_tool_mcp_subject(
        raw, require_verified_tier=require_verified_tier
    )


def interop_build_asset_catalog(entries=None) -> Dict[str, Any]:
    """外援互通 X09：构建资产目录（claimed/verified/ui_state）。

    Args:
        entries: ``[{kind, asset_id, compat?|path?}, ...]``。
    """
    from core.harness.maintenance.asset_compat import build_interop_asset_catalog

    return build_interop_asset_catalog(entries)


def fde_slice_report_binding_policy() -> Dict[str, Any]:
    """FDE Extended F07：切片 report_id 绑定策略卡。"""
    from core.apps.fde.service.extended_contracts import fde_slice_report_binding_policy as _fn

    return _fn()


def fde_workbench_signoff_surface() -> Dict[str, Any]:
    """FDE Extended F08：工作台签收面契约。"""
    from core.apps.fde.service.extended_contracts import fde_workbench_signoff_surface as _fn

    return _fn()


def fde_optional_process_contract() -> Dict[str, Any]:
    """FDE Extended F09：可选独立进程 + health 文书（非长驻授权）。"""
    from core.apps.fde.service.extended_contracts import fde_optional_process_contract as _fn

    return _fn()


def eval_evaluate_process_split_authorize(
    *,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """评测 Operational E10：A3 process_split 授权门（默认 false）。

    Args:
        approval_record_path: 非作者批准 JSON。
    """
    from core.apps.eval.service.operational_gates import (
        evaluate_eval_process_split_authorize,
    )

    return evaluate_eval_process_split_authorize(
        approval_record_path=approval_record_path
    )


def eval_evaluate_production_sla_authorize(
    *,
    approval_record_path: Optional[str] = None,
    sla_ref: str = "",
) -> Dict[str, Any]:
    """评测 Operational E11：生产 SLA authorize（默认 false）。

    Args:
        approval_record_path: 非作者批准 JSON。
        sla_ref: SLA 引用。
    """
    from core.apps.eval.service.operational_gates import (
        evaluate_eval_production_sla_authorize,
    )

    return evaluate_eval_production_sla_authorize(
        approval_record_path=approval_record_path, sla_ref=sla_ref
    )


def eval_build_dual_annotator_kappa_report(
    pairs=None,
    *,
    scope: str = "",
    annotator_a: str = "annotator_a",
    annotator_b: str = "annotator_b",
) -> Dict[str, Any]:
    """评测 Operational E12：双人标注 κ 报告（accuracy_claim=false）。

    Args:
        pairs: ``(a_pass, b_pass)`` 序列。
        scope: 范围说明。
        annotator_a: 标注者 A。
        annotator_b: 标注者 B。
    """
    from core.apps.eval.service.operational_gates import build_dual_annotator_kappa_report

    return build_dual_annotator_kappa_report(
        pairs, scope=scope, annotator_a=annotator_a, annotator_b=annotator_b
    )


def eval_evaluate_operational_bundle(
    *,
    approval_record_path: Optional[str] = None,
    sla_ref: str = "",
    kappa_pairs=None,
) -> Dict[str, Any]:
    """评测 Operational E10–E12 汇总门。

    Args:
        approval_record_path: 批准路径。
        sla_ref: E11 SLA。
        kappa_pairs: E12 成对标签。
    """
    from core.apps.eval.service.operational_gates import evaluate_eval_operational_bundle

    return evaluate_eval_operational_bundle(
        approval_record_path=approval_record_path,
        sla_ref=sla_ref,
        kappa_pairs=kappa_pairs,
    )


def interop_evaluate_production_authorize(
    *,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """外援 Operational X10：生产 authorize（默认 false）。

    Args:
        approval_record_path: 非作者批准 JSON。
    """
    from core.harness.maintenance.interop_operational import (
        evaluate_interop_production_authorize,
    )

    return evaluate_interop_production_authorize(
        approval_record_path=approval_record_path
    )


def interop_bind_supplier_sla(
    compat=None,
    *,
    sla_ref: str = "",
    vendor_id: str = "",
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """外援 Operational X11：供应商 SLA 绑定。

    Args:
        compat: 可选 COMPAT。
        sla_ref: SLA 引用。
        vendor_id: 供应商。
        approval_record_path: 批准路径。
    """
    from core.harness.maintenance.interop_operational import bind_supplier_sla

    return bind_supplier_sla(
        compat,
        sla_ref=sla_ref,
        vendor_id=vendor_id,
        approval_record_path=approval_record_path,
    )


def interop_evaluate_operational_bundle(
    *,
    approval_record_path: Optional[str] = None,
    sla_ref: str = "",
    vendor_id: str = "",
) -> Dict[str, Any]:
    """外援 Operational X10–X11 汇总门。

    Args:
        approval_record_path: 批准路径。
        sla_ref: X11 SLA。
        vendor_id: 供应商。
    """
    from core.harness.maintenance.interop_operational import (
        evaluate_interop_operational_bundle,
    )

    return evaluate_interop_operational_bundle(
        approval_record_path=approval_record_path,
        sla_ref=sla_ref,
        vendor_id=vendor_id,
    )


def fde_evaluate_production_process_authorize(
    *,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """FDE Operational F10：生产独立进程 authorize（默认 false）。

    Args:
        approval_record_path: 非作者批准 JSON。
    """
    from core.apps.fde.service.operational_contracts import (
        evaluate_fde_production_process_authorize,
    )

    return evaluate_fde_production_process_authorize(
        approval_record_path=approval_record_path
    )


def fde_evaluate_compose_long_running_authorize(
    *,
    approval_record_path: Optional[str] = None,
) -> Dict[str, Any]:
    """FDE Operational F11：compose 长驻授权（须另批 ADR；默认 false）。

    Args:
        approval_record_path: 批准 JSON（须含 adr_ref）。
    """
    from core.apps.fde.service.operational_contracts import (
        evaluate_fde_compose_long_running_authorize,
    )

    return evaluate_fde_compose_long_running_authorize(
        approval_record_path=approval_record_path
    )


def eval_run_e5_gate(
    *,
    mode: str = "pr",
    tenant_id: str = "eval-v1",
    set_id: str = "",
    baseline: str = "gold",
    candidate: str = "local",
    limit: Optional[int] = None,
    release_input: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """EVAL_V1 E5: local engineering gate + failure taxonomy (not accuracy / G2a).

    Args:
        mode: mode 参数。
        tenant_id: 租户 ID。
        set_id: set 标识。
        baseline: baseline 参数。
        candidate: candidate 参数。
        limit: 返回条数上限。
        release_input: 可选 Harness release_input（P0-R；仅 release 否决）。
    """
    from core.apps.eval.service.gate_v1 import run_e5_gate

    return run_e5_gate(
        mode=mode,
        tenant_id=tenant_id,
        set_id=set_id,
        baseline=baseline,
        candidate=candidate,
        limit=limit,
        release_input=release_input,
    )


def eval_g2a_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """eval_g2a_status。

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2a import g2a_status

    return g2a_status(tenant_id=tenant_id)


def eval_list_review_queue(
    *, tenant_id: str = "eval-v1", annotator: str = "solo_reviewer", limit: int = 100
) -> Dict[str, Any]:
    """eval_list_review_queue。

    Args:
        tenant_id: 租户 ID。
        annotator: annotator 参数。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.g2a import list_review_queue

    return list_review_queue(tenant_id=tenant_id, annotator=annotator, limit=limit)


def eval_preannotate_review_queue(
    *, tenant_id: str = "eval-v1", annotator: str = "solo_reviewer", limit: int = 500
) -> Dict[str, Any]:
    """eval_preannotate_review_queue。

    Args:
        tenant_id: 租户 ID。
        annotator: annotator 参数。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.g2a import preannotate_review_queue

    return preannotate_review_queue(
        tenant_id=tenant_id, annotator=annotator, limit=limit
    )


def eval_adjudicate_label(
    label_id: str,
    *,
    passed: bool,
    notes: str = "",
    rationale: str = "",
    tenant_id: str = "eval-v1",
) -> Dict[str, Any]:
    """eval_adjudicate_label。

    Args:
        label_id: label 标识。
        passed: passed 参数。
        notes: notes 参数。
        rationale: rationale 参数。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2a import adjudicate_label

    return adjudicate_label(
        label_id,
        passed=passed,
        notes=notes,
        rationale=rationale,
        tenant_id=tenant_id,
    )


def eval_lock_v0(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """eval_lock_v0。

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2a import lock_v0

    return lock_v0(tenant_id=tenant_id)


def eval_run_g2a_gate(
    *,
    mode: str = "nightly",
    tenant_id: str = "eval-v1",
    set_id: str = "",
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """EVAL_V1 G2a: local gate claim after v0 lock (never accuracy).

    Args:
        mode: mode 参数。
        tenant_id: 租户 ID。
        set_id: set 标识。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.g2a import run_g2a_gate

    return run_g2a_gate(
        mode=mode, tenant_id=tenant_id, set_id=set_id, limit=limit
    )


def eval_g2b_pack_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """G2b facilitation pack status (accuracy_claim stays false).

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2b import g2b_pack_status

    return g2b_pack_status(tenant_id=tenant_id)


def eval_g2b_l5_gap_disclosure(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """G2b distance-to-L5 disclosure; claims_gate default authorize=false; accuracy_claim false.

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2b import g2b_l5_gap_disclosure

    return g2b_l5_gap_disclosure(tenant_id=tenant_id)


def eval_g2b_claim_unlock_checklist(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """G2b claim unlock AND-gates; never flips accuracy_claim.

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2b import g2b_claim_unlock_checklist

    return g2b_claim_unlock_checklist(tenant_id=tenant_id)


def eval_preference_pack_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """Preference facilitation pack status (accuracy_claim stays false).

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.preference import preference_pack_status

    return preference_pack_status(tenant_id=tenant_id)


def eval_scorecard_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """Scorecard honesty snapshot (accuracy_claim / authorize stay false).

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.scorecard import scorecard_status

    return scorecard_status(tenant_id=tenant_id)


def eval_evidence_audit_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """Evidence audit snapshot (hash + attestation; accuracy_claim stays false).

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.evidence_audit import evidence_audit_status

    return evidence_audit_status(tenant_id=tenant_id)


def eval_worksheet_pack_status(
    *, tenant_id: str = "eval-v1", limit: int = 20
) -> Dict[str, Any]:
    """List human worksheet packs (facilitation; accuracy_claim stays false).

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.worksheet_pack import worksheet_pack_status

    return worksheet_pack_status(tenant_id=tenant_id, limit=limit)


def eval_worksheet_pack_generate(
    *,
    tenant_id: str = "eval-v1",
    skip_g2b: bool = False,
    skip_preference: bool = False,
) -> Dict[str, Any]:
    """Generate blank human worksheets (accuracy_claim stays false).

    Args:
        tenant_id: 租户 ID。
        skip_g2b: skip_g2b 参数。
        skip_preference: skip_preference 参数。
    """
    from core.apps.eval.service.worksheet_pack import worksheet_pack_generate

    return worksheet_pack_generate(
        tenant_id=tenant_id,
        skip_g2b=skip_g2b,
        skip_preference=skip_preference,
    )


def eval_worksheet_pack_file(
    stamp: str,
    filename: str,
    *,
    tenant_id: str = "eval-v1",
) -> Dict[str, Any]:
    """Read one worksheet pack file (text); accuracy_claim stays false.

    Args:
        stamp: stamp 参数。
        filename: filename 参数。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.worksheet_pack import worksheet_pack_file

    meta, text = worksheet_pack_file(stamp, filename, tenant_id=tenant_id)
    if not meta.get("ok"):
        return meta
    meta["content"] = text
    return meta


def eval_g2c_status(*, tenant_id: str = "eval-v1") -> Dict[str, Any]:
    """eval_g2c_status。

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2c import g2c_status

    return g2c_status(tenant_id=tenant_id)


def eval_list_g2c_retest_queue(
    *, tenant_id: str = "eval-v1", limit: int = 100
) -> Dict[str, Any]:
    """eval_list_g2c_retest_queue。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.g2c import list_g2c_retest_queue

    return list_g2c_retest_queue(tenant_id=tenant_id, limit=limit)


def eval_record_g2c_retest(
    task_id: str,
    *,
    passed: bool,
    notes: str = "",
    rationale: str = "",
    tenant_id: str = "eval-v1",
) -> Dict[str, Any]:
    """eval_record_g2c_retest。

    Args:
        task_id: task 标识。
        passed: passed 参数。
        notes: notes 参数。
        rationale: rationale 参数。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.g2c import record_g2c_retest

    return record_g2c_retest(
        task_id,
        passed=passed,
        notes=notes,
        rationale=rationale,
        tenant_id=tenant_id,
    )


def eval_compute_g2c_report(
    *, tenant_id: str = "eval-v1", persist: bool = True
) -> Dict[str, Any]:
    """eval_compute_g2c_report。

    Args:
        tenant_id: 租户 ID。
        persist: persist 参数。
    """
    from core.apps.eval.service.g2c import compute_g2c_report

    return compute_g2c_report(tenant_id=tenant_id, persist=persist)


def eval_list_gates(*, tenant_id: str = "eval-v1", limit: int = 50) -> list:
    """eval_list_gates。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).list_gates(limit=limit)


def eval_get_gate(gate_id: str, *, tenant_id: str = "eval-v1") -> Optional[Dict[str, Any]]:
    """eval_get_gate。

    Args:
        gate_id: gate 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).get_gate(gate_id)


def eval_list_judges(*, tenant_id: str = "eval-v1", limit: int = 50) -> list:
    """eval_list_judges。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).list_judges(limit=limit)


def eval_get_report(report_id: str, *, tenant_id: str = "eval-v1") -> Optional[Dict[str, Any]]:
    """eval_get_report。

    Args:
        report_id: report 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).get_report(report_id)


def eval_list_reports(*, tenant_id: str = "eval-v1", limit: int = 50) -> list:
    """List eval_reports newest-first (UI-2 Reports tab).

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.eval.service.store import get_eval_store

    return get_eval_store(tenant_id=tenant_id).list_reports(limit=limit)


def eval_compare_reports(
    baseline_id: str,
    candidate_id: str,
    *,
    tenant_id: str = "eval-v1",
) -> Dict[str, Any]:
    """P1b — compare two eval store reports (same composite_version only).

    Args:
        baseline_id: baseline 标识。
        candidate_id: candidate 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.report_compare import compare_eval_reports_by_id

    return compare_eval_reports_by_id(
        baseline_id, candidate_id, tenant_id=tenant_id
    )


# ── DIAGNOSIS_V1 C1 ───────────────────────────────────────


def diagnosis_health(*, tenant_id: str = "") -> Dict[str, Any]:
    """diagnosis_health。

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.store import get_diagnosis_store

    return get_diagnosis_store(tenant_id=tenant_id).health(tenant_id=tenant_id)


def diagnosis_create_case(
    *,
    scenario: str,
    subject_ref: str,
    tenant_id: str = "",
    baseline_ref: Optional[str] = None,
    case_id: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """diagnosis_create_case。

    Args:
        scenario: scenario 参数。
        subject_ref: subject_ref 参数。
        tenant_id: 租户 ID。
        baseline_ref: baseline_ref 参数。
        case_id: case 标识。
        meta: meta 参数。
    """
    from core.apps.diagnosis.service.store import get_diagnosis_store

    return get_diagnosis_store(tenant_id=tenant_id).create_case(
        scenario=scenario,
        subject_ref=subject_ref,
        tenant_id=tenant_id,
        baseline_ref=baseline_ref,
        case_id=case_id,
        meta=meta,
    )


def diagnosis_list_cases(*, tenant_id: str = "", limit: int = 100) -> list:
    """diagnosis_list_cases。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.diagnosis.service.store import get_diagnosis_store

    return get_diagnosis_store(tenant_id=tenant_id).list_cases(tenant_id=tenant_id, limit=limit)


def diagnosis_get_case(case_id: str, *, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """diagnosis_get_case。

    Args:
        case_id: case 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.store import get_diagnosis_store

    return get_diagnosis_store(tenant_id=tenant_id).get_case(case_id, tenant_id=tenant_id)


def diagnosis_collect(case_id: str, *, tenant_id: str = "") -> Dict[str, Any]:
    """Read-only collect via adapters; never writes source systems.

    Args:
        case_id: case 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.adapters import collect_evidence
    from core.apps.diagnosis.service.store import get_diagnosis_store

    store = get_diagnosis_store(tenant_id=tenant_id)
    case = store.get_case(case_id, tenant_id=tenant_id)
    if not case:
        raise KeyError("case_not_found")
    bundle = collect_evidence(
        scenario=str(case.get("scenario") or ""),
        subject_ref=str(case.get("subject_ref") or ""),
        baseline_ref=case.get("baseline_ref"),
    )
    evidence = list(bundle.get("evidence") or [])
    store.replace_evidence(
        case_id,
        evidence,
        tenant_id=tenant_id,
        payload={
            "adapter_payload": bundle.get("payload") or {},
            "expected": bundle.get("expected") or {},
            "fixture_id": bundle.get("fixture_id"),
            "collect_source": bundle.get("source"),
        },
    )
    return {
        "case_id": case_id,
        "evidence": evidence,
        "fixture_id": bundle.get("fixture_id"),
        "source": bundle.get("source"),
        "adapters": bundle.get("adapters") or {},
    }


def diagnosis_get_evidence(case_id: str, *, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """diagnosis_get_evidence。

    Args:
        case_id: case 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.store import get_diagnosis_store

    return get_diagnosis_store(tenant_id=tenant_id).get_evidence_bundle(
        case_id, tenant_id=tenant_id
    )


def diagnosis_run_report(case_id: str, *, tenant_id: str = "") -> Dict[str, Any]:
    """diagnosis_run_report。

    Args:
        case_id: case 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.engine import diagnose_case
    from core.apps.diagnosis.service.store import get_diagnosis_store

    store = get_diagnosis_store(tenant_id=tenant_id)
    case = store.get_case(case_id, tenant_id=tenant_id)
    if not case:
        raise KeyError("case_not_found")
    bundle = store.get_evidence_bundle(case_id, tenant_id=tenant_id) or {}
    evidence = list(bundle.get("evidence") or [])
    if not evidence:
        raise RuntimeError("case_not_ready")
    payload_wrap = bundle.get("payload") or {}
    adapter_payload = payload_wrap.get("adapter_payload") or payload_wrap
    expected = payload_wrap.get("expected") or None
    out = diagnose_case(
        case_id=case_id,
        evidence=evidence,
        payload=adapter_payload if isinstance(adapter_payload, dict) else {},
        expected=expected if isinstance(expected, dict) else None,
    )
    report = store.save_report(
        case_id,
        report=out["report"],
        findings=out["findings"],
        hypotheses=out["hypotheses"],
        recommendations=out["recommendations"],
        status=str(out["status"]),
        tenant_id=tenant_id,
    )
    return {
        "case_id": case_id,
        "status": out["status"],
        "report": report,
        "findings": out["findings"],
        "hypotheses": out["hypotheses"],
        "recommendations": out["recommendations"],
    }


def diagnosis_get_report(case_id: str, *, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """diagnosis_get_report。

    Args:
        case_id: case 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.store import get_diagnosis_store

    return get_diagnosis_store(tenant_id=tenant_id).get_report_bundle(
        case_id, tenant_id=tenant_id
    )


def diagnosis_recommendations(case_id: str, *, tenant_id: str = "") -> Dict[str, Any]:
    """Return recommendations with auto_execute forced false.

    Args:
        case_id: case 标识。
        tenant_id: 租户 ID。
    """
    from core.apps.diagnosis.service.engine import build_recommendations
    from core.apps.diagnosis.service.store import get_diagnosis_store

    store = get_diagnosis_store(tenant_id=tenant_id)
    case = store.get_case(case_id, tenant_id=tenant_id)
    if not case:
        raise KeyError("case_not_found")
    bundle = store.get_report_bundle(case_id, tenant_id=tenant_id)
    if not bundle:
        raise RuntimeError("case_not_ready")
    hyps = list(bundle.get("hypotheses") or [])
    recs = build_recommendations(hyps)
    for r in recs:
        r["auto_execute"] = False
    return {"case_id": case_id, "recommendations": recs, "auto_execute": False}


def diagnosis_fixture_metrics(
    *, limit: int = 10, blind: bool = True, subset: str = "core"
) -> Dict[str, Any]:
    """diagnosis_fixture_metrics。

    Args:
        limit: 返回条数上限。
        blind: blind 参数。
        subset: subset 参数。
    """
    from core.apps.diagnosis.service.metrics import fixture_metrics

    return fixture_metrics(limit=limit, blind=blind, subset=subset)


def list_code_review_gold_profiles() -> Dict[str, Any]:
    """噪声档位 → autoreview 参数映射。"""
    from core.apps.evaluation.code_review_gold import list_profiles

    return list_profiles()


def list_code_review_gold_reports(*, tenant_id: str = "", limit: int = 20) -> list:
    """黄金评测 JSONL 历史（不改 gold）。

    Args:
        tenant_id: 租户 ID。
        limit: 返回条数上限。
    """
    from core.apps.evaluation.code_review_gold import list_eval_reports

    return list_eval_reports(tenant_id=tenant_id, limit=limit)


def kb_eval_list_samples(*, limit: int = 100, offset: int = 0, tag: Optional[str] = None):
    """KB eval golden samples list (platform thin route).

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        tag: tag 参数。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_list_samples as _fn

    return _fn(limit=limit, offset=offset, tag=tag)


def kb_eval_create_sample(body: Dict[str, Any]):
    """kb_eval_create_sample。

    Args:
        body: 请求体。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_create_sample as _fn

    return _fn(body)


def kb_eval_delete_sample(sample_id: str):
    """kb_eval_delete_sample。

    Args:
        sample_id: sample 标识。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_delete_sample as _fn

    return _fn(sample_id)


async def kb_eval_run(body: Dict[str, Any]):
    """kb_eval_run。

    Args:
        body: 请求体。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_run as _fn

    return await _fn(body)


def kb_eval_list_reports(*, limit: int = 50, offset: int = 0):
    """kb_eval_list_reports。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_list_reports as _fn

    return _fn(limit=limit, offset=offset)


def kb_eval_import_csv_text(text: str):
    """kb_eval_import_csv_text。

    Args:
        text: text 参数。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_import_csv_text as _fn

    return _fn(text)


def kb_eval_reports_series(*, days: int = 30):
    """kb_eval_reports_series。

    Args:
        days: days 参数。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_reports_series as _fn

    return _fn(days=days)


def kb_eval_compare_reports(*, session_a: str = "", session_b: str = ""):
    """kb_eval_compare_reports。

    Args:
        session_a: session_a 参数。
        session_b: session_b 参数。
    """
    from core.apps.eval.service.kb_eval_ops import kb_eval_compare_reports as _fn

    return _fn(session_a=session_a, session_b=session_b)


async def prompt_eval_list_test_cases(
    *, template_id: str = "", limit: int = 100, offset: int = 0
):
    """prompt_eval_list_test_cases。

    Args:
        template_id: template 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_list_test_cases_async as _fn

    return await _fn(template_id=template_id, limit=limit, offset=offset)


async def prompt_eval_create_test_case(
    *,
    template_id: str,
    name: str,
    variables: Any,
    expected_keys: str,
):
    """prompt_eval_create_test_case。

    Args:
        template_id: template 标识。
        name: name 参数。
        variables: variables 参数。
        expected_keys: expected_keys 参数。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_create_test_case_async as _fn

    return await _fn(
        template_id=template_id,
        name=name,
        variables=variables,
        expected_keys=expected_keys,
    )


async def prompt_eval_update_test_case(
    *,
    case_id: str,
    name: Optional[str] = None,
    variables: Any = None,
    expected_keys: Optional[str] = None,
):
    """prompt_eval_update_test_case。

    Args:
        case_id: case 标识。
        name: name 参数。
        variables: variables 参数。
        expected_keys: expected_keys 参数。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_update_test_case_async as _fn

    return await _fn(
        case_id=case_id,
        name=name,
        variables=variables,
        expected_keys=expected_keys,
    )


async def prompt_eval_delete_test_case(*, case_id: str):
    """prompt_eval_delete_test_case。

    Args:
        case_id: case 标识。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_delete_test_case_async as _fn

    return await _fn(case_id=case_id)


async def prompt_eval_start_run(
    *,
    template_id: str,
    version_a: str,
    version_b: str,
    model: str,
    case_ids: Optional[list] = None,
):
    """prompt_eval_start_run。

    Args:
        template_id: template 标识。
        version_a: version_a 参数。
        version_b: version_b 参数。
        model: 模型名。
        case_ids: case_ids 参数。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_start_run as _fn

    return await _fn(
        template_id=template_id,
        version_a=version_a,
        version_b=version_b,
        model=model,
        case_ids=case_ids,
    )


async def prompt_eval_list_runs(
    *, template_id: str = "", limit: int = 20, offset: int = 0
):
    """prompt_eval_list_runs。

    Args:
        template_id: template 标识。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_list_runs_async as _fn

    return await _fn(template_id=template_id, limit=limit, offset=offset)


async def prompt_eval_get_run(*, run_id: str):
    """prompt_eval_get_run。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.prompt_eval_ops import prompt_eval_get_run_async as _fn

    return await _fn(run_id=run_id)


# ── runs_eval ops (ARCH v1.1c thin platform) ──────────────────────────
async def runs_eval_submit(*, run_id: str, body: Dict[str, Any], actor: Dict[str, Any]):
    """runs_eval_submit。

    Args:
        run_id: 运行 ID。
        body: 请求体。
        actor: 操作者身份。
    """
    from core.apps.eval.service.runs_eval_ops import submit_run_evaluation as _fn

    return await _fn(run_id=run_id, body=body, actor=actor)


async def runs_eval_auto(*, run_id: str):
    """runs_eval_auto。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import auto_evaluate_run as _fn

    return await _fn(run_id=run_id)


async def runs_eval_latest(*, run_id: str):
    """runs_eval_latest。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import get_latest_run_evaluation as _fn

    return await _fn(run_id=run_id)


async def runs_eval_investigate_latest(*, run_id: str):
    """runs_eval_investigate_latest。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import get_latest_investigate_report as _fn

    return await _fn(run_id=run_id)


async def runs_eval_investigate_auto(*, run_id: str):
    """runs_eval_investigate_auto。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import auto_investigate_run as _fn

    return await _fn(run_id=run_id)


async def runs_eval_state_latest(*, run_id: str):
    """runs_eval_state_latest。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import get_latest_run_state as _fn

    return await _fn(run_id=run_id)


async def runs_eval_evidence_pack_latest(*, run_id: str):
    """runs_eval_evidence_pack_latest。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import get_latest_evidence_pack as _fn

    return await _fn(run_id=run_id)


async def runs_eval_evidence_diff(
    *,
    run_id: str,
    base_evidence_pack_id: str,
    new_evidence_pack_id: str,
):
    """runs_eval_evidence_diff。

    Args:
        run_id: 运行 ID。
        base_evidence_pack_id: base_evidence_pack 标识。
        new_evidence_pack_id: new_evidence_pack 标识。
    """
    from core.apps.eval.service.runs_eval_ops import compute_run_evidence_diff as _fn

    return await _fn(
        run_id=run_id,
        base_evidence_pack_id=base_evidence_pack_id,
        new_evidence_pack_id=new_evidence_pack_id,
    )


async def runs_eval_upsert_state(
    *,
    run_id: str,
    state: Any,
    lock: Any,
    actor: Dict[str, Any],
):
    """runs_eval_upsert_state。

    Args:
        run_id: 运行 ID。
        state: state 参数。
        lock: lock 参数。
        actor: 操作者身份。
    """
    from core.apps.eval.service.runs_eval_ops import upsert_run_state as _fn

    return await _fn(run_id=run_id, state=state, lock=lock, actor=actor)


async def runs_eval_evidence(*, run_id: str):
    """runs_eval_evidence。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.runs_eval_ops import get_run_evidence as _fn

    return await _fn(run_id=run_id)


from core.apps.eval.service.runs_eval_ops import (  # noqa: E402
    RunsEvalGateFailed as RunsEvalGateFailed,
)


async def skill_eval_upsert_suite(*, body: Dict[str, Any], actor: Dict[str, Any]):
    """skill_eval_upsert_suite。

    Args:
        body: 请求体。
        actor: 操作者身份。
    """
    from core.apps.eval.service.skill_evals_ops import upsert_skill_eval_suite as _fn

    return await _fn(body=body, actor=actor)


async def skill_eval_list_suites(
    *, limit: int = 50, offset: int = 0, tenant_id: Optional[str] = None
):
    """skill_eval_list_suites。

    Args:
        limit: 返回条数上限。
        offset: 分页偏移。
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.skill_evals_ops import list_skill_eval_suites as _fn

    return await _fn(limit=limit, offset=offset, tenant_id=tenant_id)


async def skill_eval_ensure_builtin_suites(*, tenant_id: Optional[str] = None):
    """Register builtin_trigger_demo if missing (Eval Skills empty-state).

    Args:
        tenant_id: 租户 ID。
    """
    from core.apps.eval.service.skill_evals_ops import (
        ensure_builtin_skill_eval_suites as _fn,
    )

    return await _fn(tenant_id=tenant_id)


async def skill_eval_preflight(
    *,
    tenant_id: Optional[str] = None,
    eval_kind: str = "trigger",
    mode: str = "heuristic",
):
    """Eval Skills pre-run readiness (store / builtin / skill_manager|store_direct).

    Args:
        tenant_id: 租户 ID。
        eval_kind: eval_kind 参数。
        mode: mode 参数。
    """
    from core.apps.eval.service.skill_evals_ops import skill_eval_preflight as _fn

    return await _fn(tenant_id=tenant_id, eval_kind=eval_kind, mode=mode)


async def skill_eval_get_suite(*, suite_id: str):
    """skill_eval_get_suite。

    Args:
        suite_id: suite 标识。
    """
    from core.apps.eval.service.skill_evals_ops import get_skill_eval_suite as _fn

    return await _fn(suite_id=suite_id)


async def skill_eval_delete_suite(*, suite_id: str):
    """skill_eval_delete_suite。

    Args:
        suite_id: suite 标识。
    """
    from core.apps.eval.service.skill_evals_ops import delete_skill_eval_suite as _fn

    return await _fn(suite_id=suite_id)


async def skill_eval_run_suite(
    *, suite_id: str, body: Dict[str, Any], actor: Dict[str, Any]
):
    """skill_eval_run_suite。

    Args:
        suite_id: suite 标识。
        body: 请求体。
        actor: 操作者身份。
    """
    from core.apps.eval.service.skill_evals_ops import run_skill_eval_suite as _fn

    return await _fn(suite_id=suite_id, body=body, actor=actor)


async def skill_eval_get_run(*, run_id: str):
    """skill_eval_get_run。

    Args:
        run_id: 运行 ID。
    """
    from core.apps.eval.service.skill_evals_ops import get_skill_eval_run as _fn

    return await _fn(run_id=run_id)


async def skill_eval_list_results(
    *, run_id: str, limit: int = 200, offset: int = 0
):
    """skill_eval_list_results。

    Args:
        run_id: 运行 ID。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.apps.eval.service.skill_evals_ops import list_skill_eval_results as _fn

    return await _fn(run_id=run_id, limit=limit, offset=offset)


async def skill_eval_suggest(*, run_id: str, body: Dict[str, Any]):
    """skill_eval_suggest。

    Args:
        run_id: 运行 ID。
        body: 请求体。
    """
    from core.apps.eval.service.skill_evals_ops import (
        suggest_trigger_improvements as _fn,
    )

    return await _fn(run_id=run_id, body=body)


async def skill_eval_apply_suggestion(*, suite_id: str, body: Dict[str, Any]):
    """skill_eval_apply_suggestion。

    Args:
        suite_id: suite 标识。
        body: 请求体。
    """
    from core.apps.eval.service.skill_evals_ops import (
        apply_skill_eval_suggestion as _fn,
    )

    return await _fn(suite_id=suite_id, body=body)


async def skill_eval_apply_skill_md(
    *, suite_id: str, body: Dict[str, Any], actor: Dict[str, Any]
):
    """skill_eval_apply_skill_md。

    Args:
        suite_id: suite 标识。
        body: 请求体。
        actor: 操作者身份。
    """
    from core.apps.eval.service.skill_evals_ops import apply_skill_md_suggestion as _fn

    return await _fn(suite_id=suite_id, body=body, actor=actor)


async def skill_eval_compare(*, body: Dict[str, Any]):
    """skill_eval_compare。

    Args:
        body: 请求体。
    """
    from core.apps.eval.service.skill_evals_ops import compare_skill_eval_runs as _fn

    return await _fn(body=body)


async def skill_eval_create_job(
    *, suite_id: str, body: Dict[str, Any], actor: Dict[str, Any]
):
    """skill_eval_create_job。

    Args:
        suite_id: suite 标识。
        body: 请求体。
        actor: 操作者身份。
    """
    from core.apps.eval.service.skill_evals_ops import create_skill_eval_job as _fn

    return await _fn(suite_id=suite_id, body=body, actor=actor)


async def reevaluate_code_review_gold(
    *,
    profile: str = "balanced",
    gold_dir: Optional[str] = None,
    case_ids: Optional[list] = None,
    match_only: bool = False,
    limit: int = 0,
    tenant_id: str = "",
    persist: bool = True,
    record_novel: bool = False,
    baseline: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """再跑同一黄金集，并对比上一份报告的 precision/recall/p0_recall。

    Args:
        profile: 评测 profile。
        gold_dir: 黄金集目录。
        case_ids: case_ids 参数。
        match_only: match_only 参数。
        limit: 返回条数上限。
        tenant_id: 租户 ID。
        persist: persist 参数。
        record_novel: record_novel 参数。
        baseline: baseline 参数。
    """
    from core.apps.evaluation.code_review_gold import reevaluate_code_review_gold as _run

    return await _run(
        profile=profile,
        gold_dir=gold_dir,
        case_ids=case_ids,
        match_only=match_only,
        limit=limit,
        tenant_id=tenant_id,
        persist=persist,
        record_novel=record_novel,
        baseline=baseline,
    )


def summarize_task_model_routes(*, limit: int = 500) -> Dict[str, Any]:
    """Task model-route aggregates by purpose (success / upgrade / latency).

    Args:
        limit: 返回条数上限。
    """
    from core.harness.utils.task_model_lock import summarize_task_model_routes as _sum

    return _sum(limit=limit)


def evaluate_gold_profile_gate(
    *,
    profile: str = "balanced",
    risk_level: str = "high",
    tenant_id: str = "",
    force: bool = False,
) -> Dict[str, Any]:
    """同档位黄金集门禁：高风险配置变更须近期非回归 gold（ReviewBench 纪律）。

    Args:
        profile: 评测 profile。
        risk_level: risk_level 参数。
        tenant_id: 租户 ID。
        force: 是否强制。
    """
    from core.apps.evaluation.gold_profile_gate import evaluate_gold_profile_gate as _gate

    return _gate(
        profile=profile or "balanced",
        risk_level=risk_level or "low",
        tenant_id=tenant_id or "",
        force=bool(force),
    )


def get_os_sandbox_status() -> Dict[str, Any]:
    """返回 OS 原生沙箱模式诊断（P1, 对标 Codex sandboxing）。

    {mode, available, enabled, active, env, profile, fail_closed, production_tightened}——
    供诊断端点/运维面板查看 AIPLAT_SANDBOX / 生产收紧生效状态。
    """
    # exec-bypass-ok: a2-04-facade-status
    from infra.exec.os_sandbox import sandbox_env_ready

    return sandbox_env_ready()


def get_subagent_discipline_status() -> Dict[str, Any]:
    """子代理浓缩回传 / 隔离纪律诊断（生产强制 isolate）。"""
    from core.harness.execution.subagent_discipline import discipline_status

    return discipline_status()


def get_document_categories() -> list:
    """Get supported document category labels (from ConverterRegistry — single source of truth)."""
    from core.apps.document.protocol import get_document_registry
    return get_document_registry().get_available_categories()


def is_crypto_configured() -> bool:
    """Check if cryptographic keys are configured."""
    import os
    return bool(os.getenv("AIPLAT_CRYPTO_KEY_ID"))


def llm_generate_stream(*args: Any, **kwargs: Any):
    """Streaming LLM generation. Delegates to sys_llm_generate_stream.

    Args:
        args: args 参数。
        kwargs: kwargs 参数。
    """
    from core.harness.syscalls.llm import sys_llm_generate_stream
    return sys_llm_generate_stream(*args, **kwargs)


def normalize_conversation_scope(scope: Any) -> Any:
    """Normalize conversation scope values to a consistent dict format.

    Args:
        scope: scope 参数。
    """
    if isinstance(scope, dict):
        return scope
    if isinstance(scope, str):
        return {"name": scope}
    return {"name": "default"}


def secret_configured(key_id: str = "") -> bool:
    """Check if a secret key is configured.

    Args:
        key_id: key 标识。
    """
    return bool(key_id)


def set_knowledge_providers(*args: Any, **kwargs: Any) -> None:
    """Set knowledge providers for the runtime. Delegates to kb_facade.

    Args:
        args: args 参数。
        kwargs: kwargs 参数。
    """
    from core.api.facades.kb_facade import set_knowledge_providers as _impl
    _impl(*args, **kwargs)


from core.apps.document.parsers import parse_html  # v2.5: platform→CoreFacade
from core.apps.document.video import probe_duration_ms  # v2.5
from core.harness.knowledge.wiki_engine import read_page  # v2.5
from core.harness.knowledge.knowledge_ontology import validate_page_against_schema  # v2.5
from core.harness.infrastructure.infra_ocr_adapter import BBox, OCRToken, create_infra_ocr_adapter  # v2.5
from core.apps.workbench.spec_lifecycle import get_spec_lifecycle, RevisionTrigger  # v2.5

from core.harness.utils.async_utils import _run_coro_blocking  # v2.5
from core.harness.knowledge.domain_router import DomainRouter  # v2.5
from core.apps.evaluation.capability_health import capability_health_report  # v2.5 — canonical re-export
from core.harness.knowledge.capability_graph import build_capability_graph  # v2.5 — canonical re-export
from core.harness.knowledge.graph_selftest import run_graph_selftest  # A1 GOV selftest
from core.harness.knowledge.graph_sync import graph_sync_enabled, graph_memory_ttl_seconds  # A1 GOV / CG-6
from core.harness.syscalls.retrieval import sys_knowledge_retrieve  # v2.5
from core.harness.knowledge.doc_compressor import get_model_max_completion  # v2.5
from core.management.workflow_manager import WorkflowManager  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.quality.scanner import create_security_scanner  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.quality.types import VulnerabilitySeverity  # v2.5  # noqa: boundary — CoreFacade canonical re-export

from core.management.agent_manager import AgentManager  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.management.skill_manager import SkillManager  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.services.execution_store import ExecutionStore, ExecutionStoreConfig  # v2.5  # noqa: boundary — CoreFacade canonical re-export

from core.apps.fde.service.agent import run_fde_agent_one_shot  # v2.5  # noqa: boundary — CoreFacade canonical re-export
from core.apps.fde.service.clarify_dialog import (  # noqa: boundary — CoreFacade canonical re-export
    ClarifyTurnInput,
    run_clarify_turn,
    simple_extract_fields as clarify_simple_extract_fields,
)
from core.apps.fde.service.voice import run_voice_brainstorm  # noqa: boundary — CoreFacade canonical re-export
from core.apps.fde.service.delivery_pipeline_session import (  # noqa: boundary — CoreFacade canonical re-export
    approve_delivery_session as approve_fde_delivery_session,
    attach_builder_observation as attach_fde_delivery_builder_observation,
    evaluate_delivery_session as evaluate_fde_delivery_session,
    get_delivery_session as get_fde_delivery_session,
    link_builder_project as link_fde_delivery_builder_project,
    list_delivery_sessions as list_fde_delivery_sessions,
    load_delivery_template as load_fde_delivery_template,
    start_delivery_session as start_fde_delivery_session,
)
from core.apps.fde.service.delivery_plan import (  # noqa: boundary — CoreFacade canonical re-export
    generate_delivery_plan as generate_fde_delivery_plan,
    get_delivery_plan as get_fde_delivery_plan,
    load_delivery_plan_skeleton as load_fde_delivery_plan_skeleton,
    patch_delivery_plan_honesty_locks as patch_fde_delivery_plan_honesty_locks,
    patch_delivery_plan_step as patch_fde_delivery_plan_step,
    refresh_delivery_plan_progress as refresh_fde_delivery_plan_progress,
    save_delivery_plan as save_fde_delivery_plan,
)
# R1：交付前需求审阅唯一内核 = srs_delivery_review Skill（apps/fde.requirement_review 仅为 deprecated shim）
from core.engine.skills.srs_delivery_review.handler import (  # noqa: boundary — CoreFacade canonical re-export
    review_requirement_for_delivery as review_fde_requirement_for_delivery,
)
# FDE ②③ 规格引导（选域+诊断预填）亦归本 Skill；平台禁止平行 LLM 路径
from core.engine.skills.srs_delivery_review.bootstrap import (  # noqa: boundary — CoreFacade canonical re-export
    bootstrap_fde_from_requirement as bootstrap_fde_from_requirement_spec,
)
# 同一 Skill：FDE 选域+诊断字段引导（与审阅共用 TOC/精读窗；平台 understand-spec 薄封装）
from core.engine.skills.srs_delivery_review.bootstrap import (  # noqa: boundary — CoreFacade canonical re-export
    bootstrap_fde_from_requirement as bootstrap_fde_from_requirement_spec,
)
from core.apps.fde.service.security_preflight import (  # noqa: boundary
    get_latest_preflight as get_fde_security_preflight_latest,
    list_preflight_runs as list_fde_security_preflight_runs,
    preflight_signoff_gate as fde_preflight_signoff_gate,
    save_preflight_run as save_fde_security_preflight_run,
    summarize_security_dry_run as summarize_fde_security_dry_run,
)
from core.apps.fde.service.slice_bundle_export import (  # noqa: boundary — five-products slice
    export_slice_bundle,
)
from core.apps.fde.service.slice_evidence import (  # noqa: boundary — five-products slice
    build_slice_diagnosis_report,
    get_slice_diagnosis_report,
    ingest_slice_evidence,
    ingest_slice_evidence_from_jsonl,
    validate_slice_signoff_reports,
)
from core.apps.fde.service.slice_offline_policy import (  # noqa: boundary — five-products slice
    evaluate_slice_offline_policy,
)
from core.apps.fde.service.evolve_proposal_gate import (  # noqa: boundary
    approve_evolve_proposal as approve_fde_evolve_proposal,
    apply_evolve_proposal as apply_fde_evolve_proposal,
    enqueue_evolve_proposal as enqueue_fde_evolve_proposal,
    evaluate_evolve_proposal as evaluate_fde_evolve_proposal,
    get_evolve_applied_config as get_fde_evolve_applied_config,
    get_evolve_metrics as get_fde_evolve_metrics,
    list_evolve_applied as list_fde_evolve_applied,
    list_evolve_proposals as list_fde_evolve_proposals,
    record_evolve_observation as record_fde_evolve_observation,
    reject_evolve_proposal as reject_fde_evolve_proposal,
    rollback_evolve_proposal as rollback_fde_evolve_proposal,
    tick_evolve_observations as tick_fde_evolve_observations,
    sync_evolve_ops_signals as sync_fde_evolve_ops_signals,
)
from core.apps.fde.service.usage_signal import (  # noqa: boundary
    capture_usage_baseline as capture_fde_usage_baseline,
    get_usage_baseline as get_fde_usage_baseline,
    get_usage_signal as get_fde_usage_signal,
    get_usage_trend as get_fde_usage_trend,
)
from core.apps.fde.service.customer_success import (  # noqa: boundary
    evaluate_escort_exit_from_signals as evaluate_fde_escort_exit,
    get_escort_exit as get_fde_escort_exit,
    get_metric_handover as get_fde_metric_handover,
    list_domain_peers as list_fde_domain_peers,
    refresh_handover_from_usage as refresh_fde_metric_handover,
    save_escort_exit as save_fde_escort_exit,
    save_metric_handover as save_fde_metric_handover,
)

from core.security.skill_signature_gate import is_approval_resolved_approved, get_trusted_skill_pubkeys_map  # v2.5
from core.harness.ontology_engine.graph_index import GraphIndex  # v6.5 — canonical re-export for platform layer
# v2.10: management + services boundary re-exports
from core.management.prompt_app_manager import PromptAppManager  # noqa: boundary
from core.services.implicit_feedback import get_implicit_feedback_collector  # noqa: boundary
from core.management.skill_manager import SkillManager  # noqa: boundary
from core.management.skill_linter import lint_skill  # noqa: boundary
from core.management.skill_installer import SkillInstaller  # noqa: boundary
from core.management.agentskills_parser import convert_agentskills_to_aiplat, is_agentskills_format  # noqa: boundary


def skill_asset_compat_finalize(skill_dir: str, *, source=None, adapt_summary=None):
    """Write COMPAT.yaml for a skill dir (Phase A); never flips accuracy_claim.

    Args:
        skill_dir: skill_dir 参数。
        source: source 参数。
        adapt_summary: adapt_summary 参数。
    """
    from core.apps.skills.asset_compat import finalize_skill_compat

    return finalize_skill_compat(skill_dir, source=source, adapt_summary=adapt_summary)


def skill_enable_handler_draft(skill_dir: str, *, permissions=None):
    """Promote handler.py.draft → handler.py after human enable (Phase A).

    Args:
        skill_dir: Skill 目录路径。
        permissions: 可选权限列表（升格页改权限后写入 frontmatter）。
    """
    from core.apps.skills.asset_compat import enable_handler_draft

    return enable_handler_draft(skill_dir, permissions=permissions)


def skill_preview_handler_draft(skill_dir: str):
    """§5.4 升格预览：草稿摘要、权限、SOP 差异（只读）。

    Args:
        skill_dir: Skill 目录路径。
    """
    from core.apps.skills.asset_compat import preview_handler_draft

    return preview_handler_draft(skill_dir)


def skill_discard_handler_draft(skill_dir: str):
    """§5.4 丢弃 handler 草稿，继续 prompt 路径。

    Args:
        skill_dir: Skill 目录路径。
    """
    from core.apps.skills.asset_compat import discard_handler_draft

    return discard_handler_draft(skill_dir)


def skill_dry_run_handler_draft(skill_dir: str):
    """§5.4 可选试跑：静态 compile + execute 检查（不执行代码）。

    Args:
        skill_dir: Skill 目录路径。
    """
    from core.apps.skills.asset_compat import dry_run_handler_draft

    return dry_run_handler_draft(skill_dir)


def skill_run_l1_sandbox_trial(skill_dir: str):
    """外援互通 X07：L1 沙箱试调用（静态；不 exec）。

    Args:
        skill_dir: Skill 目录路径。
    """
    from core.apps.skills.asset_compat import run_l1_sandbox_trial

    return run_l1_sandbox_trial(skill_dir)


def skill_set_semantic_probe_result(
    skill_dir: str,
    *,
    passed: bool,
    evidence_refs=None,
    probe_id: str = "",
):
    """外援互通 X08：显式语义探针结果（禁止自动升 L2）。

    Args:
        skill_dir: Skill 目录路径。
        passed: 探针是否通过。
        evidence_refs: 证据引用；``passed=True`` 时必填。
        probe_id: 可选探针标识。
    """
    from core.apps.skills.asset_compat import set_semantic_probe_result

    return set_semantic_probe_result(
        skill_dir,
        passed=passed,
        evidence_refs=evidence_refs,
        probe_id=probe_id,
    )


def agent_asset_compat_finalize(agent_dir: str, *, source=None, adapt_summary=None):
    """Write COMPAT.yaml for an agent dir (Phase B); chat vs full surface honesty.

    Args:
        agent_dir: agent_dir 参数。
        source: source 参数。
        adapt_summary: adapt_summary 参数。
    """
    from core.apps.agents.asset_compat import finalize_agent_compat

    return finalize_agent_compat(agent_dir, source=source, adapt_summary=adapt_summary)


def mcp_asset_compat_finalize(mcp_dir: str, *, source=None, adapt_summary=None, connection_status=None):
    """Write COMPAT.yaml for an MCP server dir (Phase C).

    Args:
        mcp_dir: mcp_dir 参数。
        source: source 参数。
        adapt_summary: adapt_summary 参数。
        connection_status: connection_status 参数。
    """
    from core.apps.mcp.asset_compat import finalize_mcp_compat

    return finalize_mcp_compat(
        mcp_dir, source=source, adapt_summary=adapt_summary, connection_status=connection_status
    )


def mcp_list_gated_tools(mcp_dir: str, *, tool_names=None):
    """列出 MCP gated 工具确认状态。

    Args:
        mcp_dir: MCP 目录。
        tool_names: 可选工具名列表。
    """
    from core.apps.mcp.asset_compat import list_mcp_gated_tools

    return list_mcp_gated_tools(mcp_dir, tool_names=tool_names)


def mcp_confirm_tool(mcp_dir: str, tool_name: str):
    """确认单个高风险 MCP 工具（写入 policy.confirmed_tools）。

    Args:
        mcp_dir: MCP 目录。
        tool_name: 工具短名。
    """
    from core.apps.mcp.asset_compat import confirm_mcp_tool

    return confirm_mcp_tool(mcp_dir, tool_name)


def mcp_revoke_tool_confirm(mcp_dir: str, tool_name: str):
    """撤销单个 MCP 工具确认。

    Args:
        mcp_dir: MCP 目录。
        tool_name: 工具短名。
    """
    from core.apps.mcp.asset_compat import revoke_mcp_tool_confirm

    return revoke_mcp_tool_confirm(mcp_dir, tool_name)


def tool_asset_compat_finalize(tool_py: str, *, source=None, adapt_summary=None, mapped_to=None, mcp_projection=False):
    """Write COMPAT sidecar for a tool .py path (Phase C).

    Args:
        tool_py: tool_py 参数。
        source: source 参数。
        adapt_summary: adapt_summary 参数。
        mapped_to: mapped_to 参数。
        mcp_projection: mcp_projection 参数。
    """
    from core.apps.tools.asset_compat import finalize_tool_compat

    return finalize_tool_compat(
        tool_py,
        source=source,
        adapt_summary=adapt_summary,
        mapped_to=mapped_to,
        mcp_projection=mcp_projection,
    )


def tool_enable_impl_draft(tool_py: str):
    """Promote {name}.py.draft → {name}.py after human enable (Phase C).

    Args:
        tool_py: tool_py 参数。
    """
    from core.apps.tools.asset_compat import enable_tool_impl_draft

    return enable_tool_impl_draft(tool_py)


def tool_preview_impl_draft(tool_py: str):
    """Tool 实现草稿升格预览（§5.4 对齐）。

    Args:
        tool_py: 目标 ``{name}.py`` 路径。
    """
    from core.apps.tools.asset_compat import preview_tool_impl_draft

    return preview_tool_impl_draft(tool_py)


def tool_discard_impl_draft(tool_py: str):
    """丢弃 Tool 实现草稿。

    Args:
        tool_py: 目标 ``{name}.py`` 路径。
    """
    from core.apps.tools.asset_compat import discard_tool_impl_draft

    return discard_tool_impl_draft(tool_py)


def tool_dry_run_impl_draft(tool_py: str):
    """Tool 草稿静态试跑（compile + TOOL_DEF）。

    Args:
        tool_py: 目标 ``{name}.py`` 路径。
    """
    from core.apps.tools.asset_compat import dry_run_tool_impl_draft

    return dry_run_tool_impl_draft(tool_py)


def wrap_asset_install_report(
    *,
    assets: Optional[List[Dict[str, Any]]] = None,
    registered: Optional[int] = None,
    skipped: Optional[List[Any]] = None,
    warnings: Optional[List[Any]] = None,
    import_failed: bool = False,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """CoreFacade read-side InstallReport wrapper (schema=aiplat.install_report.v0).

    Args:
        assets: Asset rows.
        registered: Optional registered count.
        skipped: Optional skipped list.
        warnings: Optional warnings.
        import_failed: Majority-blocked / hard-fail flag.
        extra: Extra top-level fields.
    """
    from core.harness.maintenance.asset_compat import wrap_install_report

    return wrap_install_report(
        assets=assets,
        registered=registered,
        skipped=skipped,
        warnings=warnings,
        import_failed=import_failed,
        extra=extra,
    )


def tool_discovery_register_with_report(tools_dir: Optional[str] = None):
    """Phase D: hot-load workspace tools with COMPAT gate + install_report.v0 assets[].

    Args:
        tools_dir: tools_dir 参数。
    """
    from pathlib import Path

    from core.apps.tools.discovery import register_with_report

    # Already InstallReport-shaped via discovery._stash_discovery_report
    return register_with_report(Path(tools_dir) if tools_dir else None)


def tool_discovery_last_report(tools_dir: Optional[str] = None):
    """Phase D wrap: cached discovery report (schema=aiplat.install_report.v0).

    Args:
        tools_dir: tools_dir 参数。
    """
    from pathlib import Path

    from core.apps.tools.discovery import last_report_or_refresh

    raw = last_report_or_refresh(Path(tools_dir) if tools_dir else None)
    if isinstance(raw, dict) and raw.get("schema"):
        return raw
    return wrap_asset_install_report(
        assets=list((raw or {}).get("assets") or []),
        registered=(raw or {}).get("registered"),
        skipped=list((raw or {}).get("skipped") or []),
        warnings=(
            list((raw or {}).get("warnings") or [])
            if isinstance((raw or {}).get("warnings"), list)
            else None
        ),
        import_failed=bool((raw or {}).get("import_failed")),
    )


# v2.6 — platform→CoreFacade canonical re-exports (eliminate direct core.harness imports)
from core.harness.ontology_engine.action_registry import get_action_registry  # noqa: boundary
from core.apps.evaluation.ontology_branch import OntologyBranchManager  # noqa: boundary
from core.harness.infrastructure.lineage_store import LineageStore  # noqa: boundary
from core.apps.learning.operation_recorder import OperationRecorder  # noqa: boundary
from core.apps.evaluation.scoring_engine import load_models  # noqa: boundary
from core.apps.evaluation.metric_engine import load_metrics  # noqa: boundary
from core.harness.knowledge.versioned_ontology_store import (  # noqa: boundary
    VersionedOntologyStore,
    json_change_diff,
    project_ontology_changes,
)
from core.harness.execution.team_planner import load_team_template  # noqa: boundary
from core.apps.evaluation.knowledge_roi import KnowledgeROI  # noqa: boundary
from core.apps.learning.kpi_tracker import get_kpi_tracker  # noqa: boundary
from core.apps.finetune.full_training import get_full_training_engine  # noqa: boundary
from core.apps.finetune.distillation import get_distillation_engine  # noqa: boundary
from core.apps.evaluation.resolver import (  # noqa: boundary
    CrossDomainResolver,
    ensure_unified_customer_view,
    seed_cross_domain_config,
)
from core.harness.knowledge.convergence_engine import ConvergenceEngine  # noqa: boundary
from core.harness.execution.atomic_splitter import AtomicTaskSplitter  # noqa: boundary
from core.apps.learning.agent_network import AgentNetwork  # noqa: boundary
from core.harness.infrastructure.db_utils import get_db_connection  # noqa: boundary
from core.harness.integration import KernelRuntime  # noqa: boundary

# v2.7 — complete platform→CoreFacade canonical re-exports (all remaining harness symbols)
from core.harness.infrastructure.action_contract import ActionContractModel  # noqa: boundary
from core.harness.infrastructure.action_store import ActionStore  # noqa: boundary
from core.harness.infrastructure.function_contract import FunctionContractModel  # noqa: boundary
from core.harness.infrastructure.function_registry import (  # noqa: boundary
    get_function_registry,
    register_builtin_functions,
)
from core.harness.infrastructure.interface_contract import InterfaceContractModel  # noqa: boundary
from core.harness.infrastructure.interface_registry import (  # noqa: boundary
    get_interface_registry,
    register_builtin_interfaces,
)
from core.harness.infrastructure.workbench_runtime_guard import WorkbenchRuntimeGuard  # noqa: boundary
from core.harness.infrastructure.action_audit_validate import (  # noqa: boundary
    check_change_surface,
    load_change_surface_whitelist,
    load_audit_schema,
    classify_audit_fields,
    render_mapping_report,
)
from core.apps.evaluation.adversarial_test_suite import AdversarialTestSuite  # noqa: boundary
from core.harness.infrastructure.approval.types import ApprovalContext, RequestStatus, RuleType  # noqa: boundary
from core.harness.infrastructure.approval.manager import ApprovalManager  # noqa: boundary
from core.harness.infrastructure.gates.approval_gate import ApprovalRule  # noqa: boundary
from core.harness.infrastructure.gates.approval_trust import (  # noqa: boundary — CoreFacade re-export
    ToolApproveFlags,
    actor_is_trusted_approver,
    require_trusted_approver_or_reject,
    resolve_tool_approve_flags,
)
from core.harness.infrastructure.gates.approval_exemption import (  # noqa: boundary — CoreFacade re-export
    ApprovalExemption,
    ExemptionLedger,
    find_active_exemption,
    get_exemption_ledger,
    list_exemptions,
    load_exemptions,
    normalize_exemption,
    revoke_exemption,
    save_exemptions,
    upsert_exemption,
)
from core.harness.execution.atomic_splitter import AtomicTaskDefinition  # noqa: boundary
from core.apps.evaluation.auto_garden import AutoGarden  # noqa: boundary
from core.apps.evaluation.conversation_ingestor import ConversationIngestor  # noqa: boundary
# F2: scene_model.get_scene — harness event_loop/pipeline_prompt 经 CoreFacade
from core.apps.evaluation.scene_model import get_scene  # noqa: boundary
from core.harness.infrastructure.throttle import DecisionThrottle  # noqa: boundary
from core.harness.execution.e2e_verifier import E2EVerifier  # noqa: boundary
from core.apps.evaluation.ab_optimizer import EvalABOptimizer  # noqa: boundary
from core.apps.evaluation.workbench import EvaluatorThresholds  # noqa: boundary
from core.harness.execution.evox_executor import EvoXExecutor  # noqa: boundary
from core.apps.learning.feedback_radar import FeedbackRadar  # noqa: boundary
from core.apps.finetune.full_training import FullTrainingConfig  # noqa: boundary
from core.harness.execution.dynamic_router import GoalAwareRouter  # noqa: boundary
from core.apps.evaluation.retriever import GraphRAGRetriever  # noqa: boundary
from core.harness.security.immune_memory import ImmuneMemory  # noqa: boundary
from core.apps.document.converters._mineru import MineruConverter  # noqa: boundary
from core.apps.evaluation.okf_exporter import OKFExporter  # noqa: boundary
from core.harness.ontology_engine.engine import OntologyEngine  # noqa: boundary
from core.apps.learning.partner_selector import PartnerSelector  # noqa: boundary
from core.harness.infrastructure.gates.policy_gate import PolicyGate, PolicyDecision  # noqa: boundary
from core.harness.ontology_engine.builtin_actions import register_all  # noqa: boundary
from core.apps.evaluation.ontology_case_learning import OntologyCaseStore, _evolve_min_reward  # noqa: boundary
from core.harness.knowledge.embedder import embed_text_semantic  # noqa: boundary
from core.harness.knowledge.knowledge_ontology import export_to_owl_rdf, TIER_EDGE  # noqa: boundary
from core.harness.execution.programmatic_collector import ProgrammaticCollector  # noqa: boundary
from core.harness.infrastructure.gates.purpose_registry import PurposeRegistry  # noqa: boundary
from core.harness.execution.simulation import SimulationOrchestrator  # noqa: boundary
from core.apps.learning.skill_generator import SkillGenerator  # noqa: boundary
from core.apps.document.protocol import StreamInfo  # noqa: boundary
from core.apps.evaluation.system_evolver import SystemEvolver  # noqa: boundary
from core.apps.evaluation.system_diagnostician import SystemHealer  # noqa: boundary
from core.apps.document.template_engine import TemplateRegistry, TemplateRenderer  # noqa: boundary
from core.harness.utils.prompt_loader import _async_prompt_resolve, auto_classify, get_metadata, list_templates  # noqa: boundary
from core.harness.interfaces.agent import AgentConfig, AgentContext  # noqa: boundary
from core.harness.execution.team_planner import _enrich_stage_from_agent  # noqa: boundary
from core.apps.evaluation.governance_dashboard import aggregate_dashboard  # noqa: boundary
from core.apps.evaluation.workbench import apply_threshold_gate, persist_evaluation, validate_report  # noqa: boundary
from core.apps.evaluation.eval_protocol import (  # noqa: boundary
    SCHEMA_VERSION as EVAL_PROTOCOL_SCHEMA_VERSION,
    attach_protocol as attach_eval_protocol,
    from_generic_eval as eval_protocol_from_generic,
    from_gold_eval_result as eval_protocol_from_gold,
    from_run_evaluation as eval_protocol_from_run_evaluation,
    from_skill_eval_run as eval_protocol_from_skill_eval_run,
    to_eval_protocol_v0,
)
from core.apps.evaluation.ontology_api import (  # noqa: boundary
    SCHEMA_VERSION as ONTOLOGY_API_SCHEMA_VERSION,
    attach_ontology_api,
    from_graph_health as ontology_api_from_graph_health,
    from_structured_query as ontology_api_from_structured_query,
    from_wiki_pages as ontology_api_from_wiki_pages,
    to_ontology_api_v0,
)
from core.harness.meta.control_plane import (  # noqa: boundary
    SCHEMA_VERSION as AIPLAT_CONTROL_SCHEMA_VERSION,
    attach_control_plane,
    to_aiplat_healthz,
    to_control_plane_v0,
)
from core.harness.meta.capability_version import (  # noqa: boundary
    load_versions_ssot,
    resolve_capability_version,
)
from core.apps.learning.proposal_store import ProposalStore as _ProposalStore  # noqa: boundary

def approve(request_id: str, approved_by: str = "admin", comment: str = "") -> bool:
    """Approve a change request via ProposalStore.

    Args:
        request_id: request 标识。
        approved_by: approved_by 参数。
        comment: comment 参数。
    """
    return _ProposalStore().approve(request_id, approved_by)
from core.apps.evaluation.rule_auditor import audit_rules  # noqa: boundary
from core.harness.knowledge.capability_graph import build_capability_graph  # noqa: boundary
from core.harness.knowledge.code_graph import build_graph, clear_cache, default_roots, repo_root, PY_IMPORT_RE, JS_IMPORT_RE, strip_py_type_checking, is_code_file, should_skip, read_text, resolve_js_relative, resolve_py_module, detect_issues, convert_file_graph_to_symbols, count_cycles, health_score, blast, ScanResult  # noqa: boundary
from core.apps.evaluation.capability_health import capability_health_report  # noqa: boundary
from core.apps.evaluation.consistency_gate import check_cross_stage_consistency  # noqa: boundary
from core.apps.evaluation.domain_maturity import compare_domains, compute_domain_maturity, export_comparison_report  # noqa: boundary
from core.apps.evaluation.ontology_completeness import (  # noqa: boundary
    compute_all_ocs,
    compute_domain_ocs,
    evaluate_ocs_enterprise_scan_gate,
    evaluate_ocs_gate,
    run_ocs_enterprise_scan_suite,
)
from core.apps.evaluation.evidence_diff import compute_evidence_diff  # noqa: boundary
from core.harness.utils.model_injection import create_selected_adapter  # noqa: boundary
from core.harness.restatement.run_state import default_run_state, merge_from_evaluation, normalize_run_state  # noqa: boundary
from core.harness.knowledge.ontology_query_mapper import discover_cross_domain_analogs  # noqa: boundary
from core.apps.evaluation.scoring_engine import evaluate_batch  # noqa: boundary
from core.apps.document.parsers import extract_text_from_html  # noqa: boundary
from core.apps.evaluation.mapping_validator import generate_mapping_report, validate_all_sources  # noqa: boundary
from core.harness.optimization.abstract_goal_decomposer import get_abstract_goal_decomposer  # noqa: boundary
from core.harness.routing.skill_routing import get_all_weights  # noqa: boundary
from core.apps.learning import get_auto_learner  # noqa: boundary
from core.harness.security.crisis_detector import get_crisis_detector  # noqa: boundary
from core.harness.scheduler.cron import get_cron_scheduler  # noqa: boundary
from core.apps.evaluation.governance_pipeline import get_cycle_history, run_all_domains, run_cycle  # noqa: boundary
from core.apps.ops.deployment.deploy_engine import get_deploy_engine  # noqa: boundary — F2-8
from core.harness.infrastructure.discovery_listener import get_discovery_listener  # noqa: boundary
from core.apps.learning.tool_drift_detector import get_drift_detector  # noqa: boundary
from core.apps.learning.feedback_radar import get_feedback_radar  # noqa: boundary
from core.apps.finetune.auto_trigger import get_lora_auto_trigger  # noqa: boundary
from core.harness.execution.pipeline_run_store import get_pipeline_run_store  # noqa: boundary
from core.apps.finetune.rl_trainer import get_rl_trainer  # noqa: boundary
from core.harness.knowledge.seci_engine import get_seci_engine, hook_registered  # noqa: boundary
from core.harness.execution.trace_visualizer import get_trace_visualizer  # noqa: boundary
from core.harness.execution.decision_trace import (  # noqa: boundary
    record_decision,
    locate_max_error_node,
    trace_root_cause_chain,
    build_fix_plan,
    get_trace,
    clear_trace,
    build_execution_decision,
)
from core.harness.execution.factory_fix_plan import (  # noqa: boundary
    derive_failed_stages_from_report,
    blame_bugs_from_report,
    plan_fix_from_report,
    build_feedback_from_report,
    apply_no_platform_handler_fixes,
    align_result_assert_needles,
    extract_media_skill_remaps_from_report,
    bugs_are_no_platform_handler_only,
    bugs_are_media_handler_fixable,
    bugs_are_assert_alias_only,
    bugs_are_agent_as_skill_dominant,
    bugs_need_invoke_role_realign,
    collect_invoke_role_realigns,
    failing_true_test_ids,
    realign_test_cases_invoke_roles,
    is_agent_as_skill_target,
    build_agent_as_skill_remaps,
    parse_agent_manifest,
    ingress_skill_for_agent,
    filter_fix_plan_freeze_test_cases,
    FROZEN_TEST_CASE_ARTIFACTS,
)
from core.harness.execution.factory_blame_judge import (  # noqa: boundary
    judge_factory_blame_owner,
)
from core.harness.execution.factory_green_lock import (  # noqa: boundary
    write_factory_lock,
    read_factory_lock,
    clear_factory_lock,
    is_factory_lock_active,
    should_reuse_locked_rebuild,
    maybe_write_lock_from_test_report,
    hash_factory_artifacts,
)
from core.harness.execution.cost_budget import CostBudgetController, get_pricing, cost_for  # noqa: boundary
from core.harness.execution.hypothesis_generator import generate_hypotheses  # noqa: boundary
from core.harness.execution.governance_report import build_run_report  # noqa: boundary
from core.apps.evaluation.metric_engine import get_trend  # noqa: boundary
from core.apps.evaluation.symbol_health import is_excluded_from_dead_code  # noqa: boundary
from core.harness.execution.simulation import list_simulations, load_simulation_report  # noqa: boundary
from core.harness.knowledge.ontology_loader import load_ontology_from_yaml  # noqa: boundary
from core.harness.knowledge.ontology_bus import load_solution_archetypes, render_solution_table  # noqa: boundary
from core.apps.evaluation.scenario_selector import recommend_order  # noqa: boundary
from core.apps.evaluation.adversarial_test_suite import run_cognitive_robustness_check  # noqa: boundary
from core.apps.evaluation.metric_engine import scorecard  # P0-B4: get_trend 别名无调用者已清理
from core.harness.infrastructure.crypto.signature import sign_skill  # noqa: boundary
from core.harness.syscalls.retrieval import sys_knowledge_retrieve  # noqa: boundary

# v2.7.1 — final multi-line import symbols
from core.apps.learning.playbook import PlaybookManifest, pack_playbook, unpack_playbook  # noqa: boundary
from core.apps.value.value_calculator import BusinessGoal, get_value_calculator  # noqa: boundary
from core.harness.execution.simulation import ScenarioDefinition, ScenarioType  # noqa: boundary
from core.apps.evaluation.extractor import ExtractionPipeline, ExtractionResult, PendingExtractionStore, write_extraction_to_graph_index, file_bytes_to_text  # noqa: boundary
from core.apps.evaluation.fact_ledger_gateway_gates import (  # noqa: boundary
    UNIFIED_QUERY_GATEWAY_ROUTES,
    _empty_f1_envelope,
    _n21_to_f1_envelope,
    evaluate_gateway_contract_gate,
    evaluate_unified_query_gateway_gate,
    graphrag_to_f1_envelope,
    materials_chat_to_f1_envelope,
    require_unified_query_route,
    unified_query_gateway_routes,
    validate_gateway_response,
)
from core.apps.evaluation.fact_ledger_eval_suites import (  # noqa: boundary
    _N01_VENDOR_MATRIX_CASES,
    run_datasource_vendor_matrix_suite,
)
from core.apps.evaluation.fact_ledger_eval_gates import (  # noqa: boundary
    evaluate_claim_evidence_gate,
    evaluate_claim_revision_gate,
    evaluate_source_revision_gate,
    evaluate_revision_restore_gate,
    evaluate_revision_audit_gate,
    evaluate_restore_approval_gate,
    evaluate_revision_action_bridge_gate,
    evaluate_cross_tenant_gate,
    evaluate_datasource_connector_matrix_gate,
    evaluate_datasource_vendor_matrix_gate,
    evaluate_datasource_raw_gate,
    evaluate_fact_revision_gate,
    evaluate_raw_integrity_gate,
)
from core.harness.knowledge_pipeline.fact_ledger import (  # noqa: boundary
    FactLedger,
    FactLedgerError,
    get_fact_ledger,
    ingest_datasource_raw,
    load_object_type_bindings,
    record_extraction_as_claim,
    run_claim_evidence_suite,
    run_claim_revision_suite,
    run_source_revision_suite,
    run_revision_restore_suite,
    run_revision_audit_suite,
    run_restore_approval_suite,
    run_revision_action_bridge_suite,
    run_cross_tenant_isolation_suite,
    run_datasource_connector_matrix_suite,
    run_datasource_raw_suite,
    run_fact_revision_suite,
    run_unified_query_gateway_suite,
    unified_query_gateway,
)
from core.harness.ontology_engine.data_source import (  # noqa: boundary
    datasource_raw_connector_matrix,
    datasource_vendor_driver_matrix,
    probe_vendor_driver,
    require_datasource_raw_connector,
)
from core.apps.evaluation.unified_audit_view import (  # noqa: boundary
    evaluate_unified_audit_view_gate,
    list_unified_audit_events,
    run_unified_audit_view_suite,
)
from core.apps.evaluation.unified_audit_bus import (  # noqa: boundary
    append_unified_audit_event,
    evaluate_unified_audit_bus_gate,
    list_unified_audit_bus_events,
    materialize_unified_audit_from_view,
    run_unified_audit_bus_suite,
)
from core.apps.evaluation.fact_projector import project_facts_to_graph  # noqa: boundary
from core.apps.evaluation.object_set import ObjectSetRequest  # noqa: boundary
from core.apps.evaluation.link_traverse import LinkTraverseRequest  # noqa: boundary
from core.harness.infrastructure.gates.marking_propagation import get_entity_max_marking_level, MARKING_LABELS  # noqa: boundary


async def fact_ledger_verify_raw_integrity(
    *,
    source_id: str,
    tenant_id: str,
) -> dict:
    """CoreFacade：读时校验 Raw 快照 sha256（N01；非全量认证）。

    Args:
        source_id: 来源 ID。
        tenant_id: 调用方租户。

    Returns:
        verify 回执（ok/sha256/snapshot_uri）。

    Raises:
        FactLedgerError: 跨租户/缺失/hash 不一致。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.verify_raw_integrity(source_id, tenant_id=tenant_id)


async def fact_ledger_read_raw_bytes(
    *,
    source_id: str,
    tenant_id: str,
    verify: bool = True,
) -> bytes:
    """CoreFacade：读取不可变 Raw 快照字节（默认先验完整性）。

    Args:
        source_id: 来源 ID。
        tenant_id: 调用方租户。
        verify: True 时先 verify_raw_integrity。

    Returns:
        快照字节。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.read_raw_bytes(
        source_id, tenant_id=tenant_id, verify=verify
    )


def evaluate_fact_raw_integrity_gate(results: list | None = None) -> dict:
    """CoreFacade：N01 Raw 完整性门槛门（certified 恒 false）。

    Args:
        results: verify_raw_integrity 回执列表。

    Returns:
        gate 结果。
    """
    return evaluate_raw_integrity_gate(results)


async def fact_ledger_ingest_datasource_raw(
    *,
    tenant_id: str,
    collection_id: str,
    content: bytes,
    content_hash: str = "",
    name: str = "",
    uri: str = "",
    locator: str = "",
    connector: str = "datasource",
    domain_id: str = "",
    require_hash: bool = True,
) -> dict:
    """CoreFacade：DataSource content_hash → FactLedger Raw（N01 G；非全量认证）。

    Args:
        tenant_id: 租户。
        collection_id: 集合。
        content: 原始字节。
        content_hash: 期望 sha256；require_hash 时必填。
        name / uri / locator / connector: 来源元数据。
        domain_id: 可选域（调用方传入）。
        require_hash: 是否强制声明 hash。
    """
    return await ingest_datasource_raw(
        tenant_id=tenant_id,
        collection_id=collection_id,
        content=content,
        content_hash=content_hash,
        name=name,
        uri=uri,
        locator=locator,
        connector=connector,
        domain_id=domain_id,
        require_hash=require_hash,
    )


async def fact_ledger_run_datasource_raw_suite(
    *,
    tenant_id: str = "n01-ds-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N01 DataSource Raw 加深套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域（调用方传入）。
    """
    return await run_datasource_raw_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_datasource_raw_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N01 DataSource Raw 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。
    """
    return evaluate_datasource_raw_gate(suite)


def get_datasource_raw_connector_matrix() -> dict:
    """CoreFacade：N01 Raw 连接器矩阵声明（Core source_type 轴；certified 恒 false）。

    Returns:
        connectors / snapshot_modes；非 vendor 全量矩阵。
    """
    return datasource_raw_connector_matrix()


def ensure_datasource_raw_connector(source_type: str) -> str:
    """CoreFacade：校验 source_type 属于 Raw 连接器矩阵。

    Args:
        source_type: file/sql/api。

    Returns:
        规范化小写类型名。
    """
    return require_datasource_raw_connector(source_type)


async def fact_ledger_run_datasource_connector_matrix_suite(
    *,
    tenant_id: str = "n01-matrix-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N01 Core file/sql/api 连接器矩阵套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域（调用方传入）。
    """
    return await run_datasource_connector_matrix_suite(
        tenant_id=tenant_id, domain_id=domain_id
    )


def evaluate_fact_datasource_connector_matrix_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N01 连接器矩阵门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。
    """
    return evaluate_datasource_connector_matrix_gate(suite)


def get_datasource_vendor_driver_matrix() -> dict:
    """CoreFacade：N01 SQL vendor 驱动矩阵 + 软依赖探测（certified 恒 false）。

    Returns:
        vendors / probes；非生产连库验收 / 非 N01 certified。
    """
    return datasource_vendor_driver_matrix()


def probe_datasource_vendor_driver(vendor: str) -> dict:
    """CoreFacade：探测单个 SQL vendor 驱动软依赖。

    Args:
        vendor: sqlite / postgresql / mysql / oracle。
    """
    return probe_vendor_driver(vendor)


def fact_ledger_run_datasource_vendor_matrix_suite() -> dict:
    """CoreFacade：N01 SQL vendor 驱动矩阵套件（certified 恒 false）。

    Returns:
        套件回执；缺驱动不假绿。
    """
    return run_datasource_vendor_matrix_suite()


def evaluate_fact_datasource_vendor_matrix_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N01 vendor 驱动矩阵门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。
    """
    return evaluate_datasource_vendor_matrix_gate(suite)


async def fact_ledger_query_gateway(
    *,
    tenant_id: str,
    query: str = "",
    collection_id: str | None = None,
    domain_id: str | None = None,
    top_k: int = 8,
    require_citations: bool = True,
) -> dict:
    """CoreFacade：Fact Ledger 查询网关（租户前置；附录 F.1 最小契约）。

    Args:
        tenant_id: 租户 ID。
        query: 查询串。
        collection_id: 可选集合。
        domain_id: 可选域。
        top_k: 返回条数。
        require_citations: 无引用则 abstain。

    Returns:
        附录 F 形状的查询响应（含 confidence_factors；非全量 Gateway）。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.query_facts_gateway(
        tenant_id=tenant_id,
        query=query,
        collection_id=collection_id,
        domain_id=domain_id,
        top_k=top_k,
        require_citations=require_citations,
    )


def validate_fact_gateway_response(response: dict | None = None) -> dict:
    """CoreFacade：校验 Gateway 查询响应契约（N06；certified 恒 false）。

    Args:
        response: 网关响应。

    Returns:
        validate 结果。
    """
    return validate_gateway_response(response)


def evaluate_fact_gateway_contract_gate(responses: list | None = None) -> dict:
    """CoreFacade：N06 Gateway 契约门槛门（certified 恒 false）。

    Args:
        responses: 网关响应列表。

    Returns:
        gate 结果。
    """
    return evaluate_gateway_contract_gate(responses)


def get_unified_query_gateway_routes() -> dict:
    """CoreFacade：N06 统一 Gateway 路由轴声明（certified 恒 false）。"""
    return unified_query_gateway_routes()


def ensure_unified_query_route(route: str) -> str:
    """CoreFacade：校验统一 Gateway 路由名。

    Args:
        route: fact / object_set。
    """
    return require_unified_query_route(route)


async def fact_ledger_unified_query_gateway(
    *,
    tenant_id: str,
    query: str = "",
    route: str = "fact",
    collection_id: str | None = None,
    domain_id: str | None = None,
    top_k: int = 8,
    object_set_request: dict | None = None,
    permissions: list | None = None,
    role: str = "",
    materials_output: dict | None = None,
    graphrag_result: dict | None = None,
) -> dict:
    """CoreFacade：N06 统一 Query Gateway（含 materials/graphrag → F.1）。

    Args:
        tenant_id: 租户。
        query: 查询串。
        route: fact / object_set / wiki / index / materials_chat / graphrag。
        collection_id / domain_id / top_k: fact/wiki/index 参数。
        object_set_request: object_set 请求。
        permissions / role: object_set L1/ACL。
        materials_output: materials_chat 路由 Agent 输出。
        graphrag_result: graphrag 路由 retrieve 回执。
    """
    return await unified_query_gateway(
        tenant_id=tenant_id,
        query=query,
        route=route,
        collection_id=collection_id,
        domain_id=domain_id,
        top_k=top_k,
        object_set_request=object_set_request,
        permissions=permissions,
        role=role,
        materials_output=materials_output,
        graphrag_result=graphrag_result,
    )


def materials_chat_to_f1_envelope(
    *,
    tenant_id: str,
    output: dict | None,
    kind: str = "auto",
) -> dict:
    """CoreFacade：MaterialsChat 输出 → N06 F.1 信封（certified 恒 false）。

    Args:
        tenant_id: 租户。
        output: MaterialsChat Agent 输出。
        kind: ``auto`` / ``rag`` / ``shortcut`` / ``cache_hit``。
    """
    from core.apps.evaluation.fact_ledger_gateway_gates import (
        materials_chat_to_f1_envelope as _m,
    )

    return _m(tenant_id=tenant_id, output=output, kind=kind)


def graphrag_to_f1_envelope(
    *,
    tenant_id: str,
    result: dict | None,
    query: str = "",
) -> dict:
    """CoreFacade：GraphRAG 结果 → N06 F.1 信封（certified 恒 false）。

    Args:
        tenant_id: 租户。
        result: GraphRAG retrieve 回执。
        query: 原始查询。
    """
    from core.apps.evaluation.fact_ledger_gateway_gates import (
        graphrag_to_f1_envelope as _g,
    )

    return _g(tenant_id=tenant_id, result=result, query=query)


async def fact_ledger_run_unified_query_gateway_suite(
    *,
    tenant_id: str = "n06-unified-gw-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N06 统一 Gateway 套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。
    """
    return await run_unified_query_gateway_suite(
        tenant_id=tenant_id, domain_id=domain_id
    )


def evaluate_fact_unified_query_gateway_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N06 统一 Gateway 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。
    """
    return evaluate_unified_query_gateway_gate(suite)


async def fact_ledger_run_cross_tenant_suite(
    *,
    tenant_a: str = "n09-tenant-a",
    tenant_b: str = "n09-tenant-b",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N09 跨租户隔离加深套件（临时账本；certified 恒 false）。

    Args:
        tenant_a: 写入租户。
        tenant_b: 负向查询租户。
        domain_id: 可选域过滤（调用方传入）。

    Returns:
        套件汇总。
    """
    return await run_cross_tenant_isolation_suite(
        tenant_a=tenant_a, tenant_b=tenant_b, domain_id=domain_id
    )


def evaluate_fact_cross_tenant_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N09 跨租户门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_cross_tenant_gate(suite)


async def fact_ledger_run_claim_evidence_suite(
    *,
    tenant_id: str = "n03-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N03 Claim 证据加深套件（临时账本；certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域过滤（调用方传入）。

    Returns:
        套件汇总。
    """
    return await run_claim_evidence_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_claim_evidence_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N03 Claim 证据门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_claim_evidence_gate(suite)


async def fact_ledger_list_revisions(
    *,
    fact_id: str,
    tenant_id: str,
) -> list:
    """CoreFacade：列出 Fact 修订历史（归档 + 头；N24 最小切片）。

    Args:
        fact_id: Fact ID。
        tenant_id: 调用方租户。

    Returns:
        修订条目列表。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.list_fact_revisions(fact_id, tenant_id=tenant_id)


async def fact_ledger_get_at_revision(
    *,
    fact_id: str,
    tenant_id: str,
    revision: int,
) -> dict | None:
    """CoreFacade：按 revision 读取 Fact 快照。

    Args:
        fact_id: Fact ID。
        tenant_id: 调用方租户。
        revision: 修订号。

    Returns:
        快照；不存在则 None。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.get_fact_at_revision(
        fact_id, tenant_id=tenant_id, revision=revision
    )


async def fact_ledger_diff_revisions(
    *,
    fact_id: str,
    tenant_id: str,
    from_revision: int,
    to_revision: int,
) -> dict:
    """CoreFacade：比较两个 Fact revision 的内容差。

    Args:
        fact_id: Fact ID。
        tenant_id: 调用方租户。
        from_revision: 旧修订。
        to_revision: 新修订。

    Returns:
        diff 回执。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.diff_fact_revisions(
        fact_id,
        tenant_id=tenant_id,
        from_revision=from_revision,
        to_revision=to_revision,
    )


async def fact_ledger_run_fact_revision_suite(
    *,
    tenant_id: str = "n24-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 Fact Revision 加深套件（临时账本；certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域（调用方传入）。

    Returns:
        套件汇总。
    """
    return await run_fact_revision_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_revision_ledger_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 Fact Revision 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_fact_revision_gate(suite)


async def fact_ledger_list_claim_revisions(
    *,
    claim_id: str,
    tenant_id: str,
) -> list:
    """CoreFacade：列出 Claim 修订历史（归档 + 头；N24 最小切片）。

    Args:
        claim_id: Claim ID。
        tenant_id: 调用方租户。

    Returns:
        修订条目列表。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.list_claim_revisions(claim_id, tenant_id=tenant_id)


async def fact_ledger_get_claim_at_revision(
    *,
    claim_id: str,
    tenant_id: str,
    revision: int,
) -> dict | None:
    """CoreFacade：按 revision 读取 Claim 快照。

    Args:
        claim_id: Claim ID。
        tenant_id: 调用方租户。
        revision: 修订号。

    Returns:
        快照；不存在则 None。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.get_claim_at_revision(
        claim_id, tenant_id=tenant_id, revision=revision
    )


async def fact_ledger_diff_claim_revisions(
    *,
    claim_id: str,
    tenant_id: str,
    from_revision: int,
    to_revision: int,
) -> dict:
    """CoreFacade：比较两个 Claim revision 的内容差。

    Args:
        claim_id: Claim ID。
        tenant_id: 调用方租户。
        from_revision: 旧修订。
        to_revision: 新修订。

    Returns:
        diff 回执。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.diff_claim_revisions(
        claim_id,
        tenant_id=tenant_id,
        from_revision=from_revision,
        to_revision=to_revision,
    )


async def fact_ledger_run_claim_revision_suite(
    *,
    tenant_id: str = "n24-claim-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 Claim Revision 加深套件（临时账本；certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域（调用方传入）。

    Returns:
        套件汇总。
    """
    return await run_claim_revision_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_claim_revision_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 Claim Revision 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_claim_revision_gate(suite)


async def fact_ledger_list_source_revisions(
    *,
    source_id: str,
    tenant_id: str,
) -> list:
    """CoreFacade：列出 Source 修订历史（归档 + 头；N24 最小切片）。

    Args:
        source_id: Source ID。
        tenant_id: 调用方租户。

    Returns:
        修订条目列表。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.list_source_revisions(source_id, tenant_id=tenant_id)


async def fact_ledger_get_source_at_revision(
    *,
    source_id: str,
    tenant_id: str,
    revision: int,
) -> dict | None:
    """CoreFacade：按 revision 读取 Source 元数据快照。

    Args:
        source_id: Source ID。
        tenant_id: 调用方租户。
        revision: 修订号。

    Returns:
        快照；不存在则 None。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.get_source_at_revision(
        source_id, tenant_id=tenant_id, revision=revision
    )


async def fact_ledger_diff_source_revisions(
    *,
    source_id: str,
    tenant_id: str,
    from_revision: int,
    to_revision: int,
) -> dict:
    """CoreFacade：比较两个 Source revision 的元数据差。

    Args:
        source_id: Source ID。
        tenant_id: 调用方租户。
        from_revision: 旧修订。
        to_revision: 新修订。

    Returns:
        diff 回执。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.diff_source_revisions(
        source_id,
        tenant_id=tenant_id,
        from_revision=from_revision,
        to_revision=to_revision,
    )


async def fact_ledger_run_source_revision_suite(
    *,
    tenant_id: str = "n24-source-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 Source Revision 加深套件（临时账本；certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域（调用方传入）。

    Returns:
        套件汇总。
    """
    return await run_source_revision_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_source_revision_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 Source Revision 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_source_revision_gate(suite)


async def fact_ledger_restore_fact_at_revision(
    *,
    fact_id: str,
    tenant_id: str,
    target_revision: int,
    actor: str,
    reason: str,
) -> dict:
    """CoreFacade：按 revision 恢复 Fact 内容为新头（N24；非 UI）。

    Args:
        fact_id: Fact ID。
        tenant_id: 调用方租户。
        target_revision: 目标修订号。
        actor: 操作者。
        reason: 理由。

    Returns:
        restore 回执。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.restore_fact_at_revision(
        fact_id,
        tenant_id=tenant_id,
        target_revision=target_revision,
        actor=actor,
        reason=reason,
        enforce_write_gates=False,
    )


async def fact_ledger_restore_claim_at_revision(
    *,
    claim_id: str,
    tenant_id: str,
    target_revision: int,
    actor: str,
    reason: str,
) -> dict:
    """CoreFacade：按 revision 恢复 Claim 内容为新头（N24；非 UI）。

    Args:
        claim_id: Claim ID。
        tenant_id: 调用方租户。
        target_revision: 目标修订号。
        actor: 操作者。
        reason: 理由。

    Returns:
        restore 回执。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.restore_claim_at_revision(
        claim_id,
        tenant_id=tenant_id,
        target_revision=target_revision,
        actor=actor,
        reason=reason,
        enforce_write_gates=False,
    )


async def fact_ledger_restore_source_at_revision(
    *,
    source_id: str,
    tenant_id: str,
    target_revision: int,
    actor: str,
    reason: str,
) -> dict:
    """CoreFacade：按 revision 恢复 Source 为新头（N24；非 UI）。

    Args:
        source_id: Source ID。
        tenant_id: 调用方租户。
        target_revision: 目标修订号。
        actor: 操作者。
        reason: 理由。

    Returns:
        restore 回执。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.restore_source_at_revision(
        source_id,
        tenant_id=tenant_id,
        target_revision=target_revision,
        actor=actor,
        reason=reason,
    )


async def fact_ledger_run_revision_restore_suite(
    *,
    tenant_id: str = "n24-restore-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 Revision Restore 加深套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。

    Returns:
        套件汇总。
    """
    return await run_revision_restore_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_revision_restore_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 Revision Restore 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_revision_restore_gate(suite)


async def fact_ledger_list_revision_audit(
    *,
    tenant_id: str,
    entity_type: str = "",
    entity_id: str = "",
    event_type: str = "",
    limit: int = 100,
) -> list:
    """CoreFacade：列出 revision_audit 事件（N24；账本内，非统一总线）。

    Args:
        tenant_id: 调用方租户。
        entity_type: 可选实体类型。
        entity_id: 可选实体 ID。
        event_type: 可选事件类型。
        limit: 最大条数。

    Returns:
        审计事件列表。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.list_revision_audit(
        tenant_id=tenant_id,
        entity_type=entity_type,
        entity_id=entity_id,
        event_type=event_type,
        limit=limit,
    )


async def fact_ledger_run_revision_audit_suite(
    *,
    tenant_id: str = "n24-audit-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 Revision Audit 加深套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。

    Returns:
        套件汇总。
    """
    return await run_revision_audit_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_revision_audit_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 Revision Audit 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_revision_audit_gate(suite)


async def fact_ledger_request_revision_restore(
    *,
    tenant_id: str,
    entity_type: str,
    entity_id: str,
    target_revision: int,
    requester: str,
    reason: str,
) -> dict:
    """CoreFacade：提交审批式 restore 请求（N24；非 UI）。

    Args:
        tenant_id: 租户。
        entity_type: fact/claim/source。
        entity_id: 实体 ID。
        target_revision: 目标修订。
        requester: 请求人。
        reason: 理由。

    Returns:
        pending 请求。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.request_revision_restore(
        tenant_id=tenant_id,
        entity_type=entity_type,
        entity_id=entity_id,
        target_revision=target_revision,
        requester=requester,
        reason=reason,
    )


async def fact_ledger_list_revision_restore_requests(
    *,
    tenant_id: str,
    status: str = "",
    entity_type: str = "",
    entity_id: str = "",
    limit: int = 100,
) -> list:
    """CoreFacade：列出审批式 restore 请求。

    Args:
        tenant_id: 租户。
        status: 可选状态过滤。
        entity_type: 可选实体类型。
        entity_id: 可选实体 ID。
        limit: 最大条数。

    Returns:
        请求列表。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.list_revision_restore_requests(
        tenant_id=tenant_id,
        status=status,
        entity_type=entity_type,
        entity_id=entity_id,
        limit=limit,
    )


async def fact_ledger_approve_revision_restore(
    *,
    request_id: str,
    tenant_id: str,
    approver: str,
    reason: str,
) -> dict:
    """CoreFacade：批准并执行 restore（审批人 ≠ 请求人）。

    Args:
        request_id: 请求 ID。
        tenant_id: 租户。
        approver: 审批人。
        reason: 理由。

    Returns:
        批准后请求（含 restore 回执）。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.approve_revision_restore(
        request_id,
        tenant_id=tenant_id,
        approver=approver,
        reason=reason,
    )


async def fact_ledger_reject_revision_restore(
    *,
    request_id: str,
    tenant_id: str,
    rejector: str,
    reason: str,
) -> dict:
    """CoreFacade：拒绝 pending restore 请求。

    Args:
        request_id: 请求 ID。
        tenant_id: 租户。
        rejector: 拒绝人。
        reason: 理由。

    Returns:
        拒绝后请求。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.reject_revision_restore(
        request_id,
        tenant_id=tenant_id,
        rejector=rejector,
        reason=reason,
    )


async def fact_ledger_run_restore_approval_suite(
    *,
    tenant_id: str = "n24-restore-appr-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 审批式 Restore 加深套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。

    Returns:
        套件汇总。
    """
    return await run_restore_approval_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_restore_approval_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 审批式 Restore 门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_restore_approval_gate(suite)


async def fact_ledger_list_revision_action_bridges(
    *,
    tenant_id: str,
    entity_type: str = "",
    entity_id: str = "",
    limit: int = 100,
) -> list:
    """CoreFacade：列出 revision→ActionExecution 桥接（N24；非全量总线）。

    Args:
        tenant_id: 租户。
        entity_type: 可选实体类型。
        entity_id: 可选实体 ID。
        limit: 最大条数。

    Returns:
        桥接列表。
    """
    ledger = get_fact_ledger()
    await ledger.initialize()
    return await ledger.list_revision_action_bridges(
        tenant_id=tenant_id,
        entity_type=entity_type,
        entity_id=entity_id,
        limit=limit,
    )


async def fact_ledger_run_revision_action_bridge_suite(
    *,
    tenant_id: str = "n24-rev-action-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 Revision→Action 桥接套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。

    Returns:
        套件汇总。
    """
    return await run_revision_action_bridge_suite(
        tenant_id=tenant_id, domain_id=domain_id
    )


def evaluate_fact_revision_action_bridge_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 Revision→Action 桥接门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_revision_action_bridge_gate(suite)


async def list_fact_unified_audit_events(
    *,
    tenant_id: str,
    streams: str = "",
    package_id: str = "",
    action_id_prefix: str = "",
    entity_type: str = "",
    entity_id: str = "",
    domain_id: str = "",
    limit: int = 100,
) -> dict:
    """CoreFacade：N24 多源统一审计汇合视图（含 ActionStore/FactQuery；非 certified）。

    Args:
        tenant_id: 租户。
        streams: 逗号分隔流名；空则默认多流（含 fact_query_audit）。
        package_id: Package 流可选过滤。
        action_id_prefix: Action 流可选前缀。
        entity_type: revision 流可选实体类型。
        entity_id: revision 流可选实体 ID。
        domain_id: ActionStore 流可选域过滤。
        limit: 最大条数。

    Returns:
        汇合事件字典（certified 恒 false）。
    """
    stream_list = [p.strip() for p in (streams or "").split(",") if p.strip()] or None
    return await list_unified_audit_events(
        tenant_id=tenant_id,
        streams=stream_list,
        package_id=package_id,
        action_id_prefix=action_id_prefix,
        entity_type=entity_type,
        entity_id=entity_id,
        domain_id=domain_id,
        limit=limit,
        fact_ledger=get_fact_ledger(),
    )


async def run_fact_unified_audit_view_suite(
    *,
    tenant_id: str = "n24-unified-audit-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 统一审计视图套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。

    Returns:
        套件汇总。
    """
    return await run_unified_audit_view_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_unified_audit_view_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 统一审计视图门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_unified_audit_view_gate(suite)


def append_fact_unified_audit_event(
    *,
    tenant_id: str,
    event_id: str,
    stream: str,
    event_type: str,
    occurred_at: float = 0.0,
    actor: str = "",
    subject: str = "",
    refs: dict | None = None,
    payload: dict | None = None,
) -> dict:
    """CoreFacade：追加统一审计总线事件（幂等；非 ActionStore 合并）。

    Args:
        tenant_id: 租户。
        event_id: 事件主键。
        stream: 源流水线名。
        event_type: 事件类型。
        occurred_at: 发生时间。
        actor: 操作者。
        subject: 主体。
        refs: 引用。
        payload: 载荷。

    Returns:
        事件字典（certified 无关；幂等命中带 idempotent_hit）。
    """
    return append_unified_audit_event(
        tenant_id=tenant_id,
        event_id=event_id,
        stream=stream,
        event_type=event_type,
        occurred_at=occurred_at,
        actor=actor,
        subject=subject,
        refs=refs,
        payload=payload,
    )


def list_fact_unified_audit_bus_events(
    *,
    tenant_id: str,
    stream: str = "",
    event_type: str = "",
    limit: int = 100,
) -> list:
    """CoreFacade：列出统一审计总线事件（租户隔离）。

    Args:
        tenant_id: 租户。
        stream: 可选源流水线过滤。
        event_type: 可选事件类型。
        limit: 最大条数。

    Returns:
        事件列表。
    """
    return list_unified_audit_bus_events(
        tenant_id=tenant_id,
        stream=stream,
        event_type=event_type,
        limit=limit,
    )


async def materialize_fact_unified_audit_bus(
    *,
    tenant_id: str,
    streams: str = "",
    package_id: str = "",
    action_id_prefix: str = "",
    entity_type: str = "",
    entity_id: str = "",
    limit: int = 100,
) -> dict:
    """CoreFacade：将源流水汇合 materialize 进写总线。

    Args:
        tenant_id: 租户。
        streams: 逗号分隔源流水线；空则含 package/action/revision/action_store/fact_query_audit。
        package_id: Package 可选过滤。
        action_id_prefix: Action 可选前缀。
        entity_type: revision 可选实体类型。
        entity_id: revision 可选实体 ID。
        limit: 源侧上限。

    Returns:
        materialize 回执（certified 恒 false）。
    """
    stream_list = [p.strip() for p in (streams or "").split(",") if p.strip()] or None
    return await materialize_unified_audit_from_view(
        tenant_id=tenant_id,
        streams=stream_list,
        package_id=package_id,
        action_id_prefix=action_id_prefix,
        entity_type=entity_type,
        entity_id=entity_id,
        limit=limit,
        fact_ledger=get_fact_ledger(),
    )


async def run_fact_unified_audit_bus_suite(
    *,
    tenant_id: str = "n24-unified-audit-bus-tenant",
    domain_id: str = "",
) -> dict:
    """CoreFacade：N24 统一审计写总线套件（certified 恒 false）。

    Args:
        tenant_id: 写入租户。
        domain_id: 可选域。

    Returns:
        套件汇总。
    """
    return await run_unified_audit_bus_suite(tenant_id=tenant_id, domain_id=domain_id)


def evaluate_fact_unified_audit_bus_gate(suite: dict | None = None) -> dict:
    """CoreFacade：N24 统一审计写总线门槛门（certified 恒 false）。

    Args:
        suite: 套件回执。

    Returns:
        gate 结果。
    """
    return evaluate_unified_audit_bus_gate(suite)


async def fact_ledger_project_to_graph(
    *,
    tenant_id: str,
    domain_id: str,
    clear_projected: bool = False,
    rebuild_mode: str = "",
    rebuild_reason: str = "",
    exact_capable: bool = True,
) -> dict:
    """CoreFacade：Fact → GraphIndex 投影（可重建分类）。

    Args:
        tenant_id: 租户 ID。
        domain_id: 域 ID。
        clear_projected: 是否先清除既有投影实体。
        rebuild_mode: 可选三分类 mode；空则 exact。
        rebuild_reason: 分类理由。
        exact_capable: 是否可精确重放；False 时禁止标 exact。

    Returns:
        投影回执（含 rebuild_mode / rebuild_reason / rebuild_gate）。
    """
    return await project_facts_to_graph(
        tenant_id=tenant_id,
        domain_id=domain_id,
        clear_projected=clear_projected,
        rebuild_mode=rebuild_mode or None,
        rebuild_reason=rebuild_reason or "",
        exact_capable=exact_capable,
    )


def validate_fact_rebuild_receipt(receipt: dict) -> dict:
    """CoreFacade：校验重建分类回执（N05 门槛门；certified 恒 false）。

    Args:
        receipt: 投影/重建回执。

    Returns:
        gate 结果。
    """
    from core.apps.evaluation.fact_projector import (
        validate_rebuild_receipt as _gate,
    )

    return _gate(receipt or {})


async def fact_ledger_project_to_wiki(
    *,
    tenant_id: str,
    domain_id: str,
    clear_projected: bool = False,
    rebuild_mode: str = "",
    rebuild_reason: str = "",
    exact_capable: bool = True,
) -> dict:
    """CoreFacade：Fact → Wiki 派生页重建（N05 deepen；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 域。
        clear_projected: 是否先清除该域派生页。
        rebuild_mode: 可选三分类 mode。
        rebuild_reason: 分类理由。
        exact_capable: 是否可精确重放。
    """
    from core.apps.evaluation.wiki_rebuild import project_facts_to_wiki

    return await project_facts_to_wiki(
        tenant_id=tenant_id,
        domain_id=domain_id,
        clear_projected=clear_projected,
        rebuild_mode=rebuild_mode or None,
        rebuild_reason=rebuild_reason or "",
        exact_capable=exact_capable,
    )


def list_wiki_rebuild_pages(
    *,
    tenant_id: str,
    domain_id: str = "",
    limit: int = 200,
) -> list:
    """CoreFacade：列出 Wiki 重建派生页（租户前置）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        limit: 最大条数。
    """
    from core.apps.evaluation.wiki_rebuild import (
        list_wiki_rebuild_pages as _list,
    )

    return _list(tenant_id=tenant_id, domain_id=domain_id, limit=limit)


async def run_wiki_rebuild_suite() -> dict:
    """CoreFacade：N05 Wiki 有条件重建套件（certified 恒 false）。"""
    from core.apps.evaluation.wiki_rebuild import (
        run_wiki_rebuild_suite as _run,
    )

    return await _run()


def evaluate_wiki_rebuild_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N05 Wiki 重建门槛门（certified 恒 false）。

    Args:
        suite: ``run_wiki_rebuild_suite`` 回执。
    """
    from core.apps.evaluation.wiki_rebuild import (
        evaluate_wiki_rebuild_gate as _gate,
    )

    return _gate(suite)


async def project_facts_to_wiki_product(
    *,
    tenant_id: str,
    domain_id: str,
    clear_projected: bool = False,
    rebuild_mode: str = "",
    rebuild_reason: str = "",
    exact_capable: bool = True,
) -> dict:
    """CoreFacade：N05 产品面 Fact→Wiki + 有界 FTS sync（certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 域。
        clear_projected: 是否先清除该域派生页。
        rebuild_mode: 可选三分类 mode。
        rebuild_reason: 分类理由。
        exact_capable: 是否可精确重放。
    """
    from core.apps.evaluation.wiki_rebuild import (
        project_facts_to_wiki_product as _project,
    )

    return await _project(
        tenant_id=tenant_id,
        domain_id=domain_id,
        clear_projected=clear_projected,
        rebuild_mode=rebuild_mode or None,
        rebuild_reason=rebuild_reason or "",
        exact_capable=exact_capable,
    )


def list_wiki_rebuild_pages_product(
    *,
    tenant_id: str,
    domain_id: str = "",
    limit: int = 200,
) -> dict:
    """CoreFacade：N05 产品面列举 Wiki 重建派生页。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        limit: 最大条数。
    """
    from core.apps.evaluation.wiki_rebuild import (
        list_wiki_rebuild_pages_product as _list,
    )

    return _list(tenant_id=tenant_id, domain_id=domain_id, limit=limit)


def rebuild_wiki_fts_product() -> dict:
    """CoreFacade：N05 产品面有界 FTS 重建（非 wiki_engine_fts_full）。"""
    from core.apps.evaluation.wiki_rebuild import (
        rebuild_wiki_fts_product as _rebuild,
    )

    return _rebuild()


async def run_wiki_rebuild_product_suite() -> dict:
    """CoreFacade：N05 Wiki 重建产品面套件（certified 恒 false）。"""
    from core.apps.evaluation.wiki_rebuild import (
        run_wiki_rebuild_product_suite as _run,
    )

    return await _run()


def evaluate_wiki_rebuild_product_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N05 Wiki 重建产品面门槛门。

    Args:
        suite: ``run_wiki_rebuild_product_suite`` 回执。
    """
    from core.apps.evaluation.wiki_rebuild import (
        evaluate_wiki_rebuild_product_gate as _gate,
    )

    return _gate(suite)


def register_knowledge_gold_dataset(
    *,
    tenant_id: str,
    domain_id: str,
    version: str,
    cases: List[Dict[str, Any]],
    threshold: float = 0.8,
) -> dict:
    """CoreFacade：登记域级 gold 数据集（N10；accuracy/certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 域。
        version: 数据集版本。
        cases: Exact-match 用例。
        threshold: 通过率门槛。
    """
    from core.apps.evaluation.knowledge_gold_eval import (
        register_gold_dataset,
    )

    return register_gold_dataset(
        tenant_id=tenant_id,
        domain_id=domain_id,
        version=version,
        cases=cases,
        threshold=threshold,
    )


async def run_knowledge_gold_eval_pipeline(
    *,
    tenant_id: str,
    domain_ids: Optional[List[str]] = None,
    judge_mode: str = "exact",
) -> dict:
    """CoreFacade：跨域 gold 评测流水线（N10；accuracy/certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_ids: 可选域列表；默认 DomainRouter。
        judge_mode: ``exact`` 或 ``llm``（residual opt-in；无准确率宣称）。
    """
    from core.apps.evaluation.knowledge_gold_eval import (
        run_knowledge_gold_eval_pipeline as _run,
    )

    return await _run(
        tenant_id=tenant_id, domain_ids=domain_ids, judge_mode=judge_mode
    )


async def llm_judge_object_equiv(
    *,
    expected: str,
    actual: str,
    subject: str = "",
    predicate: str = "",
) -> dict:
    """CoreFacade：N10 residual 有界 LLM object 等价判定（certified 恒 false）。

    Args:
        expected: gold 期望 object。
        actual: 实际 object。
        subject: 可选 subject。
        predicate: 可选 predicate。
    """
    from core.apps.evaluation.knowledge_gold_eval import (
        llm_judge_object_equiv as _judge,
    )

    return await _judge(
        expected=expected,
        actual=actual,
        subject=subject,
        predicate=predicate,
    )


async def llm_judge_object_equiv_product(
    *,
    expected: str,
    actual: str,
    subject: str = "",
    predicate: str = "",
) -> dict:
    """CoreFacade：N10 产品面 LLM object 等价（默认可用；certified 恒 false）。

    Args:
        expected: gold 期望 object。
        actual: 实际 object。
        subject: 可选 subject。
        predicate: 可选 predicate。
    """
    from core.apps.evaluation.knowledge_gold_eval import (
        llm_judge_object_equiv_product as _judge,
    )

    return await _judge(
        expected=expected,
        actual=actual,
        subject=subject,
        predicate=predicate,
    )


async def run_llm_judge_product_suite() -> dict:
    """CoreFacade：N10 产品面 LLM judge 套件。"""
    from core.apps.evaluation.knowledge_gold_eval import (
        run_llm_judge_product_suite as _run,
    )

    return await _run()


def evaluate_llm_judge_product_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N10 产品面 LLM judge 门槛门。

    Args:
        suite: ``run_llm_judge_product_suite`` 回执。
    """
    from core.apps.evaluation.knowledge_gold_eval import (
        evaluate_llm_judge_product_gate as _gate,
    )

    return _gate(suite)


async def run_knowledge_gold_eval_suite() -> dict:
    """CoreFacade：N10 gold 评测套件（certified/accuracy 恒 false）。"""
    from core.apps.evaluation.knowledge_gold_eval import (
        run_knowledge_gold_eval_suite as _run,
    )

    return await _run()


def evaluate_knowledge_gold_eval_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N10 gold 评测门槛门（certified/accuracy 恒 false）。

    Args:
        suite: ``run_knowledge_gold_eval_suite`` 回执。
    """
    from core.apps.evaluation.knowledge_gold_eval import (
        evaluate_knowledge_gold_eval_gate as _gate,
    )

    return _gate(suite)


def validate_record_semantics(
    *,
    kind: str,
    data: Dict[str, Any],
) -> dict:
    """CoreFacade：单条记录级语义校验（N17；certified 恒 false）。

    Args:
        kind: 记录类型。
        data: 记录载荷。
    """
    from core.apps.evaluation.record_semantics import validate_record

    return validate_record(kind, data)


def validate_record_transition(
    *,
    machine: str,
    from_state: str,
    to_state: str,
) -> dict:
    """CoreFacade：状态机单步转换校验（N17；certified 恒 false）。

    Args:
        machine: 状态机名。
        from_state: 源状态。
        to_state: 目标状态。
    """
    from core.apps.evaluation.record_semantics import validate_transition

    return validate_transition(machine, from_state, to_state)


async def scan_record_semantics_facts(
    *,
    tenant_id: str,
    domain_id: Optional[str] = None,
    collection_id: Optional[str] = None,
    limit: int = 100,
) -> dict:
    """CoreFacade：扫描 FactLedger 记录级语义违规（N17；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        collection_id: 可选集合。
        limit: 扫描上限。
    """
    from core.apps.evaluation.record_semantics import scan_ledger_facts

    return await scan_ledger_facts(
        tenant_id=tenant_id,
        domain_id=domain_id,
        collection_id=collection_id,
        limit=limit,
    )


async def run_record_semantics_suite() -> dict:
    """CoreFacade：N17 记录级语义套件（certified 恒 false）。"""
    from core.apps.evaluation.record_semantics import (
        run_record_semantics_suite as _run,
    )

    return await _run()


def evaluate_record_semantics_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N17 记录级语义门槛门（certified 恒 false）。

    Args:
        suite: ``run_record_semantics_suite`` 回执。
    """
    from core.apps.evaluation.record_semantics import (
        evaluate_record_semantics_gate as _gate,
    )

    return _gate(suite)


def load_deployed_rbac_policy(
    *,
    policy_json: Optional[str] = None,
    policy_path: Optional[str] = None,
) -> dict:
    """CoreFacade：加载部署侧 RBAC 策略（N18；禁 reference_policy）。

    Args:
        policy_json: 可选 JSON。
        policy_path: 可选路径。
    """
    from core.apps.evaluation.deployed_rbac_policy import (
        load_deployed_policy,
    )

    return load_deployed_policy(policy_json=policy_json, policy_path=policy_path)


def evaluate_deployed_rbac_permission(
    *,
    role: str,
    action: str,
    actor_tenant: str,
    target_tenant: str,
    policy_json: Optional[str] = None,
) -> dict:
    """CoreFacade：部署侧权限评估（N18；certified 恒 false）。

    Args:
        role: 角色。
        action: 动作。
        actor_tenant: 调用方租户。
        target_tenant: 目标租户。
        policy_json: 可选策略 JSON。
    """
    from core.apps.evaluation.deployed_rbac_policy import (
        evaluate_permission,
        load_deployed_policy,
    )

    pol = load_deployed_policy(policy_json=policy_json) if policy_json else None
    return evaluate_permission(
        role=role,
        action=action,
        actor_tenant=actor_tenant,
        target_tenant=target_tenant,
        policy=pol,
    )


def run_deployed_rbac_suite() -> dict:
    """CoreFacade：N18 部署侧 RBAC 套件（certified 恒 false）。"""
    from core.apps.evaluation.deployed_rbac_policy import (
        run_deployed_rbac_suite as _run,
    )

    return _run()


def evaluate_deployed_rbac_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N18 部署侧 RBAC 门槛门（certified 恒 false）。

    Args:
        suite: ``run_deployed_rbac_suite`` 回执。
    """
    from core.apps.evaluation.deployed_rbac_policy import (
        evaluate_deployed_rbac_gate as _gate,
    )

    return _gate(suite)


def record_fact_query_audit_snapshot(
    *,
    tenant_id: str,
    kind: str,
    subject_ref: str,
    before_snapshot: Optional[Dict[str, Any]] = None,
    after_snapshot: Optional[Dict[str, Any]] = None,
    runtime_authority: str = "fact_ledger",
    meta: Optional[Dict[str, Any]] = None,
) -> dict:
    """CoreFacade：写入 Fact/Query 统一审计快照（N19；certified 恒 false）。

    Args:
        tenant_id: 租户。
        kind: fact/query。
        subject_ref: 主体引用。
        before_snapshot: 前快照。
        after_snapshot: 后快照。
        runtime_authority: 运行时权威。
        meta: 可选元数据。
    """
    from core.apps.evaluation.fact_query_audit import (
        record_audit_snapshot,
    )

    return record_audit_snapshot(
        tenant_id=tenant_id,
        kind=kind,
        subject_ref=subject_ref,
        before_snapshot=before_snapshot,
        after_snapshot=after_snapshot,
        runtime_authority=runtime_authority,
        meta=meta,
    )


def list_fact_query_audit_snapshots(
    *,
    tenant_id: str,
    kind: Optional[str] = None,
    limit: int = 50,
) -> dict:
    """CoreFacade：列出 Fact/Query 统一审计快照（N19；certified 恒 false）。

    Args:
        tenant_id: 租户。
        kind: 可选 fact/query。
        limit: 上限。
    """
    from core.apps.evaluation.fact_query_audit import (
        list_audit_snapshots,
    )

    return list_audit_snapshots(tenant_id=tenant_id, kind=kind, limit=limit)


def run_fact_query_audit_suite() -> dict:
    """CoreFacade：N19 Fact/Query 统一审计套件（certified 恒 false）。"""
    from core.apps.evaluation.fact_query_audit import (
        run_fact_query_audit_suite as _run,
    )

    return _run()


def evaluate_fact_query_audit_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N19 Fact/Query 统一审计门槛门（certified 恒 false）。

    Args:
        suite: ``run_fact_query_audit_suite`` 回执。
    """
    from core.apps.evaluation.fact_query_audit import (
        evaluate_fact_query_audit_gate as _gate,
    )

    return _gate(suite)


def evaluate_knowledge_constraint_stack(
    *,
    risk_level: str = "medium",
    required_permissions: Optional[List[str]] = None,
    actor_permissions: Optional[List[str]] = None,
    soft_constraints: Optional[List[Dict[str, Any]]] = None,
    require_audit: bool = True,
    l1_present: bool = True,
) -> dict:
    """CoreFacade：知识面 L1/L2/L3 约束栈（N20；certified 恒 false）。

    Args:
        risk_level: 风险等级。
        required_permissions: L1 所需权限。
        actor_permissions: 调用方权限。
        soft_constraints: L2 软约束。
        require_audit: 是否要求 L3 审计。
        l1_present: 是否声明 L1 门。
    """
    from core.apps.evaluation.constraint_layers import (
        evaluate_constraint_stack,
    )

    return evaluate_constraint_stack(
        risk_level=risk_level,
        required_permissions=required_permissions,
        actor_permissions=actor_permissions,
        soft_constraints=soft_constraints,
        require_audit=require_audit,
        l1_present=l1_present,
    )


def run_constraint_layers_suite() -> dict:
    """CoreFacade：N20 约束分层套件（certified 恒 false）。"""
    from core.apps.evaluation.constraint_layers import (
        run_constraint_layers_suite as _run,
    )

    return _run()


def evaluate_constraint_layers_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N20 约束分层门槛门（certified 恒 false）。

    Args:
        suite: ``run_constraint_layers_suite`` 回执。
    """
    from core.apps.evaluation.constraint_layers import (
        evaluate_constraint_layers_gate as _gate,
    )

    return _gate(suite)


def validate_query_abstain_citations(
    *,
    response: Dict[str, Any],
    require_citations_on_hit: bool = True,
) -> dict:
    """CoreFacade：校验查询 abstain+citations（N21；certified 恒 false）。

    Args:
        response: 查询响应。
        require_citations_on_hit: 命中是否要求 citations。
    """
    from core.apps.evaluation.query_abstain_citations import (
        validate_abstain_citations,
    )

    return validate_abstain_citations(
        response,
        require_citations_on_hit=require_citations_on_hit,
    )


def enforce_query_abstain_citations(
    *,
    response: Dict[str, Any],
    require_citations_on_hit: bool = True,
) -> dict:
    """CoreFacade：归一化查询 abstain+citations（N21；certified 恒 false）。

    Args:
        response: 查询响应。
        require_citations_on_hit: 命中是否要求 citations。
    """
    from core.apps.evaluation.query_abstain_citations import (
        enforce_abstain_citations,
    )

    return enforce_abstain_citations(
        response,
        require_citations_on_hit=require_citations_on_hit,
    )


async def run_query_abstain_citations_suite() -> dict:
    """CoreFacade：N21 abstain+citations 套件（certified 恒 false）。"""
    from core.apps.evaluation.query_abstain_citations import (
        run_query_abstain_citations_suite as _run,
    )

    return await _run()


def evaluate_query_abstain_citations_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N21 abstain+citations 门槛门（certified 恒 false）。

    Args:
        suite: ``run_query_abstain_citations_suite`` 回执。
    """
    from core.apps.evaluation.query_abstain_citations import (
        evaluate_query_abstain_citations_gate as _gate,
    )

    return _gate(suite)


def pack_retrieve_hits_as_query_response(
    hits: Optional[List[Dict[str, Any]]] = None,
    *,
    channel: str = "retrieve",
    query: str = "",
) -> dict:
    """CoreFacade：Wiki/KB 命中打包为查询形响应（N21；certified 恒 false）。

    Args:
        hits: 命中列表。
        channel: ``wiki`` / ``kb``。
        query: 原始查询。
    """
    from core.apps.evaluation.query_abstain_citations import (
        pack_retrieve_hits_as_query_response as _pack,
    )

    return _pack(hits, channel=channel, query=query)


def query_wiki_with_abstain(
    query: str,
    *,
    tenant_id: str = "",
    collection_ids: Optional[List[str]] = None,
    top_k: int = 8,
    require_citations_on_hit: bool = True,
) -> dict:
    """CoreFacade：Wiki 查询形 + abstain 强制（N21；certified 恒 false）。

    Args:
        query: 查询。
        tenant_id: 租户。
        collection_ids: Wiki collections。
        top_k: 召回上限。
        require_citations_on_hit: 无引用则 abstain。
    """
    from core.apps.evaluation.query_abstain_citations import (
        query_wiki_with_abstain as _q,
    )

    return _q(
        query,
        tenant_id=tenant_id,
        collection_ids=collection_ids,
        top_k=top_k,
        require_citations_on_hit=require_citations_on_hit,
    )


def query_kb_with_abstain(
    query: str,
    *,
    tenant_id: str = "",
    doc_ids: Optional[List[str]] = None,
    collection_id: str = "",
    top_k: int = 8,
    require_citations_on_hit: bool = True,
) -> dict:
    """CoreFacade：KB 查询形 + abstain 强制（N21；certified 恒 false）。

    Args:
        query: 查询。
        tenant_id: 租户。
        doc_ids: 可选文档过滤。
        collection_id: collection。
        top_k: 召回上限。
        require_citations_on_hit: 无引用则 abstain。
    """
    from core.apps.evaluation.query_abstain_citations import (
        query_kb_with_abstain as _q,
    )

    return _q(
        query,
        tenant_id=tenant_id,
        doc_ids=doc_ids,
        collection_id=collection_id,
        top_k=top_k,
        require_citations_on_hit=require_citations_on_hit,
    )


def enforce_materials_chat_output(
    *,
    output: Dict[str, Any],
    require_citations_on_hit: bool = True,
) -> dict:
    """CoreFacade：MaterialsChat RAG 出口 abstain 强制（N21；certified 恒 false）。

    Args:
        output: Agent 输出。
        require_citations_on_hit: 无引用则 abstain。
    """
    from core.apps.evaluation.query_abstain_citations import (
        enforce_materials_chat_output as _e,
    )

    return _e(output, require_citations_on_hit=require_citations_on_hit)


def enforce_materials_chat_shortcut_output(
    *,
    output: Dict[str, Any],
) -> dict:
    """CoreFacade：MaterialsChat 非 RAG 捷径出口强制（N21；certified 恒 false）。

    Args:
        output: trivial_bypass 输出。
    """
    from core.apps.evaluation.query_abstain_citations import (
        enforce_materials_chat_shortcut_output as _e,
    )

    return _e(output)


def is_materials_trivial_bypass(*, output: Dict[str, Any]) -> bool:
    """CoreFacade：判定 MaterialsChat 是否 trivial 捷径（N21）。

    Args:
        output: Agent 输出。
    """
    from core.apps.evaluation.query_abstain_citations import (
        is_materials_trivial_bypass as _i,
    )

    return _i(output)


def enforce_materials_chat_cache_hit_output(
    *,
    output: Dict[str, Any],
    require_citations_on_hit: bool = True,
) -> dict:
    """CoreFacade：MaterialsChat cache_hit 出口强制（N21；certified 恒 false）。

    Args:
        output: cache_hit 输出。
        require_citations_on_hit: 无引用则 abstain。
    """
    from core.apps.evaluation.query_abstain_citations import (
        enforce_materials_chat_cache_hit_output as _e,
    )

    return _e(output, require_citations_on_hit=require_citations_on_hit)


def is_materials_cache_hit(*, output: Dict[str, Any]) -> bool:
    """CoreFacade：判定 MaterialsChat 是否 cache_hit（N21）。

    Args:
        output: Agent 输出。
    """
    from core.apps.evaluation.query_abstain_citations import (
        is_materials_cache_hit as _i,
    )

    return _i(output)


def attach_graphrag_n21_envelope(
    *,
    result: Dict[str, Any],
    query: str = "",
    require_citations_on_hit: bool = True,
    tenant_id: str = "",
) -> dict:
    """CoreFacade：GraphRAG 附加 n21_query；租户非空时挂 gateway_f1。

    Args:
        result: GraphRAG retrieve 回执。
        query: 原始查询。
        require_citations_on_hit: 无引用则 abstain。
        tenant_id: 非空时附加 N06 ``gateway_f1``。
    """
    from core.apps.evaluation.query_abstain_citations import (
        attach_graphrag_n21_envelope as _a,
    )

    return _a(
        result,
        query=query,
        require_citations_on_hit=require_citations_on_hit,
        tenant_id=tenant_id,
    )


def attach_list_retrieve_n21_envelope(
    *,
    hits: Any,
    channel: str,
    query: str = "",
    require_citations_on_hit: bool = True,
    tenant_id: str = "",
) -> dict:
    """CoreFacade：Wiki/KB list 命中挂 n21_query（N21；不改 list 主结构）。

    Args:
        hits: list 命中或含 results 的上下文 dict。
        channel: wiki / kb / wiki_context。
        query: 原始查询。
        require_citations_on_hit: 无引用则 abstain。
        tenant_id: 非空时透传 N19 Wiki/KB 热路径审计。
    """
    from core.apps.evaluation.query_abstain_citations import (
        attach_list_retrieve_n21_envelope as _a,
    )

    return _a(
        hits,
        channel=channel,
        query=query,
        require_citations_on_hit=require_citations_on_hit,
        tenant_id=tenant_id,
    )


async def reconcile_raw_fact_index_chain(
    *,
    tenant_id: str,
    domain_id: Optional[str] = None,
    collection_id: Optional[str] = None,
    index_fact_ids: Optional[List[str]] = None,
    extra_raw_ids: Optional[List[str]] = None,
    limit: int = 500,
) -> dict:
    """CoreFacade：Raw↔Fact↔Index 对账（N14；certified 恒 false）。

    Args:
        tenant_id: 租户。
        domain_id: 可选域。
        collection_id: 可选集合。
        index_fact_ids: Index 层 fact_id。
        extra_raw_ids: 额外 Raw source_id。
        limit: 扫描上限。
    """
    from core.apps.evaluation.raw_fact_index_reconcile import (
        reconcile_raw_fact_index,
    )

    return await reconcile_raw_fact_index(
        tenant_id=tenant_id,
        domain_id=domain_id,
        collection_id=collection_id,
        index_fact_ids=index_fact_ids,
        extra_raw_ids=extra_raw_ids,
        limit=limit,
    )


async def run_raw_fact_index_reconcile_suite() -> dict:
    """CoreFacade：N14 Raw↔Fact↔Index 对账套件（certified 恒 false）。"""
    from core.apps.evaluation.raw_fact_index_reconcile import (
        run_raw_fact_index_reconcile_suite as _run,
    )

    return await _run()


def evaluate_raw_fact_index_reconcile_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N14 Raw↔Fact↔Index 对账门槛门（certified 恒 false）。

    Args:
        suite: ``run_raw_fact_index_reconcile_suite`` 回执。
    """
    from core.apps.evaluation.raw_fact_index_reconcile import (
        evaluate_raw_fact_index_reconcile_gate as _gate,
    )

    return _gate(suite)


def evaluate_lv4_false_positive(
    *,
    action_id: str,
    total: int,
    false_positives: int,
    rollback_action_id: Optional[str] = None,
    fp_rate_max: float = 0.005,
    min_samples: Optional[int] = None,
) -> dict:
    """CoreFacade：Lv4 误报门评估（N08；certified 恒 false）。

    Args:
        action_id: 动作 id。
        total: 历史执行条数。
        false_positives: 误报条数。
        rollback_action_id: 回滚动作。
        fp_rate_max: 误报率上限。
        min_samples: 最小样本。
    """
    from core.apps.evaluation.lv4_false_positive_gate import (
        evaluate_lv4_fp_gate,
    )

    return evaluate_lv4_fp_gate(
        action_id=action_id,
        total=total,
        false_positives=false_positives,
        rollback_action_id=rollback_action_id,
        fp_rate_max=fp_rate_max,
        min_samples=min_samples,
    )


def run_lv4_false_positive_gate_suite() -> dict:
    """CoreFacade：N08 Lv4 误报门套件（certified 恒 false）。"""
    from core.apps.evaluation.lv4_false_positive_gate import (
        run_lv4_false_positive_gate_suite as _run,
    )

    return _run()


def evaluate_lv4_false_positive_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N08 Lv4 误报门门槛门（certified 恒 false）。

    Args:
        suite: ``run_lv4_false_positive_gate_suite`` 回执。
    """
    from core.apps.evaluation.lv4_false_positive_gate import (
        evaluate_lv4_false_positive_gate as _gate,
    )

    return _gate(suite)


def evaluate_bounded_lv4_auto_close(
    *,
    action_id: str,
    total: int,
    false_positives: int,
    rollback_action_id: str = "",
    risk_level: str = "low",
    action_level: str = "lv4_auto_close",
    fp_rate_max: float = 0.005,
    min_samples: Optional[int] = None,
) -> dict:
    """CoreFacade：N08 有界 Lv4 auto-close 评估（非全量；certified 恒 false）。

    Args:
        action_id: 动作 id。
        total: 历史执行条数。
        false_positives: 误报条数。
        rollback_action_id: 回滚动作。
        risk_level: 风险（有界仅 low）。
        action_level: 阶梯（须 lv4_auto_close）。
        fp_rate_max: 误报率上限。
        min_samples: 最小样本。
    """
    from core.apps.evaluation.lv4_bounded_auto_close import (
        evaluate_bounded_lv4_auto_close as _eval,
    )

    return _eval(
        action_id=action_id,
        total=total,
        false_positives=false_positives,
        rollback_action_id=rollback_action_id,
        risk_level=risk_level,
        action_level=action_level,
        fp_rate_max=fp_rate_max,
        min_samples=min_samples,
    )


def run_bounded_lv4_auto_close_suite() -> dict:
    """CoreFacade：N08 有界 Lv4 auto-close 套件（certified 恒 false）。"""
    from core.apps.evaluation.lv4_bounded_auto_close import (
        run_bounded_lv4_auto_close_suite as _run,
    )

    return _run()


def evaluate_bounded_lv4_auto_close_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N08 有界 Lv4 auto-close 门槛门（certified 恒 false）。

    Args:
        suite: ``run_bounded_lv4_auto_close_suite`` 回执。
    """
    from core.apps.evaluation.lv4_bounded_auto_close import (
        evaluate_bounded_lv4_auto_close_gate as _gate,
    )

    return _gate(suite)


def evaluate_bounded_lv4_auto_close_product(
    *,
    action_id: str,
    total: int,
    false_positives: int,
    rollback_action_id: str = "",
    risk_level: str = "low",
    action_level: str = "lv4_auto_close",
    fp_rate_max: float = 0.005,
    min_samples: Optional[int] = None,
    approval_attested: bool = False,
    kill_switch_clear: bool = False,
) -> dict:
    """CoreFacade：N08 有界 Lv4 auto-close 产品面（low|medium+审批；非全量）。

    Args:
        action_id: 动作 id。
        total: 历史执行条数。
        false_positives: 误报条数。
        rollback_action_id: 回滚动作。
        risk_level: ``low`` 或 ``medium``（high 拒绝）。
        action_level: 阶梯（须 lv4_auto_close）。
        fp_rate_max: 误报率上限。
        min_samples: 最小样本。
        approval_attested: medium 须 True。
        kill_switch_clear: medium 须 True。
    """
    from core.apps.evaluation.lv4_bounded_auto_close import (
        evaluate_bounded_lv4_auto_close_product as _eval,
    )

    return _eval(
        action_id=action_id,
        total=total,
        false_positives=false_positives,
        rollback_action_id=rollback_action_id,
        risk_level=risk_level,
        action_level=action_level,
        fp_rate_max=fp_rate_max,
        min_samples=min_samples,
        approval_attested=approval_attested,
        kill_switch_clear=kill_switch_clear,
    )


def run_bounded_lv4_auto_close_product_suite() -> dict:
    """CoreFacade：N08 有界 Lv4 auto-close 产品面套件。"""
    from core.apps.evaluation.lv4_bounded_auto_close import (
        run_bounded_lv4_auto_close_product_suite as _run,
    )

    return _run()


def evaluate_bounded_lv4_auto_close_product_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：N08 有界 Lv4 auto-close 产品面门槛门。

    Args:
        suite: ``run_bounded_lv4_auto_close_product_suite`` 回执。
    """
    from core.apps.evaluation.lv4_bounded_auto_close import (
        evaluate_bounded_lv4_auto_close_product_gate as _gate,
    )

    return _gate(suite)


# ── 受控演化计算 G0 底座（design-target Phase 0；非 E2/非生产自进化）──


def register_evo_genome(genome: dict, *, persist: bool = True) -> dict:
    """CoreFacade：登记可进化 genome（G0；不写生产配置）。

    Args:
        genome: genome 契约字典。
        persist: 是否落盘到 AIPLAT_HOME。
    """
    from core.harness.evo_compute.genome_registry import register_genome as _reg

    return _reg(genome, persist=persist)


def get_evo_genome(genome_id: str) -> dict:
    """CoreFacade：读取已登记 genome。

    Args:
        genome_id: genome id。
    """
    from core.harness.evo_compute.genome_registry import get_genome as _get

    return _get(genome_id)


def list_evo_genomes() -> dict:
    """CoreFacade：列出已登记 genome。"""
    from core.harness.evo_compute.genome_registry import list_genomes as _list

    return _list()


def rank_evo_candidates(
    candidates: list,
    *,
    ranking_profile: Optional[dict] = None,
    seed: int = 0,
) -> dict:
    """CoreFacade：Pareto→ranked（架构 §4.3.1）。

    Args:
        candidates: 候选列表（含 fitness）。
        ranking_profile: 预注册排名配置。
        seed: 可复现种子。
    """
    from core.harness.evo_compute.fitness import rank_candidates as _rank

    return _rank(candidates, ranking_profile=ranking_profile, seed=seed)


def advance_evo_candidate_status(
    *,
    candidate_id: str,
    from_status: str,
    to_status: str,
    actor: str,
    evidence_ref: str = "",
    version: str = "1",
) -> dict:
    """CoreFacade：推进候选状态（含 HUMAN_GATE；禁 evaluated）。

    Args:
        candidate_id: 候选 id。
        from_status: 当前状态。
        to_status: 目标状态。
        actor: 操作者。
        evidence_ref: 证据引用。
        version: 版本。
    """
    from core.harness.evo_compute.status import advance_candidate_status as _adv

    return _adv(
        candidate_id=candidate_id,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        evidence_ref=evidence_ref,
        version=version,
    )


def evaluate_evo_candidate_offline(
    *,
    genome_id: str,
    candidate_id: str = "",
    genes: Optional[dict] = None,
    fitness: Optional[dict] = None,
    actor: str = "system_sandbox",
    seed: int = 0,
    ranking_profile: Optional[dict] = None,
    persist_evidence: bool = True,
) -> dict:
    """CoreFacade：离线沙箱评估一个候选（预计算指标；无生产写）。

    Args:
        genome_id: 已登记 genome。
        candidate_id: 候选 id。
        genes: 基因。
        fitness: 预计算适应度。
        actor: 评估 actor。
        seed: 种子。
        ranking_profile: 排名配置。
        persist_evidence: 是否落盘证据。
    """
    from core.harness.evo_compute.sandbox import evaluate_candidate_offline as _eval

    return _eval(
        genome_id=genome_id,
        candidate_id=candidate_id,
        genes=genes,
        fitness=fitness,
        actor=actor,
        seed=seed,
        ranking_profile=ranking_profile,
        persist_evidence=persist_evidence,
    )


def measure_closed_loop_baseline(
    *,
    measured: Optional[dict] = None,
    owner: str = "",
    persist: bool = True,
    as_of: Optional[str] = None,
) -> dict:
    """CoreFacade：闭环成熟度 KPI 基线落盘（工作假设 ≠ 已测）。

    Args:
        measured: 可选实测 KPI。
        owner: 基线 owner。
        persist: 是否落盘。
        as_of: 日期标记。
    """
    from core.apps.evaluation.evo_compute_baseline import measure_closed_loop_baseline as _m

    return _m(measured=measured, owner=owner, persist=persist, as_of=as_of)


def run_evo_compute_g0_suite() -> dict:
    """CoreFacade：演化计算 G0 最小套件。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g0_suite as _run

    return _run()


def evaluate_evo_compute_g0_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：演化计算 G0 门槛门（phase0_complete/e2 恒 false）。

    Args:
        suite: ``run_evo_compute_g0_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g0_gate as _gate

    return _gate(suite)


def register_evo_pilot_genomes(*, persist: bool = True) -> dict:
    """CoreFacade：登记三试点 genome（§9；不写生产）。

    Args:
        persist: 是否落盘。
    """
    from core.harness.evo_compute.pilots import register_pilot_genomes as _reg

    return _reg(persist=persist)


def get_evo_budget_policy() -> dict:
    """CoreFacade：读取演化预算策略（默认未批准）。"""
    from core.harness.evo_compute.budget import get_budget_policy as _get

    return _get()


def set_evo_budget_policy(policy: Optional[dict] = None, *, persist: bool = True) -> dict:
    """CoreFacade：设定预算上限（不自动批准）。

    Args:
        policy: 覆盖字段。
        persist: 是否落盘。
    """
    from core.harness.evo_compute.budget import set_budget_policy as _set

    return _set(policy or {}, persist=persist)


def check_evo_budget(usage: Optional[dict] = None) -> dict:
    """CoreFacade：对照硬上限检查用量。

    Args:
        usage: 当前用量字典。
    """
    from core.harness.evo_compute.budget import check_budget as _chk

    return _chk(usage)


def approve_evo_budget(
    *,
    actor: str,
    evidence_ref: str = "",
    persist: bool = True,
) -> dict:
    """CoreFacade：人工批准预算上限。

    Args:
        actor: 批准人。
        evidence_ref: 证据引用。
        persist: 是否落盘。
    """
    from core.harness.evo_compute.budget import approve_budget as _appr

    return _appr(actor=actor, evidence_ref=evidence_ref, persist=persist)


def get_evo_safety_boundary() -> dict:
    """CoreFacade：读取安全边界（默认未签字）。"""
    from core.harness.evo_compute.safety import get_safety_boundary as _get

    return _get()


def sign_evo_safety_boundary(
    *,
    actor: str,
    evidence_ref: str = "",
    persist: bool = True,
) -> dict:
    """CoreFacade：安全/SRE 签字。

    Args:
        actor: 签字人。
        evidence_ref: 证据引用。
        persist: 是否落盘。
    """
    from core.harness.evo_compute.safety import sign_safety_boundary as _sign

    return _sign(actor=actor, evidence_ref=evidence_ref, persist=persist)


def replay_evo_candidate_offline(
    *,
    genome_id: str,
    genes: Optional[dict] = None,
    fixture: Optional[dict] = None,
    use_partition: str = "validate",
    candidate_id: str = "",
    seed: int = 0,
    persist_evidence: bool = True,
) -> dict:
    """CoreFacade：夹具离线回放 → 沙箱评估。

    Args:
        genome_id: 已登记 genome。
        genes: 基因。
        fixture: 回放夹具。
        use_partition: 聚合分区。
        candidate_id: 候选 id。
        seed: 种子。
        persist_evidence: 是否落盘证据。
    """
    from core.harness.evo_compute.replay import replay_candidate_offline as _rep

    return _rep(
        genome_id=genome_id,
        genes=genes,
        fixture=fixture,
        use_partition=use_partition,
        candidate_id=candidate_id,
        seed=seed,
        persist_evidence=persist_evidence,
    )


def evaluate_evo_g0_exit_readiness(
    *,
    replay_ok: Optional[bool] = None,
    baseline_ok: bool = True,
) -> dict:
    """CoreFacade：G0 出口就绪（缺签字则 phase0_complete=false）。

    Args:
        replay_ok: 是否已有回放证据。
        baseline_ok: 基线能力是否可用。
    """
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g0_exit_readiness as _r

    return _r(replay_ok=replay_ok, baseline_ok=baseline_ok)


def run_evo_compute_g0_slice2_suite() -> dict:
    """CoreFacade：G0 slice-2 套件（三试点/预算/安全/回放；phase0_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g0_slice2_suite as _run

    return _run()


def run_evo_de_es_offline(
    *,
    genome_id: str,
    algorithm: str = "de",
    population_size: int = 8,
    generations: int = 5,
    seed: int = 42,
    F: float = 0.5,
    CR: float = 0.7,
    sigma: float = 0.08,
    ranking_profile: Optional[dict] = None,
    experiment_id: str = "",
    budget_ref: str = "",
    allow_unmanaged_search: bool = False,
) -> dict:
    """CoreFacade：离线 DE/ES 种群循环（不写生产）。

    Args:
        genome_id: 已登记 genome。
        algorithm: ``de`` 或 ``es``。
        population_size: 种群大小。
        generations: 代数。
        seed: 可复现种子。
        F: DE 缩放因子。
        CR: DE 交叉概率。
        sigma: ES 噪声。
        ranking_profile: 排名配置。
        experiment_id: 实验绑定（EV16）；受管搜索时 MUST。
        budget_ref: 预算引用。
        allow_unmanaged_search: Facade 默认 False（Neg-UM）；套件请直接调 harness 或显式 True。
    """
    from core.harness.evo_compute.orchestrator import run_de_es_offline as _run

    return _run(
        genome_id=genome_id,
        algorithm=algorithm,
        population_size=population_size,
        generations=generations,
        seed=seed,
        F=F,
        CR=CR,
        sigma=sigma,
        ranking_profile=ranking_profile,
        experiment_id=experiment_id,
        budget_ref=budget_ref,
        allow_unmanaged_search=allow_unmanaged_search,
    )


def compare_evo_holdout(
    *,
    genome_id: str,
    baseline_genes: dict,
    challenger_genes: dict,
    n_batches: int = 2,
    alpha: float = 0.05,
    min_effect: float = 0.02,
    seed: int = 0,
    holdout_partition: Optional[dict] = None,
    allow_surrogate_fallback: bool = True,
) -> dict:
    """CoreFacade：holdout 确认对比（§10.2.1；优先版本化分区）。

    Args:
        genome_id: genome。
        baseline_genes: 基线基因。
        challenger_genes: 挑战者基因。
        n_batches: 代理路径 batch 数。
        alpha: 显著性水平。
        min_effect: 最小效应量。
        seed: 代理路径种子。
        holdout_partition: 可选已加载分区。
        allow_surrogate_fallback: 无分区时是否回退代理。
    """
    from core.apps.evaluation.evo_compute_holdout import compare_holdout as _cmp

    return _cmp(
        genome_id=genome_id,
        baseline_genes=baseline_genes,
        challenger_genes=challenger_genes,
        n_batches=n_batches,
        alpha=alpha,
        min_effect=min_effect,
        seed=seed,
        holdout_partition=holdout_partition,
        allow_surrogate_fallback=allow_surrogate_fallback,
    )


def run_evo_human_gate_canary_rollback_drill(
    *,
    candidate_id: str,
    actor: str = "drill-operator",
    evidence_ref: str = "g1-drill",
) -> dict:
    """CoreFacade：Human Gate / Canary / 回滚状态机演练。

    Args:
        candidate_id: 候选 id。
        actor: 操作者。
        evidence_ref: 证据前缀。
    """
    from core.apps.evaluation.evo_compute_drill import run_human_gate_canary_rollback_drill as _drill

    return _drill(candidate_id=candidate_id, actor=actor, evidence_ref=evidence_ref)


def evaluate_evo_g1_exit_readiness(
    *,
    de_es_ok: bool = False,
    lineage_rate: float = 0.0,
    reproducible: bool = False,
    hard_constraint_ok: bool = False,
    holdout_significant: bool = False,
    drill_ok: bool = False,
) -> dict:
    """CoreFacade：G1 出口就绪（certified/e2 恒 false）。

    Args:
        de_es_ok: DE/ES 是否成功。
        lineage_rate: 血缘完整率。
        reproducible: 可复现。
        hard_constraint_ok: 硬约束零回归。
        holdout_significant: holdout 显著。
        drill_ok: 演练通过。
    """
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g1_exit_readiness as _r

    return _r(
        de_es_ok=de_es_ok,
        lineage_rate=lineage_rate,
        reproducible=reproducible,
        hard_constraint_ok=hard_constraint_ok,
        holdout_significant=holdout_significant,
        drill_ok=drill_ok,
    )


def run_evo_compute_g1_suite() -> dict:
    """CoreFacade：G1 最小套件（g1_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g1_suite as _run

    return _run()


def evaluate_evo_compute_g1_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G1 门槛门（g1_complete/certified/e2 恒 false）。

    Args:
        suite: ``run_evo_compute_g1_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g1_gate as _gate

    return _gate(suite)


def run_evo_pilot_de_es_battery(
    *,
    algorithms: Optional[list] = None,
    population_size: int = 6,
    generations: int = 2,
    seed: int = 42,
    register_pilots: bool = True,
    run_holdout: bool = True,
) -> dict:
    """CoreFacade：三试点 DE/ES 电池（汇总可复现/血缘/holdout）。

    Args:
        algorithms: 算法列表。
        population_size: 种群大小。
        generations: 代数。
        seed: 种子。
        register_pilots: 是否登记试点。
        run_holdout: 是否跑 holdout 确认。
    """
    from core.apps.evaluation.evo_compute_battery import run_pilot_de_es_battery as _bat

    return _bat(
        algorithms=algorithms,
        population_size=population_size,
        generations=generations,
        seed=seed,
        register_pilots=register_pilots,
        run_holdout=run_holdout,
    )


def run_evo_compute_g1_slice2_suite() -> dict:
    """CoreFacade：G1 slice-2 套件（三试点电池；g1_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g1_slice2_suite as _run

    return _run()


def run_evo_ga_offline(
    *,
    genome_id: str,
    population_size: int = 8,
    generations: int = 4,
    seed: int = 42,
    mutation_rate: float = 0.2,
    ranking_profile: Optional[dict] = None,
    experiment_id: str = "",
    budget_ref: str = "",
    allow_unmanaged_search: bool = False,
) -> dict:
    """CoreFacade：离散 GA 离线循环（不写生产）。

    Args:
        genome_id: 已登记 genome（须含 int 字段）。
        population_size: 种群。
        generations: 代数。
        seed: 种子。
        mutation_rate: 突变率。
        ranking_profile: 排名配置。
        experiment_id: 实验绑定（EV16）。
        budget_ref: 预算引用。
        allow_unmanaged_search: Facade 默认 False（Neg-UM）；套件请调 harness 或显式 True。
    """
    from core.harness.evo_compute.ga import run_ga_offline as _run

    return _run(
        genome_id=genome_id,
        population_size=population_size,
        generations=generations,
        seed=seed,
        mutation_rate=mutation_rate,
        ranking_profile=ranking_profile,
        experiment_id=experiment_id,
        budget_ref=budget_ref,
        allow_unmanaged_search=allow_unmanaged_search,
    )


def measure_evo_eval_coverage(measured: Optional[dict] = None) -> dict:
    """CoreFacade：评测覆盖率探针（缺测诚实上报）。

    Args:
        measured: 可选实测 coverage。
    """
    from core.apps.evaluation.evo_compute_coverage import measure_eval_coverage as _m

    return _m(measured)


def measure_evo_fde_evidence_coverage(measured: Optional[dict] = None) -> dict:
    """CoreFacade：FDE 证据覆盖率探针（缺测诚实上报）。

    Args:
        measured: 可选实测 coverage。
    """
    from core.apps.evaluation.evo_compute_coverage import measure_fde_evidence_coverage as _m

    return _m(measured)


def evaluate_evo_g2_exit_readiness(
    *,
    ga_ok: bool = False,
    safety_regression_free: bool = False,
    eval_coverage_ok: bool = False,
    fde_coverage_ok: bool = False,
) -> dict:
    """CoreFacade：G2 出口就绪（缺测覆盖则 g2_complete=false）。

    Args:
        ga_ok: GA 是否成功。
        safety_regression_free: 无安全回归。
        eval_coverage_ok: 评测覆盖达标。
        fde_coverage_ok: FDE 证据覆盖达标。
    """
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g2_exit_readiness as _r

    return _r(
        ga_ok=ga_ok,
        safety_regression_free=safety_regression_free,
        eval_coverage_ok=eval_coverage_ok,
        fde_coverage_ok=fde_coverage_ok,
    )


def run_evo_compute_g2_suite() -> dict:
    """CoreFacade：G2 最小套件（g2_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g2_suite as _run

    return _run()


def evaluate_evo_compute_g2_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G2 门槛门（g2_complete/certified/e2 恒 false）。

    Args:
        suite: ``run_evo_compute_g2_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g2_gate as _gate

    return _gate(suite)


def measure_evo_eval_coverage_from_inventory(
    *,
    covered_ids: Optional[list] = None,
    required_ids: Optional[list] = None,
) -> dict:
    """CoreFacade：评测覆盖（库存实测）。

    Args:
        covered_ids: 已覆盖能力/项。
        required_ids: 应覆盖全集。
    """
    from core.apps.evaluation.evo_compute_coverage import (
        measure_eval_coverage_from_inventory as _m,
    )

    return _m(covered_ids=covered_ids, required_ids=required_ids)


def measure_evo_fde_evidence_coverage_from_inventory(
    *,
    covered_ids: Optional[list] = None,
    required_ids: Optional[list] = None,
) -> dict:
    """CoreFacade：FDE 证据覆盖（库存实测）。

    Args:
        covered_ids: 已覆盖证据项。
        required_ids: 应覆盖证据项。
    """
    from core.apps.evaluation.evo_compute_coverage import (
        measure_fde_evidence_coverage_from_inventory as _m,
    )

    return _m(covered_ids=covered_ids, required_ids=required_ids)


def collect_evo_eval_coverage_from_capability_report(
    *,
    profile: Optional[dict] = None,
    profile_id: str = "",
    subject_kind: str = "",
    min_per_capability: Optional[int] = None,
    cases: Optional[list] = None,
) -> dict:
    """CoreFacade：经评测能力覆盖分析 → G2 评测覆盖探针（apps 仅在此桥接）。

    Args:
        profile: 评测 profile。
        profile_id: profile 标识。
        subject_kind: Subject 种类。
        min_per_capability: 每能力最小用例数。
        cases: 可选用例库。
    """
    from core.apps.evaluation.evo_compute_coverage import (
        measure_eval_coverage_from_capability_report as _m,
    )

    report = eval_analyze_capability_coverage(
        profile=profile,
        profile_id=profile_id,
        subject_kind=subject_kind,
        min_per_capability=min_per_capability,
        cases=cases,
    )
    out = _m(report if isinstance(report, dict) else None)
    out["capability_report_ok"] = bool((report or {}).get("ok"))
    out["bridged_via"] = "eval_analyze_capability_coverage"
    return out


def run_evo_compute_g2_slice2_suite() -> dict:
    """CoreFacade：G2 slice-2 套件（夹具实测；g2_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g2_slice2_suite as _run

    return _run()


def evaluate_evo_compute_g2_slice2_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G2 slice-2 门槛门。

    Args:
        suite: ``run_evo_compute_g2_slice2_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g2_slice2_gate as _gate

    return _gate(suite)


def run_evo_regression_gate(
    *,
    genome_id: str,
    baseline_genes: dict,
    challenger_genes: dict,
    dataset_version: str = "regression_fixture_v1",
    max_quality_drop: float = 0.02,
    regression_set: Optional[dict] = None,
) -> dict:
    """CoreFacade：冻结回归集自动回归门（分数不回流进化）。

    Args:
        genome_id: genome。
        baseline_genes: 基线基因。
        challenger_genes: 挑战者基因。
        dataset_version: 数据集版本。
        max_quality_drop: 允许最大质量下降。
        regression_set: 可选外部集。
    """
    from core.apps.evaluation.evo_compute_regression import run_regression_gate as _run

    return _run(
        genome_id=genome_id,
        baseline_genes=baseline_genes,
        challenger_genes=challenger_genes,
        dataset_version=dataset_version,
        max_quality_drop=max_quality_drop,
        regression_set=regression_set,
    )


def get_evo_regression_set(
    *,
    genome_id: str = "timeout.retry.v1",
    dataset_version: str = "regression_fixture_v1",
) -> dict:
    """CoreFacade：冻结回归集夹具。

    Args:
        genome_id: genome。
        dataset_version: 版本。
    """
    from core.apps.evaluation.evo_compute_regression import default_regression_set as _d

    return _d(genome_id=genome_id, dataset_version=dataset_version)


def run_evo_compute_g2_slice3_suite() -> dict:
    """CoreFacade：G2 slice-3 套件（自动回归；g2_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g2_slice3_suite as _run

    return _run()


def evaluate_evo_compute_g2_slice3_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G2 slice-3 门槛门。

    Args:
        suite: ``run_evo_compute_g2_slice3_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g2_slice3_gate as _gate

    return _gate(suite)


def detect_evo_ais_anomalies(
    events: Optional[list] = None,
    *,
    signatures: Optional[list] = None,
    false_positive_budget: float = 0.05,
    labeled_false_positives: Optional[list] = None,
) -> dict:
    """CoreFacade：AIS 异常检测（只读；不自动修复）。

    Args:
        events: 事件列表。
        signatures: 可选抗体。
        false_positive_budget: 预注册误报预算。
        labeled_false_positives: 已标注误报 hit_id。
    """
    from core.harness.evo_compute.ais import detect_anomalies as _d

    return _d(
        events,
        signatures=signatures,
        false_positive_budget=false_positive_budget,
        labeled_false_positives=labeled_false_positives,
    )


def evaluate_evo_g3_exit_readiness(
    *,
    ais_ok: bool = False,
    ais_fp_within_budget: bool = False,
    gp_dsl_only: bool = False,
    human_gate_100: bool = False,
    rollback_drill_ok: bool = False,
    loops_l4_or_waiver: bool = False,
) -> dict:
    """CoreFacade：G3 出口就绪。

    Args:
        ais_ok: AIS 可用。
        ais_fp_within_budget: 误报在预算内。
        gp_dsl_only: GP 仅 DSL。
        human_gate_100: 生产候选全经 HUMAN_GATE。
        rollback_drill_ok: 回滚演练。
        loops_l4_or_waiver: 闭环 L4 或缓释。
    """
    from core.apps.evaluation.evo_compute_exit_readiness import evaluate_g3_exit_readiness as _r

    return _r(
        ais_ok=ais_ok,
        ais_fp_within_budget=ais_fp_within_budget,
        gp_dsl_only=gp_dsl_only,
        human_gate_100=human_gate_100,
        rollback_drill_ok=rollback_drill_ok,
        loops_l4_or_waiver=loops_l4_or_waiver,
    )


def run_evo_compute_g3_suite() -> dict:
    """CoreFacade：G3 最小套件（AIS；g3_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g3_suite as _run

    return _run()


def evaluate_evo_compute_g3_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G3 门槛门。

    Args:
        suite: ``run_evo_compute_g3_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g3_gate as _gate

    return _gate(suite)


def validate_evo_gp_dsl(program: Optional[dict] = None) -> dict:
    """CoreFacade：校验 GP 程序是否仅含强类型 DSL。

    Args:
        program: DSL 程序。
    """
    from core.harness.evo_compute.gp import validate_dsl_program as _v

    return _v(program)


def run_evo_gp_offline(
    *,
    population_size: int = 6,
    generations: int = 3,
    seed: int = 42,
    seed_program: Optional[dict] = None,
) -> dict:
    """CoreFacade：离线 GP（仅 DSL；不生成核心代码）。

    Args:
        population_size: 种群。
        generations: 代数。
        seed: 种子。
        seed_program: 可选种子程序。
    """
    from core.harness.evo_compute.gp import run_gp_offline as _run

    return _run(
        population_size=population_size,
        generations=generations,
        seed=seed,
        seed_program=seed_program,
    )


def run_evo_compute_g3_slice2_suite() -> dict:
    """CoreFacade：G3 slice-2 套件（GP DSL；g3_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g3_slice2_suite as _run

    return _run()


def evaluate_evo_compute_g3_slice2_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G3 slice-2 门槛门。

    Args:
        suite: ``run_evo_compute_g3_slice2_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g3_slice2_gate as _gate

    return _gate(suite)


def audit_evo_human_gate_coverage(
    candidates: Optional[list] = None,
    *,
    require_production_path_only: bool = True,
) -> dict:
    """CoreFacade：生产路径候选 HUMAN_GATE 覆盖审计。

    Args:
        candidates: 候选行。
        require_production_path_only: 仅审计批准后路径。
    """
    from core.harness.evo_compute.human_gate_audit import audit_human_gate_coverage as _a

    return _a(
        candidates,
        require_production_path_only=require_production_path_only,
    )


def build_evo_loops_l4_assessment_report(
    *,
    levels: Optional[dict] = None,
    target_level: int = 4,
    waiver_owner: str = "",
    waiver_signed: bool = False,
    waiver_gap_list: Optional[list] = None,
    measured: bool = False,
) -> dict:
    """CoreFacade：闭环 L4 评估报告。

    Args:
        levels: 各闭环等级。
        target_level: 目标等级。
        waiver_owner: 缓释 owner。
        waiver_signed: 是否签字。
        waiver_gap_list: 差距清单。
        measured: 是否真实测量。
    """
    from core.harness.evo_compute.loops_l4 import build_loops_l4_assessment_report as _b

    return _b(
        levels=levels,
        target_level=target_level,
        waiver_owner=waiver_owner,
        waiver_signed=waiver_signed,
        waiver_gap_list=waiver_gap_list,
        measured=measured,
    )


def run_evo_compute_g3_slice3_suite() -> dict:
    """CoreFacade：G3 slice-3 套件（HITL/L4；g3_complete 恒 false）。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_g3_slice3_suite as _run

    return _run()


def evaluate_evo_compute_g3_slice3_gate(suite: Optional[dict] = None) -> dict:
    """CoreFacade：G3 slice-3 门槛门。

    Args:
        suite: ``run_evo_compute_g3_slice3_suite`` 回执。
    """
    from core.apps.evaluation.evo_compute_suite import evaluate_evo_compute_g3_slice3_gate as _gate

    return _gate(suite)


def record_evo_human_gate_decision(
    *,
    candidate_id: str,
    status: str,
    actor: str,
    evidence_ref: str,
    human_gate_passed: bool = True,
    persist: bool = True,
) -> dict:
    """CoreFacade：写入候选 HUMAN_GATE 台账（非生产配置）。

    Args:
        candidate_id: 候选 id。
        status: Candidate.status。
        actor: 审批人。
        evidence_ref: 证据。
        human_gate_passed: 是否过门。
        persist: 是否落盘。
    """
    from core.harness.evo_compute.candidate_ledger import record_human_gate_decision as _r

    return _r(
        candidate_id=candidate_id,
        status=status,
        actor=actor,
        evidence_ref=evidence_ref,
        human_gate_passed=human_gate_passed,
        persist=persist,
    )


def audit_evo_human_gate_from_ledger(
    *,
    require_production_path_only: bool = True,
) -> dict:
    """CoreFacade：从台账审计 HUMAN_GATE 覆盖。

    Args:
        require_production_path_only: 仅生产路径。
    """
    from core.harness.evo_compute.human_gate_audit import audit_human_gate_from_ledger as _a

    return _a(require_production_path_only=require_production_path_only)


def collect_evo_production_deepen_slice1(
    *,
    eval_profile: Optional[dict] = None,
    eval_profile_id: str = "",
    eval_subject_kind: str = "",
    eval_cases: Optional[list] = None,
    fde_inventory: Optional[dict] = None,
    baseline: Optional[dict] = None,
    include_canary_probe: bool = True,
    skip_eval_bridge: bool = False,
) -> dict:
    """CoreFacade：生产加深 D1 编排（活评测桥 + FDE/canary/L4/台账）。

    Args:
        eval_profile: 评测 profile（经 capability coverage 桥）。
        eval_profile_id: profile id。
        eval_subject_kind: subject 种类。
        eval_cases: 可选用例。
        fde_inventory: ``{covered_ids, required_ids}``；缺则 unavailable。
        baseline: 闭环基线回执；缺则自动 measure（可能缺测）。
        include_canary_probe: 是否只读 SkillRouter rollout。
        skip_eval_bridge: True 时不调评测桥（测诚实 unavailable）。
    """
    from core.apps.evaluation.evo_compute_baseline import measure_closed_loop_baseline
    from core.harness.evo_compute.human_gate_audit import audit_human_gate_from_ledger
    from core.harness.evo_compute.live_sources import (
        levels_from_baseline_loops,
        probe_canary_rollout,
        summarize_live_eval_coverage,
        summarize_live_fde_coverage,
    )
    from core.harness.evo_compute.loops_l4 import build_loops_l4_assessment_report

    eval_summary: dict
    if skip_eval_bridge:
        eval_summary = summarize_live_eval_coverage(None)
    else:
        try:
            bridged = collect_evo_eval_coverage_from_capability_report(
                profile=eval_profile,
                profile_id=eval_profile_id,
                subject_kind=eval_subject_kind,
                cases=eval_cases,
            )
            eval_summary = summarize_live_eval_coverage(bridged)
            eval_summary["bridged_via"] = bridged.get("bridged_via")
        except Exception as exc:  # noqa: BLE001 — 桥失败诚实不可用
            eval_summary = summarize_live_eval_coverage(None)
            eval_summary["bridge_error"] = str(exc)[:200]

    fde_summary = summarize_live_fde_coverage(fde_inventory)

    canary_summary: dict
    if include_canary_probe:
        try:
            router = get_skill_router()
            rollout = router.get_rollout_status() if router is not None else None
            rows = rollout if isinstance(rollout, list) else None
            canary_summary = probe_canary_rollout(rows)
        except Exception as exc:  # noqa: BLE001
            canary_summary = probe_canary_rollout(None)
            canary_summary["probe_error"] = str(exc)[:200]
    else:
        canary_summary = probe_canary_rollout(None)

    base = baseline
    if base is None:
        base = measure_closed_loop_baseline(owner="deepen-d1", persist=False)
    levels_pack = levels_from_baseline_loops(base if isinstance(base, dict) else None)
    l4 = build_loops_l4_assessment_report(
        levels=levels_pack.get("levels"),
        measured=bool(levels_pack.get("measured")),
    )
    hitl = audit_human_gate_from_ledger()

    return {
        "ok": True,
        "slice": "production-deepen-d1",
        "eval_coverage": eval_summary,
        "fde_coverage": fde_summary,
        "canary_probe": canary_summary,
        "loop_levels": levels_pack,
        "loops_l4_report": l4,
        "human_gate_audit": hitl,
        "g3_complete": False,
        "g2_complete": False,
        "certified": False,
        "e2_claimed": False,
        "production_write": False,
        "note": "production deepen D1 collect; live/unavailable honest; ≠ gate claim",
    }


def run_evo_compute_production_deepen_slice1_suite() -> dict:
    """CoreFacade：生产加深 D1 套件。"""
    from core.apps.evaluation.evo_compute_suite import (
        run_evo_compute_production_deepen_slice1_suite as _run,
    )

    return _run()


def evaluate_evo_compute_production_deepen_slice1_gate(
    suite: Optional[dict] = None,
) -> dict:
    """CoreFacade：生产加深 D1 门槛门。

    Args:
        suite: deepen suite 回执。
    """
    from core.apps.evaluation.evo_compute_suite import (
        evaluate_evo_compute_production_deepen_slice1_gate as _gate,
    )

    return _gate(suite)


def load_evo_holdout_partition(
    genome_id: str,
    *,
    prefer_disk: bool = True,
    allow_seed_fallback: bool = True,
) -> dict:
    """CoreFacade：加载 holdout 分区（磁盘或试点种子）。

    Args:
        genome_id: genome id。
        prefer_disk: 优先落盘。
        allow_seed_fallback: 无盘时回退种子。
    """
    from core.apps.evaluation.evo_compute_holdout_dataset import load_holdout_partition as _load

    return _load(
        genome_id,
        prefer_disk=prefer_disk,
        allow_seed_fallback=allow_seed_fallback,
    )


def install_evo_pilot_holdout_seeds(*, persist: bool = True) -> dict:
    """CoreFacade：安装三试点 holdout 种子分区。

    Args:
        persist: 是否写盘。
    """
    from core.apps.evaluation.evo_compute_holdout_dataset import install_pilot_holdout_seeds as _i

    return _i(persist=persist)


def run_evo_compute_production_deepen_slice2_suite() -> dict:
    """CoreFacade：生产加深 D2 套件（holdout 分区）。"""
    from core.apps.evaluation.evo_compute_suite import (
        run_evo_compute_production_deepen_slice2_suite as _run,
    )

    return _run()


def evaluate_evo_compute_production_deepen_slice2_gate(
    suite: Optional[dict] = None,
) -> dict:
    """CoreFacade：生产加深 D2 门槛门。

    Args:
        suite: D2 suite 回执。
    """
    from core.apps.evaluation.evo_compute_suite import (
        evaluate_evo_compute_production_deepen_slice2_gate as _gate,
    )

    return _gate(suite)


def request_evo_canary_cutover(
    *,
    candidate_id: str,
    skill_name: str,
    version: str = "evo-cand",
    rollout_percentage: int = 5,
    actor: str = "evo-canary",
    evidence_ref: str = "d3-canary",
    from_status: str = "approved",
    use_global_router: bool = False,
    canary_tenants: Optional[list] = None,
    approval_expires_at: int = 0,
    e5_claimed: bool = False,
    production_auth_id: str = "",
) -> dict:
    """CoreFacade：evo 候选 Canary 切流（默认沙箱 SkillRouter）。

    Args:
        candidate_id: 候选 id。
        skill_name: Skill 名。
        version: 灰度版本。
        rollout_percentage: 灰度百分比。
        actor: 操作者。
        evidence_ref: 证据前缀。
        from_status: 起始状态。
        use_global_router: True 才触达全局路由器并标 production_write。
        canary_tenants: 金丝雀租户。
        approval_expires_at: 人批时效（生产写路径校验）。
        e5_claimed: 若 true 一律拒绝（Neg-E5）。
        production_auth_id: 生产写授权（全局路由 Neg-PW）。
    """
    from core.harness.evo_compute.canary_bridge import request_evo_canary_cutover as _req

    return _req(
        candidate_id=candidate_id,
        skill_name=skill_name,
        version=version,
        rollout_percentage=rollout_percentage,
        actor=actor,
        evidence_ref=evidence_ref,
        from_status=from_status,
        use_global_router=use_global_router,
        canary_tenants=canary_tenants,
        approval_expires_at=approval_expires_at,
        e5_claimed=e5_claimed,
        production_auth_id=production_auth_id,
    )


def observe_evo_canary(
    *,
    skill_name: str = "",
    use_global_router: bool = False,
) -> dict:
    """CoreFacade：观察 Canary rollout（默认沙箱空实例除非全局）。

    Args:
        skill_name: 可选过滤。
        use_global_router: 是否读全局路由器。
    """
    from core.harness.evo_compute.canary_bridge import observe_evo_canary as _obs

    return _obs(skill_name=skill_name, use_global_router=use_global_router)


def rollback_evo_canary(
    *,
    candidate_id: str,
    skill_name: str,
    actor: str = "evo-canary",
    evidence_ref: str = "d3-canary",
    from_status: str = "canary",
    use_global_router: bool = False,
    force_remove: bool = True,
) -> dict:
    """CoreFacade：Canary 回滚 + 候选 rolled_back。

    Args:
        candidate_id: 候选 id。
        skill_name: Skill 名。
        actor: 操作者。
        evidence_ref: 证据前缀。
        from_status: 当前状态。
        use_global_router: 是否全局路由器。
        force_remove: 强制 remove_version。
    """
    from core.harness.evo_compute.canary_bridge import rollback_evo_canary as _rb

    return _rb(
        candidate_id=candidate_id,
        skill_name=skill_name,
        actor=actor,
        evidence_ref=evidence_ref,
        from_status=from_status,
        use_global_router=use_global_router,
        force_remove=force_remove,
    )


def run_evo_canary_cutover_rollback_cycle(
    *,
    candidate_id: str,
    skill_name: str,
    version: str = "evo-cand",
    rollout_percentage: int = 5,
    actor: str = "evo-canary",
    evidence_ref: str = "d3-canary",
    use_global_router: bool = False,
) -> dict:
    """CoreFacade：切流→观察→回滚循环（默认沙箱）。

    Args:
        candidate_id: 候选。
        skill_name: Skill。
        version: 版本。
        rollout_percentage: 灰度%。
        actor: 操作者。
        evidence_ref: 证据。
        use_global_router: 全局路由器（慎用）。
    """
    from core.harness.evo_compute.canary_bridge import (
        run_evo_canary_cutover_rollback_cycle as _cycle,
    )

    return _cycle(
        candidate_id=candidate_id,
        skill_name=skill_name,
        version=version,
        rollout_percentage=rollout_percentage,
        actor=actor,
        evidence_ref=evidence_ref,
        use_global_router=use_global_router,
    )


def run_evo_compute_production_deepen_slice3_suite() -> dict:
    """CoreFacade：生产加深 D3 套件（Canary 切流/回滚）。"""
    from core.apps.evaluation.evo_compute_suite import (
        run_evo_compute_production_deepen_slice3_suite as _run,
    )

    return _run()


def evaluate_evo_compute_production_deepen_slice3_gate(
    suite: Optional[dict] = None,
) -> dict:
    """CoreFacade：生产加深 D3 门槛门。

    Args:
        suite: D3 suite 回执。
    """
    from core.apps.evaluation.evo_compute_suite import (
        evaluate_evo_compute_production_deepen_slice3_gate as _gate,
    )

    return _gate(suite)


def collect_evo_production_deepen_d4_pack(
    *,
    levels: Optional[dict] = None,
    measured: bool = False,
    waiver_owner: str = "",
    waiver_signed: bool = False,
    waiver_gap_list: Optional[list] = None,
    require_production_path_only: bool = True,
) -> dict:
    """CoreFacade：组装 D4 活 HITL + L4/缓释包。

    Args:
        levels: 四闭环等级。
        measured: 是否实测。
        waiver_owner: 缓释 owner。
        waiver_signed: 缓释是否签字。
        waiver_gap_list: 差距清单。
        require_production_path_only: 仅生产路径候选。
    """
    from core.apps.evaluation.evo_compute_deepen_signoff import (
        collect_production_deepen_d4_pack as _c,
    )

    return _c(
        levels=levels,
        measured=measured,
        waiver_owner=waiver_owner,
        waiver_signed=waiver_signed,
        waiver_gap_list=waiver_gap_list,
        require_production_path_only=require_production_path_only,
    )


def sign_evo_production_deepen_d4(
    *,
    actor: str,
    evidence_ref: str,
    levels: Optional[dict] = None,
    measured: bool = False,
    waiver_owner: str = "",
    waiver_signed: bool = False,
    waiver_gap_list: Optional[list] = None,
    persist: bool = True,
) -> dict:
    """CoreFacade：Owner 签批 D4 deepen 包（≠ Gate 完成）。

    Args:
        actor: 签批人。
        evidence_ref: 证据。
        levels: 四闭环等级。
        measured: 是否实测。
        waiver_owner: 缓释 owner。
        waiver_signed: 缓释是否签字。
        waiver_gap_list: 差距清单。
        persist: 是否落盘。
    """
    from core.apps.evaluation.evo_compute_deepen_signoff import sign_production_deepen_d4 as _s

    return _s(
        actor=actor,
        evidence_ref=evidence_ref,
        levels=levels,
        measured=measured,
        waiver_owner=waiver_owner,
        waiver_signed=waiver_signed,
        waiver_gap_list=waiver_gap_list,
        persist=persist,
    )


def get_evo_production_deepen_d4_signoff() -> dict:
    """CoreFacade：读取 D4 签批状态。"""
    from core.apps.evaluation.evo_compute_deepen_signoff import (
        get_production_deepen_d4_signoff as _g,
    )

    return _g()


def evaluate_evo_production_deepen_d4_readiness(
    pack: Optional[dict] = None,
) -> dict:
    """CoreFacade：D4 就绪评估（ready ≠ Gate 宣称）。

    Args:
        pack: 预组装包。
    """
    from core.apps.evaluation.evo_compute_deepen_signoff import (
        evaluate_production_deepen_d4_readiness as _e,
    )

    return _e(pack)


def run_evo_compute_production_deepen_slice4_suite() -> dict:
    """CoreFacade：生产加深 D4 套件。"""
    from core.apps.evaluation.evo_compute_suite import (
        run_evo_compute_production_deepen_slice4_suite as _run,
    )

    return _run()


def evaluate_evo_compute_production_deepen_slice4_gate(
    suite: Optional[dict] = None,
) -> dict:
    """CoreFacade：生产加深 D4 门槛门。

    Args:
        suite: D4 suite 回执。
    """
    from core.apps.evaluation.evo_compute_suite import (
        evaluate_evo_compute_production_deepen_slice4_gate as _gate,
    )

    return _gate(suite)


def collect_evo_production_deepen_track_closeout(
    *,
    run_suites: bool = True,
) -> dict:
    """CoreFacade：组装 D5 生产加深轨收口包。

    Args:
        run_suites: 是否现场跑 D1–D4+PSO suite。
    """
    from core.apps.evaluation.evo_compute_deepen_closeout import (
        collect_production_deepen_track_closeout as _c,
    )

    return _c(run_suites=run_suites)


def evaluate_evo_production_deepen_track_closeout(
    pack: Optional[dict] = None,
) -> dict:
    """CoreFacade：D5 收口就绪评估（ready ≠ Gate）。

    Args:
        pack: 预组装收口包。
    """
    from core.apps.evaluation.evo_compute_deepen_closeout import (
        evaluate_production_deepen_track_closeout as _e,
    )

    return _e(pack)


def run_evo_compute_production_deepen_slice5_suite() -> dict:
    """CoreFacade：生产加深 D5 套件。"""
    from core.apps.evaluation.evo_compute_suite import (
        run_evo_compute_production_deepen_slice5_suite as _run,
    )

    return _run()


def evaluate_evo_compute_production_deepen_slice5_gate(
    suite: Optional[dict] = None,
) -> dict:
    """CoreFacade：生产加深 D5 门槛门。

    Args:
        suite: D5 suite 回执。
    """
    from core.apps.evaluation.evo_compute_suite import (
        evaluate_evo_compute_production_deepen_slice5_gate as _gate,
    )

    return _gate(suite)


def run_evo_pso_offline(
    *,
    genome_id: str,
    swarm_size: int = 8,
    iterations: int = 5,
    seed: int = 42,
    w: float = 0.72,
    c1: float = 1.4,
    c2: float = 1.4,
    ranking_profile: Optional[dict] = None,
    experiment_id: str = "",
    budget_ref: str = "",
    allow_unmanaged_search: bool = False,
) -> dict:
    """CoreFacade：离线 PSO 基线对照（非主算法）。

    Args:
        genome_id: 已登记 genome。
        swarm_size: 粒子数。
        iterations: 迭代。
        seed: 种子。
        w/c1/c2: PSO 超参。
        ranking_profile: 排名配置。
        experiment_id: 实验绑定（EV16）。
        budget_ref: 预算引用。
        allow_unmanaged_search: Facade 默认 False（Neg-UM）；套件请调 harness 或显式 True。
    """
    from core.harness.evo_compute.pso import run_pso_offline as _run

    return _run(
        genome_id=genome_id,
        swarm_size=swarm_size,
        iterations=iterations,
        seed=seed,
        w=w,
        c1=c1,
        c2=c2,
        ranking_profile=ranking_profile,
        experiment_id=experiment_id,
        budget_ref=budget_ref,
        allow_unmanaged_search=allow_unmanaged_search,
    )


def compare_evo_pso_vs_de_es(
    *,
    genome_id: str,
    population_size: int = 8,
    generations: int = 5,
    seed: int = 42,
    de_algorithm: str = "de",
) -> dict:
    """CoreFacade：PSO vs DE/ES 代理对照（无优越性宣称）。

    Args:
        genome_id: genome。
        population_size: 种群。
        generations: 代数。
        seed: 种子。
        de_algorithm: de 或 es。
    """
    from core.harness.evo_compute.pso import compare_pso_vs_de_es as _cmp

    return _cmp(
        genome_id=genome_id,
        population_size=population_size,
        generations=generations,
        seed=seed,
        de_algorithm=de_algorithm,
    )


def run_evo_compute_pso_baseline_suite() -> dict:
    """CoreFacade：PSO 基线套件。"""
    from core.apps.evaluation.evo_compute_suite import run_evo_compute_pso_baseline_suite as _run

    return _run()


def evaluate_evo_compute_pso_baseline_gate(
    suite: Optional[dict] = None,
) -> dict:
    """CoreFacade：PSO 基线门槛门。

    Args:
        suite: suite 回执。
    """
    from core.apps.evaluation.evo_compute_suite import (
        evaluate_evo_compute_pso_baseline_gate as _gate,
    )

    return _gate(suite)


# v2.7.2 — de-privatized internal symbols
from core.apps.document.converters._mineru import table_text_to_cells, parse_markdown_table, cells_to_markdown, load_mineru_content_list  # noqa: boundary


# ═══════════════════════════════════════════════════════════════
# P0-B3: wired subsystems (arena / voice_loop / wake_agent)
# ═══════════════════════════════════════════════════════════════

def arena_leaderboard() -> list:
    """Get Darwin Arena Elo leaderboard (empty before first run)."""
    from core.apps.eval.arena.arena import DarwinArena
    return DarwinArena().leaderboard()


async def arena_run_round_robin(contenders: list, matches_per_pair: int = 3,
                                benchmark_fn=None, on_match=None) -> dict:
    """Manually trigger a round-robin tournament.

    Args:
        contenders: list of (name, agent_fn) tuples
        matches_per_pair: matches per head-to-head pair
        benchmark_fn: async (name, fn) -> float; defaults to a no-op scorer
    """
    from core.apps.eval.arena.arena import DarwinArena

    async def _default_benchmark(name, fn):
        # Deterministic fallback so manual runs work without a real benchmark:
        # score by function identity hash (0..1) — callers should pass a real fn.
        import hashlib
        h = hashlib.md5(f"{name}:{fn}".encode()).hexdigest()
        return int(h[:4], 16) / 65535.0

    arena = DarwinArena()
    result = await arena.round_robin(
        contenders=contenders,
        benchmark_fn=benchmark_fn or _default_benchmark,
        matches_per_pair=matches_per_pair,
        on_match=on_match,
    )
    return {
        "leaderboard": result.leaderboard,
        "promotions": [{"name": p.name, "rating": p.rating,
                        "win_rate": p.win_rate, "promoted": p.promoted,
                        "reason": p.promotion_reason} for p in result.promotions],
        "total_matches": len(result.matches),
        "total_duration_s": result.total_duration_s,
    }


async def voice_loop_process(audio_path: str, llm_callback=None) -> dict:
    """Full voice loop: STT → Agent → Browser/Tool → TTS (manual trigger).

    Args:
        audio_path: audio_path 参数。
        llm_callback: llm_callback 参数。
    """
    from core.apps.multimodal.voice_loop import VoiceLoop
    return await VoiceLoop().process_voice_command(audio_path, llm_callback=llm_callback)


def wake_agent_status() -> dict:
    """Get WakeAgent filesystem-change detector status."""
    from core.harness.monitoring.wake_agent import get_wake_agent
    agent = get_wake_agent()
    return {
        "paths": agent.paths,
        "interval": agent.interval,
        "running": agent._running,
        "change_count": agent._change_counter,
    }


def get_observability_contract() -> dict:
    """Declared production observability stack (Prometheus + EventBus + run_graph)."""
    from core.harness.observability.contract import get_observability_contract as _get
    return _get()


def get_production_depth_report() -> dict:
    """Agent OS production-depth readiness report for diagnostics UI."""
    from core.harness.observability.production_depth import build_production_depth_report
    return build_production_depth_report()


def get_failure_domain_aggregate(
    session_id: str,
    *,
    run_id: str = "",
    limit: int = 200,
) -> dict:
    """Phase G panel-min: aggregate session failures by stall/layer.

    Args:
        session_id: session / project id.
        run_id: optional run filter.
        limit: max events to scan.

    Returns:
        Dict with by_stall, by_layer, total, samples (internal; not CAPABILITIES).
    """
    from core.harness.observability.failure_attribution import aggregate_failure_domains

    return aggregate_failure_domains(session_id, run_id=run_id, limit=limit)


def get_session_ttft_markers(session_id: str) -> dict:
    """Q6：暴露 session TTFT / lazy-provision 标记（诊断面；内部符号）。

    Args:
        session_id: session / project id.

    Returns:
        Dict with first_token_at / first_provision_at / deltas when available.
    """
    from core.harness.execution.exec_adapter import session_ttft_markers

    return session_ttft_markers(session_id)


def list_ttft_host_apm(session_id: str) -> list:
    """Q6 多机 TTFT：按 host 汇总 APM JSONL。

    Args:
        session_id: session / project id。

    Returns:
        每 host 一条摘要列表。
    """
    from core.harness.execution.exec_adapter import list_ttft_host_apm as _list

    return _list(session_id)


def get_session_edges_diag(session_id: str) -> dict:
    """Q7：暴露 parent→child 事件边与金路径判定（诊断面；内部符号）。

    Args:
        session_id: 父 session / project id。

    Returns:
        ``child_session_resume_view`` 结果。
    """
    from core.harness.execution.session_events import child_session_resume_view

    return child_session_resume_view(session_id)


def assert_q7_gold_path(session_id: str) -> dict:
    """Q7 硬门：独立子金路径未满足则抛错（经 CoreFacade）。

    Args:
        session_id: 父 session / project id。

    Returns:
        金路径满足时的 resume 视图。

    Raises:
        ValueError: 金路径未满足。
    """
    from core.harness.execution.session_events import assert_q7_gold_path as _assert

    return _assert(session_id)


def list_brain_hosts(session_id: str) -> list:
    """Q7 many-brains：父 session 独立子边上的 distinct host_id。

    Args:
        session_id: 父 session / project id。

    Returns:
        排序后的 host_id 列表。
    """
    from core.harness.execution.session_events import list_brain_hosts as _hosts

    return _hosts(session_id)


def note_external_resume(
    session_id: str,
    *,
    source: str,
    run_id: str = "",
    extra: dict | None = None,
) -> bool:
    """非 Pipeline 续跑入口的 Session 事件登记（平台经门面调用）。

    Args:
        session_id: 会话 / project id。
        source: 来源标签（builder/org/agents/graphs）。
        run_id: 可选 pipeline run。
        extra: 附加载荷。

    Returns:
        是否写入事件。
    """
    from core.harness.execution.session_events import note_external_resume as _note

    return _note(session_id, source=source, run_id=run_id, extra=extra)


def get_infra_exec_health() -> dict:
    """infra Exec 后端健康快照（诊断默认面；替代仅看 legacy drivers）。

    Returns:
        ``ExecEnvironmentManager.health()`` 字典；失败时 ``ok=False``。
    """
    try:
        from infra.exec import create_exec_manager

        return dict(create_exec_manager().health() or {})
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def get_architecture_health_report() -> dict:
    """W6: Agent architecture health (policy/bypass/plan_execute/router/CRAG/autonomy)."""
    from core.harness.observability.architecture_health import build_architecture_health_report
    return build_architecture_health_report()


def agent_event_ingress_status() -> dict:
    """AgentEventIngress stats (file inbox / messaging → run_workspace_agent)."""
    from core.harness.infrastructure.agent_event_ingress import get_agent_event_ingress
    return get_agent_event_ingress().stats


async def wake_agent_start(paths: list = None) -> dict:
    """Start WakeAgent watching (zero-token checksum polling).

    Args:
        paths: paths 参数。
    """
    from core.harness.monitoring.wake_agent import get_wake_agent
    agent = get_wake_agent(paths)
    if not agent._running:
        await agent.start()
    return {"running": agent._running, "paths": agent.paths}


async def wake_agent_stop() -> dict:
    """Stop WakeAgent."""
    from core.harness.monitoring.wake_agent import get_wake_agent
    agent = get_wake_agent()
    agent.stop()
    return {"running": False}

def cross_validation_verify(output: dict, *, domain_id: str = DomainRouter.PLATFORM_DEFAULT_GRAPH_DOMAIN) -> dict:
    """Run CrossValidationGate semantic verification (equipment/process/quality).

    Args:
        output: output 参数。
        domain_id: domain 标识。
    """
    from core.harness.infrastructure.gates.cross_validation_gate import CrossValidationGate
    gate = CrossValidationGate()
    if not gate.is_ready():
        return {"ready": False, "violations": [], "note": "below activation threshold"}
    result = gate.verify(output, domain_id=domain_id)
    return {
        "ready": True,
        "valid": getattr(result, "valid", True),
        "violations": [
            {"layer": v.layer, "severity": v.severity, "detail": v.detail}
            for v in getattr(result, "cross_violations", [])
        ],
        "layers_checked": getattr(result, "layers_checked", []),
        "reason": getattr(result, "reason", ""),
    }

# PRD quality gate + pack loader (Builder PM path — platform MUST import via CoreFacade)
from core.harness.execution.prd_gate_loader import clear_prd_gate_pack_cache  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_gate_loader import load_prd_gate_packs  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_gate_loader import materialize_prd_gate_seeds  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import apply_gate_to_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import assess_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import enrich_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import factory_finalize_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import materialize_prd_artifact  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import set_prd_markdown_parser  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import seed_confirmed_prd_into_state  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import restore_prd_data_baseline  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import collect_decision_enum_catalog  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import followup_questions_from_report  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import format_decision_enum_catalog  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import format_pm_gate_guidance  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import is_media_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import looks_like_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.app_page_skill_inject import extract_skill_routing  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.app_page_skill_inject import extract_ui_bindings  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.app_page_skill_inject import inject_app_page_skills  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.app_page_skill_inject import parse_app_page_payload  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.app_page_skill_inject import repair_frontend_pages_raw  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.app_page_skill_inject import skill_routing_context_block  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import apply_stage_output_sanitizers  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_dual_component_stages  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_dual_ingest_stages  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_wizard_stage_io  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_wizard_io_true_test_case  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_result_dashboard_sections  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import canonicalize_app_page_media_skills  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_manifest_dual_ui_bindings  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_manifest_ui_binding_pair  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_result_dashboard_skill  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_agent_app_skill_consistency  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_agent_app_cross_artifact_consistency  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_platform_media_skill_contracts  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import normalize_media_skill_names  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import extract_real_http_routes  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import pick_routing_blob  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import repair_frontend_pages_with_prd  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import resolve_architecture_mode  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import sanitize_architecture_artifact  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import sanitize_test_cases_artifact  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import strip_reasoning_preamble  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import prune_deployed_app_to_manifest  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.factory_artifact_sanitize import ensure_side_chat_from_ui_bindings  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import check_file_rules  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import check_wizard_stage_io  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import check_result_dashboard_sections  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import (  # noqa: boundary — CoreFacade canonical re-export
    RESULT_DASHBOARD_SECTION_TYPES,
    result_dashboard_section_types,
)
from core.harness.execution.true_test_runtime import classify_execution  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import is_blocked_url  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import run_page_smoke  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import run_platform_check  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_runtime import run_true_test_case  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.true_test_plain import (  # noqa: boundary — CoreFacade canonical re-export
    humanize_true_test_bug_title,
    humanize_true_test_fix,
    humanize_true_test_reason,
)
from core.apps.multimodal.media_skill_handlers import execute_media_skill  # noqa: boundary — CoreFacade canonical re-export
from core.apps.multimodal.media_skill_handlers import list_platform_media_skill_names  # noqa: boundary — CoreFacade canonical re-export
from core.apps.multimodal.media_skill_handlers import path0_qa_for_invent_name  # noqa: boundary — CoreFacade canonical re-export
from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name  # noqa: boundary — CoreFacade canonical re-export
from core.apps.multimodal.media_skill_handlers import resolve_platform_media_skill  # noqa: boundary — CoreFacade canonical re-export
from core.apps.multimodal.media_skill_handlers import suggest_platform_media_skill  # noqa: boundary — CoreFacade canonical re-export
# F2: media_pack_* → apps/multimodal — harness 经 CoreFacade（禁直导；已导出 handlers 符号不重复）
from core.apps.multimodal.media_pack_api import (  # noqa: boundary
    HANDLERS,
    URL_DOWNLOAD_FAIL_MARKERS,
    apply_media_prd_infer,
    default_transcript_section,
    demo_platform_host_markers,
    extract_media_skill_remaps_from_report,
    is_asr_required_pipeline,
    is_features_only_pipeline,
    is_prompt_only_skill_name,
    media_acoustic_labels_key,
    media_acoustic_nested_fields,
    media_allowed_video_extensions,
    media_assert_needle_aliases,
    media_contains_synonyms,
    media_default_dashboard_sections,
    media_default_keyframes_contains_assert,
    media_enrich_role_case,
    media_field_gte_paths,
    media_field_path_aliases,
    media_fix_plan_frontend_needles,
    media_fixture_alias,
    media_handler_fix_signals,
    media_input_only_needles,
    media_max_upload_bytes,
    media_open_decision_keys,
    media_overview_token_covered,
    media_pack_domain_ids,
    media_prd_infer_kinds,
    media_qa_commitment_needles,
    media_result_section_type_aliases,
    media_result_section_types,
    media_section_key_type_hints,
    media_skill_body_hints,
    media_skill_name_looks_subtitle,
    media_skip_assert_needles,
    media_speech_merge_acoustic_clause,
    media_speech_merge_desc_markers,
    media_status_value_aliases,
    media_vision_interval_input_needles,
    media_vision_output_needles,
    media_vision_weak_needles,
    parse_prd_obj,
    prepare_true_test_media_params,
    prune_invent_alias_skill_dirs,
    resolve_speech_pipeline_from_obj,
    scrub_out_of_scope_pack_triggers,
    speech_pipeline_fe_guidance,
)
from core.apps.multimodal.media_pack_contracts import (  # noqa: boundary
    media_pack_contract_ok,
    media_pack_contract_roles,
)
from core.harness.execution.prd_markdown import parse_prd_markdown  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import matched_domain_packs  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import matched_packs_for_text  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import normalize_constraints  # noqa: boundary — CoreFacade canonical re-export
from core.harness.execution.prd_quality_gate import render_prd_markdown  # noqa: boundary — CoreFacade canonical re-export

# Digital human curated SFT loop (platform MUST import via CoreFacade)
from core.apps.digital_human.service.consultant_sft_loop import (  # noqa: boundary — CoreFacade canonical re-export
    maybe_submit_digital_human_sft,
)
from core.apps.digital_human.service.consultant_personal import (  # noqa: boundary — CoreFacade canonical re-export
    remember_correction,
)
from core.apps.digital_human.service.consultant_persona_genome import (  # noqa: boundary — CoreFacade canonical re-export
    CONSULTANT_PERSONA_GENOME_ID,
    consultant_persona_genome_spec,
    draft_persona_genes_from_notes,
    load_persona_gene_receipt,
    probe_persona_receipt_whitelist,
    propose_consultant_persona_genes,
    register_consultant_persona_genome,
)
from core.apps.digital_human.service.factory_agent_genome import (  # noqa: boundary — CoreFacade canonical re-export
    FACTORY_AGENT_PROFILE_GENOME_ID,
    factory_agent_profile_genome_spec,
    list_lifeform_genome_briefs,
    load_factory_profile_receipt,
    probe_factory_receipt_whitelist,
    probe_lifeform_gene_receipts,
    propose_factory_agent_profile,
    register_factory_agent_profile_genome,
)
from core.apps.digital_human.service.fde_evidence_genome import (  # noqa: boundary — CoreFacade canonical re-export
    FDE_EVIDENCE_ORDER_GENOME_ID,
    fde_evidence_order_genome_spec,
    load_fde_evidence_gene_receipt,
    propose_fde_evidence_order_genes,
    register_fde_evidence_order_genome,
)
from core.apps.digital_human.service.eval_retest_genome import (  # noqa: boundary — CoreFacade canonical re-export
    EVAL_RETEST_POLICY_GENOME_ID,
    eval_retest_policy_genome_spec,
    load_eval_retest_gene_receipt,
    propose_eval_retest_policy_genes,
    register_eval_retest_policy_genome,
)
from core.apps.digital_human.service.context_memory_genomes import (  # noqa: boundary — CoreFacade canonical re-export
    CONTEXT_LAYER_BUDGET_GENOME_ID,
    MEMORY_COMPRESSION_POLICY_GENOME_ID,
    context_layer_budget_genome_spec,
    load_context_layer_gene_receipt,
    load_memory_compression_gene_receipt,
    memory_compression_policy_genome_spec,
    probe_context_receipt_compare,
    probe_l7_context_memory_receipt_compare,
    probe_memory_receipt_compare,
    propose_context_layer_budget_genes,
    propose_memory_compression_policy_genes,
    register_context_layer_budget_genome,
    register_memory_compression_policy_genome,
)
from core.apps.digital_human.service.evo_budget_genome import (  # noqa: boundary — CoreFacade canonical re-export
    EVO_BUDGET_LIMITS_GENOME_ID,
    evo_budget_limits_genome_spec,
    load_evo_budget_gene_receipt,
    propose_evo_budget_limits_genes,
    register_evo_budget_limits_genome,
)
from core.apps.digital_human.service.evo_population_genome import (  # noqa: boundary — CoreFacade canonical re-export
    EVO_POPULATION_SIZE_GENOME_ID,
    evo_population_size_genome_spec,
    load_evo_population_gene_receipt,
    propose_evo_population_size_genes,
    register_evo_population_size_genome,
)
from core.apps.digital_human.service.pipeline_stage_combo_genome import (  # noqa: boundary — CoreFacade canonical re-export
    PIPELINE_STAGE_COMBO_GENOME_ID,
    load_stage_combo_gene_receipt,
    pipeline_stage_combo_genome_spec,
    propose_pipeline_stage_combo_genes,
    register_pipeline_stage_combo_genome,
)
from core.apps.digital_human.service.retrieval_rrf_fusion_genome import (  # noqa: boundary — CoreFacade canonical re-export
    RETRIEVAL_RRF_FUSION_GENOME_ID,
    load_rrf_fusion_gene_receipt,
    probe_retrieval_eval_bridge,
    propose_retrieval_rrf_fusion_genes,
    register_retrieval_rrf_fusion_genome,
    retrieval_rrf_fusion_genome_spec,
)
from core.harness.evo_compute.skill_assembly import (  # noqa: boundary — CoreFacade canonical re-export
    build_consultant_skill_assembly,
    build_context_skill_assembly,
    build_eval_skill_assembly,
    build_evolution_skill_assembly,
    build_exec_skill_assembly,
    build_factory_agent_skill_assembly,
    build_fde_skill_assembly,
    build_knowledge_skill_assembly,
    build_memory_skill_assembly,
    build_skill_assembly,
)
from core.apps.digital_human.service.evolution_proposals import (  # noqa: boundary — CoreFacade canonical re-export
    create_evolution_proposal,
    decide_evolution_proposal,
    ensure_pilot_config_proposals,
    expire_evolution_proposal,
    list_evolution_proposals,
    maybe_propose_from_feedback,
    maybe_propose_purpose_bind,
    maybe_propose_sft_promote,
    pending_human_gate_count,
    propose_pilot_config,
    propose_purpose_bind_from_latest,
    rollback_evolution_proposal,
    supersede_evolution_proposal,
)
from core.apps.digital_human.service.evolution_status import (  # noqa: boundary — CoreFacade canonical re-export
    behavior_lessons_ops_summary,
    fitness_ops_summary,
    probe_fitness_eval_bridge,
    get_evolution_status_snapshot,
)
from core.apps.digital_human.service.behavior_validate import (  # noqa: boundary — CoreFacade canonical re-export
    propose_behavior_lesson_expression,
    run_behavior_validate_case,
    run_behavior_validate_file,
)
from core.apps.digital_human.service.evolution_experiments import (  # noqa: boundary — CoreFacade canonical re-export
    assert_production_express_allowed,
    assert_search_bound_to_experiment,
    create_evolution_experiment,
    get_evolution_experiment,
    list_evolution_experiments,
    resolve_search_experiment_bind,
)
from core.apps.digital_human.service.evolution_freeze import (  # noqa: boundary — CoreFacade canonical re-export
    assert_production_write_not_frozen,
    get_evolution_freeze_state,
    list_evolution_freeze_audit,
    set_evolution_freeze,
)
from core.apps.digital_human.service.evolution_raci import (  # noqa: boundary — CoreFacade canonical re-export
    assert_approver_separation,
    assert_freeze_operator,
    list_freeze_authorized_actors,
    load_raci_roster,
)
from core.apps.digital_human.service.evolution_drills import (  # noqa: boundary — CoreFacade canonical re-export
    evolution_drill_ops_summary,
    get_latest_evolution_drill,
    list_evolution_drills,
    run_and_record_rollback_drill,
)
from core.apps.digital_human.service.evolution_metrics import (  # noqa: boundary — CoreFacade canonical re-export
    append_goal_metrics,
    load_all_series,
    load_goal_series,
)
from core.apps.digital_human.service.evolution_production_auth import (  # noqa: boundary — CoreFacade canonical re-export
    assert_production_write_authorized,
    issue_production_write_auth,
    list_production_write_auths,
    revoke_production_write_auth,
)
from core.harness.evo_compute.ais import (  # noqa: boundary — CoreFacade canonical re-export
    assert_ais_detect_only,
    attempt_ais_auto_repair,
)
from core.harness.evo_compute.ais_journal import (  # noqa: boundary — CoreFacade canonical re-export
    ais_ops_summary,
    list_ais_detections,
    record_ais_detection,
)
from core.harness.evo_compute.lineage_store import (  # noqa: boundary — CoreFacade canonical re-export
    append_lineage_edges,
    lineage_ops_summary,
    list_lineage,
)
from core.harness.evo_compute.status import (  # noqa: boundary — CoreFacade canonical re-export
    advance_candidate_status,
    expire_approved_candidate,
    map_legacy_reject,
    supersede_approved_candidate,
)
from core.harness.evo_compute.ga import (  # noqa: boundary — CoreFacade canonical re-export
    discrete_gene_specs,
)
from core.harness.evo_compute.stub_host import (  # noqa: boundary — CoreFacade canonical re-export
    StubHostAdapter,
    run_stub_host_journey,
    stub_apply_port_rollback,
)
from core.harness.evo_compute.ports import (  # noqa: boundary — CoreFacade canonical re-export
    ports_contract_summary,
)
from core.harness.evo_compute.honesty import (  # noqa: boundary — CoreFacade canonical re-export
    honesty_locks,
    with_honesty_locks,
)
from core.harness.evo_compute.fitness import (  # noqa: boundary — CoreFacade canonical re-export
    fitness_vector_fields,
)
from core.apps.evaluation.evo_compute_holdout import (  # noqa: boundary — CoreFacade canonical re-export
    resolve_claim_eligible,
)
from core.apps.evaluation.evo_compute_negatives_suite import (  # noqa: boundary — CoreFacade canonical re-export
    evaluate_evo_system_negatives_gate,
    run_evo_system_negatives_suite,
)
from core.harness.evo_compute.core_approval import (  # noqa: boundary — CoreFacade canonical re-export
    assert_core_ready_documented,
    get_evo_core_approval_status,
)
from core.apps.digital_human.service.consultant_sft_gate import (  # noqa: boundary — CoreFacade canonical re-export
    evaluate_sft_promote_gate,
)
from core.apps.digital_human.service.consultant_purpose_bind import (  # noqa: boundary — CoreFacade canonical re-export
    active_consultant_bind_meta,
    load_purpose_bind,
    purpose_bind_enabled,
    write_purpose_bind,
)
from core.apps.digital_human.service.domain_evolution_bridge import (  # noqa: boundary — CoreFacade canonical re-export
    build_fde_inventory_from_delivery_plans,
    refresh_domain_inventories,
    scan_domain_evolution_proposals,
)
from core.apps.digital_human.service.evolution_goals import (  # noqa: boundary — CoreFacade canonical re-export
    list_evolution_goals,
    measure_all_evolution_goals,
    measure_evolution_goal,
)
from core.apps.digital_human.service.evolution_optimize import (  # noqa: boundary — CoreFacade canonical re-export
    ensure_platform_consultant_optimization_config,
    optimize_pilot_genes_sandbox,
    propose_from_low_rated_trajectories,
    run_platform_consultant_prompt_optimize_offline,
)


def submit_digital_human_curated_sft(
    *,
    force: bool = False,
    dry_run: bool = False,
):
    """策展达标后提交小朱微调任务（不切换顾问生产路由）。

    Args:
        force: 忽略指纹防抖。
        dry_run: 只统计不提交。

    Returns:
        maybe_submit_digital_human_sft 结果 dict。
    """
    return maybe_submit_digital_human_sft(force=force, dry_run=dry_run)


def list_digital_human_evolution_proposals(
    *,
    status: str | None = None,
    kind: str | None = None,
    limit: int = 50,
):
    """列出小朱进化提案。

    Args:
        status: 状态过滤。
        kind: 类型过滤。
        limit: 条数上限。
    """
    return list_evolution_proposals(status=status, kind=kind, limit=limit)


def create_digital_human_evolution_proposal(
    *,
    kind: str,
    title: str,
    summary: str = "",
    payload: dict | None = None,
    tenant_id: str = "",
    session_id: str = "",
    status: str = "HUMAN_GATE",
):
    """创建小朱进化提案（默认 HUMAN_GATE）。

    Args:
        kind: 提案类型。
        title: 标题。
        summary: 摘要。
        payload: 载荷。
        tenant_id: 租户。
        session_id: 会话。
        status: 初始状态。
    """
    return create_evolution_proposal(
        kind=kind,
        title=title,
        summary=summary,
        payload=payload,
        tenant_id=tenant_id,
        session_id=session_id,
        status=status,
    )


def decide_digital_human_evolution_proposal(
    *,
    decision: str,
    proposal_id: str = "",
    index: int | None = None,
    actor: str = "user",
    apply: bool = True,
    reason: str = "",
):
    """批准/拒绝小朱进化提案（批准可有界应用；永不改生产选模）。

    Args:
        decision: approve|reject。
        proposal_id: 提案 id。
        index: 待批 1-based 序号。
        actor: 决策人。
        apply: 批准后是否应用。
        reason: 拒绝原因（reject MUST）；批准备注可选。
    """
    return decide_evolution_proposal(
        decision=decision,
        proposal_id=proposal_id,
        index=index,
        actor=actor,
        apply=apply,
        reason=reason,
    )


def rollback_digital_human_evolution_proposal(
    *,
    proposal_id: str,
    actor: str = "user",
    reason: str = "",
):
    """回滚已应用/已批准进化提案（有界撤销；永不改生产选模）。

    Args:
        proposal_id: 提案 id。
        actor: 操作人。
        reason: 纠偏原因。
    """
    return rollback_evolution_proposal(
        proposal_id=proposal_id,
        actor=actor,
        reason=reason,
    )


def get_digital_human_evolution_status(*, limit: int = 50):
    """进化运营快照：健康切片 + 人批（账龄/拒绝原因）+ 实验列表。

    Args:
        limit: 提案/时间线条数上限。
    """
    return get_evolution_status_snapshot(limit=limit)


def get_digital_human_behavior_lessons(*, limit: int = 50):
    """EV20 行为教训台账摘要（草案→表达可观测；不改 SKILL.md）。

    Args:
        limit: 返回行数上限。
    """
    return behavior_lessons_ops_summary(limit=limit)


def get_digital_human_fitness_ops():
    """EV04 Fitness 硬约束运营摘要（契约 + 夹具自检；非生产评测桥接）。"""
    return fitness_ops_summary()


def probe_digital_human_fitness_eval_bridge():
    """EV04 P4-bridge-min：fitness↔holdout 评测桥草稿（只读；production_eval_bridged 恒 false）。"""
    return probe_fitness_eval_bridge()


def run_digital_human_behavior_validate(
    case: Optional[Dict[str, Any]] = None,
    *,
    path: str = "",
) -> Dict[str, Any]:
    """EV20 最小对照复跑（EvaluatePort 夹具 → record_verification 载荷）。

    Args:
        case: 对照个案字典（与 path 二选一；path 优先）。
        path: YAML/JSON 个案文件路径。
    """
    if path:
        return run_behavior_validate_file(path)
    return run_behavior_validate_case(case if isinstance(case, dict) else {})


def propose_digital_human_behavior_lesson_expression(
    *,
    rule_id: str,
    actor: str = "user",
    tenant_id: str = "",
) -> Dict[str, Any]:
    """EV20：已验证 promote_draft → HUMAN_GATE 提案（不改 SKILL.md）。

    Args:
        rule_id: experience_feedback rule_id。
        actor: 发起人。
        tenant_id: 租户。
    """
    return propose_behavior_lesson_expression(
        rule_id=rule_id, actor=actor, tenant_id=tenant_id
    )

def list_digital_human_evolution_experiments(*, limit: int = 50, status: str = ""):
    """列出进化实验台账（EV16 最小持久化）。

    Args:
        limit: 最多条数。
        status: 可选状态过滤。
    """
    return list_evolution_experiments(limit=limit, status=status or None)


def create_digital_human_evolution_experiment(**kwargs):
    """创建进化实验对象（e5_claimed 恒 false）。

    Args:
        **kwargs: 透传 create_evolution_experiment 字段。
    """
    return create_evolution_experiment(**kwargs)


def get_digital_human_evolution_experiment(experiment_id: str):
    """按 id 取进化实验。

    Args:
        experiment_id: 实验 id。
    """
    return get_evolution_experiment(experiment_id)


def get_digital_human_evolution_freeze():
    """CoreFacade：进化冻结窗状态（EV18）。"""
    return get_evolution_freeze_state()


def set_digital_human_evolution_freeze(
    *,
    active: bool,
    actor: str = "platform-oncall",
    reason: str = "",
    duration_sec: int = 0,
    ends_at: int = 0,
):
    """CoreFacade：开启/关闭进化冻结窗。

    Args:
        active: True 开启。
        actor: 操作人。
        reason: 原因。
        duration_sec: 相对时长秒。
        ends_at: 绝对结束 unix。
    """
    return set_evolution_freeze(
        active=active,
        actor=actor,
        reason=reason,
        duration_sec=duration_sec,
        ends_at=ends_at,
    )


def list_digital_human_evolution_freeze_audit(*, limit: int = 50):
    """CoreFacade：冻结窗审计列表。

    Args:
        limit: 条数。
    """
    return list_evolution_freeze_audit(limit=limit)


def get_digital_human_evolution_raci():
    """CoreFacade：RACI 名册摘要（core_ready 前置，非签字）。"""
    return load_raci_roster()


def run_digital_human_evolution_rollback_drill(
    *,
    candidate_id: str = "",
    actor: str = "drill-operator",
    persist_evidence: bool = True,
):
    """CoreFacade：执行并记录 EV19 回滚演练。

    Args:
        candidate_id: 候选 id。
        actor: 操作人。
        persist_evidence: 是否写入标准证据目录。
    """
    return run_and_record_rollback_drill(
        candidate_id=candidate_id,
        actor=actor,
        persist_evidence=persist_evidence,
    )


def list_digital_human_evolution_drills(*, limit: int = 50):
    """CoreFacade：演练台账列表。

    Args:
        limit: 条数。
    """
    return list_evolution_drills(limit=limit)


def get_digital_human_evolution_drill_summary(*, limit: int = 20):
    """CoreFacade：演练运营摘要。

    Args:
        limit: 条数。
    """
    return evolution_drill_ops_summary(limit=limit)


def issue_digital_human_production_write_auth(**kwargs):
    """CoreFacade：签发 production_write 授权（EV12）。

    Args:
        **kwargs: 透传 issue_production_write_auth。
    """
    return issue_production_write_auth(**kwargs)


def revoke_digital_human_production_write_auth(**kwargs):
    """CoreFacade：撤销 production_write 授权。

    Args:
        **kwargs: 透传 revoke_production_write_auth。
    """
    return revoke_production_write_auth(**kwargs)


def list_digital_human_production_write_auths(*, limit: int = 50):
    """CoreFacade：生产写授权列表。

    Args:
        limit: 条数。
    """
    return list_production_write_auths(limit=limit)


def run_evo_stub_host_journey():
    """CoreFacade：假宿主三端口最小旅程（EV14 切片，非认证）。"""
    return run_stub_host_journey()


def attempt_evo_ais_auto_repair(**kwargs):
    """CoreFacade：AIS 自动修复（Neg-AIS 恒拒绝上线）。

    Args:
        **kwargs: 透传 attempt_ais_auto_repair。
    """
    return attempt_ais_auto_repair(**kwargs)


def run_evo_system_negatives_suite_facade():
    """CoreFacade：附录 N.2 负向用例套件（不宣称 core_ready）。"""
    return run_evo_system_negatives_suite()


def evaluate_evo_system_negatives_gate_facade(suite: dict | None = None):
    """CoreFacade：负向套件门（永不抬升 certified）。

    Args:
        suite: 可选已跑套件。
    """
    return evaluate_evo_system_negatives_gate(suite)


def get_evo_core_approval_status_facade(
    *,
    include_raci: bool = True,
    include_negatives_hint: bool = True,
):
    """CoreFacade：实现侧 core_ready 批准文书只读状态。

    Args:
        include_raci: 是否附带 RACI 名册摘要。
        include_negatives_hint: 是否附带套件字段恒 false 提示。
    """
    return get_evo_core_approval_status(
        include_raci=include_raci,
        include_negatives_hint=include_negatives_hint,
    )


def assert_evo_core_ready_documented_facade(*, require: bool = True):
    """CoreFacade：文书 core_ready 门禁辅助。

    Args:
        require: True 时未批准返回 ok=False。
    """
    return assert_core_ready_documented(require=require)


def check_digital_human_evolution_search_bound(*, experiment_id: str = "", budget_ref: str = ""):
    """搜索绑定检查（Neg-UM）。

    Args:
        experiment_id: 实验 id。
        budget_ref: 预算引用。
    """
    return assert_search_bound_to_experiment(
        experiment_id=experiment_id,
        budget_ref=budget_ref,
    )


def check_digital_human_evolution_production_express(
    *,
    status: str = "",
    approval_expires_at: int = 0,
    e5_claimed: bool = False,
):
    """生产表达门禁检查（Neg-HG / Neg-E5）。

    Args:
        status: 提案/候选状态。
        approval_expires_at: 批准过期时间。
        e5_claimed: 是否宣称 E5。
    """
    return assert_production_express_allowed(
        status=status,
        approval_expires_at=approval_expires_at,
        e5_claimed=e5_claimed,
    )


def propose_digital_human_pilot_config(
    *,
    genome_id: str,
    title: str = "",
    summary: str = "",
    tenant_id: str = "",
    session_id: str = "",
):
    """为 evo 三试点创建 pilot_config 待批提案。

    Args:
        genome_id: routing.weights.v1 等。
        title: 标题。
        summary: 摘要。
        tenant_id: 租户。
        session_id: 会话。
    """
    return propose_pilot_config(
        genome_id=genome_id,
        title=title,
        summary=summary,
        tenant_id=tenant_id,
        session_id=session_id,
    )


def ensure_digital_human_pilot_proposals(*, tenant_id: str = ""):
    """幂等确保三试点各有待批提案。

    Args:
        tenant_id: 租户。
    """
    return ensure_pilot_config_proposals(tenant_id=tenant_id)


def evaluate_digital_human_sft_promote_gate(
    *,
    proposal: dict | None = None,
    payload: dict | None = None,
):
    """小朱 sft_promote 最小 holdout 门（不改生产选模）。

    Args:
        proposal: 完整提案。
        payload: 或直接传载荷。
    """
    return evaluate_sft_promote_gate(proposal=proposal, payload=payload)


def propose_digital_human_purpose_bind(
    *,
    job_id: str = "",
    model: str = "",
    purpose: str = "auto",
    source_proposal_id: str = "",
    tenant_id: str = "",
    session_id: str = "",
    from_latest: bool = False,
):
    """创建 purpose_bind 待批提案（第二道人批）。

    Args:
        job_id: 微调任务 id（from_latest=False 时必填）。
        model: 建议模型名。
        purpose: purpose 名。
        source_proposal_id: 上游提案。
        tenant_id: 租户。
        session_id: 会话。
        from_latest: True 时从最近 sft_promote/SFT 状态推断。
    """
    if from_latest or not (job_id or "").strip():
        return propose_purpose_bind_from_latest(
            tenant_id=tenant_id,
            session_id=session_id,
        )
    return maybe_propose_purpose_bind(
        job_id=job_id,
        model=model,
        purpose=purpose,
        source_proposal_id=source_proposal_id,
        tenant_id=tenant_id,
        session_id=session_id,
    )


def get_digital_human_purpose_bind():
    """读取顾问 purpose 绑定回执（只读）。"""
    return {
        "ok": True,
        "enabled": purpose_bind_enabled(),
        "bind": load_purpose_bind(),
        "active": active_consultant_bind_meta(),
        "production_model_changed": False,
        "feeds_global_routing": False,
    }


def register_digital_human_persona_genome(*, persist: bool = True):
    """登记顾问人格 Genome consultant.persona.v1（D.interaction）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_consultant_persona_genome(persist=persist)


def draft_digital_human_persona_genes(*, tenant_id: str = ""):
    """从笔记起草顾问人格 genes（不落盘）。

    Args:
        tenant_id: 租户。
    """
    return draft_persona_genes_from_notes(tenant_id=tenant_id)


def propose_digital_human_persona_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建顾问人格基因待批（批准只写回执；不改选模、不热改 ControlProfile）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_consultant_persona_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_digital_human_persona_genes(*, tenant_id: str = ""):
    """读取顾问人格基因规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    return {
        "ok": True,
        "genome_id": CONSULTANT_PERSONA_GENOME_ID,
        "spec": consultant_persona_genome_spec(),
        "receipt": load_persona_gene_receipt(tenant_id=tenant_id),
        "draft": draft_persona_genes_from_notes(tenant_id=tenant_id),
        "assembly": build_consultant_skill_assembly(
            tenant_id=(tenant_id or "").strip() or DomainRouter.default_tenant()
        ),
        "production_model_changed": False,
        "e5_claimed": False,
    }


def build_evo_skill_assembly(
    *,
    lifeform_id: str,
    domain_id: str,
    organs: list | None = None,
    genes_ref: str | None = None,
    evaluation_ref: str = "",
    gate: str = "HUMAN_GATE",
):
    """构建跨生命体 skill_assembly.v1 描述。

    Args:
        lifeform_id: 生命体 id。
        domain_id: D.* 域。
        organs: 器官列表。
        genes_ref: genome_id 或空。
        evaluation_ref: 评测引用。
        gate: 人批门类型。
    """
    return build_skill_assembly(
        lifeform_id=lifeform_id,
        domain_id=domain_id,
        organs=organs,
        genes_ref=genes_ref,
        evaluation_ref=evaluation_ref,
        gate=gate,
    )


def build_factory_agent_assembly(
    *,
    agent_id: str,
    skill_ids: list | None = None,
    genes_ref: str | None = "factory.agent_profile.v1",
):
    """生成 Agent 技能装配导出。

    Args:
        agent_id: 生成物 agent id。
        skill_ids: 技能名列表。
        genes_ref: 基因座；默认 factory.agent_profile.v1。
    """
    return build_factory_agent_skill_assembly(
        agent_id=agent_id,
        skill_ids=skill_ids,
        genes_ref=genes_ref,
    )


def register_factory_agent_genome(*, persist: bool = True):
    """登记生成 Agent 档案 Genome factory.agent_profile.v1（D.factory）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_factory_agent_profile_genome(persist=persist)


def propose_factory_agent_genome(
    *,
    agent_id: str,
    skill_ids: list | None = None,
    genes: dict | None = None,
    tenant_id: str = "",
    session_id: str = "",
):
    """创建生成 Agent 档案基因待批（批准只写回执，不热更新）。

    Args:
        agent_id: 生成物 id。
        skill_ids: 声明技能。
        genes: 可选显式 genes。
        tenant_id: 租户。
        session_id: 会话。
    """
    return propose_factory_agent_profile(
        agent_id=agent_id,
        skill_ids=skill_ids,
        genes=genes,
        tenant_id=tenant_id,
        session_id=session_id,
    )


def get_factory_agent_genome(*, agent_id: str = ""):
    """读取生成 Agent 档案规格与回执（只读）。

    Args:
        agent_id: 生成物 id；空则只返回规格与生命体简表。
    """
    aid = (agent_id or "").strip()
    return {
        "ok": True,
        "genome_id": FACTORY_AGENT_PROFILE_GENOME_ID,
        "spec": factory_agent_profile_genome_spec(),
        "receipt": load_factory_profile_receipt(agent_id=aid) if aid else None,
        "assembly": (
            build_factory_agent_skill_assembly(agent_id=aid) if aid else None
        ),
        "lifeform_genomes": list_lifeform_genome_briefs(),
        "production_model_changed": False,
        "e5_claimed": False,
    }


def list_evo_lifeform_genomes():
    """顾问/工厂/FDE/评测已登记 Genome 简表。"""
    return {
        "ok": True,
        "items": list_lifeform_genome_briefs(),
        "e5_claimed": False,
    }


def probe_evo_lifeform_gene_receipts(
    *,
    tenant_id: str = "",
    agent_id: str = "",
):
    """沙箱探针：只读汇总生命体基因回执（不改热路径）。

    Args:
        tenant_id: 租户。
        agent_id: 可选工厂 agent id。
    """
    return probe_lifeform_gene_receipts(
        tenant_id=tenant_id,
        agent_id=agent_id,
    )


def probe_evo_l1_optional_sandbox_canary(*, tenant_id: str = ""):
    """L1：探针后可选沙箱 Canary 要约（不切流；硬禁默触全局路由）。

    Args:
        tenant_id: 租户。
    """
    from core.harness.evo_compute.canary_bridge import (
        probe_optional_sandbox_canary_after_receipts as _probe,
    )

    return _probe(tenant_id=tenant_id)


def run_evo_l1_optional_sandbox_canary(
    *,
    tenant_id: str = "",
    candidate_id: str = "",
    skill_name: str = "evo.exec.sandbox_probe",
    rollout_percentage: int = 5,
    actor: str = "sandbox_probe_actor",
    use_global_router: bool = False,
):
    """L1：探针合格后跑沙箱 Canary 切流↔回滚；``use_global_router=True`` 一律拒绝。

    Args:
        tenant_id: 租户。
        candidate_id: 候选 id；空则自动生成。
        skill_name: 沙箱 Skill 名。
        rollout_percentage: 灰度%。
        actor: 操作者。
        use_global_router: 必须为 False；True 被拒绝。
    """
    from core.harness.evo_compute.canary_bridge import (
        run_optional_sandbox_canary_after_probe as _run,
    )

    return _run(
        tenant_id=tenant_id,
        candidate_id=candidate_id,
        skill_name=skill_name,
        rollout_percentage=rollout_percentage,
        actor=actor,
        use_global_router=use_global_router,
    )


def register_fde_evidence_genome(*, persist: bool = True):
    """登记 FDE 证据顺序 Genome fde.evidence_order.v1（D.fde）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_fde_evidence_order_genome(persist=persist)


def propose_fde_evidence_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建 FDE 证据顺序基因待批（批准只写回执）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_fde_evidence_order_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_fde_evidence_genome(*, tenant_id: str = ""):
    """读取 FDE 证据顺序规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": FDE_EVIDENCE_ORDER_GENOME_ID,
        "spec": fde_evidence_order_genome_spec(),
        "receipt": load_fde_evidence_gene_receipt(tenant_id=tid),
        "assembly": build_fde_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
    }


def register_eval_retest_genome(*, persist: bool = True):
    """登记评测补测策略 Genome eval.retest_policy.v1（D.eval）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_eval_retest_policy_genome(persist=persist)


def propose_eval_retest_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建评测补测策略基因待批（批准只写回执）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_eval_retest_policy_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_eval_retest_genome(*, tenant_id: str = ""):
    """读取评测补测策略规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": EVAL_RETEST_POLICY_GENOME_ID,
        "spec": eval_retest_policy_genome_spec(),
        "receipt": load_eval_retest_gene_receipt(tenant_id=tid),
        "assembly": build_eval_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
        "claim_eligible": False,
    }


def register_context_layer_genome(*, persist: bool = True):
    """登记上下文层预算 Genome context.layer_budget.v1（D.context）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_context_layer_budget_genome(persist=persist)


def propose_context_layer_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建上下文层预算基因待批（批准只写沙箱回执）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_context_layer_budget_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_context_layer_genome(*, tenant_id: str = ""):
    """读取上下文层预算规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": CONTEXT_LAYER_BUDGET_GENOME_ID,
        "spec": context_layer_budget_genome_spec(),
        "receipt": load_context_layer_gene_receipt(tenant_id=tid),
        "assembly": build_context_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
    }


def register_memory_compression_genome(*, persist: bool = True):
    """登记记忆压缩策略 Genome memory.compression_policy.v1（D.memory）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_memory_compression_policy_genome(persist=persist)


def propose_memory_compression_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建记忆压缩策略基因待批（批准只写沙箱回执）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_memory_compression_policy_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_memory_compression_genome(*, tenant_id: str = ""):
    """读取记忆压缩策略规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": MEMORY_COMPRESSION_POLICY_GENOME_ID,
        "spec": memory_compression_policy_genome_spec(),
        "receipt": load_memory_compression_gene_receipt(tenant_id=tid),
        "assembly": build_memory_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
    }


def register_evo_budget_genome(*, persist: bool = True):
    """登记进化预算 Genome evo.budget_limits.v1（D.evolution）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_evo_budget_limits_genome(persist=persist)


def propose_evo_budget_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建进化预算基因待批（批准只写沙箱回执；不改 budget 策略）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_evo_budget_limits_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_evo_budget_genome(*, tenant_id: str = ""):
    """读取进化预算规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": EVO_BUDGET_LIMITS_GENOME_ID,
        "spec": evo_budget_limits_genome_spec(),
        "receipt": load_evo_budget_gene_receipt(tenant_id=tid),
        "assembly": build_evolution_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "budget_approved": False,
    }


def register_stage_combo_genome(*, persist: bool = True):
    """登记阶段组合 Genome pipeline.stage_combo.v1（D.exec）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_pipeline_stage_combo_genome(persist=persist)


def propose_stage_combo_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建阶段组合基因待批（批准只写沙箱回执；不改 Pipeline/全局路由）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_pipeline_stage_combo_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_stage_combo_genome(*, tenant_id: str = ""):
    """读取阶段组合规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": PIPELINE_STAGE_COMBO_GENOME_ID,
        "spec": pipeline_stage_combo_genome_spec(),
        "receipt": load_stage_combo_gene_receipt(tenant_id=tid),
        "assembly": build_exec_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
    }


def register_rrf_fusion_genome(*, persist: bool = True):
    """登记 RRF 融合 Genome retrieval.rrf_fusion.v1（D.knowledge）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_retrieval_rrf_fusion_genome(persist=persist)


def propose_rrf_fusion_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建 RRF 融合基因待批（批准只写沙箱回执；不改检索热路径）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_retrieval_rrf_fusion_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_rrf_fusion_genome(*, tenant_id: str = ""):
    """读取 RRF 融合规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": RETRIEVAL_RRF_FUSION_GENOME_ID,
        "spec": retrieval_rrf_fusion_genome_spec(),
        "receipt": load_rrf_fusion_gene_receipt(tenant_id=tid),
        "assembly": build_knowledge_skill_assembly(tenant_id=tid),
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
    }


def probe_evo_retrieval_eval_bridge(*, tenant_id: str = ""):
    """L2：RRF 回执 → 可选评测桥草稿（只读；禁改检索热路径）。

    Args:
        tenant_id: 租户。
    """
    return probe_retrieval_eval_bridge(tenant_id=tenant_id)


def probe_evo_l3_persona_receipt_whitelist(*, tenant_id: str = ""):
    """L3：人格回执 → tool_policy 对照白名单（只读；禁改选模 / ControlProfile）。

    Args:
        tenant_id: 租户。
    """
    return probe_persona_receipt_whitelist(tenant_id=tenant_id)


def probe_evo_l4_factory_receipt_whitelist(*, agent_id: str = ""):
    """L4：工厂档案回执 → tool_policy 对照白名单（只读；禁热更 / 禁改选模）。

    Args:
        agent_id: 生成物 agent id。
    """
    return probe_factory_receipt_whitelist(agent_id=agent_id)


def probe_evo_l7_context_memory_receipt_compare(*, tenant_id: str = ""):
    """L7：上下文/记忆回执 → 对照建议（只读；禁改 ControlProfile / 默认压缩）。

    Args:
        tenant_id: 租户。
    """
    return probe_l7_context_memory_receipt_compare(tenant_id=tenant_id)


def register_evo_population_genome(*, persist: bool = True):
    """登记进化种群 Genome evo.population_size.v1（D.evolution）。

    Args:
        persist: 是否落盘 Registry。
    """
    return register_evo_population_size_genome(persist=persist)


def propose_evo_population_genome(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: dict | None = None,
):
    """创建进化种群基因待批（批准只写沙箱回执；不改 orchestrator 默认）。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 可选显式 genes。
    """
    return propose_evo_population_size_genes(
        tenant_id=tenant_id,
        session_id=session_id,
        genes=genes,
    )


def get_evo_population_genome(*, tenant_id: str = ""):
    """读取进化种群规格与回执（只读）。

    Args:
        tenant_id: 租户。
    """
    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    return {
        "ok": True,
        "genome_id": EVO_POPULATION_SIZE_GENOME_ID,
        "spec": evo_population_size_genome_spec(),
        "receipt": load_evo_population_gene_receipt(tenant_id=tid),
        "assembly": build_evolution_skill_assembly(
            tenant_id=tid,
            genes_ref=EVO_POPULATION_SIZE_GENOME_ID,
        ),
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
    }


def scan_digital_human_domain_evolution(
    *,
    eval_inventory: dict | None = None,
    fde_inventory: dict | None = None,
    knowledge_cases: list | None = None,
    include_evolver_snapshot: bool = True,
    use_fixtures_if_empty: bool = False,
    tenant_id: str = "",
):
    """扫描 FDE/评测/知识缺口并写入 HUMAN_GATE 提案。

    Args:
        eval_inventory: 评测库存。
        fde_inventory: FDE 证据库存。
        knowledge_cases: 高奖励案例列表。
        include_evolver_snapshot: 是否读自演进 last_run。
        use_fixtures_if_empty: 仅测试夹具。
        tenant_id: 租户。
    """
    return scan_domain_evolution_proposals(
        eval_inventory=eval_inventory,
        fde_inventory=fde_inventory,
        knowledge_cases=knowledge_cases,
        include_evolver_snapshot=include_evolver_snapshot,
        use_fixtures_if_empty=use_fixtures_if_empty,
        tenant_id=tenant_id,
    )


def refresh_digital_human_domain_inventories(
    *,
    persist: bool = True,
    only_missing: bool = False,
):
    """刷新顾问侧 eval/fde 库存文件（扫描前也会自动调用）。

    Args:
        persist: 是否落盘。
        only_missing: True 时仅补写缺失库存（不覆盖已有人工文件）。
    """
    return refresh_domain_inventories(persist=persist, only_missing=only_missing)


def build_digital_human_fde_inventory():
    """从交付计划骨架 + 落盘计划生成 FDE 证据库存（不落盘）。

    Returns:
        build_fde_inventory_from_delivery_plans 结果。
    """
    return build_fde_inventory_from_delivery_plans()


def list_digital_human_evolution_goals():
    """列出五域机读进化目标规格。

    Returns:
        list_evolution_goals 结果。
    """
    return list_evolution_goals()


def measure_digital_human_evolution_goal(goal_id: str):
    """测量单域进化目标进度。

    Args:
        goal_id: 如 consultant.sft_quality.v1。
    """
    return measure_evolution_goal(goal_id)


def measure_digital_human_evolution_goals():
    """测量全部五域进化目标进度。

    Returns:
        measure_all_evolution_goals 汇总 dict。
    """
    return measure_all_evolution_goals()


def propose_digital_human_low_rated_seeds(*, limit: int = 5, tenant_id: str = ""):
    """从低好评轨迹生成 seed_qa 待批草稿。

    Args:
        limit: 最多新建条数。
        tenant_id: 租户。
    """
    return propose_from_low_rated_trajectories(limit=limit, tenant_id=tenant_id)


def optimize_digital_human_pilot_genes(genome_id: str):
    """沙箱短程 DE 优化试点基因（不切全局路由）。

    Args:
        genome_id: 试点 genome id。
    """
    return optimize_pilot_genes_sandbox(genome_id)


async def optimize_platform_consultant_prompts_offline(*, dry_run: bool = True):
    """离线 PromptOptimizer（platform_consultant）；默认 dry_run；禁热路径。

    Args:
        dry_run: True 只确保配置；False 执行优化循环（仍不宣称写生产 AGENT.md）。
    """
    return await run_platform_consultant_prompt_optimize_offline(dry_run=dry_run)


def ensure_platform_consultant_prompt_optimize_config():
    """确保 platform_consultant 离线优化 YAML 已落到 AIPLAT_DATA。"""
    return ensure_platform_consultant_optimization_config()


# --- Capability asset admit (P0 unified lifecycle) ---


def admit_capability_asset(kind: str, name: str, **kwargs):
    """统一资产准入（单资产 Receipt）；复用 asset_compat，不替换 tier。

    Args:
        kind: agent|skill|tool|mcp|team。
        name: 资产名。
        **kwargs: path/files/scope/app_name/lifecycle 等，见 asset_admit。
    """
    from core.harness.maintenance.asset_admit import admit_capability_asset as _admit

    return _admit(kind, name, **kwargs)


def admit_capability_batch(app_name: str, **kwargs):
    """批量 admit → BatchReceipt。

    Args:
        app_name: 工厂 app / project id。
        **kwargs: app_root/items/bom/scope。
    """
    from core.harness.maintenance.asset_admit import admit_capability_batch as _batch

    return _batch(app_name, **kwargs)


def evaluate_deploy_gate(batch_receipt, *, mode: str = "chat_preview"):
    """deploy 两档硬门（chat_preview | full）；默认对话预览档。

    Args:
        batch_receipt: admit_capability_batch 回执。
        mode: chat_preview（默认）或 full。
    """
    from core.harness.maintenance.asset_admit import evaluate_deploy_gate as _gate

    return _gate(batch_receipt, mode=mode)


def list_bindable_capabilities(kinds=None):
    """可绑能力投影：HANDLERS + ToolRegistry + MCP∩allowlist + 窄 Engine Skill。

    Args:
        kinds: 可选过滤列表 media|tools|mcp_tools|engine_skills。
    """
    from core.harness.maintenance.asset_admit import list_bindable_capabilities as _list

    return _list(kinds=kinds)


def list_factory_bindable_assets(kinds=None):
    """工厂核：可 bind 资产扁平列表（平台 Skill/Tool/MCP；不称 Path0 特权）。

    Args:
        kinds: 可选 ``skill|tool|mcp``（兼容 media/tools）。
    """
    from core.harness.maintenance.asset_admit import list_factory_bindable_assets as _list

    return _list(kinds=kinds)


def parse_skill_test_contract(skill_md: str):
    """解析 SKILL.md 最小 test_contract（assert_allowlist / fixture kinds）。

    Args:
        skill_md: SKILL.md 全文。
    """
    from core.harness.maintenance.asset_admit import parse_skill_test_contract as _parse

    return _parse(skill_md)


def format_bindable_catalog_prompt(kinds=None, *, max_per_kind: int = 40):
    """生成注入 agent_engineering 的可绑目录块（默认 media + tools）。

    Args:
        kinds: 可选 kind 列表；默认 media+tools。
        max_per_kind: 每类最多条数。
    """
    from core.harness.maintenance.asset_admit import format_bindable_catalog_prompt as _fmt

    return _fmt(kinds, max_per_kind=max_per_kind)


def validate_capability_bom(bom, assets):
    """校验 capability_bom 与产物集合（create 项必须有 FILE 产物）。

    Args:
        bom: architecture capability_bom[]。
        assets: admit 回执或 {kind,name} 扫描项。
    """
    from core.harness.maintenance.asset_admit import validate_capability_bom as _val

    return _val(bom, assets)


def validate_bom_agent_cardinality(bom, architecture=None):
    """BOM 开单硬闸：默认最多 1 个 agent create；team 不豁免。

    Args:
        bom: architecture capability_bom[]。
        architecture: 可选；``bom_multi_agent_waiver`` + ``multi_agent_rationale``。
    """
    from core.harness.maintenance.asset_admit import (
        validate_bom_agent_cardinality as _card,
    )

    return _card(bom, architecture=architecture)


def extract_capability_bom(architecture):
    """从 architecture 产物提取 capability_bom[]。

    Args:
        architecture: dict / JSON 字符串 / raw_output 包装。
    """
    from core.harness.maintenance.asset_admit import extract_capability_bom as _ext

    return _ext(architecture)


def referenced_skill_names_from_architecture(architecture):
    """Skill 引用集：优先 capability_bom，否则回退 routing/agents/ui_bindings。

    Args:
        architecture: dict / JSON 字符串 / raw_output 包装。
    """
    from core.harness.maintenance.asset_admit import (
        referenced_skill_names_from_architecture as _ref,
    )

    return _ref(architecture)


def admit_agent_app_artifact(raw: str, **kwargs):
    """对 agent_app FILE 产物跑 batch admit（sanitize / quality_gate 用）。

    Args:
        raw: ## FILE: 文本。
        **kwargs: app_name/architecture/scope。
    """
    from core.harness.maintenance.asset_admit import admit_agent_app_artifact as _admit

    return _admit(raw, **kwargs)


def products_from_agent_app_text(raw: str):
    """从 ## FILE: 产物文本解析 kind/name。

    Args:
        raw: agent_app 原始输出。
    """
    from core.harness.maintenance.asset_admit import products_from_agent_app_text as _prod

    return _prod(raw)


def emit_bom_capability_drafts(raw: str, **kwargs):
    """按 BOM create 补齐 tool/mcp draft FILE 块（P1b；默认非 schedulable）。

    Args:
        raw: agent_app 原文。
        **kwargs: architecture/app_name。
    """
    from core.harness.maintenance.asset_admit import emit_bom_capability_drafts as _emit

    return _emit(raw, **kwargs)


def is_empty_skill_body(body: str) -> bool:
    """判断 Skill 是否为空/占位（P1b 边界检测）。

    Args:
        body: SKILL.md 正文。
    """
    from core.harness.maintenance.asset_admit import is_empty_skill_body as _empty

    return _empty(body)


def normalize_asset_kind(kind: str) -> str:
    """BOM/产物 kind 归一到 AssetKind（workflow→team）。

    Args:
        kind: 原始 kind。
    """
    from core.harness.maintenance.asset_admit import normalize_asset_kind as _norm

    return _norm(kind)


def render_team_draft_file_block(app_name: str, name: str, **kwargs):
    """生成 apps/{app}/teams/{name}.yaml FILE 块（禁止 workflows 根）。

    Args:
        app_name: 工厂 app。
        name: team id。
        **kwargs: reason/agent_ids。
    """
    from core.harness.maintenance.asset_admit import render_team_draft_file_block as _render

    return _render(app_name, name, **kwargs)


def admit_team_asset(name: str, **kwargs):
    """Team 薄回执（绑本 app Agent；禁 workflows 路径）。

    Args:
        name: team id。
        **kwargs: path/scope/app_name/known_agent_ids。
    """
    from core.harness.maintenance.asset_admit import admit_team_asset as _admit

    return _admit(name, **kwargs)


def load_asset_schema_contract(path=None):
    """加载资产 schema 契约（P2 SSOT：asset_schema_contract.yaml）。

    Args:
        path: 可选覆盖路径。
    """
    from core.harness.maintenance.asset_schema import load_asset_schema_contract as _load

    return _load(path)


def validate_asset_text(text: str, kind: str, contract=None):
    """校验 AGENT.md / SKILL.md 文本（create/conformance/admit 共用）。

    Args:
        text: 文件全文。
        kind: skill|agent。
        contract: 可选契约覆盖。
    """
    from core.harness.maintenance.asset_schema import validate_asset_text as _val

    return _val(text, kind, contract=contract)


def validate_asset_file(path, kind: str, contract=None):
    """校验磁盘上的 AGENT.md / SKILL.md（create/conformance 共用）。

    Args:
        path: 文件路径。
        kind: skill|agent。
        contract: 可选契约覆盖。
    """
    from core.harness.maintenance.asset_schema import validate_asset_file as _val

    return _val(path, kind, contract=contract)


def list_boundary_fail_codes():
    """边界规则声明的 fail_code 列表（Hint / admit 共用）。"""
    from core.harness.maintenance.asset_boundary import list_boundary_fail_codes as _list

    return _list()


def schema_ok(kind: str, *, text=None, path=None, contract=None):
    """统一 schema_ok（空 violations → ok）。

    Args:
        kind: skill|agent。
        text: 可选全文。
        path: 可选文件或目录。
        contract: 可选契约。
    """
    from core.harness.maintenance.asset_schema import schema_ok as _ok

    return _ok(kind, text=text, path=path, contract=contract)


def load_asset_boundary_rules(path=None):
    """读取 asset_boundary_rules.yaml。

    Args:
        path: 可选覆盖路径。
    """
    from core.harness.maintenance.asset_admit import load_asset_boundary_rules as _load

    return _load(path)


def get_factory_skill_policy():
    """工厂 Skill 策略（invent lifecycle / role remap；YAML + Path0 roles）。

    Returns:
        factory_skill_policy dict。
    """
    from core.harness.maintenance.asset_admit import get_factory_skill_policy as _get

    return _get()


def get_true_test_role_signals():
    """测真 → Path0 role 结构化信号（禁 harness 扫产品中文题干）。

    Returns:
        ``{role: {modalities|assert_needles|actions|…}}``。
    """
    from core.harness.maintenance.asset_admit import get_true_test_role_signals as _get

    return _get()


def get_true_test_enrich_gates():
    """测真 enrich 平台门 + 通用 fixture 别名（禁 /tmp/<app> 硬编码）。

    Returns:
        token 列表与 ``fixture_aliases``。
    """
    from core.harness.maintenance.asset_admit import get_true_test_enrich_gates as _get

    return _get()


def get_media_pack_field_policy():
    """媒体 pack 字段别名 / 归属 role（禁 harness 硬编码表）。

    Returns:
        ``{agent_field_aliases|sop_input_key_aliases|field_owner_roles}``。
    """
    from core.harness.maintenance.asset_admit import get_media_pack_field_policy as _get

    return _get()


def media_pack_enabled() -> bool:
    """媒体垂直 pack 是否启用（``AIPLAT_MEDIA_PACK``；默认开）。

    Returns:
        False 时跳过 media PRD gate 与 Path0 合同套种。
    """
    from core.apps.multimodal.media_pack_api import media_pack_enabled as _en

    return bool(_en())


def default_platform_skill_for_role(role: str):
    """Path0 default_by_role[role]；Harness 勿写死聚合实名。

    Args:
        role: 如 aggregator。
    """
    from core.harness.maintenance.asset_admit import default_platform_skill_for_role as _def

    return _def(role)


def platform_media_skills_for_role(role: str):
    """Path0 指定 role 的 skill 名集合。

    Args:
        role: 角色名。
    """
    from core.harness.maintenance.asset_admit import platform_media_skills_for_role as _names

    return _names(role)


def match_boundary_rule(text: str, *, expect_kind=None):
    """按信号匹配边界规则（BOM/admit/Hint 共用）。

    Args:
        text: 描述文本。
        expect_kind: 可选实际产物 kind；冲突时带 fail_code。
    """
    from core.harness.maintenance.asset_admit import match_boundary_rule as _match

    return _match(text, expect_kind=expect_kind)


def hints_for_kind(kind: str, *, text: str = ""):
    """按 kind + 可选描述从 boundary YAML 生成 UX 提示（Hint 消费方）。

    Args:
        kind: agent|skill|tool|mcp|team。
        text: 可选描述。
    """
    from core.harness.maintenance.asset_boundary import hints_for_kind as _hints

    return _hints(kind, text=text)


def static_copy_for_kind(kind: str):
    """AssetBoundaryHint 静态文案：title + YAML bullets。

    Args:
        kind: 资产 kind。
    """
    from core.harness.maintenance.asset_boundary import static_copy_for_kind as _copy

    return _copy(kind)


def list_promotable_factory_assets(app_name: str):
    """列出工厂 app 可晋升资产（UI 勾选）。

    Args:
        app_name: app / project id。
    """
    from core.harness.maintenance.asset_admit import list_promotable_factory_assets as _list

    return _list(app_name)


def list_factory_app_asset_inventory(app_name: str, architecture=None):
    """工厂应用资产只读清单（落盘 ∪ BOM；Team=Workflow）。

    Args:
        app_name: 工厂 app 名。
        architecture: 可选架构产物，用于标注 bind/create。
    """
    from core.harness.maintenance.asset_admit import list_factory_app_asset_inventory as _inv

    return _inv(app_name, architecture=architecture)


def backfill_factory_capability_bom(architecture, items=None, **kwargs):
    """一键把仅落盘资产补进 architecture.capability_bom。

    Args:
        architecture: 架构 dict / raw_output。
        items: ``[{kind,name}]``；缺省不加（调用方传 disk_only）。
        **kwargs: reason 等。
    """
    from core.harness.maintenance.asset_admit import backfill_capability_bom as _bf

    return _bf(architecture, items, **kwargs)


def factory_hitl_prereview(artifact_key: str = "", payload=None, stage_id: str = "", state=None):
    """工厂 HITL 自动预审（L0 结构 + 可选 L1 Ollaya；默认不自动驳回）。

    Args:
        artifact_key: 待审产物键。
        payload: 产物内容。
        stage_id: 阶段 id。
        state: 可选 pipeline state。
    """
    from core.harness.execution.factory_hitl_prereview import factory_hitl_prereview as _fn

    return _fn(
        artifact_key=artifact_key,
        payload=payload,
        stage_id=stage_id,
        state=state,
    )


def hydrate_artifact_prereviews(
    state,
    *,
    skip_l1: bool = False,
    fill_missing_l1: bool = True,
    stages=None,
):
    """读时补齐工厂产物预审（sidecar + L0；缺 L1 时补跑 Ollaya 并落盘）。

    Args:
        state: pipeline state。
        skip_l1: True 时本趟绝不调 Ollaya。
        fill_missing_l1: 非 skip_l1 时对 skip_l1 占位/缺失 L1 补跑独立裁决。
        stages: 可选阶段配置（空 input_artifacts 时回退 Agent 契约）。
    """
    from core.harness.execution.factory_hitl_prereview import (
        hydrate_artifact_prereviews as _fn,
    )

    return _fn(
        state,
        skip_l1=skip_l1,
        fill_missing_l1=fill_missing_l1,
        stages=stages,
    )


def collect_upstream_id_coverage_gaps(
    state,
    *,
    stage=None,
    artifact=None,
    stages=None,
    coverage_keys=None,
    max_points: int = 12,
):
    """上游 FR/US 等 id 相对本阶段产物的确定性覆盖缺口（生成契约，非 L0/L1）。

    Args:
        state: pipeline state。
        stage: 当前阶段。
        artifact: 本阶段产物。
        stages: 团队 stages。
        coverage_keys: 显式上游键。
        max_points: 最多条数。
    """
    from core.harness.execution.upstream_id_coverage import (
        collect_upstream_id_coverage_gaps as _fn,
    )

    return _fn(
        state,
        stage=stage,
        artifact=artifact,
        stages=stages,
        coverage_keys=coverage_keys,
        max_points=max_points,
    )


def format_upstream_coverage_feedback(gaps, *, attempt: int = 1, max_attempts: int = 1):
    """把上游覆盖缺口编成同阶段打回反馈（``UPSTREAM_COVERAGE:`` 前缀）。

    Args:
        gaps: 缺口短句列表。
        attempt: 打回序号。
        max_attempts: 最大打回次数。
    """
    from core.harness.execution.upstream_id_coverage import (
        format_upstream_coverage_feedback as _fn,
    )

    return _fn(gaps, attempt=attempt, max_attempts=max_attempts)


def promote_factory_assets_to_workspace(project_id: str, app_name: str, items=None, **kwargs):
    """工厂一键晋升到工作区（P4）：写 ~/.aiplat + admit draft；审计 factory_promote。

    Args:
        project_id: 项目 id。
        app_name: app 名。
        items: 拟晋升项 [{kind,name}]；缺省扫 app。
        **kwargs: submit_for_review/on_conflict。
    """
    from core.harness.maintenance.asset_admit import promote_factory_assets_to_workspace as _promo

    return _promo(project_id, app_name, items, **kwargs)
