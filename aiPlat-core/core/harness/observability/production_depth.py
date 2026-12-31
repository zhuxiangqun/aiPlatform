"""Production-depth readiness report for agent OS gaps.

Aggregates: stage reflection, exec/sandbox docker prefer, event ingress,
vector backend, observability contract.

callers: diagnostics GET /diagnostics/production-depth, CoreFacade.get_production_depth_report
"""

from __future__ import annotations

import inspect
import os
import shutil
from typing import Any, Dict, List


def _status(ok: bool, *, warn: bool = False) -> str:
    if ok:
        return "pass"
    return "warn" if warn else "fail"


def build_production_depth_report() -> Dict[str, Any]:
    """Synchronous readiness snapshot (safe for health checks / UI)."""
    checks: List[Dict[str, Any]] = []
    profile = (os.getenv("AIPLAT_PROFILE") or "").strip().lower()
    docker_bin = bool(shutil.which("docker"))

    # 1) Stage reflection closed
    reflection_ok = False
    reflection_detail = ""
    try:
        from core.harness.execution.pipeline_engine import PipelineEngine
        from core.harness.execution import stage_reflection as sr

        src = inspect.getsource(PipelineEngine._capture_stage_reflection)
        reflection_ok = "return None" not in src and "capture_stage_reflection" in src
        reflection_detail = f"module={sr.__name__} wired={reflection_ok}"
    except Exception as e:
        reflection_detail = f"{type(e).__name__}: {e}"
    checks.append({
        "id": "stage_reflection",
        "title": "Pipeline 阶段反思闭合",
        "status": _status(reflection_ok),
        "detail": reflection_detail,
        "hint": "pipeline_engine → stage_reflection.capture_stage_reflection",
    })

    recursion_ok = False
    recursion_detail = ""
    try:
        # 为什么：深度探针经 CoreFacade 取 harness_recursion 符号，禁 harness→apps 直导
        from core.api.core_facade import (
            format_library_overlay,
            library_path,
            step_from_state,
        )
        from core.harness.execution.langgraph.stage_runner import StageRunner

        src = inspect.getsource(StageRunner.run)
        recursion_ok = (
            "copy_contrast_signals" in src
            and callable(step_from_state)
            and callable(format_library_overlay)
        )
        recursion_detail = (
            f"module=harness_recursion surface={recursion_ok} "
            f"library={library_path().name}"
        )
    except Exception as e:
        recursion_detail = f"{type(e).__name__}: {e}"
    checks.append({
        "id": "harness_recursion",
        "title": "对照式 Harness 改进库接线",
        "status": _status(recursion_ok),
        "detail": recursion_detail,
        "hint": "stage_runner.copy_contrast_signals → stage_reflection → harness_recursion",
    })

    # 2) Exec / sandbox docker preference
    prefer_exec = (
        profile == "production"
        or (os.getenv("AIPLAT_EXEC_PREFER_DOCKER") or "").lower() in ("1", "true", "yes", "y")
    )
    prefer_sandbox = (
        profile == "production"
        or (os.getenv("AIPLAT_SANDBOX_PREFER_DOCKER") or "").lower() in ("1", "true", "yes", "y")
    )
    explicit_backend = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip().lower()
    exec_ready = bool(explicit_backend == "docker" or (prefer_exec and docker_bin))
    checks.append({
        "id": "exec_docker",
        "title": "危险执行优先 Docker",
        "status": _status(exec_ready, warn=True),
        "detail": (
            f"profile={profile or '(unset)'} prefer_docker={prefer_exec} "
            f"AIPLAT_EXEC_BACKEND={explicit_backend or '(unset)'} docker_bin={docker_bin}"
        ),
        "hint": "export AIPLAT_PROFILE=production 或 AIPLAT_EXEC_PREFER_DOCKER=true，并安装 docker",
    })
    checks.append({
        "id": "sandbox_docker",
        "title": "Stage sandbox 优先 Docker",
        "status": _status(prefer_sandbox and docker_bin, warn=True),
        "detail": f"prefer_sandbox_docker={prefer_sandbox} docker_bin={docker_bin}",
        "hint": "export AIPLAT_SANDBOX_PREFER_DOCKER=true（或 AIPLAT_PROFILE=production）",
    })

    # 2b) OS sandbox production tighten (bwrap/seatbelt; fail-open only in dev)
    os_sb: Dict[str, Any] = {}
    try:
        # exec-bypass-ok: a2-05-production-depth
        from infra.exec.os_sandbox import sandbox_env_ready

        os_sb = sandbox_env_ready()
    except Exception as e:
        os_sb = {"error": f"{type(e).__name__}: {e}"}
    if profile == "production":
        os_ok = bool(os_sb.get("active") and os_sb.get("fail_closed"))
        checks.append({
            "id": "os_sandbox_tighten",
            "title": "OS 沙箱生产收紧",
            "status": _status(os_ok, warn=True),
            "detail": str(os_sb),
            "hint": "AIPLAT_PROFILE=production 自动启用；安装 bwrap/sandbox-exec；紧急 AIPLAT_SANDBOX_FAIL_OPEN=true",
        })
    else:
        checks.append({
            "id": "os_sandbox_tighten",
            "title": "OS 沙箱生产收紧",
            "status": "pass",
            "detail": f"non-production fail-open OK; {os_sb}",
            "hint": "生产切换 AIPLAT_PROFILE=production 后强制 OS sandbox",
        })

    # 2c) Subagent return discipline (condense + isolate)
    sub_disc: Dict[str, Any] = {}
    try:
        from core.harness.execution.subagent_discipline import discipline_status

        sub_disc = discipline_status()
    except Exception as e:
        sub_disc = {"error": f"{type(e).__name__}: {e}"}
    if profile == "production":
        disc_ok = bool(sub_disc.get("force_isolate_active"))
        checks.append({
            "id": "subagent_discipline",
            "title": "子代理浓缩回传纪律",
            "status": _status(disc_ok, warn=True),
            "detail": str(sub_disc),
            "hint": "AIPLAT_SUBAGENT_FORCE_ISOLATE=auto|on；AIPLAT_SUBAGENT_MAX_RETURN_CHARS",
        })
    else:
        checks.append({
            "id": "subagent_discipline",
            "title": "子代理浓缩回传纪律",
            "status": "pass",
            "detail": f"non-production OK; {sub_disc}",
            "hint": "生产 profile 下强制 isolate_context + 回传硬信封",
        })

    # 3) Agent event ingress
    ingress_enabled = (os.getenv("AIPLAT_AGENT_EVENT_INGRESS") or "").lower() in (
        "1", "true", "yes", "y",
    )
    ingress_stats: Dict[str, Any] = {}
    try:
        from core.harness.infrastructure.agent_event_ingress import get_agent_event_ingress
        ingress_stats = get_agent_event_ingress().stats
    except Exception as e:
        ingress_stats = {"error": f"{type(e).__name__}"}
    checks.append({
        "id": "agent_event_ingress",
        "title": "Agent 事件唤醒",
        "status": _status(ingress_enabled, warn=True),
        "detail": str(ingress_stats),
        "hint": "export AIPLAT_AGENT_EVENT_INGRESS=true；投递 ~/.aiplat/agent_events/inbox/*.json",
    })

    # 4) Vector backend
    vector_backend = "faiss"
    try:
        from core.harness.infrastructure.infra_bridge import resolve_vector_backend
        vector_backend = resolve_vector_backend(None)
    except Exception:
        vector_backend = (
            os.getenv("AIPLAT_VECTOR_BACKEND")
            or os.getenv("AIPLAT_VECTOR_DB")
            or "faiss"
        ).lower()
    vector_prod = vector_backend in ("milvus", "chroma", "pinecone") or profile != "production"
    checks.append({
        "id": "vector_backend",
        "title": "向量存储生产后端",
        "status": _status(vector_prod, warn=True),
        "detail": f"resolved={vector_backend} profile={profile or '(unset)'}",
        "hint": "生产建议 AIPLAT_VECTOR_BACKEND=milvus（或 chroma/pinecone）",
    })

    # 5) Observability contract
    contract: Dict[str, Any] = {}
    try:
        from core.harness.observability.contract import get_observability_contract
        contract = get_observability_contract()
    except Exception as e:
        contract = {"healthy": False, "error": f"{type(e).__name__}: {e}"}
    checks.append({
        "id": "observability_contract",
        "title": "可观测契约 (Prometheus+EventBus+run_graph)",
        "status": _status(bool(contract.get("healthy"))),
        "detail": contract.get("note") or str(contract.get("probes") or ""),
        "hint": (
            "契约内：Prometheus + EventBus + run_graph + syscall_events。"
            "ELK/OpenSearch 刻意标为 out_of_contract（可选外部接入，不算平台缺口）。"
        ),
        "contract": contract,
    })

    # 5.5) Phase G — failure attribution (session/brain/hand/provider)
    attr_ok = False
    attr_detail = ""
    try:
        from core.harness.observability.failure_attribution import (
            aggregate_failure_domains,
            attribute_failure,
        )

        sample = attribute_failure("sandbox_dead", failover_reason="sandbox_dead", error_code="EXEC002")
        attr_ok = sample.get("layer") == "hand" and callable(aggregate_failure_domains)
        attr_detail = f"layer={sample.get('layer')} stall={sample.get('stall_domain')}"
    except Exception as e:
        attr_detail = f"{type(e).__name__}: {e}"
    checks.append({
        "id": "failure_attribution",
        "title": "失败域归因 (session/brain/hand/provider)",
        "status": _status(attr_ok),
        "detail": attr_detail,
        "hint": "observability.failure_attribution + exec_adapter.map_sandbox_dead",
    })

    # 5.6) Q1 — production session lease must be redis (cattle / multi-host)
    lease_be = "file"
    try:
        from core.harness.execution.session_lease import lease_backend

        lease_be = lease_backend()
    except Exception as e:
        lease_be = f"error:{type(e).__name__}"
    if profile == "production":
        lease_ok = lease_be == "redis"
        checks.append({
            "id": "session_lease_redis",
            "title": "生产 Session 租约强制 Redis",
            "status": _status(lease_ok, warn=True),
            "detail": f"lease_backend={lease_be}",
            "hint": "AIPLAT_PROFILE=production → redis；紧急 AIPLAT_SESSION_LEASE_ALLOW_FILE=1",
        })
    else:
        checks.append({
            "id": "session_lease_redis",
            "title": "生产 Session 租约强制 Redis",
            "status": "pass",
            "detail": f"non-production OK; lease_backend={lease_be}",
            "hint": "生产 profile 下强制 redis lease",
        })

    # 5.7) Q6 — code tool 默认 infra.exec；legacy 仅 ALLOW（生产禁止 ALLOW）
    exec_be = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
    allow_legacy = (os.getenv("AIPLAT_ALLOW_LEGACY_EXEC") or "").strip().lower() in (
        "1", "true", "yes", "y",
    )
    forbid_legacy = (os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in (
        "1", "true", "yes", "y",
    )
    default_infra_ok = True
    try:
        # 为什么：深度探针经 CoreFacade 取 CodeExecutionTool，禁 harness→apps 直导
        from core.api.core_facade import CodeExecutionTool

        src = inspect.getsource(CodeExecutionTool.execute)
        # 为什么：默认须 ensure_exec_handle；legacy drivers 已删（legacy_removed）
        default_infra_ok = (
            "ensure_exec_handle" in src
            and "legacy_removed" in src
            and "get_exec_driver" not in src
        )
    except Exception:
        default_infra_ok = False
    if profile == "production":
        # 为什么：生产须 FORBID，且 ALLOW 不得生效（code.py 已强制清 ALLOW）
        checks.append({
            "id": "exec_via_infra",
            "title": "生产强制 FORBID legacy ExecDriver",
            "status": _status(forbid_legacy and default_infra_ok, warn=True),
            "detail": (
                f"FORBID_LEGACY={forbid_legacy} default_infra_code={default_infra_ok} "
                f"ALLOW_LEGACY={allow_legacy} AIPLAT_EXEC_BACKEND={exec_be or '(unset)'}"
            ),
            "hint": "生产必须 AIPLAT_FORBID_LEGACY_EXEC=1；code tool 默认 infra",
        })
    else:
        checks.append({
            "id": "exec_via_infra",
            "title": "代码执行默认 infra Exec（legacy 须 ALLOW）",
            "status": _status(default_infra_ok, warn=True),
            "detail": (
                f"default_infra_code={default_infra_ok} "
                f"ALLOW_LEGACY={allow_legacy} FORBID_LEGACY={forbid_legacy} "
                f"backend={exec_be or '(unset)'}"
            ),
            "hint": "未设 ALLOW 时不得静默走 get_exec_driver；生产另须 FORBID=1",
        })

    # 6) W6 — Agent architecture health (policy / bypass / plan_execute / router / CRAG / autonomy)
    arch_report: Dict[str, Any] = {}
    try:
        from core.harness.observability.architecture_health import build_architecture_health_report

        arch_report = build_architecture_health_report()
        for row in arch_report.get("checks") or []:
            if isinstance(row, dict) and row.get("id"):
                checks.append(row)
    except Exception as e:
        checks.append({
            "id": "architecture_health",
            "title": "架构健康 · 聚合失败",
            "status": "fail",
            "detail": f"{type(e).__name__}: {e}",
            "hint": "core.harness.observability.architecture_health",
        })

    passed = sum(1 for c in checks if c["status"] == "pass")
    warned = sum(1 for c in checks if c["status"] == "warn")
    failed = sum(1 for c in checks if c["status"] == "fail")
    overall = "pass" if failed == 0 and warned == 0 else ("warn" if failed == 0 else "fail")

    return {
        "status": overall,
        "score": int(round(100.0 * passed / max(len(checks), 1))),
        "profile": profile or "(unset)",
        "summary": {"pass": passed, "warn": warned, "fail": failed, "total": len(checks)},
        "checks": checks,
        "architecture_health": arch_report or None,
    }
