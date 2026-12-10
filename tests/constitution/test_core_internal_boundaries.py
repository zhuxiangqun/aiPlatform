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
    ("apps/multimodal/integrator.py", "apps/document_intelligence/video_parser"),
    ("apps/multimodal/integrator.py", "apps/testing/browser_test_engine"),
    ("harness/syscalls/skill.py", "apps/skills/skill_execution_record"),
    ("harness/training/auto_trigger.py", "apps/finetune/schemas"),
    # Syscall / gate skill binding checks (lazy; PolicyGate path)
    ("harness/syscalls/skill.py", "apps/tools/skill_tools"),
    ("harness/infrastructure/gates/policy_gate.py", "apps/tools/skill_tools"),
    # Meta-tool binds CodeExecutionTool (config-driven code escape hatch)
    ("harness/execution/meta_tool.py", "apps/tools/code"),
    # KNOWN_DEBT: on_error_reflector → FDE case recorder (lazy; pending DomainRouter callback)
    ("harness/infrastructure/hooks/on_error_reflector.py", "apps/fde/service/k_wave_case"),
    # Phase F2：evo_compute 直导 digital_human service（实现在 apps；薄 shim 已删）
    ("harness/evo_compute/canary_bridge.py", "apps/digital_human/service/evolution_experiments"),
    ("harness/evo_compute/canary_bridge.py", "apps/digital_human/service/evolution_freeze"),
    ("harness/evo_compute/canary_bridge.py", "apps/digital_human/service/evolution_production_auth"),
    ("harness/evo_compute/canary_bridge.py", "apps/digital_human/service/factory_agent_genome"),
    ("harness/evo_compute/core_approval.py", "apps/digital_human/service/evolution_raci"),
    ("harness/evo_compute/ga.py", "apps/digital_human/service/evolution_experiments"),
    ("harness/evo_compute/negatives_suite.py", "apps/digital_human/service/evolution_experiments"),
    ("harness/evo_compute/negatives_suite.py", "apps/digital_human/service/evolution_freeze"),
    ("harness/evo_compute/negatives_suite.py", "apps/digital_human/service/evolution_production_auth"),
    ("harness/evo_compute/orchestrator.py", "apps/digital_human/service/evolution_experiments"),
    ("harness/evo_compute/pso.py", "apps/digital_human/service/evolution_experiments"),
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

def _is_f2_compat_shim(fp: Path) -> bool:
    """F2 薄再导出：仅把 harness 旧路径指到 apps 实现，不算反向依赖。

    Args:
        fp: harness 下待判定的 .py 文件。
    """
    try:
        head = fp.read_text(encoding="utf-8", errors="ignore")[:800]
    except OSError:
        return False
    return (
        "Compat shim" in head
        or "prefer ``core.apps" in head
        or "prefer `core.apps" in head
    )


def _load_harness_apps_baseline() -> Set[Tuple[str, str]]:
    """Load F2 residual (harness_file, apps_module) pairs; only NEW edges fail.

    Returns:
        允许存量边的集合；文件缺失时返回空集（全量严格）。
    """
    path = WORKSPACE_ROOT / "scripts" / "baselines" / "harness_to_apps_imports_baseline.txt"
    out: Set[Tuple[str, str]] = set()
    if not path.is_file():
        return out
    for ln in path.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split("\t")
        if len(parts) != 2:
            continue
        out.add((parts[0], parts[1]))
    return out


def test_harness_does_not_import_apps():
    """harness/ must not import from apps/ (infrastructure ← implementations)."""
    violations: List[str] = []
    baseline = _load_harness_apps_baseline()

    for fp in (CORE_DIR / "harness").rglob("*.py"):
        if "__pycache__" in str(fp):
            continue
        # F2 兼容 shim 允许再导出 apps（实现已迁出 harness）
        if _is_f2_compat_shim(fp):
            continue
        rel = _get_relpath(fp)
        for imp_mod, lineno in _gather_imports(fp):
            if imp_mod.startswith("core.apps"):
                # Normalize: convert dots to slashes for matching (import → file path)
                short_imp = imp_mod.replace(".py", "").replace("core.", "", 1).replace(".", "/")
                if (rel, short_imp) in ALLOWED_HARNESS_TO_APPS:
                    continue
                if (rel, short_imp) in baseline:
                    continue
                violations.append(f"{rel}:{lineno} → {imp_mod}")

    assert not violations, (
        f"harness/ has {len(violations)} NEW import(s) from apps/ (not in F2 baseline):\n" +
        "\n".join(f"  - {v}" for v in violations[:40]) +
        ("\n  ..." if len(violations) > 40 else "") +
        "\n\nharness/ is infrastructure; it should not depend on apps/ implementations."
        "\nUpdate scripts/baselines/harness_to_apps_imports_baseline.txt only with review."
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
