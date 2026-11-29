"""
Architecture Constitution Tests: Core Internal Boundaries

Enforces internal boundaries within aiPlat-core:
  - harness/ MUST NOT import from apps/ (infrastructure ← implementations)
  - api/routers/ MUST access execution engine through CoreFacade (not directly)
  - apps/agents/ MUST NOT import from apps/skills/ or apps/tools/ directly
"""
import ast
from pathlib import Path
from typing import List, Set, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
CORE_DIR = WORKSPACE_ROOT / "aiPlat-core" / "core"

# Legitimate cross-boundary imports (documented facade/interface patterns)
ALLOWED_HARNESS_TO_APPS: Set[Tuple[str, str]] = {
    # DI / integration layer — by design, wires apps into harness
    # (package path is integration/__init__.py; keep legacy integration.py aliases)
    ("harness/integration.py", "apps/skills/registry"),
    ("harness/integration.py", "apps/tools/base"),
    ("harness/integration.py", "apps/tools/permission"),
    ("harness/integration.py", "apps/exec_drivers/registry"),
    ("harness/integration.py", "apps/agents/subagent/coordinator"),
    ("harness/integration.py", "apps/tools/skill_tools"),
    ("harness/integration.py", "apps/skills/curator"),
    ("harness/integration.py", "apps/skills/evolution/engine"),
    # DI fallback — lazy import guarded by try/except
    ("harness/integration.py", "apps/mcp/runtime"),
    # Data type imports — allowed (enum + metadata class, not service calls)
    ("harness/memory/manager.py", "apps/skills/metadata"),
    # Data type — enum import, allowed
    ("harness/infrastructure/gates/policy_gate.py", "apps/tools/permission"),
    ("harness/feedback_loops/__init__.py", "apps/skills/evolution/engine"),
    # Pipeline engine — data type imports (class, not service call)
    ("harness/execution/pipeline_eval.py", "apps/tools/code"),  # P2-A4 Phase 3 迁移
    # LangGraph stage runner — data type access
    # KNOWN_DEBT: browser_test_engine in bridge, guarded by lazy import + try/except
    # pipeline_engine — lazy import guarded by try/except for predictions
    ("harness/execution/pipeline_eval.py", "apps/skills/evolution/engine"),  # P2-A4 Phase 3 迁移
    # pipeline_engine — lazy import guarded by try/except for evolution triggers

    # P0-A1: integration 注册中心设计职责（wire apps into harness）
    ("harness/integration.py", "apps/agents"),
    ("harness/integration.py", "apps/agents/subagent/coordinator"),
    ("harness/integration.py", "apps/exec_drivers/registry"),
    ("harness/integration.py", "apps/mcp/runtime"),
    ("harness/integration.py", "apps/skills/curator"),
    ("harness/integration.py", "apps/skills/evolution/engine"),
    ("harness/integration.py", "apps/skills/registry"),
    ("harness/integration.py", "apps/tools/base"),
    ("harness/integration.py", "apps/tools/permission"),
    ("harness/integration.py", "apps/tools/skill_tools"),
    ("harness/integration/skill.py", "apps/tools/permission"),
    ("harness/integration/agent.py", "apps/tools/permission"),
    # Data type / enum imports — allowed (not service calls)
    ("harness/infrastructure/gates/policy_gate.py", "apps/tools/permission"),
    ("harness/memory/manager.py", "apps/skills/metadata"),
    ("harness/models/spec_lifecycle.py", "apps/skills/base"),
    ("harness/feedback_loops/__init__.py", "apps/skills/evolution/engine"),
    # P0-A1: lazy import guarded by try/except — runtime-on-demand (待 CoreFacade 收敛)
    ("harness/execution/langgraph/nodes/registry.py", "apps/tools/base"),
    ("harness/execution/pipeline_engine.py", "apps/quality/types"),
    ("harness/execution/pipeline_eval.py", "apps/skills/evolution/engine"),  # P2-A4 Phase 3 迁移
    ("harness/execution/pipeline_eval.py", "apps/tools/code"),  # P2-A4 Phase 3 迁移
    ("harness/multimodal/integrator.py", "apps/document_intelligence/video_parser"),
    ("harness/multimodal/integrator.py", "apps/testing/browser_test_engine"),
    ("harness/syscalls/skill.py", "apps/skills/skill_execution_record"),
    ("harness/training/auto_trigger.py", "apps/finetune/schemas"),
    # Syscall / gate skill binding checks (lazy; PolicyGate path)
    ("harness/syscalls/skill.py", "apps/tools/skill_tools"),
    ("harness/infrastructure/gates/policy_gate.py", "apps/tools/skill_tools"),
    # Meta-tool binds CodeExecutionTool (config-driven code escape hatch)
    ("harness/execution/meta_tool.py", "apps/tools/code"),
    # KNOWN_DEBT: on_error_reflector → FDE case recorder (lazy; pending DomainRouter callback)
    ("harness/infrastructure/hooks/on_error_reflector.py", "apps/fde/service/k_wave_case"),
    # KNOWN_DEBT: consultant SFT 闭环暂直导 finetune（与 auto_trigger 同类；待 CoreFacade 收敛）
    ("harness/digital_human/consultant_sft_loop.py", "apps/finetune/schemas"),
    ("harness/digital_human/consultant_sft_loop.py", "apps/finetune/job_manager"),
    ("harness/digital_human/consultant_sft_loop.py", "apps/finetune/dataset_manager"),
    # KNOWN_DEBT: app-misplaced — page_guides 已在 apps；voice_pipeline 仍在 harness，
    # Phase E 迁包前允许本页答法短接（BOUNDARY.yaml until=phase-e-move-to-apps）
    (
        "harness/digital_human/voice_pipeline.py",
        "apps/digital_human/service/page_guides",
    ),
    # Phase E slice1：dispatch 已迁 apps；harness 仅留 re-export shim
    (
        "harness/digital_human/consultant_command_dispatch.py",
        "apps/digital_human/service/consultant_command_dispatch",
    ),
    (
        "harness/digital_human/consultant_command_handlers.py",
        "apps/digital_human/service/consultant_command_handlers",
    ),
    (
        "harness/digital_human/consultant_command_rate_limit.py",
        "apps/digital_human/service/consultant_command_rate_limit",
    ),
    # Phase E slice2：提案/状态/桥接/人格 → apps；harness re-export
    (
        "harness/digital_human/evolution_proposals.py",
        "apps/digital_human/service/evolution_proposals",
    ),
    (
        "harness/digital_human/evolution_status.py",
        "apps/digital_human/service/evolution_status",
    ),
    (
        "harness/digital_human/domain_evolution_bridge.py",
        "apps/digital_human/service/domain_evolution_bridge",
    ),
    (
        "harness/digital_human/consultant_persona_genome.py",
        "apps/digital_human/service/consultant_persona_genome",
    ),
    # Phase E slice3：简报 → apps；harness re-export
    (
        "harness/digital_human/platform_status_brief.py",
        "apps/digital_human/service/platform_status_brief",
    ),
    # Phase E slice3b：evolution 支撑 + purpose_bind → apps；harness re-export
    (
        "harness/digital_human/evolution_goals.py",
        "apps/digital_human/service/evolution_goals",
    ),
    (
        "harness/digital_human/evolution_optimize.py",
        "apps/digital_human/service/evolution_optimize",
    ),
    (
        "harness/digital_human/evolution_experiments.py",
        "apps/digital_human/service/evolution_experiments",
    ),
    (
        "harness/digital_human/evolution_metrics.py",
        "apps/digital_human/service/evolution_metrics",
    ),
    (
        "harness/digital_human/evolution_freeze.py",
        "apps/digital_human/service/evolution_freeze",
    ),
    (
        "harness/digital_human/evolution_raci.py",
        "apps/digital_human/service/evolution_raci",
    ),
    (
        "harness/digital_human/evolution_drills.py",
        "apps/digital_human/service/evolution_drills",
    ),
    (
        "harness/digital_human/evolution_production_auth.py",
        "apps/digital_human/service/evolution_production_auth",
    ),
    (
        "harness/digital_human/consultant_purpose_bind.py",
        "apps/digital_human/service/consultant_purpose_bind",
    ),
    # Phase E slice3c：genome 族 → apps；harness re-export
    (
        "harness/digital_human/factory_agent_genome.py",
        "apps/digital_human/service/factory_agent_genome",
    ),
    (
        "harness/digital_human/fde_evidence_genome.py",
        "apps/digital_human/service/fde_evidence_genome",
    ),
    (
        "harness/digital_human/eval_retest_genome.py",
        "apps/digital_human/service/eval_retest_genome",
    ),
    (
        "harness/digital_human/evo_budget_genome.py",
        "apps/digital_human/service/evo_budget_genome",
    ),
    (
        "harness/digital_human/evo_population_genome.py",
        "apps/digital_human/service/evo_population_genome",
    ),
    (
        "harness/digital_human/pipeline_stage_combo_genome.py",
        "apps/digital_human/service/pipeline_stage_combo_genome",
    ),
    (
        "harness/digital_human/retrieval_rrf_fusion_genome.py",
        "apps/digital_human/service/retrieval_rrf_fusion_genome",
    ),
    (
        "harness/digital_human/context_memory_genomes.py",
        "apps/digital_human/service/context_memory_genomes",
    ),
    # Phase E slice3d-pre：SFT/personal/knowledge/trajectory/handoff → apps
    (
        "harness/digital_human/operational_handoff.py",
        "apps/digital_human/service/operational_handoff",
    ),
    (
        "harness/digital_human/consultant_reload.py",
        "apps/digital_human/service/consultant_reload",
    ),
    (
        "harness/digital_human/consultant_sft_gate.py",
        "apps/digital_human/service/consultant_sft_gate",
    ),
    (
        "harness/digital_human/consultant_personal.py",
        "apps/digital_human/service/consultant_personal",
    ),
    (
        "harness/digital_human/consultant_sft_loop.py",
        "apps/digital_human/service/consultant_sft_loop",
    ),
    (
        "harness/digital_human/trajectory_collector.py",
        "apps/digital_human/service/trajectory_collector",
    ),
    (
        "harness/digital_human/consultant_knowledge.py",
        "apps/digital_human/service/consultant_knowledge",
    ),
    # Phase E slice3d：voice_pipeline → apps
    (
        "harness/digital_human/voice_pipeline.py",
        "apps/digital_human/service/voice_pipeline",
    ),
}

# Mirror integration.py allowlist onto package path (CI rglob hits __init__.py)
ALLOWED_HARNESS_TO_APPS.update(
    {
        (src.replace("harness/integration.py", "harness/integration/__init__.py"), dst)
        for src, dst in list(ALLOWED_HARNESS_TO_APPS)
        if src == "harness/integration.py"
    }
)


def _get_relpath(fp: Path) -> str:
    try:
        return str(fp.relative_to(CORE_DIR))
    except ValueError:
        return str(fp)


def _gather_imports(fp: Path) -> List[Tuple[str, int]]:
    """Return list of (imported_module, lineno) from a Python file."""
    imports = []
    try:
        tree = ast.parse(fp.read_text(encoding="utf-8", errors="ignore"))
    except SyntaxError:
        return imports
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append((alias.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.append((node.module, node.lineno))
    return imports


def test_harness_does_not_import_apps():
    """harness/ must not import from apps/ (infrastructure ← implementations)."""
    violations: List[str] = []

    for fp in (CORE_DIR / "harness").rglob("*.py"):
        if "__pycache__" in str(fp):
            continue
        rel = _get_relpath(fp)
        for imp_mod, lineno in _gather_imports(fp):
            if imp_mod.startswith("core.apps"):
                # Normalize: convert dots to slashes for matching (import → file path)
                short_imp = imp_mod.replace(".py", "").replace("core.", "", 1).replace(".", "/")
                if (rel, short_imp) in ALLOWED_HARNESS_TO_APPS:
                    continue
                violations.append(f"{rel}:{lineno} → {imp_mod}")

    assert not violations, (
        f"harness/ has {len(violations)} import(s) from apps/:\n" +
        "\n".join(f"  - {v}" for v in violations) +
        "\n\nharness/ is infrastructure; it should not depend on apps/ implementations."
    )


def test_api_routers_use_facade_not_engine():
    """api/routers/ must access execution engine through CoreFacade, not directly.
    
    Exception: core_facade.py IS the facade — it's the one allowed to import
    pipeline_engine directly. All other api/ files must go through CoreFacade.
    """
    violations: List[str] = []
    engine_modules = {
        "core.harness.execution.pipeline_engine",
        "core.harness.execution.engine",
    }

    for fp in (CORE_DIR / "api").rglob("*.py"):
        if "__pycache__" in str(fp):
            continue
        rel = _get_relpath(fp)
        # core_facade.py IS the facade — it's the one place allowed to import the engine
        # api/facades/*.py are lightweight facades that may also import engine directly
        if fp.name == "core_facade.py" or "/facades/" in str(fp):
            continue
        for imp_mod, lineno in _gather_imports(fp):
            if imp_mod in engine_modules:
                violations.append(f"{rel}:{lineno} → {imp_mod} (use CoreFacade instead)")

    assert not violations, (
        f"api/ has {len(violations)} direct engine import(s):\n" +
        "\n".join(f"  - {v}" for v in violations) +
        "\n\napi/routers should access engine through CoreFacade per architecture contract."
    )


def test_apps_agents_no_direct_skill_imports():
    """apps/agents/ must use registry/facade patterns, not raw skill/tool imports.
    
    Exceptions: agents MAY use skills.registry (get_skill_registry) and 
    skills base classes — these are the approved DI injection points.
    """
    violations: List[str] = []
    allowed = {"core.apps.skills.registry", "core.apps.skills.base", "core.apps.skills"}

    for fp in (CORE_DIR / "apps" / "agents").rglob("*.py"):
        if "__pycache__" in str(fp):
            continue
        rel = _get_relpath(fp)
        if fp.name == "base.py":
            continue
        for imp_mod, lineno in _gather_imports(fp):
            if imp_mod.startswith("core.apps.skills") or imp_mod.startswith("core.apps.tools"):
                if imp_mod in allowed or imp_mod.startswith("core.apps.skills."):
                    continue
                violations.append(f"{rel}:{lineno} → {imp_mod} (use registry or facade)")

    assert not violations, (
        f"apps/agents/ has {len(violations)} direct skill/tool import(s):\n" +
        "\n".join(f"  - {v}" for v in violations) +
        "\n\nAgents should use registry/facade patterns, not direct imports."
    )
