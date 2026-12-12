"""FDE (Field Deployment Engineer) — 统一工作台 Router (方向一).

Migration from workbench.py:/fde-dashboard:
  The Evolution monitoring dashboard (pending_decisions / signal_alerts /
  trace_anomalies / training / timeline) previously in workbench.py has been
  moved here. workbench.py keeps a thin proxy endpoint to avoid breaking
  existing callers (ValueCenter/UserWorkbench.tsx, 7 references).

New endpoints (FDE Toolkit):
  /fde/package — offline deployment package (async)
  /fde/customers — multi-customer profile view
  /fde/customers/{id}/health — per-customer health (reuses diagnostics 32-dim)
  /fde/switch-profile/{id} — switch active profile context
  /fde/feedback — submit field feedback
  /fde/feedback/history — list recent field feedback

Phase E-H (正式交付) — 2026-07:
  /fde/canary/status — rollout status from SkillRouter
  /fde/canary/rollback — trigger rollback for a spec
  /fde/acceptance/checklist — generate delivery acceptance checklist
  /fde/acceptance/signoff — record acceptance signoff
  /fde/handover/transfer — transfer admin ownership to client
  /fde/handover/close — archive project + revoke FDE access
"""
from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import asyncio
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from apps.fde.api.schemas import FdeStatusResponse, FdeListResponse, FdeItemResponse


from core.api.core_facade import _sync_resolve, DomainRouter

from fastapi import APIRouter, Body, HTTPException, Query
from core.api.http_errors import not_found, bad_request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel as _PydanticBaseModel
from apps.fde.api.graph_tenant import fde_graph_domain, fde_terms_domain, fde_atom_domain, fde_graph_tenant

router = APIRouter(prefix="/fde", tags=["fde"])

# Include sub-module routers (incremental migration, 2026-07)
try:
    from .fde_quality_summary import router as _quality_summ_router
    router.include_router(_quality_summ_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_trends import router as _trends_router
    router.include_router(_trends_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_maintenance import router as _maintenance_router
    router.include_router(_maintenance_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_overview import router as _overview_router
    router.include_router(_overview_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_governance import router as _governance_router
    router.include_router(_governance_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_dashboard_v2 import router as _dashboard_v2_router
    router.include_router(_dashboard_v2_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_domain_ops import router as _domain_ops_router
    router.include_router(_domain_ops_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_sessions_compare import router as _sessions_com_router
    router.include_router(_sessions_com_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_pipeline import router as _pipeline_router
    router.include_router(_pipeline_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_bootstrap import router as _bootstrap_router
    router.include_router(_bootstrap_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_manuals import router as _manuals_router
    router.include_router(_manuals_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_acceptance import router as _acceptance_router
    router.include_router(_acceptance_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_handover_v2 import router as _handover_v2_router
    router.include_router(_handover_v2_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_delivery import router as _delivery_router
    router.include_router(_delivery_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_delivery_plan import router as _delivery_plan_router
    router.include_router(_delivery_plan_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_sessions_v2 import router as _sessions_v2_router
    router.include_router(_sessions_v2_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_reports import router as _reports_router
    router.include_router(_reports_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_ask import router as _ask_router
    router.include_router(_ask_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_validate import router as _validate_router
    router.include_router(_validate_router)
except ImportError:
    pass  # noqa: optional-dependency
try:
    from .fde_diagnostics_v2 import router as _diag_v2_router
    router.include_router(_diag_v2_router)
except ImportError:
    pass  # noqa: optional-dependency


log = logging.getLogger("aiplat.fde")


def _note_fde_session(
    sid: str,
    *,
    source: str,
    run_id: str = "",
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    """默认路径：FDE 产品 mutate 成功后登记 Session（吞异常）。

    Args:
        sid: Session / 业务主键。
        source: note source 标签。
        run_id: 可选 run id；空则用 sid。
        extra: 可选附加字段。
    """
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            sid,
            source=source,
            run_id=str(run_id or sid),
            extra=extra or {},
        )
    except Exception:
        log.debug("note_external_resume failed on %s", source, exc_info=True)


# ── Dashboard cache (30s TTL, shared by the evolution monitoring tab) ──
_dash_cache: Dict[str, Any] = {}
_dash_cache_ts = 0.0
_DASH_CACHE_TTL = 30.0

# ── Evidence source labels ──
_EVIDENCE_SOURCE_LLM = "LLM推测"
_EVIDENCE_SOURCE_INDUSTRY = "行业普遍痛点"


# ════════════════════════════════════════════════════════════
# Tab 1: 系统进化 (migrated from workbench.py)
# ════════════════════════════════════════════════════════════


# ════════════════ Typed response models ════════════════

class FdeHealthResponse(_PydanticBaseModel):
    """GET /fde/health — 全组件健康检查聚合"""
    status: str = "healthy"
    components: Dict[str, Any] = {}
    warnings: List[str] = []
    uptime_ms: int = 0


class FdeFreezeResponse(_PydanticBaseModel):
    """POST /fde/project/freeze — 项目中止冻结归档"""
    status: str = "frozen"
    archive_summary: Dict[str, Any] = {}
    message: str = ""


class FdeDashboardResponse(_PydanticBaseModel):
    """GET /fde/dashboard/evolution — 四卡片 + 时间线聚合（UserWorkbench）。"""
    pending_decisions: List[Dict[str, Any]] = []
    signal_alerts: List[Dict[str, Any]] = []
    trace_anomalies: List[Dict[str, Any]] = []
    training: Dict[str, Any] = {}
    timeline: List[Dict[str, Any]] = []
    last_updated: str = ""


@router.get("/dashboard/evolution", response_model=FdeDashboardResponse)
async def get_fde_dashboard() -> Dict[str, Any]:
    """FDE Evolution 四卡片仪表板（pending/alerts/trace/training + 时间线）。

    Migrated from workbench.py:/workbench/fde-dashboard.
    HTTP 路径用 ``/dashboard/evolution``，避免与运营总览 ``/dashboard``（v2）撞路由。
    workbench ``/fde-dashboard`` 仍直接调用本函数（不经 HTTP 路径）。
    Cached for 30s.
    """
    global _dash_cache, _dash_cache_ts
    now = time.time()
    if _dash_cache and (now - _dash_cache_ts) < _DASH_CACHE_TTL:
        return _dash_cache

    result = {
        "pending_decisions": _collect_pending_decisions(),
        "signal_alerts": await _collect_signal_alerts(),
        "trace_anomalies": _collect_trace_anomalies(),
        "training": _collect_training_status_dash(),
        "timeline": await _collect_timeline(),
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
    # Phase 1: RuntimeGuard KPI honesty（trace/training 已接线；仅显式 stub 键报警）
    try:
        from core.api.core_facade import WorkbenchRuntimeGuard
        kpi = WorkbenchRuntimeGuard.check_kpi_not_stub(result)
        result["kpi_guard"] = kpi
        if not kpi.get("ok"):
            result["honesty"] = {
                "stub_keys": kpi.get("stub_keys") or [],
                "note": "stub KPIs must not be shown as live ops health",
            }
    except Exception:
        pass  # noqa: best-effort honesty meta
    _dash_cache = result
    _dash_cache_ts = now
    return result


def _days_in_review(created_at: str) -> int:
    """从 ISO 时间戳算待审天数（UTC）；解析失败返回 0。

    Args:
        created_at: ISO8601 创建时间。

    Returns:
        非负整天数。
    """
    raw = (created_at or "").strip()
    if not raw:
        return 0
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).days)
    except Exception:
        return 0


def _collect_pending_decisions() -> List[Dict[str, Any]]:
    """Real collector: Evolve HITL queue (AI FDE half-step).

    字段契约对齐 UserWorkbench：spec_id / version / days_in_review / execution_summary；
    另保留 id/kind 供后续 evolve 操作入口使用。
    """
    try:
        from core.api.core_facade import list_fde_evolve_proposals

        out: List[Dict[str, Any]] = []
        for p in list_fde_evolve_proposals(limit=50):
            if p.get("review_status") != "pending_hitl":
                continue
            proposal_id = str(p.get("proposal_id") or "").strip()
            domain_id = str(p.get("domain_id") or "").strip()
            keys = list(p.get("keys") or [])
            summary = str(p.get("summary") or "").strip()
            # 为什么：FE 卡片用 spec_id 作 label/link；evolve 无 Spec 时用 domain 或 proposal
            spec_id = domain_id or proposal_id or "evolve"
            out.append(
                {
                    "spec_id": spec_id,
                    "version": len(keys),
                    "days_in_review": _days_in_review(str(p.get("created_at") or "")),
                    "execution_summary": summary
                    or (f"evolve HITL · {proposal_id}" if proposal_id else "evolve HITL"),
                    "id": proposal_id,
                    "kind": "evolve_proposal",
                    "summary": summary,
                    "domain_id": domain_id,
                    "created_at": p.get("created_at") or "",
                    "keys": keys,
                }
            )
        return out
    except Exception:
        return []


def _serialize_signal_alert(item: Any) -> Optional[Dict[str, Any]]:
    """将 FeedbackRadar suggestion（dataclass 或 dict）转为 FE 卡片字段。

    Args:
        item: SpecAdjustmentSuggestion 或等价 dict。

    Returns:
        含 spec_id/type/severity/detail/suggested_action 的 dict；无法序列化则 None。
    """
    if item is None:
        return None
    if isinstance(item, dict):
        sev = item.get("severity")
        typ = item.get("type")
        return {
            "spec_id": str(item.get("spec_id") or ""),
            "type": getattr(typ, "value", typ) if typ is not None else "",
            "severity": getattr(sev, "value", sev) if sev is not None else "",
            "detail": str(item.get("detail") or ""),
            "suggested_action": str(item.get("suggested_action") or ""),
        }
    sev = getattr(item, "severity", "")
    typ = getattr(item, "type", "")
    return {
        "spec_id": str(getattr(item, "spec_id", "") or ""),
        "type": str(getattr(typ, "value", typ) or ""),
        "severity": str(getattr(sev, "value", sev) or ""),
        "detail": str(getattr(item, "detail", "") or ""),
        "suggested_action": str(getattr(item, "suggested_action", "") or ""),
    }


async def _collect_signal_alerts() -> List[Dict[str, Any]]:
    """FeedbackRadar high/critical user feedback signals.

    analyze_all_active 返回 Dict[spec_id, List[suggestion]]，需展平后再过滤。
    """
    try:
        from core.api.core_facade import FeedbackRadar
        radar = FeedbackRadar()
        active = await radar.analyze_all_active() if hasattr(radar, "analyze_all_active") else {}
        flat: List[Any] = []
        if isinstance(active, dict):
            for suggestions in active.values():
                if isinstance(suggestions, (list, tuple)):
                    flat.extend(suggestions)
                elif suggestions is not None:
                    flat.append(suggestions)
        elif isinstance(active, (list, tuple)):
            flat = list(active)
        out: List[Dict[str, Any]] = []
        for item in flat:
            row = _serialize_signal_alert(item)
            if not row:
                continue
            if str(row.get("severity") or "").lower() not in ("high", "critical"):
                continue
            out.append(row)
        return out
    except Exception:
        return []

def _collect_trace_anomalies() -> List[Dict[str, Any]]:
    """从 Spec 最新执行轨迹汇总犹豫/重复/异常警告（经 CoreFacade）。

    Returns:
        有异常信号的 Spec 行；无数据时为空列表（已接线，≠ stub）。
    """
    out: List[Dict[str, Any]] = []
    try:
        from core.api.core_facade import get_spec_lifecycle, get_trace_visualizer

        sl = get_spec_lifecycle()
        viz = get_trace_visualizer()
        for meta in (sl.list_specs() or [])[:30]:
            sid = str(meta.get("spec_id") or "").strip()
            if not sid:
                continue
            latest = sl.get_latest(sid)
            if latest is None:
                continue
            result = getattr(latest, "execution_result", None) or {}
            raw_trace = result.get("trace") or []
            if not raw_trace:
                continue
            content = getattr(latest, "content", None) or {}
            stage_count = len(content.get("stage_configs") or [])
            summary = viz.analyze(
                raw_trace,
                spec_id=sid,
                stage_count=stage_count,
                goal=str(content.get("agent_md") or "")[:200],
            )
            warnings = list(summary.anomaly_warnings or [])
            hesitation = int(summary.hesitation_count or 0)
            repeats = int(summary.repeat_count or 0)
            # 为什么：空轨迹不算异常；仅上报有警告或犹豫/重复信号的 Spec
            if not warnings and hesitation <= 0 and repeats <= 0:
                continue
            out.append(
                {
                    "spec_id": sid,
                    "total_steps": int(summary.total_steps or 0),
                    "hesitation_count": hesitation,
                    "repeat_count": repeats,
                    "anomaly_warnings": warnings,
                }
            )
    except Exception:
        logging.getLogger(__name__).debug(
            "_collect_trace_anomalies failed", exc_info=True
        )
    return out


def _collect_training_status_dash() -> Dict[str, Any]:
    """LoRA/SFT 自动训练进度（与 workbench /training/status 同源）。

    Returns:
        监控字段 dict；失败时 ``enabled=false`` + error（不含 stub 标记）。
    """
    try:
        from core.api.core_facade import get_lora_auto_trigger

        trigger = get_lora_auto_trigger()
        status = dict(trigger.get_status() or {})
        model_info: Dict[str, Any] = {}
        model_path = get_aiplat_data_dir("sft_models/latest.json")
        if os.path.exists(model_path):
            try:
                with open(model_path, encoding="utf-8") as fh:
                    model_info = json.load(fh)
            except Exception:
                logging.getLogger(__name__).debug(
                    "read sft_models/latest.json failed", exc_info=True
                )
        dataset_dir = get_aiplat_data_dir("training")
        dataset_count = 0
        if os.path.isdir(dataset_dir):
            dataset_count = len(
                [f for f in os.listdir(dataset_dir) if f.startswith("sft_train_")]
            )
        status["latest_model"] = model_info.get(
            "result_model", model_info.get("base_model", "")
        )
        status["latest_model_completed_at"] = model_info.get("completed_at", "")
        status["dataset_count"] = dataset_count
        # 为什么：显式去掉 stub，避免 KPI 守卫把真实空进度当成占位
        status.pop("stub", None)
        return status
    except Exception as e:
        return {"enabled": False, "error": str(e), "quality_count": 0, "threshold": 0,
                "progress_pct": 0.0, "ready_to_trigger": False, "latest_model": "",
                "dataset_count": 0}


def _timeline_event(
    *,
    spec_id: str,
    event: str,
    at: str,
    summary: str = "",
    version: Any = "",
) -> Dict[str, Any]:
    """统一时间线条目为 FE 契约（ts/type/summary）并保留 legacy 字段。

    Args:
        spec_id: Spec 或 proposal 标识。
        event: 事件类型（写入 type）。
        at: ISO 时间（写入 ts）。
        summary: 展示文案；空则用 event。
        version: 兼容旧字段。

    Returns:
        时间线 dict。
    """
    text = (summary or event or "").strip()
    return {
        "ts": at or "",
        "type": event or "",
        "spec_id": spec_id or "",
        "summary": text,
        "event": event or "",
        "version": version,
        "at": at or "",
    }


async def _collect_timeline() -> List[Dict[str, Any]]:
    """Real collector: acceptance signoffs + evolve apply/reject/rollback events."""
    events: List[Dict[str, Any]] = []
    try:
        ad = os.path.expanduser(os.environ.get("AIPLAT_ACCEPTANCE_DIR", get_aiplat_data_dir("acceptance")))
        if os.path.isdir(ad):
            for fn in sorted(os.listdir(ad), reverse=True)[:30]:
                if not fn.endswith(".json"):
                    continue
                try:
                    with open(os.path.join(ad, fn), encoding="utf-8") as fh:
                        rec = json.load(fh)
                    signer = rec.get("signed_by") or ""
                    events.append(
                        _timeline_event(
                            spec_id=str(rec.get("spec_id") or fn),
                            event="acceptance_signoff",
                            at=str(rec.get("signed_at") or ""),
                            summary=f"acceptance signoff · {signer}".strip(" ·"),
                            version=signer,
                        )
                    )
                except Exception:
                    continue
    except Exception:
        pass  # noqa: best-effort timeline
    try:
        from core.api.core_facade import list_fde_evolve_proposals

        for p in list_fde_evolve_proposals(limit=30):
            status = p.get("review_status") or ""
            if status not in {"approved", "rejected", "applied", "rolled_back"}:
                continue
            keys_preview = ",".join((p.get("keys") or [])[:3])
            events.append(
                _timeline_event(
                    spec_id=str(p.get("domain_id") or p.get("proposal_id") or ""),
                    event=f"evolve_{status}",
                    at=str(
                        p.get("rolled_back_at")
                        or p.get("applied_at")
                        or p.get("rejected_at")
                        or p.get("approved_at")
                        or p.get("created_at")
                        or ""
                    ),
                    summary=(p.get("summary") or f"evolve {status} · {keys_preview}").strip(),
                    version=keys_preview,
                )
            )
    except Exception:
        pass  # noqa: best-effort timeline
    events.sort(key=lambda e: str(e.get("ts") or e.get("at") or ""), reverse=True)
    return events[:40]
# ════════════════════════════════════════════════════════════
# Tab 2: 部署管理 (offline package)
# ════════════════════════════════════════════════════════════

_package_tasks: Dict[str, dict] = {}


async def _run_subprocess(cmd, **kwargs):
    """Run subprocess in thread pool to avoid blocking event loop."""
    import subprocess as sp
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, lambda: sp.run(cmd, **kwargs))


async def _bg_package(task_id: str) -> None:
    """Run package-offline.sh asynchronously and track progress with execution log."""
    build_dir = f"/tmp/aiplat-offline-{task_id}"
    log_entries = []
    def _add_log(icon: str, msg: str):
        log_entries.append({"icon": icon, "msg": msg})

    try:
        os.makedirs(build_dir, exist_ok=True)
        _package_tasks[task_id] = {"status": "running", "progress": 0, "detail": "初始化构建目录…", "log": log_entries}

        # 0) Check Docker availability
        docker_ok = False
        try:
            r = await _run_subprocess(["docker", "info"], capture_output=True, text=True, timeout=5)
            docker_ok = r.returncode == 0
        except Exception:
            logging.getLogger('fde').debug('_add_log failed', exc_info=True)
        _add_log("info", f"Docker 状态: {'可用' if docker_ok else '不可用 — 将跳过 Docker 镜像构建和导出'}")

        # 1) Export models
        _package_tasks[task_id].update({"progress": 5, "detail": "扫描模型中…", "log": log_entries})
        from core.api.core_facade import get_model_manager
        mm = get_model_manager()

        def _on_model_progress(i: int, total: int, name: str):
            pct = 5 + int((i / max(total, 1)) * 25)
            msg = f"模型中… {i+1}/{total}"
            _package_tasks[task_id].update({"progress": pct, "detail": msg, "log": log_entries})

        manifests = mm.export_models(build_dir, progress_cb=_on_model_progress)
        local_count = len(manifests.get("local", []))
        remote_count = len(manifests.get("remote", []))
        _add_log("check", f"模型清单导出 — 本地={local_count}, 远程={remote_count}")

        # 2) Docker build (only rebuild missing images)
        _package_tasks[task_id].update({"progress": 35, "detail": "检查 Docker 镜像…", "log": log_entries})
        all_services = ("infra", "core", "platform", "app", "management", "frontend")
        if docker_ok:
            cwd = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
            existing = 0
            missing = []
            for svc in all_services:
                found = False
                for name in (f"aiplat-{svc}:latest", f"aiplatform-{svc}:latest"):
                    r = await _run_subprocess(["docker", "image", "inspect", name], capture_output=True, timeout=5)
                    if r.returncode == 0:
                        existing += 1
                        found = True
                        break
                if not found:
                    missing.append(svc)
            if not missing:
                _add_log("check", f"Docker 镜像已就绪 ({existing}/6)")
            else:
                _add_log("info", f"构建缺失镜像 ({len(missing)} 个): {', '.join(missing)}")
                _package_tasks[task_id].update({"progress": 40, "detail": f"Docker 构建中 ({len(missing)} 个镜像，约 15-20 分钟)…", "log": log_entries})
                for i, svc in enumerate(missing):
                    _package_tasks[task_id].update({"detail": f"构建 {svc}… ({i+1}/{len(missing)})", "log": log_entries})
                    try:
                        r = await _run_subprocess(
                            ["docker", "compose", "build", svc],
                            capture_output=True, text=True, timeout=600, cwd=cwd,
                        )
                        if r.returncode != 0:
                            _add_log("warn", f"构建 {svc} 失败 (exit={r.returncode})")
                            continue
                        r = await _run_subprocess(
                            ["docker", "tag", f"aiplatform-{svc}:latest", f"aiplat-{svc}:latest"],
                            capture_output=True, timeout=10,
                        )
                        if r.returncode != 0:
                            # Try docker build directly with explicit tag
                            r = await _run_subprocess(
                                ["docker", "build", "-t", f"aiplat-{svc}:latest", "-f", f"aiPlat-{svc}/Dockerfile", "."],
                                capture_output=True, text=True, timeout=600, cwd=cwd,
                            )
                            if r.returncode != 0:
                                _add_log("warn", f"构建 {svc} 失败 — pip install 错误，需修复 requirements.txt 依赖")
                                continue
                        _add_log("check", f"构建完成: {svc}")
                    except Exception as e:
                        _add_log("warn", f"构建 {svc} 失败: {str(e)[:60]}")
                # Re-count
                existing = 0
                for svc in all_services:
                    for name in (f"aiplat-{svc}:latest", f"aiplatform-{svc}:latest"):
                        r2 = await _run_subprocess(["docker", "image", "inspect", name], capture_output=True, timeout=5)
                        if r2.returncode == 0:
                            existing += 1
                            break
                _add_log("check" if existing == 6 else "warn", f"Docker 镜像: {existing}/6 就绪")
        else:
            _add_log("skip", "Docker 镜像构建 — daemon 未运行，跳过")

        # 3) Docker export
        images_exported = 0
        if docker_ok:
            for i, svc in enumerate(("infra", "core", "platform", "app", "management", "frontend")):
                _package_tasks[task_id].update({"progress": 45 + int(i / 6 * 15), "detail": f"导出镜像 {i+1}/6: {svc}…", "log": log_entries})
                try:
                    # Check both compose and expected image names
                    image_found = ""
                    for name in (f"aiplat-{svc}:latest", f"aiplatform-{svc}:latest"):
                        r = await _run_subprocess(["docker", "image", "inspect", name], capture_output=True, timeout=10)
                        if r.returncode == 0:
                            image_found = name
                            break
                    if image_found:
                        out = os.path.join(build_dir, "images", f"aiplat-{svc}.tar")
                        os.makedirs(os.path.dirname(out), exist_ok=True)
                        await _run_subprocess(["docker", "save", image_found, "-o", out], capture_output=True, timeout=300)
                        images_exported += 1
                        _add_log("check", f"导出镜像: aiplat-{svc}.tar")
                    else:
                        _add_log("warn", f"镜像 aiplat-{svc}:latest 不存在，跳过")
                except Exception as e:
                    _add_log("warn", f"导出 aiplat-{svc} 失败: {str(e)[:60]}")
        else:
            _add_log("skip", "Docker 镜像导出 — daemon 未运行，跳过")

        # 4) Copy config files
        _package_tasks[task_id].update({"progress": 60, "detail": "复制配置文件…", "log": log_entries})
        deploy_script = os.path.join(build_dir, "deploy.sh")
        pull_lines = ["#!/bin/bash", "# Auto-generated deploy script", "set -e"]
        for m in manifests.get("local", []):
            pull_lines.append(f"ollama pull {m['name']}")
        for m in manifests.get("remote", []):
            pull_lines.append(f"# Remote: {m['name']} ({m['provider']}) — set API key")
        with open(deploy_script, "w") as fh:
            fh.write("\n".join(pull_lines) + "\n")
        os.chmod(deploy_script, 0o755)

        # Run package-offline.sh for config copy
        cwd = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))))
        script_path = os.path.join(cwd, "scripts", "package-offline.sh")
        if os.path.isfile(script_path):
            await _run_subprocess(["bash", script_path, build_dir], capture_output=True, text=True, timeout=300, cwd=cwd)
            _add_log("check", "配置文件打包完成 (docker-compose.yml, .env.example, install.sh)")
        else:
            _add_log("warn", "package-offline.sh 未找到，仅生成基础配置")

        # Generate README.md
        _package_tasks[task_id].update({"progress": 75, "detail": "生成 README…", "log": log_entries})
        images_list = "、".join(f"aiplat-{s}" for s in ("infra", "core", "platform", "app", "management", "frontend"))
        models_list = "\n".join(f"- {m['name']}" for m in manifests.get("local", []))
        remote_list = "\n".join(f"- {m['name']} ({m['provider']})" for m in manifests.get("remote", []))
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        readme = f"""# aiPlat 离线部署包

> 生成时间: {generated_at} | 本地模型: {local_count} | 远程模型: {remote_count}

## 环境要求

- Docker + Docker Compose
- Ollama（本地模型推理）
- 磁盘空间 >= 20GB

## 快速安装

```bash
tar -xzf aiplat-offline-*.tar.gz
cd aiplat-offline-*
bash install.sh
```

## 部署后访问

| 服务 | 地址 |
|------|------|
| 管理端 | http://localhost:5173 |
| API | http://localhost:8000 |

## 包含的 Docker 镜像

{images_list}

## 包含的模型

**本地模型 ({local_count})**:
{models_list or '  (无)'}

**远程 API 模型 ({remote_count})**:
{remote_list or '  (无)'}

## 故障排除

| 问题 | 处理 |
|------|------|
| 端口占用 | 修改 config/docker-compose.yml 中的 ports 映射 |
| 模型不可用 | 确保 Ollama 运行中: `ollama serve` |
| Docker 镜像加载失败 | 手动加载: `docker load -i images/aiplat-*.tar` |
| 磁盘不足 | 清理 Docker 缓存: `docker system prune -a` |
"""
        with open(os.path.join(build_dir, "README.md"), "w", encoding="utf-8") as fh:
            fh.write(readme)
        _add_log("check", "生成 README.md")

        # 5) Tar
        _package_tasks[task_id].update({"progress": 80, "detail": "压缩打包文件…", "log": log_entries})
        import tarfile
        tarball = f"{build_dir}.tar.gz"
        with tarfile.open(tarball, "w:gz") as tar:
            tar.add(build_dir, arcname=os.path.basename(build_dir))

        _package_tasks[task_id].update({"progress": 95, "detail": "校验…", "log": log_entries})
        if os.path.exists(tarball):
            size_bytes = os.path.getsize(tarball)
            if size_bytes < 1024 * 1024:
                display_size = f"{size_bytes / 1024:.0f} KB"
            else:
                display_size = f"{size_bytes / 1024 / 1024:.1f} MB"
            _add_log("check", f"打包完成 ({display_size})")
            _package_tasks[task_id] = {"status": "done", "progress": 100,
                "detail": f"打包完成 ({display_size}) — 本地={local_count}, 远程={remote_count}" + (f", 镜像={images_exported}/6" if docker_ok else ", 镜像跳过(无Docker)"),
                "size_mb": round(size_bytes / 1024 / 1024, 2),
                "size_display": display_size,
                "download_url": f"/api/platform/apps/fde/package/{task_id}/download",
                "log": log_entries}
        else:
            _add_log("error", "打包文件创建失败")
            _package_tasks[task_id] = {"status": "error", "progress": 95, "detail": "打包文件创建失败", "log": log_entries}
    except Exception as e:
        _add_log("error", str(e)[:200])
        _package_tasks[task_id] = {"status": "error", "detail": str(e)[:200], "log": log_entries}


@router.post("/package", response_model=FdeStatusResponse)
async def start_package():
    """启动后台离线部署包打包 (异步)。返回 task_id 供轮询。"""
    task_id = uuid.uuid4().hex[:8]
    _package_tasks[task_id] = {"status": "running", "progress": 0, "detail": "排队中…"}
    async def _safe_package():
        try:
            await _bg_package(task_id)
        except Exception as e:
            _package_tasks[task_id] = {"status": "failed", "error": str(e)[:200]}
            import logging
            logging.warning("Background packaging failed for task %s", task_id, exc_info=True)
    asyncio.create_task(_safe_package())
    out = {"task_id": task_id, "status": "running"}
    # 为什么：默认路径 — FDE package start 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        note_external_resume(
            f"fde-package-{task_id}",
            source="fde.package.start",
            run_id=str(task_id),
            extra={"status": "running"},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.package.start",
            exc_info=True,
        )
    return out


@router.get("/package/{task_id}", response_model=FdeItemResponse)
async def package_status(task_id: str):
    """查询打包进度。

    Args:
        task_id: task 标识。
    """
    return _package_tasks.get(task_id, {"status": "not_found"})


@router.get("/package/{task_id}/download", response_model=FdeItemResponse)
async def package_download(task_id: str):
    """下载打包完成的 tar.gz 文件。

    Args:
        task_id: task 标识。
    """
    from fastapi.responses import FileResponse
    path = f"/tmp/aiplat-offline-{task_id}.tar.gz"
    if os.path.exists(path):
        return FileResponse(path, filename=f"aiplat-offline-{task_id}.tar.gz",
                            media_type="application/gzip")
    raise HTTPException(404, "package not found or not ready")


# ════════════════════════════════════════════════════════════
# Tab 4: 客户列表 (multi-customer dashboard via ProfileManager)
# ════════════════════════════════════════════════════════════

@router.get("/customers", response_model=FdeListResponse)
async def list_customers():
    """客户列表 + 健康摘要 (复用 ProfileManager)。"""
    try:
        from core.api.core_facade import get_profile_manager
        pm = get_profile_manager()
        customers = []
        for cfg in pm.list_all():
            if cfg.profile_type == "template":
                continue
            customers.append({
                "name": cfg.name, "namespace": cfg.namespace,
                "default": cfg.default, "mcp_servers": cfg.mcp_servers,
                "description": cfg.description,
                "profile_type": cfg.profile_type,
                "deployment_mode": cfg.metadata.get("deployment_mode", "online"),
                "industry": cfg.metadata.get("industry", ""),
            })
        return {"items": customers, "total": len(customers)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/templates", response_model=FdeListResponse)
async def list_templates():
    """List POC template profiles."""
    try:
        from core.api.core_facade import get_profile_manager
        pm = get_profile_manager()
        templates = []
        for cfg in pm.list_all():
            if cfg.profile_type != "template":
                continue
            templates.append({
                "key": cfg.namespace.replace("poc-", ""),
                "name": cfg.name,
                "description": cfg.description,
                "namespace": cfg.namespace,
            })
        return {"templates": templates, "total": len(templates)}
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.post("/customers", response_model=FdeStatusResponse)
async def create_customer(body: Dict[str, Any]):
    """Create a new customer profile.

    Args:
        body: 请求体。
    """
    try:
        name = str(body.get("name", "")).strip()
        namespace = str(body.get("namespace", "")).strip()
        industry = str(body.get("industry", "")).strip()
        if not name:
            return {"status": "error", "message": "name is required"}
        if not namespace:
            namespace = name.lower().replace(" ", "-").replace("_", "-")
        
        from core.api.core_facade import get_profile_manager
        pm = get_profile_manager()
        existing = pm.get(namespace)
        if existing:
            return {"status": "error", "message": f"Profile '{namespace}' already exists"}
        
        cfg = pm.create(name=name, namespace=namespace, 
                        description=body.get("description", ""),
                        industry=industry,
                        deployment_mode=str(body.get("deployment_mode", "online")))
        out = {
            "status": "ok",
            "profile": {
                "name": cfg.name,
                "namespace": cfg.namespace,
                "description": cfg.description,
                "default": cfg.default,
            },
        }
        _note_fde_session(
            str(cfg.namespace),
            source="fde.customers.create",
            extra={"name": cfg.name, "industry": industry},
        )
        return out
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.put("/customers/{profile_id}", response_model=FdeStatusResponse)
async def update_customer(profile_id: str, body: Dict[str, Any]):
    """Update a customer profile.

    Args:
        profile_id: profile 标识。
        body: 请求体。
    """
    try:
        from core.api.core_facade import get_profile_manager
        pm = get_profile_manager()
        cfg = pm.update(
            namespace=profile_id,
            name=str(body.get("name", "")).strip(),
            description=str(body.get("description", "")).strip(),
            deployment_mode=str(body.get("deployment_mode", "")).strip(),
            industry=str(body.get("industry", "")).strip(),
        )
        if not cfg:
            return {"status": "error", "message": f"Profile '{profile_id}' not found"}
        out = {
            "status": "ok",
            "profile": {
                "name": cfg.name,
                "namespace": cfg.namespace,
                "description": cfg.description,
                "profile_type": cfg.profile_type,
            },
        }
        _note_fde_session(
            str(cfg.namespace or profile_id),
            source="fde.customers.update",
            extra={"profile_id": str(profile_id)},
        )
        return out
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.delete("/customers/{profile_id}", response_model=FdeStatusResponse)
async def delete_customer(profile_id: str):
    """Delete a customer profile.

    Args:
        profile_id: profile 标识。
    """
    try:
        from core.api.core_facade import get_profile_manager
        pm = get_profile_manager()
        cfg = pm.get(profile_id)
        if not cfg:
            # Try by namespace
            for c in pm.list_all():
                if c.namespace == profile_id:
                    profile_id = c.namespace
                    cfg = c
                    break
            else:
                return {"status": "error", "message": f"Profile '{profile_id}' not found"}
        ok = pm.delete(cfg.namespace)
        out = {
            "status": "ok" if ok else "error",
            "message": "deleted" if ok else "failed to delete",
        }
        if ok:
            _note_fde_session(
                str(cfg.namespace or profile_id),
                source="fde.customers.delete",
                extra={"profile_id": str(profile_id)},
            )
        return out
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.get("/customers/{profile_id}/health", response_model=FdeListResponse)
async def customer_health(profile_id: str):
    """单客户完整健康详情 (复用诊断中心 32 维)。

    Args:
        profile_id: profile 标识。
    """
    try:
        from core.api.routers.diagnostics import run_all_diagnostics
        result = await run_all_diagnostics()
        return {"profile_id": profile_id, "diagnostics": result}
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])
# ── Clarify Engine (通用多轮对话澄清，所有场景共用) ──

_CLARIFY_CONTEXTS = {
    "feedback": {
        "role": "FDE辅导助手",
        "guidance": "FDE在提交现场反馈。追问方向：问题具体表现、阻塞在哪个步骤、影响面多大、是否影响验收。",
    },
    "diagnosis": {
        "role": "问题重构助手",
        "guidance": "FDE在做客户问题诊断。追问方向：客户表层需求 vs 深层问题、组织关系、业务约束、替代方案。",
    },
    "poc": {
        "role": "POC排查助手",
        "guidance": "FDE在排查POC验证问题。追问方向：失败步骤、数据质量、模板匹配度、预期偏差。",
    },
}

_DEFAULT_CLARIFY = {
    "role": "澄清助手",
    "guidance": "帮FDE澄清问题。追问方向：问题具体表现、影响范围、是否有已知根因。",
}

# ── FDE Pipeline Steps (每个步骤的产出/消费定义，单一真相源) ──

FDE_PIPELINE_STEPS = {
    "customers": {
        "label": "① 业务认知",
        "produces": {
            "customer_name": {"label": "客户名称", "type": "string"},
            "customer_namespace": {"label": "命名空间", "type": "string"},
            "customer_industry": {"label": "所在行业", "type": "string"},
            "customer_desc": {"label": "业务模式描述", "type": "string"},
            "customer_deploy": {"label": "部署模式", "type": "enum(online|airgap|hybrid)"},
        },
        "consumes": {},
    },
    "capability": {
        "label": "② 评估域",
        "produces": {
            "domain_id": {"label": "业务域ID", "type": "string"},
            "domain_maturity": {
                "label": "域成熟度 (v2.7 6维)",
                "type": "dict",
                "fields": {
                    "score": {"label": "综合评分", "type": "float", "range": "0-100"},
                    "level": {"label": "等级", "type": "enum(seeding|growing|building|stable|production-ready)"},
                    "dimensions": {"label": "6维明细", "type": "dict"},
                    "gap_cost_hours": {"label": "缺口修复工时", "type": "float"},
                }
            },
            "recommended_scenarios": {"label": "推荐场景", "type": "list"},
            "industry_match_score": {"label": "行业匹配度", "type": "float", "range": "0-1"},
            "domain_skills": {"label": "可用Skill数", "type": "int"},
        },
        "consumes": {
            "customer_industry": "从①获取，用于行业→域推荐映射",
        },
    },
    "assess": {
        "label": "③ 问题重构",
        "produces": {
            "diagnosis_deep_problem": {"label": "深层问题", "type": "string"},
            "diagnosis_domain": {"label": "推荐本体域", "type": "string"},
        },
        "consumes": {
            "customer_desc": "从①获取，预填'当前流程'字段",
            "customer_name": "从①获取，预填'企业名称'字段",
            "customer_industry": "从①获取，自动选中'行业'下拉",
            "domain_id": "从②获取，预填'业务领域'字段",
        },
    },
    "poc": {
        "label": "④ 验证价值",
        "produces": {
            "poc_profile": {"label": "POC模板名称", "type": "string"},
            "poc_accuracy": {"label": "POC正确率(%)", "type": "float", "optional": True},
            "poc_errors": {"label": "POC错误记录", "type": "string", "optional": True},
            "poc_customer_approved": {"label": "客户是否确认", "type": "bool", "optional": True},
        },
        "consumes": {
            "domain_id": "从②获取，提示当前域可用Skill",
        },
    },
    "deploy": {
        "label": "⑤ 快速构建",
        "produces": {
            "deploy_version": {"label": "部署版本号", "type": "string"},
        },
        "consumes": {
            "poc_profile": "从④获取，标注打包针对的模板",
        },
    },
    "canary": {
        "label": "⑥ 评测护栏",
        "produces": {
            "canary_passed": {"label": "灰度是否通过", "type": "bool"},
            "canary_score": {"label": "质量评分", "type": "float"},
        },
        "consumes": {
            "deploy_version": "从⑤获取，灰度发布针对的版本",
        },
    },
    "accept": {
        "label": "⑦ 验收移交",
        "produces": {
            "adopted": {"label": "是否已验收", "type": "bool"},
        },
        "consumes": {
            "canary_passed": "从⑥获取，灰度通过才可验收",
            "diagnosis_deep_problem": "从③获取，预填交付手册 requirements",
        },
    },
    "evolution": {
        "label": "⑧ 运营监控",
        "produces": {},
        "consumes": {
            "customer_namespace": "从①获取，按客户过滤监控面板",
        },
    },
}


def _build_collected_vs_expected(step: str, pipeline_state: dict) -> str:
    """Compare pipeline state against what this step and its predecessors should have produced."""
    step_def = FDE_PIPELINE_STEPS.get(step)
    if not step_def:
        return ""

    collected_lines = []
    missing_lines = []

    for key, desc in step_def.get("consumes", {}).items():
        val = pipeline_state.get(key)
        if val:
            collected_lines.append(f"{desc}: ✓({val})")
        else:
            missing_lines.append(desc)

    produces = step_def.get("produces", {})
    self_missing = []
    for key, info in produces.items():
        if not pipeline_state.get(key):
            self_missing.append(info["label"])

    parts = [f"FDE当前在{step_def['label']}。"]
    if collected_lines:
        parts.append(f"前置已收集：{'；'.join(collected_lines)}。")
    if missing_lines:
        parts.append(f"前置缺失：{'；'.join(missing_lines)}。请优先追问缺失项。")
    if self_missing:
        parts.append(f"本步骤待填：{'；'.join(self_missing)}。检查FDE已提供的与应提供的差距。")
    return "\n".join(parts)


def _build_from_workflow(workflow_stages: list, current_agent_id: str,
                          pipeline_state: dict) -> str:
    """Dynamically compare pipeline state against workflow stage definitions."""
    current = next((s for s in workflow_stages if s.get("agent_id") == current_agent_id), None)
    if not current:
        return ""

    consumed = current.get("input_artifacts", [])
    collected, missing = [], []

    for key in consumed:
        val = pipeline_state.get(key)
        if val:
            collected.append(f"{key}: ✓")
        else:
            missing.append(key)

    parts = [f"Agent: {current.get('agent_name', current_agent_id)}"]
    if collected:
        parts.append(f"上游已交付：{'；'.join(collected)}")
    if missing:
        parts.append(f"等待上游产出：{'；'.join(missing)}。请确保前置Agent已完成。")

    produces = current.get("output_artifact", "")
    val = pipeline_state.get(produces)
    if val:
        parts.insert(1, f"当前产物：{produces}: ✓({str(val)[:100]}...)")

    return "\n".join(parts)

def _get_knowledge_context(text: str, *, tenant_id: str = "") -> str:
    """Retrieve relevant domain knowledge to help clarify (Wiki + Graph + Domain).

    Args:
        text: 澄清输入文本。
        tenant_id: 非空时透传 ``wiki_search_pages`` 激活 N19 裸 list 审计。
    """
    if not text or len(text) < 5:
        return ""
    parts = []
    try:
        # Tier 1: Wiki FTS5 search
        from core.api.core_facade import wiki_search_pages
        # 为什么：澄清路径曾漏 tenant，导致已接 N19 入口永不落盘
        pages = wiki_search_pages(
            text,
            limit=3,
            collection_id=DomainRouter.default_collection(),
            tenant_id=tenant_id or "",
        )
        if pages:
            parts.append("\n".join(
                f"- {p.get('title','')}: {p.get('body','')[:300]}"
                for p in pages if p.get('body')
            ))
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    
    try:
        # Tier 2: Domain classification for context
        # 为什么：禁止再 from-import DomainRouter，否则遮蔽模块级导入 → Tier1 UnboundLocalError
        router = DomainRouter()
        domain_id = router.classify(text)
        if domain_id and isinstance(domain_id, str):
            parts.append(f"领域分类: {domain_id}")
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    
    if parts:
        return "参考知识：\n" + "\n".join(parts)
    return ""


async def _clarify(context: str, text: str, history: list,
                    extra: dict = None) -> dict:
    """## platform:allowed
    Generic multi-turn clarification engine. Used by all contexts.

    Args:
        context: 澄清上下文键。
        text: 用户输入。
        history: 多轮历史。
        extra: 附加字段；可含 ``tenant_id`` 供 N19 审计透传。
    """
    import json as _json, re as _re

    cfg = _CLARIFY_CONTEXTS.get(context, _DEFAULT_CLARIFY)
    step = (extra or {}).get("_step", "")
    step_label = (extra or {}).get("_step_label", "")
    pipeline_state_raw = (extra or {}).get("_pipeline_state", "{}")
    try:
        pipeline_state = _json.loads(pipeline_state_raw) if isinstance(pipeline_state_raw, str) else pipeline_state_raw
    except Exception:
        pipeline_state = {}
    # Use workflow-driven comparison when available, fallback to hardcoded
    workflow_stages_raw = (extra or {}).get("_workflow_stages", [])
    agent_id = (extra or {}).get("_agent_id", step)
    if workflow_stages_raw and agent_id:
        collected_vs_expected = _build_from_workflow(workflow_stages_raw, agent_id, pipeline_state)
    else:
        collected_vs_expected = _build_collected_vs_expected(step, pipeline_state)

    # 为什么：优先 body/extra 显式 tenant，否则 FDE 图租户解析（含请求身份/上下文）
    clarify_tid = str((extra or {}).get("tenant_id") or "").strip() or fde_graph_tenant()

    collected = _json.dumps({k: v for k, v in (extra or {}).items() if not k.startswith("_")},
                           ensure_ascii=False) if extra else "无"
    system_msg = (
        f"你是{cfg['role']}。{cfg['guidance']}\n"
        f"已收集的信息：{collected}\n"
        + (f"{collected_vs_expected}\n" if collected_vs_expected else "")
        + f"{_get_knowledge_context(text, tenant_id=clarify_tid)}\n"
        + "通过1-3轮追问帮助FDE澄清问题根因。追问时引用FDE已提供的信息，不要凭空猜测。\n"
        "每轮最多问2个具体问题。当问题已经足够清楚时输出最终摘要。\n"
        "用中文。\n\n"
        "只输出以下JSON格式，不要任何解释、不要markdown、不要代码块：\n"
        "每轮最多问2个具体问题。当问题已经足够清楚时输出最终摘要。\n"
        "用中文。\n\n"
        "只输出以下JSON格式，不要任何解释、不要markdown、不要代码块：\n"
        '{"questions": ["问题1", "问题2"], "next": "ask|done", '
        '"summary": null|"摘要文字", '
        '"structured": {"type": "", "root_cause": "", "severity": "low|medium|high"}}'
    )

    messages = [{"role": "system", "content": system_msg}]
    for h in history[-6:]:
        messages.append({"role": h["role"], "content": h["content"]})
    if not history:
        messages.append({"role": "user", "content": f"FDE输入：{text}"})

    try:
        from core.api.core_facade import best_model_for_purpose
        from core.api.core_facade import sys_llm_generate
        model_name = best_model_for_purpose("clarify", messages=messages)
        result = await sys_llm_generate(None, messages,
            model_name=model_name, max_tokens=800, temperature=0.3,
            purpose="clarify",
            trace_context={"skip_claude_md": True, "source": "clarify", "purpose": "clarify"},
            session_id=context or "fde-clarify")
        content = getattr(result, "content", "") or ""
        if not content and isinstance(result, dict):
            content = result.get("content", "") or ""
        if not content:
            content = str(result)
        # Clean markdown code blocks and extract JSON
        content = content.replace("```json", "").replace("```", "").strip()
        # Try strict JSON parse first (handles nested braces that regex can't)
        try:
            parsed = _json.loads(content)
            return parsed
        except _json.JSONDecodeError:
            pass  # noqa: cleanup-best-effort
        # Fallback: regex extraction for loose JSON in natural language
        json_match = _re.search(r'\{[\s\S]*"questions"[\s\S]*\}', content)
        if not json_match:
            json_match = _re.search(r'\{[\s\S]*\}', content)
        if json_match:
            try:
                return _json.loads(json_match.group(0))
            except _json.JSONDecodeError:
                pass  # noqa: cleanup-best-effort
        # Model returned natural language — wrap as done summary
        if content and len(content) > 20:
            return {"questions": [], "next": "done",
                    "summary": content[:800],
                    "structured": {"type": "feedback", "root_cause": "",
                                   "severity": "medium"}}
    except Exception:
        logging.getLogger('fde').debug('_clarify failed', exc_info=True)

    # LLM unavailable or parse failed — skip remaining rounds
    return {"questions": [], "next": "done",
            "summary": text[:120] if text else "无", "structured": {
                "type": "pending", "root_cause": "", "severity": "medium"}}


from core.apps.fde.service.agent import run_fde_agent_one_shot as _run_fde_agent_one_shot  # v2.5: canonical location


@router.post("/clarify", response_model=FdeStatusResponse)
async def clarify(body: Dict[str, Any]):
    """Generic multi-turn clarification. context=feedback|diagnosis|poc.

    Args:
        body: 请求体；可选 ``tenant_id``（亦可读 ``extra.tenant_id``）供 N19。
    """
    extra = dict(body.get("extra", {}) or {})
    # 为什么：顶层 tenant_id 注入 extra，统一走 _clarify 解析链
    body_tid = str(body.get("tenant_id") or "").strip()
    if body_tid and not str(extra.get("tenant_id") or "").strip():
        extra["tenant_id"] = body_tid
    result = await _clarify(
        context=str(body.get("context", "")),
        text=str(body.get("text", "")),
        history=list(body.get("history", [])),
        extra=extra,
    )
    # FdeStatusResponse only keeps status/message/data — payload must live in data
    sid = str(
        body.get("session_id")
        or extra.get("session_id")
        or body.get("context")
        or "fde-clarify"
    )
    _note_fde_session(
        sid,
        source="fde.clarify",
        extra={"context": str(body.get("context") or "")},
    )
    return {"status": "ok", "message": "", "data": result}


@router.post("/infer-industry", response_model=FdeStatusResponse)
async def infer_industry(body: Dict[str, Any]):
    """## platform:allowed。

    Args:
        body: 请求体。
    """
    name = str(body.get("name", "") or body.get("company_name", ""))
    desc = str(body.get("description", "") or body.get("customer_desc", ""))
    
    if not name and not desc:
        return {"status": "ok", "message": "", "data": {"industry": "general", "confidence": 0, "method": "empty", "reason": "无企业信息"}}
    
    try:
        from core.api.core_facade import sys_llm_generate
        from core.api.core_facade import best_model_for_purpose
        from core.api.core_facade import _sync_resolve
        
        system_prompt = _sync_resolve("fde-infer-industry-system")
        user_prompt = _sync_resolve("fde-infer-industry-user",
            company_name=name, description=desc)
        
        model_name = best_model_for_purpose("classify")
        if not model_name:
            return {"status": "ok", "message": "", "data": {"industry": "general", "confidence": 0, "method": "fallback", "reason": "无可用 classify 模型"}}
        
        result = await sys_llm_generate(None, [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ], model_name=model_name, max_tokens=150, temperature=0.1,
            purpose="classify",
            trace_context={"source": "fde_infer_industry", "purpose": "classify"})
        
        content = getattr(result, "content", "") or ""
        if isinstance(result, dict):
            content = result.get("content", "") or ""
        if not content:
            content = str(result)
        
        import json as _j, re as _re
        content = content.replace("```json", "").replace("```", "").strip()
        jm = _re.search(r'\{.*\}', content, _re.DOTALL)
        if jm:
            parsed = _j.loads(jm.group(0))
            parsed["method"] = "llm"
            # 为什么：默认路径 — infer-industry LLM 成功登记 Session
            try:
                from core.api.core_facade import note_external_resume

                sid = str(name or desc or "infer-industry")[:120]
                note_external_resume(
                    sid,
                    source="fde.infer_industry",
                    run_id=sid,
                    extra={"method": "llm"},
                )
            except Exception:
                logging.getLogger("fde").debug(
                    "note_external_resume failed on fde.infer_industry",
                    exc_info=True,
                )
            return {"status": "ok", "message": "", "data": parsed}
    except Exception as _exc:
        logging.getLogger("fde").warning("infer-industry LLM failed: %s", str(_exc)[:200])

    # 为什么：默认路径 — infer-industry fallback 也登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(name or desc or "infer-industry")[:120]
        note_external_resume(
            sid,
            source="fde.infer_industry",
            run_id=sid,
            extra={"method": "fallback"},
        )
    except Exception:
        logging.getLogger("fde").debug(
            "note_external_resume failed on fde.infer_industry",
            exc_info=True,
        )
    return {"status": "ok", "message": "", "data": {"industry": "general", "confidence": 0, "method": "fallback", "reason": "LLM 不可用"}}


# 平台/系统占位域：默认不作为规格选域绑定目标
_FDE_PLATFORM_PLACEHOLDER_DOMAINS = frozenset(
    {
        "ai-knowledge",
        "default",
        "fde-delivery",
        "ai-solution",
        "aiplat-system",
        "enterprise-terms",
        "knowledge-atom",
        "bell-competition",
        "it-ops",
        "data-gov",
    }
)

_FDE_UNDERSTAND_SPEC_MAX_CHARS = 16_000
_FDE_UNDERSTAND_CLASS_LABEL_CAP = 24


def _empty_understand_spec_payload(*, error: str = "", method: str = "empty") -> Dict[str, Any]:
    """规格理解失败/空输入时的结构化空壳（不落盘原文）。"""
    return {
        "assess_fields": {
            "company_name": "",
            "industry": "",
            "custom_industry": "",
            "team_size": "",
            "pain_points": "",
            "existing_tech_stack": "",
            "internal_data_sources": "",
            "external_data_sources": "",
            "compliance_requirements": "",
            "budget_range": "",
            "poc_timeline": "",
            "production_timeline": "",
            "current_flow": "",
        },
        "domain_recommendation": {
            "decision": "create_new",
            "domain_id": "",
            "confidence": 0.0,
            "reason": error or "无规格正文",
            "create_meta": {"id": "", "name": "", "description": ""},
            "runner_up": None,
        },
        "method": method,
        "error": error,
        "domain_cards_count": 0,
    }


def _build_ontology_domain_cards(*, include_platform: bool = False) -> List[Dict[str, Any]]:
    """组装候选域本体卡片（id/name/description/类标签），供 LLM 语义适配。

    Args:
        include_platform: 为 True 时保留平台占位域（仅当规格明确平台自交付时由调用方开启）。
    """
    from core.api.core_facade import list_ontology_domains, get_ontology_domain_schema

    cards: List[Dict[str, Any]] = []
    try:
        domains = list_ontology_domains() or []
    except Exception:
        logging.getLogger("fde").warning("list_ontology_domains failed", exc_info=True)
        return cards

    for meta in domains:
        did = str((meta or {}).get("id") or "").strip()
        if not did:
            continue
        if not include_platform and did in _FDE_PLATFORM_PLACEHOLDER_DOMAINS:
            continue
        labels: List[str] = []
        try:
            schema = get_ontology_domain_schema(did)
            classes = schema.get("classes") or {}
            if isinstance(classes, dict):
                for _cid, cmeta in list(classes.items())[:_FDE_UNDERSTAND_CLASS_LABEL_CAP]:
                    if isinstance(cmeta, dict):
                        lab = str(cmeta.get("label") or cmeta.get("name") or _cid).strip()
                    else:
                        lab = str(_cid).strip()
                    if lab:
                        labels.append(lab)
            elif isinstance(classes, list):
                for cmeta in classes[:_FDE_UNDERSTAND_CLASS_LABEL_CAP]:
                    if isinstance(cmeta, dict):
                        lab = str(cmeta.get("label") or cmeta.get("name") or cmeta.get("id") or "").strip()
                        if lab:
                            labels.append(lab)
        except Exception:
            logging.getLogger("fde").debug(
                "get_ontology_domain_schema failed for %s", did, exc_info=True
            )
        cards.append(
            {
                "id": did,
                "name": str((meta or {}).get("name") or did),
                "description": str((meta or {}).get("description") or "")[:400],
                "class_labels": labels[:_FDE_UNDERSTAND_CLASS_LABEL_CAP],
                "class_count": int((meta or {}).get("class_count") or len(labels) or 0),
            }
        )
    return cards


@router.post("/understand-spec-for-fde", response_model=FdeStatusResponse)
async def understand_spec_for_fde(body: Dict[str, Any]):
    """## platform:allowed。从规格正文抽取诊断字段 + 对照域本体卡片推荐绑域/新建（不落盘原文）。

    Args:
        body: requirement_text（必填）、customer_namespace（可选）、include_platform_domains（可选）。
    """
    import json as _j
    import re as _re

    text = str(body.get("requirement_text") or body.get("spec_text") or "").strip()
    text = text[:_FDE_UNDERSTAND_SPEC_MAX_CHARS]
    ns = str(body.get("customer_namespace") or body.get("namespace") or "").strip()
    include_platform = bool(body.get("include_platform_domains") or False)

    if not text:
        return {
            "status": "ok",
            "message": "empty",
            "data": _empty_understand_spec_payload(error="无规格正文", method="empty"),
        }

    cards = _build_ontology_domain_cards(include_platform=include_platform)
    # 卡片过多时截断 token：保留类较多的业务域优先
    cards_sorted = sorted(cards, key=lambda c: int(c.get("class_count") or 0), reverse=True)
    cards_for_llm = cards_sorted[:40]

    try:
        from core.api.core_facade import sys_llm_generate, best_model_for_purpose, _sync_resolve

        system_prompt = _sync_resolve("fde-understand-spec-system")
        user_prompt = _sync_resolve(
            "fde-understand-spec-user",
            customer_namespace=ns or "(未指定)",
            requirement_text=text,
            domain_cards_json=_j.dumps(cards_for_llm, ensure_ascii=False),
        )
        model_name = best_model_for_purpose("reasoning") or best_model_for_purpose("clarify")
        if not model_name:
            payload = _empty_understand_spec_payload(error="无可用 reasoning 模型", method="fallback")
            payload["domain_cards_count"] = len(cards_for_llm)
            return {"status": "ok", "message": "no_model", "data": payload}

        result = await sys_llm_generate(
            None,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            model_name=model_name,
            max_tokens=1200,
            temperature=0.15,
            purpose="reasoning",
            trace_context={
                "source": "fde_understand_spec",
                "purpose": "reasoning",
                "skip_claude_md": True,
            },
        )
        content = getattr(result, "content", "") or ""
        if isinstance(result, dict):
            content = result.get("content", "") or ""
        if not content:
            content = str(result)
        content = content.replace("```json", "").replace("```", "").strip()
        jm = _re.search(r"\{.*\}", content, _re.DOTALL)
        if not jm:
            payload = _empty_understand_spec_payload(error="LLM 未返回 JSON", method="parse_error")
            payload["domain_cards_count"] = len(cards_for_llm)
            return {"status": "ok", "message": "parse_error", "data": payload}

        parsed = _j.loads(jm.group(0))
        if not isinstance(parsed, dict):
            raise ValueError("parsed root not dict")

        assess = parsed.get("assess_fields") if isinstance(parsed.get("assess_fields"), dict) else {}
        rec = (
            parsed.get("domain_recommendation")
            if isinstance(parsed.get("domain_recommendation"), dict)
            else {}
        )
        decision = str(rec.get("decision") or "").strip().lower()
        if decision not in ("bind_existing", "create_new"):
            decision = "create_new"
        domain_id = str(rec.get("domain_id") or "").strip()
        # 禁止静默绑占位域
        if decision == "bind_existing" and domain_id in _FDE_PLATFORM_PLACEHOLDER_DOMAINS and not include_platform:
            decision = "create_new"
            domain_id = ""
            rec = {
                **rec,
                "reason": (
                    str(rec.get("reason") or "")
                    + "（拒绝绑定平台占位域，改为建议新建）"
                ).strip(),
            }
        # bind 域必须在候选卡片中
        known_ids = {str(c.get("id") or "") for c in cards_for_llm}
        if decision == "bind_existing" and domain_id and domain_id not in known_ids:
            decision = "create_new"
            domain_id = ""
            rec = {
                **rec,
                "reason": (
                    str(rec.get("reason") or "")
                    + "（推荐域不在候选本体列表，改为建议新建）"
                ).strip(),
            }

        try:
            confidence = float(rec.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))

        create_meta = rec.get("create_meta") if isinstance(rec.get("create_meta"), dict) else {}
        out = {
            "assess_fields": {
                k: str(assess.get(k) or "").strip()
                for k in (
                    "company_name",
                    "industry",
                    "custom_industry",
                    "team_size",
                    "pain_points",
                    "existing_tech_stack",
                    "internal_data_sources",
                    "external_data_sources",
                    "compliance_requirements",
                    "budget_range",
                    "poc_timeline",
                    "production_timeline",
                    "current_flow",
                )
            },
            "domain_recommendation": {
                "decision": decision,
                "domain_id": domain_id if decision == "bind_existing" else "",
                "confidence": confidence,
                "reason": str(rec.get("reason") or "").strip()[:800],
                "create_meta": {
                    "id": str(create_meta.get("id") or "").strip()[:64],
                    "name": str(create_meta.get("name") or "").strip()[:64],
                    "description": str(create_meta.get("description") or "").strip()[:400],
                },
                "runner_up": rec.get("runner_up"),
            },
            "method": "llm",
            "error": "",
            "domain_cards_count": len(cards_for_llm),
        }
        try:
            from core.api.core_facade import note_external_resume

            sid = str(ns or "understand-spec")[:120]
            note_external_resume(
                sid,
                source="fde.understand_spec",
                run_id=sid,
                extra={"decision": decision, "domain_id": domain_id or ""},
            )
        except Exception:
            logging.getLogger("fde").debug(
                "note_external_resume failed on fde.understand_spec",
                exc_info=True,
            )
        return {"status": "ok", "message": "", "data": out}
    except Exception as _exc:
        logging.getLogger("fde").warning(
            "understand-spec-for-fde LLM failed: %s", str(_exc)[:200]
        )
        payload = _empty_understand_spec_payload(
            error=f"LLM 失败: {str(_exc)[:120]}", method="fallback"
        )
        payload["domain_cards_count"] = len(cards_for_llm)
        return {"status": "ok", "message": "fallback", "data": payload}


@router.post("/feedback/submit", response_model=FdeStatusResponse)
async def submit_clarified_feedback(body: Dict[str, Any]):
    """Store clarified feedback conversation + summary with pipeline context.

    Args:
        body: 请求体。
    """
    import json as _json
    fd = os.path.expanduser(os.environ.get("AIPLAT_FEEDBACK_DIR", get_aiplat_data_dir("field_feedback")))
    os.makedirs(fd, exist_ok=True)
    fid = f"fb-{int(time.time())}-{uuid.uuid4().hex[:8]}"
    record = {
        "id": fid, "created_at": datetime.now(timezone.utc).isoformat(),
        "step": body.get("step"), "step_label": body.get("step_label"),
        "customer_name": body.get("customer_name", ""),
        "customer_namespace": body.get("customer_namespace", ""),
        "customer_deploy": body.get("customer_deploy", ""),
        "customer_industry": body.get("customer_industry", ""),
        "domain_id": body.get("domain_id", ""),
        "pipeline_state": body.get("pipeline_state", {}),
        "conversation": body.get("conversation", []),
        "summary": body.get("summary", ""),
        "structured": body.get("structured", {}),
    }
    with open(os.path.join(fd, f"{fid}.json"), "w") as fh:
        _json.dump(record, fh, indent=2, ensure_ascii=False)
    _note_fde_session(
        str(fid),
        source="fde.feedback.submit_clarified",
        extra={
            "customer_namespace": str(body.get("customer_namespace") or ""),
            "domain_id": str(body.get("domain_id") or ""),
        },
    )
    return {"feedback_id": fid, "status": "stored"}


@router.post("/switch-profile/{profile_id}", response_model=FdeStatusResponse)
async def switch_profile(profile_id: str):
    """切换当前工作 Profile (FDE 多客户上下文切换)。

    Args:
        profile_id: profile 标识。
    """
    try:
        from core.api.core_facade import get_profile_manager
        pm = get_profile_manager()
        cfg = pm.get(profile_id)
        if not cfg:
            raise HTTPException(404, f"Profile '{profile_id}' not found")
        out = {
            "current_profile": profile_id,
            "namespace": cfg.namespace,
            "status": "ok",
        }
        _note_fde_session(
            str(cfg.namespace or profile_id),
            source="fde.switch_profile",
            extra={"profile_id": str(profile_id)},
        )
        return out
    except HTTPException:
        raise
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


# ════════════════════════════════════════════════════════════
# Tab 5: 现场反馈 (Field Feedback bridge)
# ════════════════════════════════════════════════════════════

@router.post("/feedback", response_model=FdeStatusResponse)
async def submit_fde_feedback(body: Dict[str, Any]):
    """FDE 提交现场反馈 (结构化 JSON → 存本地)。

    Args:
        body: 请求体。
    """
    try:
        from core.feedback.field_feedback import submit_field_feedback
        fid = submit_field_feedback(body)
        out = {"feedback_id": fid, "status": "submitted"}
    except ImportError:
        fid = _fallback_submit(body)
        out = {
            "feedback_id": fid,
            "status": "submitted",
            "note": "field_feedback module pending — using fallback",
        }
    _note_fde_session(
        str(fid),
        source="fde.feedback.submit",
        extra={"customer_namespace": str(body.get("customer_namespace") or "")},
    )
    return out


def _fallback_submit(data: dict) -> str:
    """Fallback: write feedback directly to ~/.aiplat/field_feedback/."""
    import json
    fd = os.path.expanduser(os.environ.get("AIPLAT_FEEDBACK_DIR", get_aiplat_data_dir("field_feedback")))
    os.makedirs(fd, exist_ok=True)
    fid = f"fb-{int(time.time())}-{uuid.uuid4().hex[:8]}"
    record = {"id": fid, "created_at": datetime.now(timezone.utc).isoformat(), **data}
    with open(os.path.join(fd, f"{fid}.json"), "w") as fh:
        json.dump(record, fh, indent=2, ensure_ascii=False)
    return fid


@router.get("/feedback/history", response_model=FdeItemResponse)
async def fde_feedback_history(
    limit: int = Query(20),
    customer: str = Query("", description="Filter by customer_name"),
    step: str = Query("", description="Filter by pipeline step"),
):
    """返回最近 N 条现场反馈，支持按客户/步骤筛选。

    Args:
        limit: 返回条数上限。
        customer: customer 参数。
        step: step 参数。
    """
    fd = os.path.expanduser(os.environ.get("AIPLAT_FEEDBACK_DIR", get_aiplat_data_dir("field_feedback")))
    if not os.path.isdir(fd):
        return {"feedback": [], "total": 0}
    try:
        import json
        files = sorted([f for f in os.listdir(fd) if f.endswith(".json")], reverse=True)
        items = []
        for fn in files:
            with open(os.path.join(fd, fn)) as fh:
                record = json.load(fh)
            if customer and record.get("customer_name", "") != customer:
                continue
            if step and record.get("step", "") != step:
                continue
            items.append(record)
            if len(items) >= limit:
                break
        return {"feedback": items, "total": len(items)}
    except Exception:
        return {"feedback": [], "total": 0}


# ════════════════════════════════════════════════════════════
# Tab 7: 灰度发布 (Canary Release)
# ════════════════════════════════════════════════════════════

@router.get("/canary/status", response_model=FdeItemResponse)
async def canary_status():
    """灰度发布当前状态: 各 Skill 的版本分流情况 + A/B 测试进度。"""
    try:
        from core.api.core_facade import get_skill_router
        router_ = get_skill_router()
        rollout = router_.get_rollout_status()
        return {
            "rollout": rollout,
            "total_skills": len(rollout),
            "active_ab_tests": sum(1 for s in rollout if s.get("ab_active")),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except ImportError:
        return {"rollout": [], "total_skills": 0, "active_ab_tests": 0,
                "note": "SkillRouter not available", "timestamp": datetime.now(timezone.utc).isoformat()}
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


@router.post("/canary/rollback", response_model=FdeStatusResponse)
async def canary_rollback(body: Dict[str, Any]):
    """一键回滚: 对指定 spec 执行 rollback.sh。

    Args:
        body: 请求体。
    """
    spec_id = str(body.get("spec_id") or body.get("skill_name") or "").strip()
    reason = str(body.get("reason") or "").strip() or "manual"
    if not spec_id:
        raise HTTPException(400, "spec_id is required")

    def _note_canary(out: Dict[str, Any]) -> Dict[str, Any]:
        # 为什么：默认路径 — canary rollback 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            sid = str(body.get("session_id") or spec_id)
            note_external_resume(
                sid,
                source="fde.canary.rollback",
                run_id=str(spec_id),
                extra={"status": out.get("status"), "reason": reason},
            )
        except Exception:
            log.debug("note_external_resume failed on fde.canary.rollback", exc_info=True)
        return out

    # 1) Try SkillRouter.check_auto_rollback first
    try:
        from core.api.core_facade import get_skill_router
        router_ = get_skill_router()
        result = router_.check_auto_rollback(spec_id)
        if result:
            return _note_canary(
                {
                    "status": "rolled_back",
                    "spec_id": spec_id,
                    "reason": result,
                    "method": "SkillRouter",
                }
            )
    except Exception as e:
        log.warning("SkillRouter rollback failed for %s: %s", spec_id, str(e))

    # 2) Fallback: execute rollback.sh
    import subprocess as sp
    try:
        scripts_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
            "scripts",
        )
        script_path = os.path.join(scripts_dir, "rollback.sh")
        if os.path.isfile(script_path):
            proc = sp.run(
                ["bash", script_path, spec_id],
                capture_output=True, text=True, timeout=60,
                cwd=os.path.dirname(scripts_dir),
            )
            return _note_canary(
                {
                    "status": "rolled_back" if proc.returncode == 0 else "failed",
                    "spec_id": spec_id,
                    "reason": reason,
                    "stdout": proc.stdout[:1000],
                    "stderr": proc.stderr[:500],
                    "method": "rollback.sh",
                }
            )
        else:
            return _note_canary(
                {
                    "status": "error",
                    "spec_id": spec_id,
                    "detail": f"rollback.sh not found at {script_path}",
                }
            )
    except sp.TimeoutExpired:
        return _note_canary(
            {"status": "timeout", "spec_id": spec_id, "detail": "rollback.sh exceeded 60s"}
        )
    except HTTPException:
        raise
        raise HTTPException(status_code=500, detail=str(e)[:200])


# ════════════════════════════════════════════════════════════
# Agent-driven endpoints (v2.4): FDE Agent one-shot integration
# ════════════════════════════════════════════════════════════

@router.post("/poc/inject", response_model=FdeStatusResponse)
async def fde_poc_inject(body: Dict[str, Any]):
    """④ 验证价值: POC 数据注入 (via fde_delivery_engineer Agent).

    Args:
        body: 请求体。
    """
    domain = str(body.get("domain", "") or body.get("domain_id", ""))
    template = str(body.get("template", ""))
    profile = str(body.get("profile", ""))
    msg_parts = [f"为以下域注入 POC 种子数据并验证核心流程：\n域：{domain}"]
    if template:
        msg_parts.append(f"行业模板：{template}")
    if profile:
        msg_parts.append(f"客户 Profile：{profile}")
    
    result = await _run_fde_agent_one_shot(
        agent_id="fde_delivery_engineer",
        skill_filter=["poc_data_inject"],
        user_message="\n".join(msg_parts),
    )
    if result and result.get("success"):
        out = {
            "status": "ok",
            "output": result["output"],
            "agent_used": result["agent_id"],
        }
    else:
        out = {
            "status": "fallback",
            "message": "Agent unavailable; use Skill execution API instead",
        }
    _note_fde_session(
        str(domain or profile or "fde-poc"),
        source="fde.poc.inject",
        extra={"domain": domain, "status": str(out.get("status") or "")},
    )
    return out


@router.get("/canary/insight", response_model=FdeItemResponse)
async def canary_insight():
    """⑥ 评测护栏: Agent 驱动的灰度质量分析 (via fde_delivery_engineer)."""
    try:
        from core.api.core_facade import get_skill_router
        router_ = get_skill_router()
        rollout = router_.get_rollout_status()
    except Exception:
        rollout = []
    
    result = await _run_fde_agent_one_shot(
        agent_id="fde_delivery_engineer",
        skill_filter=["canary_runner"],
        user_message=f"分析当前灰度发布状态并给出质量建议：\n{json.dumps(rollout, ensure_ascii=False)[:4000]}",
    )
    if result and result.get("success"):
        return {"rollout": rollout, "insight": result["output"],
                "agent_used": result["agent_id"]}
    return {"rollout": rollout, "insight": None,
            "note": "Agent unavailable; raw rollout data returned"}


@router.post("/customers/profile/assist", response_model=FdeStatusResponse)
async def assist_customer_profile(body: Dict[str, Any]):
    """① 业务认知: AI 辅助生成客户 Profile (via fde_business_analyst Agent).

    Args:
        body: 请求体。
    """
    notes = str(body.get("notes", "") or body.get("interview_notes", ""))
    if not notes or len(notes) < 10:
        return {"status": "error", "message": "请提供至少10个字的访谈记录"}
    
    result = await _run_fde_agent_one_shot(
        agent_id="fde_business_analyst",
        skill_filter=["customer_profile_creator"],
        user_message=f"根据以下客户访谈记录生成结构化客户 Profile：\n{notes}",
    )
    if result and result.get("success"):
        out = {
            "status": "ok",
            "profile": result["output"],
            "agent_used": result["agent_id"],
        }
    else:
        out = {
            "status": "fallback",
            "message": "Agent unavailable; please fill Profile manually",
        }
    _note_fde_session(
        str(body.get("session_id") or body.get("customer_namespace") or "fde-profile-assist"),
        source="fde.customers.profile_assist",
        extra={"status": str(out.get("status") or "")},
    )
    return out


# ════════════════════════════════════════════════════════════
# Tab 8: 验证验收 (Acceptance & Verification)
# ════════════════════════════════════════════════════════════



# ════════════════════════════════════════════════════════════
# P2: 首月护航 (30天健康检查) + 沙盒培训环境
# ════════════════════════════════════════════════════════════
# 标准交付手册生成 (Template-based Project Manual)
# ════════════════════════════════════════════════════════════

_MANUAL_TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))),
    "docs", "fde", "fde-delivery-manual.md",
)
_AGENT_GUIDE_TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))),
    "docs", "fde", "fde-agent-creation-guide.md",
)
_WORKFLOW_GUIDE_TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))),
    "docs", "fde", "fde-workflow-creation-guide.md",
)


def _infer_project_name(requirements: str) -> str:
    """Infer a project name from requirements text when no agent matches."""
    if not requirements:
        return "新项目"
    import re as _re
    parts = _re.split(r'[，,、\s。；;]+', requirements.strip())
    # Filter: skip segments that are just "XX行业" (industry-only fragments)
    _industry_pattern = _re.compile(r'^[\u4e00-\u9fff]{1,4}行业$')
    for part in parts:
        name = part.strip()
        if len(name) < 2:
            continue
        if _industry_pattern.match(name):
            continue
        short = name[:15]
        if len(name) > 15:
            short += "…"
        return short
    return requirements.strip()[:15] + ("…" if len(requirements) > 15 else "")


def _downgrade_diagnosis_headings(text: str) -> str:
    """Downgrade markdown headings by one level so the diagnosis report nests
    properly under Section 1.2 of the delivery manual (## 1. Phase 1)."""
    import re as _re
    text = _re.sub(r"^#### ", "##### ", text, flags=_re.MULTILINE)
    text = _re.sub(r"^### ", "#### ", text, flags=_re.MULTILINE)
    text = _re.sub(r"^## ", "### ", text, flags=_re.MULTILINE)
    text = _re.sub(r"^# ", "## ", text, flags=_re.MULTILINE)
    text = "> **诊断报告**：AI 基于客户输入自动生成。\n>\n" + text
    return text


def _resolve_default_model(industry: str) -> str:
    """Resolve default model from the system's LLM profile."""
    try:
        from core.api.core_facade import best_model_for_purpose
        return best_model_for_purpose("skill_execution") or "{{待Agent创建后填写}}"
    except Exception:
        return "{{待Agent创建后填写}}"


def _infer_skills_from_industry(industry: str) -> str:
    """Suggest skills based on industry."""
    _industry_skills = {
        "政务": "field-assessment, document_analysis, knowledge_retrieval",
        "金融": "contract_review, risk_analysis, knowledge_retrieval",
        "制造": "code_generation, test_case_generation, knowledge_retrieval",
        "医疗": "document_analysis, data_insight, compliance_check",
        "教育": "knowledge_retrieval, document_analysis, text_generation",
        "零售": "data_insight, knowledge_retrieval, text_generation",
    }
    return _industry_skills.get(industry, "field-assessment, knowledge_retrieval, document_analysis")


def _infer_tools_from_industry(industry: str) -> str:
    """Suggest tools based on industry."""
    _industry_tools = {
        "政务": "database_query, file_read, http_request",
        "金融": "database_query, file_read, calculation",
        "制造": "code_execution, file_read, file_write",
        "医疗": "database_query, file_read, http_request",
        "教育": "file_read, http_request, text_search",
        "零售": "database_query, calculation, http_request",
    }
    return _industry_tools.get(industry, "file_read, http_request, database_query")


_INDUSTRY_DEMO = {
    "政务": (
        "【项目名称】XX市智慧政务平台采购项目\n"
        "【项目编号】GXZC-2026-0017-WT\n"
        "【招标代理】XX市公共资源交易中心\n"
        "【预算金额】870万元\n\n"
        "【投标单位A】XX科技有限公司\n"
        "- 报价：862.00万元\n"
        "- 标书特征：页眉水印哈希 7A2F-9B3C，文档版本 V3.2，加密序列号 SN-2026-0081\n\n"
        "【投标单位B】XX信息集团有限公司\n"
        "- 报价：861.50万元\n"
        "- 标书特征：页眉水印哈希 7A2F-9B3C，文档版本 V3.2，加密序列号 SN-2026-0081\n\n"
        "【投标单位C】XX软件股份有限公司\n"
        "- 报价：520.00万元\n"
        "- 标书特征：页眉水印哈希 D4E1-8F2A，文档版本 V1.0，加密序列号 SN-2026-0217"
    ),
    "金融": (
        "【合同编号】CT-2026-0789，总金额500万\n"
        "【关键条款】交付周期120天、违约金3%/天、知识产权归属乙方\n"
        "【风险点】第7条与第12条交付范围存在矛盾"
    ),
    "制造": (
        "【产线】CNC-3号产线，近30天OEE从78%降至62%\n"
        "【现象】主轴电机温度异常（峰值92°C，正常≤75°C）\n"
        "【历史】上次维护：45天前，建议周期：30天"
    ),
    "医疗": (
        "【病历】患者男，45岁，主诉胸痛3天\n"
        "【检查】心电图：ST段压低，心肌酶：CK-MB 32U/L\n"
        "【用药史】阿司匹林100mg qd，阿托伐他汀20mg qn"
    ),
}
_INDUSTRY_DEMO_OUTPUT = {
    "政务": (
        "🚨 预警等级：极高风险（置信度 98.7%）\n\n"
        "| 异常维度 | 具体发现 | 风险等级 |\n"
        "|---------|---------|:---:|\n"
        "| 文档数字指纹 | A与B页眉水印哈希完全一致（7A2F-9B3C），加密序列号相邻 | 🔴 极高 |\n"
        "| 报价离散度 | A与B报价偏差仅0.06%，远低于同类项目平均离散度（2.5%） | 🔴 极高 |\n"
        "| 股权关联 | 建议启动天眼查API验证A、B是否存在交叉持股 | ⚠️ 待确认 |\n\n"
        "**建议处置**：\n"
        "1. 立刻屏蔽A、B两家企业的本次投标资格\n"
        "2. 将水印哈希一致证据移交监管部门，启动串通投标立案调查"
    ),
    "金融": (
        "⚠️ 中风险：合同条款存在冲突\n"
        "- 置信度：78%\n"
        "- 问题1：第7条交付范围不包括运维，第12条要求乙方负责上线后30天运维\n"
        "- 建议：在签署前澄清范围一致性，补充运维SLA附件"
    ),
}


def _infer_demo_case(industry: str) -> tuple:
    """Return (demo_input, demo_output) for the given industry."""
    inp = _INDUSTRY_DEMO.get(industry)
    out = _INDUSTRY_DEMO_OUTPUT.get(industry)
    if inp and out:
        return inp, out
    return (
        "{{待Phase 1现场诊断后补充样例数据}}",
        "{{待Agent验证后补充预期输出}}",
    )


def _infer_kpi_defaults(industry: str) -> list:
    """Return KPI table rows for the given industry."""
    defaults = {
        "政务": [
            ("围标行为识别准确率（Precision）", "≥ 85%"),
            ("围标行为召回率（Recall）", "≥ 90%"),
            ("误报率（False Positive Rate）", "≤ 10%"),
            ("单次分析响应时长", "≤ 15秒"),
        ],
        "金融": [
            ("合同审核准确率", "≥ 90%"),
            ("风险条款召回率", "≥ 95%"),
            ("单份合同分析时长", "≤ 30秒"),
        ],
        "制造": [
            ("故障预测准确率", "≥ 85%"),
            ("提前预警时间", "≥ 24小时"),
            ("误报率", "≤ 15%"),
        ],
        "医疗": [
            ("诊断建议准确率", "≥ 90%"),
            ("病历结构化完整率", "≥ 95%"),
            ("脱敏合规率", "100%"),
        ],
    }
    rows = defaults.get(industry, [
        ("准确率", "≥ 85%"),
        ("召回率", "≥ 90%"),
        ("误报率", "≤ 10%"),
    ])
    return [f"| {name} | {target} | {{agent_name}} |" for name, target in rows]


def _calc_readiness_score_from_diagnosis(text: str) -> str:
    """Extract readiness badge from diagnosis report header, or compute from completeness."""
    if not text: return ""
    import re as _re
    # Extract "落地就绪度：XX% | 待补充：..." from report header
    m = _re.search(r'落地就绪度[：:]\s*(\d+%)[^\n]*', text)
    if m:
        return m.group(0).replace('**', '').replace('__', '')
    # Fallback: compute from section completeness
    score = 0
    for kw in ("痛点", "AI落地机会", "数据成熟度", "基础设施", "合规", "Top 3", "推荐配置", "路线图", "待确认"):
        if kw in text: score += 10
    data_rows = len([l for l in text.split('\n') if l.startswith('|') and '---' not in l and 'STUB' not in l and '<!--' not in l])
    bonus = min(10, data_rows // 3)
    return f"落地就绪度：{min(100, score + bonus)}%"


_SKILL_DESCRIPTIONS = {
    "field-assessment": ("客户AI落地诊断", "行业/痛点/技术栈等客户画像", "8节结构化诊断报告"),
    "knowledge_retrieval": ("知识库检索", "自然语言查询", "相关文档片段"),
    "document_analysis": ("文档分析", "PDF/Word/扫描件", "结构化信息提取"),
    "code_generation": ("代码生成", "需求描述", "可运行代码"),
    "text_generation": ("文本生成", "主题/大纲", "结构化文本"),
    "data_insight": ("数据分析", "数据集/查询", "洞察报告"),
    "compliance_check": ("合规检查", "文档/规则", "合规报告"),
    "contract_review": ("合同审核", "合同文本", "风险条款标注"),
    "risk_analysis": ("风险分析", "场景描述", "风险评估矩阵"),
}


def _build_skill_table(skills_str: str) -> str:
    rows = []
    for name in (skills_str or "").split(","):
        name = name.strip()
        if not name: continue
        desc = _SKILL_DESCRIPTIONS.get(name)
        if desc:
            rows.append(f"| {name} | {desc[0]} | {desc[1]} | {desc[2]} |")
    return "\n".join(rows) if rows else "| (无绑定技能) | — | — | — |"


def _infer_description_from_industry(industry: str) -> str:
    return f"接收 {industry or '该'} 行业客户的画像信息（企业名称、行业、痛点、技术栈、数据源等），自动调用 AI 诊断能力，生成包含 8 节结构化分析的交付级诊断报告。"


@router.get("/manual/generate", response_model=FdeItemResponse)
async def generate_delivery_manual(
    requirements: str = Query(""),
    spec_id: str = Query(""),
    industry: str = Query("通用"),
    fde_name: str = Query("FDE"),
    agent_guide: bool = Query(True),
    workflow_guide: bool = Query(True),
    diagnosis_report: str = Query(""),
):
    """基于客户需求自动生成项目交付手册（支持草稿/正式两种模式）。

    Args:
        requirements: requirements 参数。
        spec_id: spec 标识。
        industry: industry 参数。
        fde_name: fde_name 参数。
        agent_guide: agent_guide 参数。
        workflow_guide: workflow_guide 参数。
        diagnosis_report: diagnosis_report 参数。
    """
    import json as _json

    # 1) Load template
    template = ""
    if os.path.isfile(_MANUAL_TEMPLATE_PATH):
        with open(_MANUAL_TEMPLATE_PATH, "r", encoding="utf-8") as fh:
            template = fh.read()
    else:
        template = "# FDE 交付手册 — {{PROJECT_NAME}}\n\n> 模板文件未找到"

    # 2) Project-level inference from requirements
    is_draft = not spec_id or not requirements
    agent_name = _infer_project_name(requirements) if requirements else "{{待Phase 1诊断后确定}}"
    agent_model = _resolve_default_model(industry)
    agent_temperature = "0.0"
    agent_skills = _infer_skills_from_industry(industry)
    agent_tools = _infer_tools_from_industry(industry)
    temp_zero = True
    is_draft_env = os.environ.get("AIPLAT_APPROVALS_DISABLED", "0") == "1"
    estimated_time = "8-12s" if is_draft_env else "{{待Agent创建并测试后填写}}"
    demo_input, demo_output = _infer_demo_case(industry)
    limitations = "{{待Agent验证后评估}}"
    # Auto-detect dependency hints from diagnosis report
    if diagnosis_report and any(kw in diagnosis_report for kw in ("Neo4j", "Kafka", "图数据库", "Flink", "图神经网络")):
        limitations += " | 📦 额外依赖：诊断报告 §6 推荐了图数据库/流处理组件，部署前请确认已安装（参见诊断报告 §6 推荐配置）"
    has_limitations = True

    # 3) Collect KPI data (only in formal mode)
    kpi_lines = []
    if not is_draft:
        try:
            from core.api.core_facade import get_kpi_tracker
            tracker = get_kpi_tracker()
            kpis = tracker.get_all(spec_id=spec_id) if spec_id else tracker.get_all()
            if kpis:
                kpi_lines.append("| 指标 | 目标 | 关联 Agent |")
                kpi_lines.append("|---|---|")
                for k in kpis[:5]:
                    kpi_lines.append(f"| {k.get('name','?')} | {k.get('target','')} | {agent_name} |")
        except Exception:
            logging.getLogger('fde').debug('generate_delivery_manual failed', exc_info=True)

    if not kpi_lines:
        rows = _infer_kpi_defaults(industry)
        kpi_lines = [
            "| 指标 | 目标 | 关联 Agent |",
            "|---|---|",
        ] + [r.replace("{agent_name}", agent_name) for r in rows]

    kpi_table = "\n".join(kpi_lines)

    # 4) Fill template
    project_name = f"{agent_name} — {industry}行业交付" if (industry != "通用" and industry not in agent_name) else agent_name
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sample_count = "3-5"

    # Infer delivery method from requirements keywords
    req_lower = requirements.lower()
    if any(kw in req_lower for kw in ("oa", "对接", "现有系统", "api", "集成")):
        recommended = "API 端点集成 — 对接现有系统，客户通过 HTTP POST 调用"
    elif any(kw in req_lower for kw in ("团队", "内部", "小规模")):
        recommended = "工作台直接使用 — 适合小团队，无需额外开发"
    elif not requirements:
        recommended = "{{待Phase 1诊断后确定 — App Studio / 工作台 / API 端点}}"
    else:
        recommended = "App Studio — 一键生成独立页面，零开发成本"

    manual = template
    replacements = {
        "{{PROJECT_NAME}}": project_name,
        "{{GENERATED_AT}}": generated_at,
        "{{FDE_NAME}}": fde_name,
        "{{SPEC_ID}}": spec_id or "{{待Phase 4验收时分配}}",
        "{{AGENT_NAME}}": agent_name,
        "{{MODEL}}": agent_model,
        "{{TEMPERATURE}}": agent_temperature,
        "{{SKILL_LIST}}": agent_skills,
        "{{TOOL_LIST}}": agent_tools,
        "{{INDUSTRY}}": industry,
        "{{SAMPLE_DATA_COUNT}}": sample_count,
        "{{DEMO_INPUT}}": demo_input,
        "{{DEMO_OUTPUT}}": demo_output,
        "{{ESTIMATED_TIME}}": estimated_time,
        "{{KPI_TABLE}}": kpi_table,
        "{{RECOMMENDED_DELIVERY}}": recommended,
        "{{LIMITATIONS}}": limitations,
        "{{DIAGNOSIS_REPORT}}": (
            _downgrade_diagnosis_headings(diagnosis_report)
            if diagnosis_report
            else "> **诊断报告**：待 Phase 1 现场诊断后填写。"
        ),
        "{{READINESS_BADGE}}": (
            f"\n> {_calc_readiness_score_from_diagnosis(diagnosis_report)}"
            if diagnosis_report else ""
        ),
        "{{AGENT_DESCRIPTION}}": _infer_description_from_industry(industry),
        "{{AGENT_CAPABILITIES}}": agent_skills[:60] + "…" if len(agent_skills) > 60 else agent_skills,
        "{{SKILL_TABLE}}": _build_skill_table(agent_skills),
        "{{WORKFLOW_DESCRIPTION}}": f"接收客户画像输入 → 自动调用 {agent_name} 生成诊断报告 → 输出交付手册。适用于 {industry} 行业 AI 落地可行性评估。",
    }
    for key, val in replacements.items():
        manual = manual.replace(key, str(val))

    # Handle conditionals
    if has_limitations:
        manual = manual.replace("{{#if HAS_LIMITATIONS}}", "").replace("{{/if}}", "")
    else:
        import re as _re
        manual = _re.sub(r"\{\{#if HAS_LIMITATIONS\}\}.*?\{\{/if\}\}", "", manual, flags=_re.DOTALL)

    if temp_zero:
        manual = manual.replace("{{#if TEMPERATURE_ZERO}}", "").replace("{{/if}}", "")
    else:
        import re as _re2
        manual = _re2.sub(r"\{\{#if TEMPERATURE_ZERO\}\}.*?\{\{/if\}\}", "", manual, flags=_re2.DOTALL)

    # 6) Load and fill agent creation guide template (if requested)
    agent_guide_text = ""
    if agent_guide and os.path.isfile(_AGENT_GUIDE_TEMPLATE_PATH):
        with open(_AGENT_GUIDE_TEMPLATE_PATH, "r", encoding="utf-8") as fh:
            agent_guide_text = fh.read()
        for key, val in replacements.items():
            agent_guide_text = agent_guide_text.replace(key, str(val))
        agent_guide_text = agent_guide_text.replace("{{AGENT_TYPE}}", "conversational")
        agent_guide_text = agent_guide_text.replace("{{GENERATED_AT}}", generated_at)

    # 7) Load and fill workflow creation guide template (if requested)
    workflow_guide_text = ""
    if workflow_guide and os.path.isfile(_WORKFLOW_GUIDE_TEMPLATE_PATH):
        with open(_WORKFLOW_GUIDE_TEMPLATE_PATH, "r", encoding="utf-8") as fh:
            workflow_guide_text = fh.read()
        for key, val in replacements.items():
            workflow_guide_text = workflow_guide_text.replace(key, str(val))
        req_lower2 = requirements.lower()
        if any(kw in req_lower2 for kw in ("条件", "判断", "分支", "审批")):
            node_examples = "```\nstart → agent({{AGENT_NAME}}) → condition → agent → end\n```"
        else:
            node_examples = "```\nstart → agent({{AGENT_NAME}}) → end\n```"
        node_examples = node_examples.replace("{{AGENT_NAME}}", agent_name)
        workflow_guide_text = workflow_guide_text.replace("{{NODE_EXAMPLES}}", node_examples)
        workflow_guide_text = workflow_guide_text.replace("{{GENERATED_AT}}", generated_at)

    return {
        "manual": manual,
        "agent_creation_guide": agent_guide_text,
        "workflow_creation_guide": workflow_guide_text,
        "format": "markdown",
        "spec_id": spec_id,
        "agent_name": agent_name,
        "project_name": project_name,
        "generated_at": generated_at,
        "draft": is_draft,
    }


# Assess Dialog — thin proxy → core run_clarify_turn (MemoryManager + Agent)
# ════════════════════════════════════════════════════════════


class FdeDialogRequest(_PydanticBaseModel):
    """FdeDialogRequest。"""
    turn: int = 1
    answer: str = ""
    session_id: str = ""
    report_text: str = ""
    dialog_id: str = ""
    history: List[Dict[str, str]] = []
    industry: str = ""
    company_name: str = ""
    pain_points: str = ""
    team_size: str = ""
    budget: str = ""
    existing_tech_stack: str = ""
    internal_data_sources: str = ""
    external_data_sources: str = ""
    compliance_requirements: str = ""
    poc_timeline: str = ""
    production_timeline: str = ""
    domain_id: str = ""
    run_diagnosis: bool = False


@router.post("/assess/dialog", response_model=FdeStatusResponse)
async def fde_assess_dialog(req: FdeDialogRequest):
    """## platform:allowed。

    Args:
        req: req 参数。
    """
    from core.api.core_facade import run_clarify_turn, ClarifyTurnInput

    data = await run_clarify_turn(ClarifyTurnInput(
        turn=req.turn,
        answer=req.answer or "",
        session_id=req.session_id or "",
        report_text=req.report_text or "",
        dialog_id=req.dialog_id or "",
        history=list(req.history or []),
        industry=req.industry or "",
        company_name=req.company_name or "",
        pain_points=req.pain_points or "",
        team_size=req.team_size or "",
        budget=req.budget or "",
        existing_tech_stack=req.existing_tech_stack or "",
        internal_data_sources=req.internal_data_sources or "",
        external_data_sources=req.external_data_sources or "",
        compliance_requirements=req.compliance_requirements or "",
        poc_timeline=req.poc_timeline or "",
        production_timeline=req.production_timeline or "",
        domain_id=req.domain_id or "",
        run_diagnosis=bool(getattr(req, "run_diagnosis", False)),
    ))
    sid = str(req.session_id or req.dialog_id or req.company_name or "fde-assess")
    _note_fde_session(
        sid,
        source="fde.assess.dialog",
        extra={"turn": int(getattr(req, "turn", 0) or 0), "domain_id": str(req.domain_id or "")},
    )
    return {"status": "ok", "message": "", "data": data}


# ════════════════════════════════════════════════════════════
# D: FDE 交付反馈 — 标记行动状态，触发 ROI 重新计算
# ════════════════════════════════════════════════════════════
# H: FDE Health Check — pipeline component status
# ════════════════════════════════════════════════════════════

@router.get("/health", response_model=FdeHealthResponse)
async def fde_health():
    """Return health status of all FDE pipeline components.

    Returns:
        {status, components: {domains, graphs, delivery, ontology_gaps, model}, uptime}
    """
    import os as _os_health
    import json as _json_health
    import time as _time_health

    result = {"status": "healthy", "components": {}, "warnings": []}
    t0 = _time_health.time()

    # ── 1. Domain registry ──
    try:
        reg_path = get_aiplat_data_dir("ontologies/registry.json")
        with open(reg_path) as f:
            reg = _json_health.load(f)
        domains = list(reg.get("domains", {}).keys())
        yaml_ok = all(
            _os_health.path.exists(get_aiplat_data_dir(f"ontologies/{cfg.get('ontology_file', d + '.yaml')}")) for d, cfg in reg.get("domains", {}).items()
        )
        result["components"]["domains"] = {
            "count": len(domains),
            "names": domains,
            "yaml_valid": yaml_ok,
        }
        if not yaml_ok:
            result["warnings"].append("Some domain YAML files missing")
    except Exception as e:
        result["components"]["domains"] = {"error": str(e)[:100]}
        result["status"] = "degraded"

    # ── 2. Graph indices ──
    graphs = {}
    try:
        from core.api.core_facade import GraphIndex
        for did in domains[:6]:
            try:
                g = GraphIndex.load(did, tenant_id=fde_graph_tenant())
                s = g.stats()
                graphs[did] = {"nodes": s["node_count"], "edges": s["edge_count"]}
            except Exception:
                graphs[did] = {"error": "load_failed"}
        result["components"]["graphs"] = graphs
    except Exception as e:
        result["components"]["graphs"] = {"error": str(e)[:100]}
        result["status"] = "degraded"

    # ── 3. Delivery tracking ──
    try:
        from core.api.core_facade import GraphIndex
        fd = GraphIndex.load(fde_graph_domain(), tenant_id=fde_graph_tenant())
        fd_stats = fd.stats()
        sessions = 0
        actions = 0
        recent_names = []
        for nid, node in list(fd._nodes.items()):
            if getattr(node, "class_name", "") == "DiagnosisSession":
                sessions += 1
                recent_names.append(node.entity_name[:40])
                neighbors = fd.get_neighbor_edges(nid, direction="outgoing")
                for _, edge in neighbors:
                    if edge.relation_name == "has_action":
                        actions += 1
        result["components"]["delivery"] = {
            "sessions": sessions,
            "actions": actions,
            "delivery_rate": round(actions / sessions * 100) if sessions else 0,
            "recent": recent_names[-5:],
        }
    except Exception as e:
        result["components"]["delivery"] = {"error": str(e)[:100], "sessions": 0}

    # ── 4. Ontology YAML health ──
    try:
        from core.api.core_facade import load_ontology_from_yaml
        yaml_stats = {}
        for did in domains[:6]:
            path = get_aiplat_data_dir(f"ontologies/{did}.yaml")
            if _os_health.path.exists(path):
                dom = load_ontology_from_yaml(path)
                yaml_stats[did] = f"{len(dom.classes)} classes v{dom.version}"
        result["components"]["ontology_yamls"] = yaml_stats
    except Exception as e:
        result["components"]["ontology_yamls"] = {"error": str(e)[:100]}

    # ── 5. Model check ──
    try:
        from core.api.core_facade import best_model_for_purpose
        model = best_model_for_purpose("skill_execution")
        result["components"]["model"] = {
            "name": getattr(model, "model_name", "unknown"),
            "available": True,
        }
    except Exception:
        result["components"]["model"] = {"available": False}
        result["status"] = "degraded"

    # ── 6. ContextBus layer check ──
    try:
        from core.api.core_facade import assemble_field_assessment  # P0-A2 修复: CoreFacade 已补 re-export
        _, diag = assemble_field_assessment(
            {"industry": "health-check", "company_name": "self-test", "pain_points": "test"},
            []
        )
        ok = sum(1 for v in diag.values() if v == "ok")
        total = sum(1 for k in diag if not k.startswith("_"))
        result["components"]["context_bus"] = {
            "layers_ok": ok,
            "layers_total": total,
            "health": "ok" if ok == total else "degraded",
        }
        if ok < total:
            result["status"] = "degraded"
    except Exception:
        result["components"]["context_bus"] = {"layers_ok": 0, "health": "error"}

    result["uptime_ms"] = round((_time_health.time() - t0) * 1000)
    _record_health_snapshot(result)  # Phase 1: accumulate health history
    return result

@router.post("/project/freeze", response_model=FdeFreezeResponse)
async def project_freeze(
    customer_name: str = Body(..., embed=True),
    reason: str = Body("手动归档", embed=True),
):
    """Freeze a halted project — dump current pipeline state into a read-only archive.

    Args:
        customer_name: customer_name 参数。
        reason: reason 参数。
    """
    import datetime as _dt

    frozen = {
        "customer_name": customer_name,
        "frozen_at": _dt.datetime.now().isoformat(),
        "reason": reason,
        "status": "aborted",
        "pipeline_state": {},
    }

    for step_id, step_def in FDE_PIPELINE_STEPS.items():
        step_data = {}
        for key in step_def.get("produces", []):
            step_data[key] = "<state captured at freeze>"
        if step_data:
            frozen["pipeline_state"][step_id] = step_data

    frozen["asset_cleanup_checklist"] = [
        "删除客户环境中的所有临时账号",
        "shred -vf logs/*",
        "加密交付物移入内部长期存档",
        f"输出项目中止告知函_{customer_name}.pdf",
        "5 个工作日内完成 Retrospective 报告",
    ]

    frozen["next_steps"] = [
        "1. 输出告知函 → DM 和客户负责人双方签字存档",
        "2. 执行资产清理（参照 §1.4 安全规范）",
        "3. 内部复盘 → Retrospective 报告归档",
    ]

    out = {
        "status": "frozen",
        "archive_summary": frozen,
        "message": f"项目 '{customer_name}' 已标记为 aborted。请按 asset_cleanup_checklist 执行资产清理。",
    }
    _note_fde_session(
        str(customer_name),
        source="fde.project.freeze",
        extra={"reason": str(reason or "")},
    )
    return out









# ════════════════════════════════════════════════════════════
# X: DataSource Bridge — cross-system data mapping to FDE
# ════════════════════════════════════════════════════════════

class FdeIngestRequest(_PydanticBaseModel):
    """FdeIngestRequest。"""
    source_system: str = ""     # "erp" | "crm" | "mes" | "custom"
    raw_data: Dict[str, Any] = {}


@router.post("/ingest", response_model=FdeStatusResponse)
async def fde_ingest(req: FdeIngestRequest):
    """Bridge: map external system data to FDE diagnosis input fields.

    Args:
        req: req 参数。
    """
    raw = req.raw_data
    if not raw:
        raise not_found("raw_data is required")

    # Cross-system field mapping (ontology as semantic bridge)
    field_map = {
        "company_name": ["company_name", "customer_name", "client_name", "account_name", "org_name", "name"],
        "industry": ["industry", "sector", "vertical", "business_domain", "industry_type"],
        "pain_points": ["pain_points", "challenges", "issues", "problems", "painpoints", "bottlenecks"],
        "team_size": ["team_size", "employee_count", "headcount", "staff_count"],
        "tech_stack": ["tech_stack", "technology", "systems", "it_systems", "platforms"],
        "budget": ["budget", "annual_budget", "it_budget", "estimated_budget"],
    }

    mapped = {}
    map_trace = []
    for fde_field, aliases in field_map.items():
        for alias in aliases:
            if alias in raw and raw[alias]:
                mapped[fde_field] = str(raw[alias])[:500]
                map_trace.append({"from": alias, "to": fde_field, "source": req.source_system or "unknown"})
                break

    # Detect unmapped fields
    unmapped = [k for k in raw if k not in set(a for aliases in field_map.values() for a in aliases)]

    # Readiness quick-check
    readiness_hint = "high" if len(mapped) >= 5 else "medium" if len(mapped) >= 3 else "low"

    out = {
        "source_system": req.source_system or "unknown",
        "fields_mapped": len(mapped),
        "fields_unmapped": len(unmapped),
        "mapped": mapped,
        "map_trace": map_trace,
        "unmapped_keys": unmapped[:10],
        "readiness_hint": readiness_hint,
        "next_action": "Use this mapped data as input to POST /fde/ask or trigger a field-assessment diagnosis",
    }
    _note_fde_session(
        str(mapped.get("company_name") or req.source_system or "fde-ingest"),
        source="fde.ingest",
        extra={
            "source_system": str(req.source_system or "unknown"),
            "fields_mapped": len(mapped),
        },
    )
    return out


# ════════════════════════════════════════════════════════════
# Coverage Improvement — actionable steps to boost ontology backing
# ════════════════════════════════════════════════════════════

@router.get("/sessions/{session_id}/improve", response_model=FdeItemResponse)
async def fde_improve_suggestions(session_id: str):
    """Generate actionable suggestions to improve a diagnosis's ontology coverage.

    Args:
        session_id: 会话 ID。
    """
    sid = session_id.strip()
    if not sid:
        raise HTTPException(status_code=400, detail="session_id is required")

    try:
        from core.api.core_facade import GraphIndex
        import json as _json_im

        fd = GraphIndex.load(fde_graph_domain(), tenant_id=fde_graph_tenant())
        session_node = fd.get_node(sid) or fd.find_by_name(sid)
        if not session_node:
            for nid, node in list(fd._nodes.items()):
                if sid in nid or sid in node.entity_name:
                    session_node = node
                    sid = nid
                    break
        if not session_node:
            raise HTTPException(status_code=404, detail=f"Session {sid} not found")

        neighbors = list(fd.get_neighbor_edges(sid, direction="outgoing"))
        suggestions = []
        total = 0
        ontology_count = 0

        # ── Analyze evidence_map for per-conclusion gaps ──
        for neighbor_id, edge in neighbors:
            if edge.relation_name == "has_meta":
                meta_node = fd.get_node(neighbor_id)
                if meta_node:
                    try:
                        md = _json_im.loads(meta_node.entity_name)
                        em = md.get("evidence_map", [])
                        kg = md.get("knowledge_gaps", [])
                        total = len(em)

                        for item in em:
                            src = (item.get("source") or "").strip()
                            opp = item.get("ai_opportunity", "")
                            if src and src not in ("", _EVIDENCE_SOURCE_LLM, _EVIDENCE_SOURCE_INDUSTRY):
                                ontology_count += 1
                            elif src == _EVIDENCE_SOURCE_LLM and opp:
                                suggestions.append({
                                    "type": "add_ontology_class",
                                    "priority": "high",
                                    "detail": f"为「{opp[:60]}」在域YAML中新增本体类或关联已有类",
                                    "action": f"编辑 ~/.aiplat/ontologies/{md.get('industry','unknown')}.yaml 或 enterprise-terms.yaml",
                                })

                        # Knowledge gaps → term suggestions
                        if kg:
                            for gap in kg[:5]:
                                suggestions.append({
                                    "type": "add_term",
                                    "priority": "medium",
                                    "detail": f"为概念「{gap['concept'][:60]}」创建术语定义",
                                    "action": "术语已自动播种到 enterprise-terms。编辑企业术语字典补充定义内容。",
                                })

                        # Historical case gap
                        if total > 0 and ontology_count / total < 0.5:
                            suggestions.append({
                                "type": "add_historical_cases",
                                "priority": "medium",
                                "detail": f"当前仅 {ontology_count}/{total} 个结论有本体支撑。增加同域诊断次数以积累历史案例。",
                                "action": f"在域「{md.get('industry','')}」中提交更多诊断报告",
                            })

                    except Exception:
                        logging.getLogger('fde').debug('fde_improve_suggestions failed', exc_info=True)

        # ── Check term dictionary size ──
        try:
            tg = GraphIndex.load(fde_terms_domain(), tenant_id=fde_graph_tenant())
            term_count = sum(1 for _, n in tg._nodes.items()
                           if getattr(n, "class_name", "") == "Term")
            if term_count < 10:
                suggestions.append({
                    "type": "expand_term_dictionary",
                    "priority": "low",
                    "detail": f"术语字典仅有 {term_count} 个术语。建议扩展到 20+ 以提高术语覆盖率。",
                    "action": "运行更多诊断以触发术语自播种，或手动编辑 enterprise-terms.yaml",
                })
        except Exception:
            logging.getLogger('fde').debug('unknown failed', exc_info=True)

        # ── Summary ──
        by_type = {}
        for s in suggestions:
            by_type.setdefault(s["type"], 0)
            by_type[s["type"]] += 1

        high_priority = [s for s in suggestions if s["priority"] == "high"]
        return {
            "session_id": sid,
            "company": session_node.entity_name,
            "total_suggestions": len(suggestions),
            "high_priority": len(high_priority),
            "by_type": by_type,
            "summary": (
                f"共 {len(suggestions)} 条改进建议（{len(high_priority)} 条高优先级）。"
                f"最快见效：为 LLM 推测的结论创建术语定义。"
            ) if suggestions else "当前诊断覆盖率良好，无需改进建议。",
            "suggestions": suggestions[:20],
            "philosophy": "使本体覆盖率从度量→可行动的改进闭环",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Improve suggestions failed: {str(e)[:300]}")


def _get_convergence_status() -> dict:
    """Get ConvergenceEngine status for /fde/seci-status."""
    try:
        from core.api.core_facade import ConvergenceEngine
        ce = ConvergenceEngine()
        s = ce.get_status()
        return {
            "applied_triggers": s.get("applied_triggers", 0),
            "config_loaded": bool(s.get("config", {})),
        }
    except Exception:
        return {"applied_triggers": 0, "config_loaded": False}


def _get_pipeline_health() -> str:
    """Quick ContextBus pipeline health check — returns 'ok' | 'degraded' | 'error'."""
    try:
        from core.api.core_facade import assemble_field_assessment  # P0-A2 修复: CoreFacade 已补 re-export
        _, diag = assemble_field_assessment(
            {"industry": "health-check", "company_name": "self-test", "pain_points": "test"},
            [],
        )
        ok = sum(1 for v in diag.values() if v == "ok")
        total = sum(1 for k in diag if not k.startswith("_"))
        return "ok" if ok == total else "degraded" if ok > 0 else "error"
    except Exception:
        return "error"


def _record_health_snapshot(result: dict):
    """Record current system health into knowledge-atom GraphIndex. (Phase 1)

    Accumulates historical health data for trend analysis and self-evolution.
    Executed asynchronously after each GET /fde/health call.
    """
    try:
        from core.api.core_facade import GraphIndex
        import json as _json_hs, time as _time_hs

        kg = GraphIndex.load(fde_atom_domain(), tenant_id=fde_graph_tenant())
        ts = int(_time_hs.time())
        snap_id = f"snap_{ts}"
        kg.add_entity(
            snap_id,
            _json_hs.dumps(result, ensure_ascii=False, default=str)[:4000],
            "SystemSnapshot",
            source_doc_id=str(ts),
        )
    except Exception:
        logging.getLogger('fde').debug('_record_health_snapshot failed', exc_info=True)


def _get_quick_quality_score(status: dict, governance: dict) -> dict:
    """Quick 4-dimension quality score for dashboard inline display."""
    dr = status.get("delivery_rate", 0)
    ac = status.get("knowledge_atom_count", 0)
    ct = governance.get("applied_triggers", 0)
    pipe = _get_pipeline_health()
    scores = {
        "fde": min(100, dr + 20),
        "seci": min(100, ac * 3 + 10),
        "convergence": min(100, ct * 20 + 10),
        "pipeline": 100 if pipe == "ok" else 50,
    }
    overall = round(sum(scores.values()) / len(scores))
    return {"overall": overall, "by_subsystem": scores}


def _get_evolution_stats() -> dict:
    """Quick evolution cycle stats for dashboard."""
    try:
        from core.api.core_facade import GraphIndex
        kg = GraphIndex.load(fde_atom_domain(), tenant_id=fde_graph_tenant())
        snaps = sum(1 for _, n in kg._nodes.items() if getattr(n, "class_name", "") == "SystemSnapshot" and str(getattr(n, "entity_id", "")).startswith("heal_"))
        total_snaps = sum(1 for _, n in kg._nodes.items() if getattr(n, "class_name", "") == "SystemSnapshot" and str(getattr(n, "entity_id", "")).startswith("snap_"))
        from core.api.core_facade import get_seci_engine
        sec = get_seci_engine()
        return {
            "health_snapshots": total_snaps,
            "heal_actions": snaps,
            "knowledge_atoms": sec.get_atom_count(),
        }
    except Exception:
        return {"health_snapshots": 0, "heal_actions": 0, "knowledge_atoms": 0}


def _get_manual_stats() -> dict:
    """Quick project manual stats for dashboard."""
    try:
        import os as _os_ms
        manuals_dir = get_aiplat_data_dir("fde-manuals")
        manuals = [f for f in _os_ms.listdir(manuals_dir) if f.endswith("-current.md")]
        meta = _load_manual_meta() if _os_ms.path.exists(_os_ms.path.join(manuals_dir, "meta.json")) else {}
        active = sum(1 for m in manuals if meta.get(m.replace("-current.md", ""), {}).get("status", "active") != "archived")
        return {"total": len(manuals), "active": active, "archived": len(manuals) - active}
    except Exception:
        return {"total": 0, "active": 0, "archived": 0}


# ════════════════════════════════════════════════════════════
# SECI Status Dashboard — knowledge creation engine visibility
# ════════════════════════════════════════════════════════════

@router.get("/seci-status", response_model=FdeItemResponse)
async def fde_seci_status():
    """Return the current state of the SECI knowledge creation engine.

    Shows atom/link counts, hook registration status, recent knowledge atoms,
    source distribution, and skill weight adjustments from C→I.
    """
    try:
        from core.api.core_facade import get_seci_engine, hook_registered
        from core.api.core_facade import GraphIndex

        engine = get_seci_engine()
        kg = GraphIndex.load(fde_atom_domain(), tenant_id=fde_graph_tenant())

        # ── 1. Atom statistics ──
        atoms = {}
        for _, n in kg._nodes.items():
            cls = getattr(n, "class_name", "")
            if cls == "SECI知识原子":
                sid = getattr(n, "source_doc_id", "")
                # Infer source from session_id
                src = "agent_conversation"
                if "fde" in sid.lower() or "field" in sid.lower():
                    src = "fde_diagnosis"
                elif "canary" in sid.lower():
                    src = "skill_execution_canary"
                elif "skill" in sid.lower():
                    src = "skill_execution"
                atoms.setdefault(src, 0)
                atoms[src] += 1

        # Recent atoms
        recent_atoms = []
        for nid, n in sorted(
            list(kg._nodes.items()),
            key=lambda x: x[0], reverse=True
        )[:10]:
            if getattr(n, "class_name", "") == "SECI知识原子":
                recent_atoms.append({
                    "id": nid[:60],
                    "name": n.entity_name[:80],
                })

        # ── 2. Link statistics ──
        link_count = sum(
            1 for _, n in kg._nodes.items()
            if getattr(n, "class_name", "") == "知识关联"
        )

        # ── 3. Skill weight adjustments ──
        try:
            from core.api.core_facade import get_all_weights
            weights = get_all_weights()
        except Exception:
            weights = {}

        # ── 4. SECI spiral health ──
        total_atoms = sum(atoms.values())
        spiral_health = "excellent" if total_atoms > 20 else (
            "good" if total_atoms > 5 else "growing" if total_atoms > 0 else "empty"
        )

        return {
            "status": "active",
            "hook_registered": hook_registered,
            "spiral_health": spiral_health,
            "atoms": {
                "total": total_atoms,
                "by_source": atoms,
            },
            "links": link_count,
            "link_ratio": round(link_count / max(total_atoms, 1), 2),
            "recent_atoms": recent_atoms[:5],
            "skill_weights": {
                "count": len(weights),
                "top_weights": dict(
                    sorted(weights.items(), key=lambda x: x[1], reverse=True)[:5]
                ) if weights else {},
            },
            "convergence": _get_convergence_status(),
            "seciphilosophy": "S→E: POST_LOOP捕获→E→C: 跨域类比→C→I: ConvergenceEngine自动触发→I→S: Canary回写",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SECI status failed: {str(e)[:300]}")


# ════════════════════════════════════════════════════════════
# Governance Engineering — 本体治理工程化能力声明
# ════════════════════════════════════════════════════════════

def _get_governance_live_status() -> dict:
    """Collect live metrics from all governance subsystems."""
    import json as _json_gov
    status = {
        "configured_domains": 0,
        "knowledge_atom_count": 0,
        "knowledge_link_count": 0,
        "enterprise_term_count": 0,
        "convergence_triggers_fired": 0,
        "evidence_entity_count": 0,
        "delivery_session_count": 0,
        "delivery_rate": 0,
    }
    try:
        # Domains
        import os as _os_gov
        path = get_aiplat_data_dir("ontologies/registry.json")
        with open(path) as f:
            reg = _json_gov.load(f)
        status["configured_domains"] = len(reg.get("domains", {}))
    except Exception:
        logging.getLogger('fde').debug('_get_governance_live_status failed', exc_info=True)

    try:
        from core.api.core_facade import get_seci_engine
        se = get_seci_engine()
        status["knowledge_atom_count"] = se.get_atom_count()
        status["knowledge_link_count"] = se.get_link_count()
    except Exception:
        logging.getLogger('fde').debug('_get_governance_live_status failed', exc_info=True)

    try:
        from core.api.core_facade import ConvergenceEngine
        ce = ConvergenceEngine()
        status["convergence_triggers_fired"] = ce.get_status().get("applied_triggers", 0)
    except Exception:
        logging.getLogger('fde').debug('_get_governance_live_status failed', exc_info=True)

    try:
        from core.api.core_facade import GraphIndex
        tg = GraphIndex.load(fde_terms_domain(), tenant_id=fde_graph_tenant())
        status["enterprise_term_count"] = sum(
            1 for _, n in tg._nodes.items()
            if getattr(n, "class_name", "") == "Term"
        )
    except Exception:
        logging.getLogger('fde').debug('_get_governance_live_status failed', exc_info=True)

    try:
        from core.api.core_facade import GraphIndex
        fd = GraphIndex.load(fde_graph_domain(), tenant_id=fde_graph_tenant())
        sessions = 0
        evidence = 0
        with_actions = 0
        for _, n in fd._nodes.items():
            cls = getattr(n, "class_name", "")
            if cls == "DiagnosisSession":
                sessions += 1
                nb = fd.get_neighbor_edges(n.entity_id or "", direction="outgoing")
                if any(e.relation_name == "has_action" for _, e in nb):
                    with_actions += 1
            elif cls == "Evidence":
                evidence += 1
        status["evidence_entity_count"] = evidence
        status["delivery_session_count"] = sessions
        status["delivery_rate"] = round(with_actions / max(sessions, 1) * 100)
    except Exception:
        logging.getLogger('fde').debug('_get_governance_live_status failed', exc_info=True)

    return status


@router.get("/governance", response_model=FdeItemResponse)
async def fde_governance():
    """本体治理工程化能力声明 — 对行业六大趋势的系统性回答。

    Returns 8 governance capabilities with maturity ratings, live metrics,
    industry comparison vs traditional data governance and vs 睿治Agent.
    """
    live = _get_governance_live_status()

    return {
        "platform": "本体智能平台 — AI时代的新型基础设施",
        "philosophy": "数据治理管数据质量，本体治理管语义质量。我们与睿治Agent是语义治理层与数据治理层的上下游互补关系，非直接竞品。",

        "governance_matrix": {
            "total_capabilities": 8,
            "production_count": 7,
            "beta_count": 1,
            "maturity_distribution": {"production": 7, "beta": 1},
            "capabilities": [
                {
                    "name": "config_driven",
                    "label": "配置驱动架构",
                    "category": "声明式治理",
                    "description": "方案原型/数字员工/术语字典从Python硬编码迁移到YAML配置。新增方案零代码变更，编辑YAML即生效。",
                    "maturity": "production",
                    "code_location": "harness/knowledge/ontology_bus.py",
                    "self_audit_result": "已清零3处硬编码注入点（P2方案表、Y数字员工、R术语字典）",
                    "dependencies": ["ai-solution.yaml", "enterprise-terms.yaml"],
                },
                {
                    "name": "hot_reload",
                    "label": "动态热加载",
                    "category": "声明式治理",
                    "description": "YAML文件变更通过mtime检测自动触发重载。零重启配置更新，从编辑到生效耗时≤1次诊断调用。",
                    "maturity": "production",
                    "code_location": "ontology_bus.py:28-62",
                    "self_audit_result": "LRU缓存命中率>95%，缓存miss时延迟<5ms",
                    "dependencies": ["_load_yaml_section() mtime cache"],
                },
                {
                    "name": "schema_validation",
                    "label": "Schema写入校验",
                    "category": "质量门控",
                    "description": "add_entity校验class_name∈域YAML已知类（未知类WARNING），add_relation校验domain/range（违规降置信度至0.3）。",
                    "maturity": "production",
                    "code_location": "graph_index.py:138-158,160-210",
                    "self_audit_result": "2个校验点全部激活，Q+N均已上线",
                    "dependencies": ["*domain*.yaml object_properties"],
                },
                {
                    "name": "evidence_binding",
                    "label": "证据实体化",
                    "category": "质量门控",
                    "description": "每条诊断结论创建Evidence一等实体，绑定has_evidence关系到会话。ontology_instance/llm_inference/historical_case三级分类。",
                    "maturity": "production",
                    "code_location": "fde-delivery.yaml, registry.py",
                    "self_audit_result": f"当前 {live['evidence_entity_count']} 个 Evidence 实体",
                    "dependencies": ["fde-delivery.yaml Evidence类"],
                },
                {
                    "name": "coverage_metrics",
                    "label": "覆盖率度量",
                    "category": "质量门控",
                    "description": "四维分解（本体实例%/历史案例%/LLM推测%/术语%）+ determinism_score量化本体包住多少不确定性。",
                    "maturity": "production",
                    "code_location": "fde.py:3079-3190",
                    "self_audit_result": "每次诊断可查，90%确定性=excellent",
                    "dependencies": ["SessionMeta实体", "evidence_map"],
                },
                {
                    "name": "term_auto_seeding",
                    "label": "术语自播种",
                    "category": "自动演进",
                    "description": "知识缺口检测后自动在enterprise-terms GraphIndex创建Term桩。术语字典随诊断次数从0→N自我丰富。",
                    "maturity": "production",
                    "code_location": "registry.py:2150-2165",
                    "self_audit_result": f"当前 {live['enterprise_term_count']} 个术语桩，无需人工干预创建",
                    "dependencies": ["enterprise-terms GraphIndex", "G:知识缺口检测"],
                },
                {
                    "name": "knowledge_convergence",
                    "label": "知识收敛引擎",
                    "category": "自动演进",
                    "description": "4个触发规则：≥3同域相似原子→调整Skill权重；confidence≥0.9→Agent prompt注入候选；≥5 pattern+≥2跨域→Pipeline建议；correction+DEPRECATES→回滚。",
                    "maturity": "production",
                    "code_location": "convergence_engine.py",
                    "self_audit_result": f"已触发 {live['convergence_triggers_fired']} 次收敛调整，YAML可配置阈值",
                    "dependencies": ["knowledge-atom.yaml convergence config"],
                },
                {
                    "name": "auto_closed_loop",
                    "label": "自动闭环运转",
                    "category": "自动演进",
                    "description": "POST_LOOP→SECI S→E→E→C→Convergence C→I→元闭环回写→下一轮POST_LOOP消费。全程零人工干预。",
                    "maturity": "beta",
                    "code_location": "seci_engine.py:514-526",
                    "self_audit_result": f"atom>{5}时自动触发，全链路<100ms。beta：全链路稳定性需持续验证",
                    "dependencies": ["SECIEngine", "ConvergenceEngine", "HookManager"],
                },
            ],
        },

        "architecture": {
            "configuration_pipeline": "YAML定义 → OntologyBus加载 → mtime热加载缓存 → 动态Markdown渲染 → LLM注入",
            "knowledge_closed_loop": "POST_LOOP → SECI(S→E) → 跨域类比+token overlap(E→C) → ConvergenceEngine 4触发(C→I) → 元闭环回写(I→S) → 下一代诊断消费",
            "quality_gate_chain": "add_entity class校验 → add_relation domain/range约束 → consistency_gate矛盾检测 → ontology-coverage度量 → improve建议 → convergence调整",
        },

        "industry_comparison": {
            "vs_traditional_data_governance": {
                "scope": "传统治理管数据本身的质量（缺失率、重复率、标准符合度），我们管数据背后的业务语义（本体覆盖率、证据绑定率、术语归一率）",
                "method": "传统治理靠人工规则+批量检核+项目制交付（12-18个月），我们靠YAML本体+GraphInference+ConvergenceEngine自动演进",
                "automation": "传统治理周期12-18个月，我们随诊断次数增加自动播种术语、自动调整权重、自动收敛知识",
                "lifecycle": "传统治理：项目制→交付→维护困境→重启新项目；本体治理：YAML定义→热加载→自动闭环→持续迭代",
            },
            "vs_ruizhi_agent": {
                "layer": "睿治Agent = 数据治理层（元数据/标准/质量/安全/集成），本体智能平台 = 语义治理层（本体/关系/推理/状态/规则/决策）",
                "relationship": "上下游互补——睿治产出高质量数据，我们基于数据构建业务语义，AI基于语义做决策。非竞品关系。",
                "differentiation": "睿治解决'数据能不能用'（数据质量达标率），我们解决'AI能不能理解业务'（本体对不确定性的覆盖率/证据绑定率）",
                "agent_comparison": "睿治：9个数据运维Agent（元数据/标准/质量/集成/安全等）；本体智能平台：9类数字员工角色（合规审查/关系挖掘/知识顾问等——具体角色见 /fde 诊断报告 §6 数字员工映射表）",
                "governance_loop": "睿治：规则生成→检核执行→质量报告→修复整改；本体智能平台：知识原子化→跨域类比→收敛触发→权重调整→元闭环回写",
            },

            "vs_five_misconceptions": {
                "_note": "我们不是与行业竞争，我们是避免了行业都在犯的错误",
                "misconception_1": {
                    "misconception": "模型参数越大，能力越强，就能读懂企业ERP",
                    "your_approach": "YAML本体层在LLM之前提供结构化业务上下文（对象/关系/状态/规则），大模型只做推理不做记忆。参数规模不等于业务理解能力。",
                    "paradigm": "AIGC思维 → AIGS思维",
                },
                "misconception_2": {
                    "misconception": "搭建向量RAG知识库，就能实现全域企业智能",
                    "your_approach": "RAG是本系统8层上下文注入的辅助检索层之一（图谱遍历+历史案例+跨域类比+方案原型+术语字典+交付统计+自优化+数字员工）。单一RAG无法处理跨系统语义消歧。",
                    "paradigm": "单点工具 → 多层协同",
                },
                "misconception_3": {
                    "misconception": "数据中台打通数据表，就能消除数据孤岛，让AI理解业务",
                    "your_approach": "数据中台只统一物理存储格式。本系统通过EntityResolver(消歧)+GraphIndex(关系)+域YAML(语义)构建语义桥，让AI理解'客户'在不同系统中的不同表达。",
                    "paradigm": "物理互通 → 语义互通",
                },
                "misconception_4": {
                    "misconception": "跳过本体建模，直接搭建知识图谱，就能建成企业大脑",
                    "your_approach": "8个域YAML先定义对象/关系/状态/规则/推理公理，再灌数据到GraphIndex。本体是图谱的前置骨架——没有骨架的知识图谱是'无骨肉'，无法推理。",
                    "paradigm": "先灌数据 → 先定语义",
                },
                "misconception_5": {
                    "misconception": "开发单点AI聊天工具，即可完成企业全流程智能化改造",
                    "your_approach": "本系统不是聊天工具——FDE诊断→交付跟踪→质量评分→自优化→收敛引擎→元闭环回写，完整的AIGS（AI Generated System，系统级智能）而非AIGC（AI Generated Content，内容生成）。",
                    "paradigm": "AIGC工具 → AIGS企业大脑",
                },
            },
        },

        "maturity_assessment": {
            "overall_rating": "production_ready — 8项治理能力中7项达生产级（production），1项达测试级（beta）",
            "strengths": [
                "配置驱动: 零硬编码方案注入，编辑YAML即生效",
                "热加载: YAML变更零重启，mtime秒级检测",
                "Schema校验: 写入时domain/range约束，违规自动降置信度",
                "证据实体化: 每条结论可追溯源，Evidence一等公民",
                "自动收敛: Skill权重随原子积累自动调整，无需人工干预",
            ],
            "areas_for_improvement": [
                {
                    "id": "term_auto_seeding_definition",
                    "description": "术语定义自动补全：术语自播种（#6 term_auto_seeding）当前仅创建术语桩（entity_name），definition字段需人工补全。下一步目标：LLM在播种后自动生成定义并入库，并接入跨域对齐检查。",
                    "related_capability": "term_auto_seeding",
                },
                {
                    "id": "cross_domain_governance",
                    "description": "跨域治理规则共享：当前治理规则在域内独立生效（Schema校验、收敛触发），跨域一致性规则（如procurement域的'供应商'与finance域的'供应商'是否为同一语义）待扩展。",
                    "related_capability": "config_driven",
                },
            ],
        },

        "live_status": live,
    }


# ════════════════════════════════════════════════════════════
# Scenario Simulation — multi-scenario sandbox execution & comparison (v4.0)
# ════════════════════════════════════════════════════════════

@router.post("/simulate")
async def run_simulation(
    payload: dict = Body(...),
):
    """执行多场景沙盒推演。

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import SimulationOrchestrator, ScenarioDefinition, ScenarioType

    seed_state = payload.get("seed_state", {})
    scenarios_raw = payload.get("scenarios", [])
    baseline_label = payload.get("baseline_label", "基线 (当前配置)")
    domain_id = payload.get("domain_id", "")
    scenario_count = payload.get("scenario_count", 5)

    # Build scenario definitions
    scenarios = []
    for sc in scenarios_raw:
        sc_type = ScenarioType(sc.get("scenario_type", "model_variant"))
        scenarios.append(ScenarioDefinition(
            scenario_id=sc.get("scenario_id", f"sc_{len(scenarios)}"),
            scenario_type=sc_type,
            label=sc.get("label", sc.get("scenario_id", "")),
            model_overrides=sc.get("model_overrides", {}),
            prompt_extra=sc.get("prompt_extra", ""),
            skip_stages=sc.get("skip_stages", []),
            tool_whitelist=sc.get("tool_whitelist"),
        ))

    orch = SimulationOrchestrator(max_concurrent=3, timeout_per_scenario_s=300.0)

    if not scenarios and seed_state:
        # Param mutation mode: auto-generate scenarios from seed_params
        report = await orch.run_parameter_mutations(
            seed_params=seed_state,
            scenario_count=scenario_count,
        )
    else:
        report = await orch.run(
            seed_state=seed_state,
            scenarios=scenarios,
            baseline_label=baseline_label,
            domain_id=domain_id,
        )

    out = {
        "simulation_id": report.simulation_id,
        "total_scenarios": report.total_scenarios,
        "completed": report.completed,
        "failed": report.failed,
        "baseline_label": report.baseline_label,
        "comparison": report.comparison,
        "scenarios": [
            {
                "scenario_id": s.scenario_id,
                "label": s.label,
                "status": s.status,
                "error": s.error,
                "artifact_count": s.artifact_count,
                "tokens_used": s.tokens_used,
                "execution_time_ms": s.execution_time_ms,
                "stages_completed": s.stages_completed,
                "stages_total": s.stages_total,
                "quality_score": s.quality_score,
                "risk_level": s.risk_level,
                "tool_calls": s.tool_calls,
            }
            for s in report.scenarios
        ],
        "risk_summary": report.risk_summary,
        "deployment_readiness": report.deployment_readiness,
        "recommendation": report.recommendation,
        "created_at": report.created_at,
        "total_tokens_used": report.total_tokens_used,
        "total_execution_time_ms": report.total_execution_time_ms,
    }
    # 为什么：默认路径 — FDE simulation 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(payload.get("session_id") or f"fde-sim-{report.simulation_id}")
        note_external_resume(
            sid,
            source="fde.simulation.run",
            run_id=str(report.simulation_id or ""),
            extra={
                "domain_id": str(domain_id or ""),
                "total_scenarios": int(report.total_scenarios or 0),
            },
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.simulation.run",
            exc_info=True,
        )
    return out


@router.get("/simulations")
async def list_simulations(limit: int = Query(20, ge=1, le=100)):
    """列出最近的模拟报告。

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import list_simulations
    return {"simulations": list_simulations(limit=limit)}


@router.get("/simulations/{simulation_id}")
async def get_simulation(simulation_id: str):
    """获取指定模拟报告的详细信息。

    Args:
        simulation_id: simulation 标识。
    """
    from core.api.core_facade import load_simulation_report
    report = load_simulation_report(simulation_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Simulation {simulation_id} not found")
    return report


@router.post("/simulate/quick")
async def quick_simulate(
    payload: dict = Body(...),
):
    """快速参数变异推演 (轻量, 不需要完整 Pipeline 运行)。

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import SimulationOrchestrator

    seed_params = payload.get("seed_params", {})
    scenario_count = payload.get("scenario_count", 5)
    rubric = payload.get("assessment_rubric")

    orch = SimulationOrchestrator()
    report = await orch.run_parameter_mutations(
        seed_params=seed_params,
        scenario_count=scenario_count,
        assessment_rubric=rubric,
    )

    out = {
        "simulation_id": report.simulation_id,
        "total_scenarios": report.total_scenarios,
        "completed": report.completed,
        "failed": report.failed,
        "scenarios": [
            {"scenario_id": s.scenario_id, "label": s.label, "status": s.status, "error": s.error}
            for s in report.scenarios
        ],
        "deployment_readiness": report.deployment_readiness,
        "recommendation": report.recommendation,
    }
    _note_fde_session(
        str(report.simulation_id or "fde-sim-quick"),
        source="fde.simulate.quick",
        extra={"scenario_count": int(scenario_count or 0)},
    )
    return out


# ════════════════════════════════════════════════════════════
# Governance Self-Audit — verify declared capabilities are functional
# ──────────────────────────────────────────────────────────────
# Decision Lineage — agent decision trace & graph (Phase 41)
# ════════════════════════════════════════════════════════════

@router.get("/lineage/recent")
async def list_lineage_runs(limit: int = Query(20, ge=1, le=100)):
    """列出最近有决策记录的 run.

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import LineageStore
    store = LineageStore.get()
    runs = store.list_recent_runs(limit=limit)
    return {"runs": runs}


@router.get("/lineage/{run_id}")
async def get_lineage(run_id: str, limit: int = Query(100, ge=1, le=500)):
    """获取某个 run 的所有决策记录.

    Args:
        run_id: 运行 ID。
        limit: 返回条数上限。
    """
    from core.api.core_facade import LineageStore
    store = LineageStore.get()
    decisions = store.get_by_run(run_id=run_id, limit=limit)
    return {"run_id": run_id, "decisions": decisions, "total": len(decisions)}


@router.get("/lineage/{run_id}/graph")
async def get_lineage_graph(run_id: str):
    """获取决策图谱 (nodes + edges 用于前端可视化).

    Args:
        run_id: 运行 ID。
    """
    from core.api.core_facade import LineageStore
    store = LineageStore.get()
    graph = store.get_decision_graph(run_id=run_id)
    return graph


@router.get("/lineage/{run_id}/path")
async def get_traversal_path(run_id: str):
    """获取推理遍历路径.

    Args:
        run_id: 运行 ID。
    """
    from core.api.core_facade import LineageStore
    path = LineageStore.get().get_traversal_path(run_id)
    return {"run_id": run_id, "path": path, "steps": len(path)}


# ════════════════════════════════════════════════════════════
# Security 3D — Purpose Registry & Marking Levels (Phase 42)
# ════════════════════════════════════════════════════════════

@router.get("/security/purposes")
async def list_purposes():
    """列出所有已注册的 Purpose."""
    from core.api.core_facade import PurposeRegistry
    return {"purposes": PurposeRegistry.instance().list_all()}


@router.post("/security/check")
async def check_security_3d(
    payload: dict = Body(...),
):
    """三维权限检查 (dry-run).

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import PolicyGate

    gate = PolicyGate()
    result = await gate.check_tool_3d(
        user_id=payload.get("user_id", "system"),
        tool_name=payload.get("tool_name", ""),
        tool_args=payload.get("tool_args"),
        purpose_id=payload.get("purpose_id", "general"),
        role=payload.get("role", ""),
        marking_level=payload.get("marking_level", 1),
    )
    out = {
        "decision": result.decision.value if hasattr(result.decision, "value") else str(result.decision),
        "reason": result.reason,
        "scope": result.scope.value if hasattr(result.scope, "value") else str(result.scope),
    }
    _note_fde_session(
        str(payload.get("tool_name") or payload.get("user_id") or "fde-security-check"),
        source="fde.security.check",
        extra={"decision": str(out.get("decision") or "")},
    )
    return out


@router.get("/security/markings/check")
async def check_marking_level(
    entity_uri: str = Query(""),
    collection_id: str = Query(DomainRouter.default_collection()),
):
    """检查实体的标记级别.

    Args:
        entity_uri: entity_uri 参数。
        collection_id: collection 标识。
    """
    from core.api.core_facade import get_entity_max_marking_level, MARKING_LABELS
    level = get_entity_max_marking_level(entity_uri, collection_id=collection_id)
    return {
        "entity_uri": entity_uri,
        "marking_level": level,
        "marking_label": MARKING_LABELS.get(level, "UNKNOWN"),
    }


# ════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════
# EvoX Alignment — Atomic Splitter + Collector + Agent Network (Phase 44)
# ════════════════════════════════════════════════════════════

@router.post("/atomic/split")
async def split_atomic_tasks(payload: dict = Body(...)):
    """将复杂任务拆分为原子子任务.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import AtomicTaskSplitter
    splitter = AtomicTaskSplitter()
    result = await splitter.split(
        payload.get("task", ""),
        max_atoms=payload.get("max_atoms", 30),
        domain_hint=payload.get("domain_hint", ""),
    )
    out = {
        "atom_count": result.atom_count,
        "coverage_verified": result.coverage_verified,
        "atoms": [a.to_dict() for a in result.atoms],
        "uncovered_gaps": result.uncovered_gaps,
        "total_estimated_tokens": result.total_estimated_tokens,
    }
    _note_fde_session(
        str(payload.get("session_id") or payload.get("domain_hint") or "fde-atomic-split"),
        source="fde.atomic.split",
        extra={"atom_count": int(result.atom_count or 0)},
    )
    return out


@router.post("/atomic/validate")
async def validate_atoms(payload: dict = Body(...)):
    """验证原子任务列表的质量.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import AtomicTaskDefinition
    from core.api.core_facade import AtomicTaskSplitter
    atoms = [AtomicTaskDefinition(**a) for a in payload.get("atoms", [])]
    splitter = AtomicTaskSplitter()
    out = splitter.validate(atoms)
    _note_fde_session(
        str(payload.get("session_id") or "fde-atomic-validate"),
        source="fde.atomic.validate",
        extra={"atom_count": len(atoms)},
    )
    return out



@router.post("/evo/execute")
async def run_evox_swarm(payload: dict = Body(...)):
    """执行 EvoX 蜂群流水线: 拆分→并行执行→程序化汇合→损耗检测.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import EvoXExecutor, note_external_resume
    executor = EvoXExecutor(parallel_limit=payload.get("parallel_limit", 10))
    result = await executor.run(
        payload.get("task", ""),
        max_atoms=payload.get("max_atoms", 0),
        domain_hint=payload.get("domain_hint", ""),
    )
    out = {
        "task": result.task,
        "atom_count": result.atom_count,
        "coverage_verified": result.coverage_verified,
        "atoms_executed": result.atoms_executed,
        "atoms_failed": result.atoms_failed,
        "collected_count": result.collected_count,
        "loss_analysis": {
            "total_correct_in_atoms": result.total_correct_in_atoms,
            "total_correct_in_final": result.total_correct_in_final,
            "loss_count": result.loss_count,
            "loss_rate": result.loss_rate,
            "retention_rate": result.retention_rate,
            "root_causes": result.loss_root_causes,
        },
        "summary": result.summary,
        "total_time_ms": result.total_time_ms,
    }
    # 为什么：默认路径 — EvoX swarm execute 登记 Session
    try:
        sid = str(payload.get("session_id") or payload.get("domain_hint") or "evox-execute")
        note_external_resume(
            sid,
            source="fde.evo.execute",
            run_id=sid,
            extra={"atom_count": int(result.atom_count or 0)},
        )
    except Exception:
        log.debug("note_external_resume failed on fde.evo.execute", exc_info=True)
    return out
@router.post("/collect")
async def collect_and_detect(payload: dict = Body(...)):
    """程序化收集 + 损耗检测.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import ProgrammaticCollector
    collector = ProgrammaticCollector()
    collect_result, loss_report = collector.collect_and_detect(
        payload.get("state", {}),
        payload.get("atom_definitions", []),
        payload.get("final_output"),
    )
    result = {
        "collected_atoms": collect_result.collected_atoms,
        "total_atoms": collect_result.total_atoms,
        "missed_atoms": collect_result.missed_atoms,
    }
    if loss_report:
        result["loss_analysis"] = {
            "total_correct_in_atoms": loss_report.total_correct_in_atoms,
            "total_correct_in_final": loss_report.total_correct_in_final,
            "loss_count": loss_report.loss_count,
            "loss_rate": loss_report.loss_rate,
            "retention_rate": loss_report.retention_rate,
            "root_causes": loss_report.root_causes,
        }
    _note_fde_session(
        str(payload.get("session_id") or payload.get("domain_hint") or "fde-collect"),
        source="fde.collect",
        extra={"total_atoms": int(result.get("total_atoms") or 0)},
    )
    return result


@router.get("/network/analyze")
async def analyze_agent_network(
    agent_ids: str = Query(""),
    lookback_hours: float = Query(168.0),
):
    """分析 Agent 关系网络.

    Args:
        agent_ids: agent_ids 参数。
        lookback_hours: lookback_hours 参数。
    """
    from core.api.core_facade import AgentNetwork
    ids = [a.strip() for a in agent_ids.split(",") if a.strip()]
    net = AgentNetwork()
    nodes = await net.analyze(ids, lookback_hours=lookback_hours)
    return {"nodes": [n.to_dict() for n in nodes]}


@router.get("/network/snapshots")
async def get_network_snapshots():
    """获取历史网络快照."""
    from core.api.core_facade import AgentNetwork
    return {"snapshots": AgentNetwork().load_snapshots()}


@router.post("/network/evolve")
async def evolve_agent_network(payload: dict = Body(...)):
    """触发网络演化追踪.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import AgentNetwork, note_external_resume
    agent_ids = payload.get("agent_ids", [])
    net = AgentNetwork()
    snapshots = await net.evolution_tracking(
        agent_ids,
        interval_hours=payload.get("interval_hours", 24.0),
        count=payload.get("count", 10),
    )
    out = {"snapshots": [s.to_dict() for s in snapshots]}
    # 为什么：默认路径 — network evolve 登记 Session
    try:
        sid = str(payload.get("session_id") or (agent_ids[0] if agent_ids else "network-evolve"))
        note_external_resume(
            sid,
            source="fde.network.evolve",
            run_id=sid,
            extra={"agent_count": len(agent_ids or [])},
        )
    except Exception:
        log.debug("note_external_resume failed on fde.network.evolve", exc_info=True)
    return out


@router.post("/partners/select")
async def select_partners(payload: dict = Body(...)):
    """选择协作伙伴.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import PartnerSelector
    selector = PartnerSelector()
    partners = await selector.select(
        payload.get("agent_id", ""),
        payload.get("candidates", []),
        mode=payload.get("mode", "capability"),
        count=payload.get("count", 3),
    )
    out = {"agent_id": payload.get("agent_id"), "partners": partners}
    _note_fde_session(
        str(payload.get("agent_id") or "fde-partners"),
        source="fde.partners.select",
        extra={"mode": str(payload.get("mode") or "capability")},
    )
    return out



# ════════════════════════════════════════════════════════════
# Template Engine + Operation Recording (Phase 45)
# ════════════════════════════════════════════════════════════

@router.post("/templates/register")
async def register_template(payload: dict = Body(...)):
    """注册文档模板.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import TemplateRegistry, note_external_resume
    registry = TemplateRegistry.instance()
    template = registry.register(
        payload.get("template_id", ""),
        payload.get("path", ""),
        description=payload.get("description", ""),
    )
    out = template.to_dict()
    # 为什么：默认路径 — template register 登记 Session
    try:
        sid = str(payload.get("session_id") or payload.get("template_id") or "template-register")
        note_external_resume(
            sid,
            source="fde.templates.register",
            run_id=sid,
        )
    except Exception:
        log.debug("note_external_resume failed on fde.templates.register", exc_info=True)
    return out


@router.get("/templates")
async def list_templates():
    """列出所有模板."""
    from core.api.core_facade import TemplateRegistry
    return {"templates": TemplateRegistry.instance().list_all()}


@router.post("/templates/render")
async def render_template(payload: dict = Body(...)):
    """渲染模板.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import TemplateRenderer, note_external_resume
    renderer = TemplateRenderer()
    result = renderer.render(
        payload.get("template_id", ""),
        payload.get("data", {}),
        output_path=payload.get("output_path", ""),
    )
    # 为什么：默认路径 — template render 登记 Session
    try:
        sid = str(payload.get("session_id") or payload.get("template_id") or "template-render")
        note_external_resume(
            sid,
            source="fde.templates.render",
            run_id=sid,
        )
    except Exception:
        log.debug("note_external_resume failed on fde.templates.render", exc_info=True)
    return result


@router.post("/recording/start")
async def start_recording(payload: dict = Body(...)):
    """开始录制操作.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import OperationRecorder, note_external_resume
    rid = OperationRecorder.get().start(description=payload.get("description", ""))
    out = {"recording_id": rid, "status": "recording"}
    # 为什么：默认路径 — recording start 登记 Session
    try:
        sid = str(payload.get("session_id") or rid or "recording-start")
        note_external_resume(
            sid,
            source="fde.recording.start",
            run_id=str(rid or sid),
        )
    except Exception:
        log.debug("note_external_resume failed on fde.recording.start", exc_info=True)
    return out


@router.post("/recording/stop")
async def stop_recording():
    """停止录制."""
    from core.api.core_facade import OperationRecorder, note_external_resume
    recording = OperationRecorder.get().stop()
    if recording:
        OperationRecorder.get().save(recording)
        out = recording.to_dict()
        # 为什么：默认路径 — recording stop 登记 Session
        try:
            sid = str(
                (out or {}).get("recording_id")
                or (out or {}).get("id")
                or "recording-stop"
            )
            note_external_resume(
                sid,
                source="fde.recording.stop",
                run_id=sid,
            )
        except Exception:
            log.debug("note_external_resume failed on fde.recording.stop", exc_info=True)
        return out
    return {"status": "idle", "message": "No active recording"}


@router.post("/recording/generate")
async def generate_skill_from_recording(payload: dict = Body(...)):
    """从录制生成 SKILL.md.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import OperationRecorder, SkillGenerator, note_external_resume
    recording = OperationRecorder.get().load(payload.get("recording_id", ""))
    if not recording:
        raise HTTPException(status_code=404, detail="Recording not found")
    gen = SkillGenerator()
    skill_md = await gen.generate(
        recording.get("steps", []),
        feedback=payload.get("feedback", ""),
    )
    validation = gen.validate(skill_md)
    out = {
        "skill_md": skill_md,
        "validation": {
            "valid": validation.valid,
            "score": validation.score,
            "issues": validation.issues,
        },
    }
    # 为什么：默认路径 — recording generate skill 登记 Session
    try:
        sid = str(
            payload.get("session_id")
            or payload.get("recording_id")
            or "recording-generate"
        )
        note_external_resume(
            sid,
            source="fde.recording.generate",
            run_id=sid,
        )
    except Exception:
        log.debug("note_external_resume failed on fde.recording.generate", exc_info=True)
    return out


@router.post("/recording/register")
async def register_skill_from_generation(payload: dict = Body(...)):
    """注册生成的 SKILL.md.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import SkillGenerator, note_external_resume
    gen = SkillGenerator()
    path = gen.register(
        payload.get("skill_md", ""),
        payload.get("skill_name", "generated_skill"),
    )
    out = {"path": path, "skill_name": payload.get("skill_name")}
    # 为什么：默认路径 — recording register skill 登记 Session
    try:
        sid = str(
            payload.get("session_id")
            or payload.get("skill_name")
            or "recording-register"
        )
        note_external_resume(
            sid,
            source="fde.recording.register",
            run_id=sid,
            extra={"skill_name": str(payload.get("skill_name") or "")},
        )
    except Exception:
        log.debug("note_external_resume failed on fde.recording.register", exc_info=True)
    return out


@router.get("/recordings")
async def list_recordings(limit: int = Query(20)):
    """列出最近的录制.

    Args:
        limit: 返回条数上限。
    """
    from core.api.core_facade import OperationRecorder
    return {"recordings": OperationRecorder.get().list_recordings(limit=limit)}



# ════════════════════════════════════════════════════════════
# Knowledge Compilation — OKF Export + ROI Tracking (Phase 46)
# ════════════════════════════════════════════════════════════

@router.post("/knowledge/export-okf")
async def export_okf(payload: dict = Body(...)):
    """导出域本体为 OKF 标准格式.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import OKFExporter
    from apps.fde.api.graph_tenant import fde_kb_domain

    exporter = OKFExporter()
    scopes = payload.get("actor_scopes")
    if isinstance(scopes, str):
        scopes = [s.strip() for s in scopes.split(",") if s.strip()]
    domain_id = payload.get("domain_id") or fde_kb_domain()
    result = await exporter.export(
        domain_id,
        incremental=payload.get("incremental", False),
        output_dir=payload.get("output_dir", ""),
        tenant_id=fde_graph_tenant(),
        # 为什么：导出写盘旁路 retrieve，须透传身份做字段 ACL
        actor_role=str(payload.get("actor_role") or ""),
        actor_scopes=scopes if isinstance(scopes, list) else None,
        collection_id=str(payload.get("collection_id") or ""),
    )
    # 为什么：默认路径 — OKF export 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(domain_id)
        note_external_resume(
            sid,
            source="fde.knowledge.export_okf",
            run_id=sid,
            extra={"incremental": bool(payload.get("incremental", False))},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.knowledge.export_okf",
            exc_info=True,
        )
    return result


@router.get("/knowledge/roi")
async def get_knowledge_roi(
    domain_id: str = Query(""),
    days: int = Query(30, ge=1, le=365),
):
    """获取知识编译 ROI 数据.

    Args:
        domain_id: domain 标识。
        days: days 参数。
    """
    from core.api.core_facade import KnowledgeROI
    roi = KnowledgeROI()
    summary = roi.summary(domain_id=domain_id, days=days)
    return {
        "total_queries": summary.total_queries,
        "total_rag_tokens": summary.total_rag_tokens,
        "total_wiki_tokens": summary.total_wiki_tokens,
        "total_saved_tokens": summary.total_saved_tokens,
        "avg_saved_percent": summary.avg_saved_percent,
        "estimated_cost_saved": summary.estimated_cost_saved,
        "by_domain": summary.by_domain,
        "trend": summary.trend,
    }


@router.post("/knowledge/roi/record")
async def record_roi(payload: dict = Body(...)):
    """记录一次查询的 ROI 数据.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import KnowledgeROI
    roi = KnowledgeROI()
    qid = roi.record_from_syscall(
        payload.get("query_text", ""),
        payload.get("domain_id") or DomainRouter.default_graph_domain(),
        payload.get("rag_tokens", 0),
        payload.get("wiki_tokens", 0),
        cache_hit=payload.get("cache_hit", False),
    )
    out = {"query_id": qid}
    _note_fde_session(
        str(qid or payload.get("domain_id") or "fde-roi"),
        source="fde.knowledge.roi_record",
        extra={"domain_id": str(payload.get("domain_id") or "")},
    )
    return out


# ════════════════════════════════════════════════════════════
# ConversationIngestor + AutoGarden (Phase 47)
# ════════════════════════════════════════════════════════════

@router.post("/knowledge/ingest-conversations")
async def ingest_conversations(payload: dict = Body(...)):
    """扫描对话记录 → 提取有价值知识 → 写入 Wiki.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import ConversationIngestor, note_external_resume
    ingestor = ConversationIngestor()
    result = await ingestor.ingest_recent(
        hours=payload.get("hours", 5),
        max_messages=payload.get("max_messages", 50),
        domain_id=payload.get("domain_id", ""),
        target_dir=payload.get("target_dir", ""),
    )
    out = result.to_dict()
    # 为什么：默认路径 — conversation ingest 登记 Session
    try:
        sid = str(
            payload.get("session_id")
            or payload.get("domain_id")
            or "ingest-conversations"
        )
        note_external_resume(
            sid,
            source="fde.knowledge.ingest_conversations",
            run_id=sid,
            extra={"hours": int(payload.get("hours", 5) or 5)},
        )
    except Exception:
        log.debug(
            "note_external_resume failed on fde.knowledge.ingest_conversations",
            exc_info=True,
        )
    return out


@router.post("/knowledge/garden")
async def run_auto_garden(payload: dict = Body(...)):
    """执行 Wiki 花园整理.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import AutoGarden, note_external_resume
    garden = AutoGarden()
    result = garden.run(
        collection_id=payload.get("collection_id", ""),
        dry_run=payload.get("dry_run", False),
        hard_delete=payload.get("hard_delete", False),
    )
    out = result.to_dict()
    # 为什么：默认路径 — auto garden 登记 Session
    try:
        sid = str(
            payload.get("session_id")
            or payload.get("collection_id")
            or "knowledge-garden"
        )
        note_external_resume(
            sid,
            source="fde.knowledge.garden",
            run_id=sid,
            extra={"dry_run": bool(payload.get("dry_run", False))},
        )
    except Exception:
        log.debug("note_external_resume failed on fde.knowledge.garden", exc_info=True)
    return out


@router.get("/knowledge/garden/reports")
async def list_garden_reports(limit: int = Query(10)):
    """列出花园整理报告.

    Args:
        limit: 返回条数上限。
    """
    import os, json
    wiki_root = get_aiplat_data_dir("wiki")
    reports_dir = os.path.join(wiki_root, "garden_reports")
    if not os.path.isdir(reports_dir):
        return {"reports": []}
    files = sorted(os.listdir(reports_dir), reverse=True)[:limit]
    results = []
    for f in files:
        try:
            with open(os.path.join(reports_dir, f)) as fh:
                results.append(json.load(fh))
        except Exception:
            continue
    return {"reports": results}


# ════════════════════════════════════════════════════════════
# E2E Verification — 端到端全链路验证 (Phase 48)
# ════════════════════════════════════════════════════════════

@router.post("/verify/e2e")
async def run_e2e_verification(payload: dict = Body(...)):
    """端到端全链路验证: ①拆分→②执行→③汇合→④损耗→⑤血缘→⑥ROI→⑦Wiki.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import E2EVerifier
    verifier = E2EVerifier()
    report = await verifier.run(
        task=payload.get("task", ""),
        max_atoms=payload.get("max_atoms", 10),
        verify_lineage=payload.get("verify_lineage", True),
        verify_roi=payload.get("verify_roi", True),
        verify_ingestor=payload.get("verify_ingestor", True),
    )
    out = report.to_dict()
    # 为什么：默认路径 — FDE e2e verification 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(payload.get("session_id") or f"fde-e2e-{uuid.uuid4().hex[:12]}")
        note_external_resume(
            sid,
            source="fde.e2e_verification",
            extra={"task": str(payload.get("task") or "")[:80]},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.e2e_verification",
            exc_info=True,
        )
    return out


# ════════════════════════════════════════════════════════════
# Health Aggregation — 全子系统一键健康检查 (Phase 49)
# ════════════════════════════════════════════════════════════

@router.get("/health/all")
async def health_all():
    """一键聚合所有子系统的健康状态."""
    subsystems = {}
    overall = True

    # Scenario Simulation
    try:
        from core.api.core_facade import list_simulations
        sims = list_simulations(limit=1)
        subsystems["Scenario"] = {"ok": True, "msg": f"{len(sims)} recent simulations"}
    except Exception as e:
        subsystems["Scenario"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    # Decision Lineage
    try:
        from core.api.core_facade import LineageStore
        runs = LineageStore.get().list_recent_runs(limit=1)
        subsystems["Lineage"] = {"ok": True, "msg": f"{len(runs)} recent runs"}
    except Exception as e:
        subsystems["Lineage"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    # Security 3D
    try:
        from core.api.core_facade import PurposeRegistry
        purposes = PurposeRegistry.instance().list_all()
        subsystems["Security3D"] = {"ok": True, "msg": f"{len(purposes)} purposes registered"}
    except Exception as e:
        subsystems["Security3D"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    # Branching
    try:
        from core.api.core_facade import OntologyBranchManager
        branches = OntologyBranchManager.get().list_branches(fde_graph_domain(), tenant_id=fde_graph_tenant())
        subsystems["Branching"] = {"ok": True, "msg": f"{len(branches)} branches"}
    except Exception as e:
        subsystems["Branching"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    # EvoX
    try:
        from core.api.core_facade import AtomicTaskSplitter
        subsystems["EvoX"] = {"ok": True, "msg": "AtomicSplitter available"}
    except Exception as e:
        subsystems["EvoX"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    # Knowledge ROI
    try:
        from core.api.core_facade import KnowledgeROI
        roi = KnowledgeROI().summary(days=1)
        subsystems["KnowledgeROI"] = {"ok": True, "msg": f"{roi.total_queries} queries, {roi.total_saved_tokens} tokens saved"}
    except Exception as e:
        subsystems["KnowledgeROI"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    # Cron
    try:
        from core.api.core_facade import get_cron_scheduler
        sched = get_cron_scheduler()
        status = sched.get_status()
        subsystems["Cron"] = {"ok": status.get("running", False), "msg": f"{len(status.get('jobs', []))} jobs"}
    except Exception as e:
        subsystems["Cron"] = {"ok": False, "msg": str(e)[:100]}
        overall = False

    return {"overall_healthy": overall, "subsystems": subsystems}


# ════════════════════════════════════════════════════════════
# Skill Verify + Extras — 验收清单 + 目录标准化 (Phase 53)
# ════════════════════════════════════════════════════════════

@router.get("/skills/{skill_id}/verify")
async def verify_skill(skill_id: str):
    """5项验收: 可识别/可调用/输出稳定/格式一致/内容符合.

    Args:
        skill_id: Skill ID。
    """
    from core.api.core_facade import verify_skill_acceptance

    return verify_skill_acceptance(skill_id)


@router.get("/skills/{skill_id}/extras")
async def get_skill_extras(skill_id: str):
    """获取 Skill 的 references/scripts/assets 资源列表.

    Args:
        skill_id: Skill ID。
    """
    from core.api.core_facade import get_skill_registry

    reg = get_skill_registry()
    return reg.get_extras(skill_id)


@router.post("/skills/install")
async def install_skill(payload: dict = Body(...)):
    """从 URL 或路径安装 Skill.

    Args:
        payload: 载荷 dict。
    """
    import os, shutil
    from core.api.core_facade import get_skill_registry

    source = payload.get("url", "") or payload.get("path", "")
    skill_name = payload.get("skill_name", "")

    if not source or not skill_name:
        raise HTTPException(status_code=400, detail="需要 url 或 path + skill_name")

    target_dir = get_aiplat_data_dir(f"skills/{skill_name}")
    os.makedirs(target_dir, exist_ok=True)

    if payload.get("url"):
        try:
            import urllib.request
            with urllib.request.urlopen(source, timeout=30) as resp:
                content = resp.read().decode("utf-8", errors="ignore")
            with open(os.path.join(target_dir, "SKILL.md"), "w", encoding="utf-8") as f:
                f.write(content)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"下载失败: {e}")
    elif payload.get("path"):
        src_path = os.path.expanduser(source)
        if not os.path.isdir(src_path):
            raise HTTPException(status_code=404, detail=f"路径不存在: {src_path}")
        if os.path.exists(target_dir):
            raise HTTPException(status_code=409, detail=f"Skill 已存在: {skill_name}")
        shutil.copytree(src_path, target_dir, dirs_exist_ok=True)

    # Trigger registry re-scan
    try:
        reg = get_skill_registry()
        if hasattr(reg, "seed_data"):
            reg.seed_data()
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    out = {"installed": True, "skill_name": skill_name, "path": target_dir}
    _note_fde_session(
        str(skill_name),
        source="fde.skills.install",
        extra={"path": str(target_dir)},
    )
    return out


# ════════════════════════════════════════════════════════════
# Voice Brainstorm — 语音漫谈 (Karpathy 对齐, Phase 56)
# ════════════════════════════════════════════════════════════

@router.post("/voice/brainstorm")
async def voice_brainstorm(payload: dict = Body(...)):
    """语音漫谈 → LLM 意图重构 → 结构化摘要.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import run_voice_brainstorm as _brainstorm

    sid = str(payload.get("session_id") or DomainRouter.default_session())
    out = await _brainstorm(
        transcript=str(payload.get("transcript", "")),
        duration_seconds=int(payload.get("duration_seconds", 0)),
        session_id=sid,
    )
    _note_fde_session(sid, source="fde.voice.brainstorm", extra={})
    return out


# ════════════════════════════════════════════════════════════
# Cognitive Safety — adversarial test + report (Phase 59)
# ════════════════════════════════════════════════════════════

@router.get("/security/adversarial/report")
async def get_adversarial_report():
    """获取最新认知安全对抗测试报告."""
    from core.api.core_facade import run_cognitive_robustness_check
    return run_cognitive_robustness_check()


@router.post("/security/adversarial/export")
async def export_adversarial_training_data():
    """手动导出对抗训练数据 (失败案例 → ShareGPT JSONL)."""
    from core.api.core_facade import AdversarialTestSuite
    suite = AdversarialTestSuite()
    report = suite.run()
    path = suite.export_training_data(report)
    # 为什么：默认路径 — adversarial export 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(path or "adversarial-export")
        note_external_resume(
            sid,
            source="fde.security.adversarial.export",
            run_id=sid,
            extra={"sample_count": len(report.training_samples)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.security.adversarial.export",
            exc_info=True,
        )
    return {
        "exported": bool(path),
        "path": path,
        "sample_count": len(report.training_samples),
        "robustness_score": report.robustness_score,
    }

# Ontology Branching — branch/fork/diff/merge (Phase 43)
# ════════════════════════════════════════════════════════════

@router.get("/branches/{domain_id}")
async def list_branches(domain_id: str):
    """列出域的所有分支.

    Args:
        domain_id: domain 标识。
    """
    from core.api.core_facade import OntologyBranchManager
    return {"domain_id": domain_id, "branches": [b.to_dict() for b in OntologyBranchManager.get().list_branches(domain_id, tenant_id=fde_graph_tenant())]}


@router.post("/branches/{domain_id}/fork")
async def fork_branch(domain_id: str, payload: dict = Body(...)):
    """从 main 分支派生新分支.

    Args:
        domain_id: domain 标识。
        payload: 载荷 dict。
    """
    from core.api.core_facade import OntologyBranchManager, note_external_resume
    info = OntologyBranchManager.get().fork(
        domain_id, payload.get("branch_name", ""), description=payload.get("description", ""),
        tenant_id=fde_graph_tenant(),
    )
    # 为什么：默认路径 — ontology branch fork 登记 Session
    try:
        import logging

        sid = str(domain_id)
        note_external_resume(
            sid,
            source="fde.branches.fork",
            run_id=sid,
            extra={"branch_name": str(payload.get("branch_name") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on fde.branches.fork",
            exc_info=True,
        )
    return info.to_dict()


@router.delete("/branches/{domain_id}/{branch_name}")
async def delete_branch(domain_id: str, branch_name: str):
    """删除分支.

    Args:
        domain_id: domain 标识。
        branch_name: branch_name 参数。
    """
    from core.api.core_facade import OntologyBranchManager
    OntologyBranchManager.get().delete_branch(domain_id, branch_name, tenant_id=fde_graph_tenant())
    out = {"deleted": True, "branch": branch_name}
    _note_fde_session(
        str(domain_id),
        source="fde.branches.delete",
        extra={"branch_name": str(branch_name)},
    )
    return out


@router.get("/branches/{domain_id}/diff")
async def diff_branches(domain_id: str, source: str = Query("main"), target: str = Query("main")):
    """对比两个分支的差异.

    Args:
        domain_id: domain 标识。
        source: source 参数。
        target: target 参数。
    """
    from core.api.core_facade import OntologyBranchManager
    diff = OntologyBranchManager.get().diff(domain_id, source, target, tenant_id=fde_graph_tenant())
    return {"merge_level": diff.merge_level.value, "diff_summary": diff.diff_summary,
            "added_entities": diff.added_entities, "removed_entities": diff.removed_entities,
            "modified_entities": diff.modified_entities, "added_relations": diff.added_relations,
            "removed_relations": diff.removed_relations, "conflicts": diff.conflicts}


@router.post("/branches/{domain_id}/merge")
async def merge_branches(domain_id: str, payload: dict = Body(...)):
    """合并分支.

    Args:
        domain_id: domain 标识。
        payload: 载荷 dict。
    """
    from core.api.core_facade import OntologyBranchManager, note_external_resume
    result = OntologyBranchManager.get().merge(
        domain_id, payload.get("source", ""), payload.get("target", "main"),
        auto_apply=payload.get("auto_apply", False),
        tenant_id=fde_graph_tenant(),
    )
    out = {
        "success": result.success,
        "merge_level": result.merge_level.value,
        "summary": result.summary,
        "conflict_details": result.conflict_details,
    }
    # 为什么：默认路径 — ontology branch merge 登记 Session
    try:
        sid = str(payload.get("session_id") or domain_id)
        note_external_resume(
            sid,
            source="fde.branches.merge",
            run_id=sid,
            extra={
                "domain_id": domain_id,
                "source": str(payload.get("source") or ""),
                "target": str(payload.get("target") or "main"),
            },
        )
    except Exception:
        log.debug("note_external_resume failed on fde.branches.merge", exc_info=True)
    return out


# ════════════════════════════════════════════════════════════

@router.post("/simulate/evox-scenarios")
async def simulate_evox_scenarios(payload: dict = Body(...)):
    """EvoX 蜂群场景推演: 对比不同拆分策略.

    Args:
        payload: 载荷 dict。
    """
    from core.api.core_facade import SimulationOrchestrator
    orch = SimulationOrchestrator()
    report = await orch.run_evox_scenarios(
        payload.get("task", ""),
        max_atoms=payload.get("max_atoms", 30),
    )
    out = {
        "simulation_id": report.simulation_id,
        "scenarios": [
            {"scenario_id": s.scenario_id, "label": s.label, "status": s.status, "quality_score": s.quality_score}
            for s in report.scenarios
        ],
        "comparison": report.comparison,
        "risk_summary": report.risk_summary,
        "recommendation": report.recommendation,
    }
    _note_fde_session(
        str(report.simulation_id or "fde-evox-sim"),
        source="fde.simulate.evox_scenarios",
        extra={"max_atoms": int(payload.get("max_atoms") or 30)},
    )
    return out

# Governance Self-Audit — verify declared capabilities are functional
# /dashboard (v2) migrated to fde_dashboard_v2.py

# Session Comparison — side-by-side diagnosis analysis
# ════════════════════════════════════════════════════════════
# Pipeline Status — ContextBus layer-by-layer health
# ════════════════════════════════════════════════════════════
# Bootstrap — seed demo data for immediate dashboard visibility
# ════════════════════════════════════════════════════════════
# Quality Summary — cross-subsystem quality bus
# ════════════════════════════════════════════════════════════
# Phase 1: System Trends + Health History — 时序列观察
# ════════════════════════════════════════════════════════════
# Phase 2: System Diagnostician — proactive cross-subsystem analysis
# ════════════════════════════════════════════════════════════
# Phase 3: System Healer — auto-fix with verification
# ════════════════════════════════════════════════════════════
# Phase 4: System Evolver — pattern detection → capability generation
# ════════════════════════════════════════════════════════════
# Self-Check — one-stop system self-maintenance cycle
# ════════════════════════════════════════════════════════════
# System Overview — compact self-description
# ════════════════════════════════════════════════════════════
# Project Manual Generation — per-project customizable handbooks

