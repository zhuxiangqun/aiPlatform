"""五域最小自动优化闭环（Phase B）：只产 DRAFT/HUMAN_GATE 草稿，不写生产。

非目标：不宣称 E5；不自动改选模；不 auto_apply 本体。
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_data_dir

logger = logging.getLogger("aiplat.digital_human.evolution_optimize")


def build_eval_remediation_plan(
    missing_ids: Optional[List[str]],
    *,
    tenant_id: str = "",
) -> List[Dict[str, Any]]:
    """评测缺口 → 有序补测任务草稿（可读 eval.retest_policy 回执重排）。

    ``auto_apply_fill=dry_run_ok`` 时附带 dry_run 填题草稿字段，仍不写
    runs_eval / 不宣称 claim。``never`` 时仅人工补测说明。

    Args:
        missing_ids: 缺失能力/库存 id。
        tenant_id: 租户（用于读回执；无回执则保持输入序）。
    """
    ordered = list(missing_ids or [])
    fill_priority = "inventory_order"
    auto_apply_fill = "never"
    candidate_mode = "draft_only"
    try:
        from core.apps.digital_human.service.eval_retest_genome import (
            load_eval_retest_gene_receipt,
            reorder_missing_ids_for_fill_priority,
        )
        from core.harness.knowledge.domain_router import DomainRouter

        tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
        receipt = load_eval_retest_gene_receipt(tenant_id=tid)
        genes = (receipt or {}).get("genes") if isinstance(receipt, dict) else {}
        if isinstance(genes, dict):
            if genes.get("fill_priority"):
                fill_priority = str(genes.get("fill_priority") or fill_priority)
                ordered = reorder_missing_ids_for_fill_priority(
                    ordered, fill_priority=fill_priority
                )
            if genes.get("auto_apply_fill"):
                auto_apply_fill = str(genes.get("auto_apply_fill") or auto_apply_fill)
            if genes.get("candidate_mode"):
                candidate_mode = str(genes.get("candidate_mode") or candidate_mode)
    except Exception:
        logger.debug("eval retest gene reorder skipped", exc_info=True)
    dry_run = auto_apply_fill == "dry_run_ok"
    plan: List[Dict[str, Any]] = []
    for i, mid in enumerate(ordered):
        sid = str(mid or "").strip()
        if not sid:
            continue
        row: Dict[str, Any] = {
            "capability_id": sid,
            "priority": i + 1,
            "action": "add_or_fix_eval_coverage",
            "fill_priority": fill_priority,
            "auto_apply_fill": auto_apply_fill,
            "candidate_mode": candidate_mode,
            "runs_eval_changed": False,
            "claim_eligible": False,
            "note": (
                "dry_run 填题草稿（对照回执）；不写 runs_eval、不宣称 claim"
                if dry_run
                else "人工补测/补 inventory；不自动改 runs_eval 策略"
            ),
        }
        if dry_run:
            # 仅草稿字段：供人批对照；禁止落库 / 改门禁
            row["dry_run_fill"] = {
                "schema": "aiplat.eval_dry_run_fill.v1",
                "capability_id": sid,
                "mode": candidate_mode,
                "status": "draft",
                "applied": False,
                "production_write": False,
                "prompt_stub": f"[dry_run] draft case for missing coverage: {sid}",
            }
        plan.append(row)
        if len(plan) >= 40:
            break
    return plan


def build_fde_completion_plan(
    missing_ids: Optional[List[str]],
    *,
    tenant_id: str = "",
) -> List[Dict[str, Any]]:
    """FDE 未完成 step → 有序补齐清单（可读 fde.evidence_order 回执重排）。

    Args:
        missing_ids: 未 done 的 step id。
        tenant_id: 租户（用于读回执；无回执则保持输入序≈骨架）。
    """
    ordered = list(missing_ids or [])
    order_policy = "phase_skeleton"
    checklist_strictness = "require_human_tick"
    signoff_gate = "manual_only"
    try:
        from core.apps.digital_human.service.fde_evidence_genome import (
            load_fde_evidence_gene_receipt,
            reorder_missing_ids_for_policy,
        )
        from core.harness.knowledge.domain_router import DomainRouter

        tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
        receipt = load_fde_evidence_gene_receipt(tenant_id=tid)
        genes = (receipt or {}).get("genes") if isinstance(receipt, dict) else {}
        if isinstance(genes, dict):
            if genes.get("order_policy"):
                order_policy = str(genes.get("order_policy") or order_policy)
                ordered = reorder_missing_ids_for_policy(
                    ordered, order_policy=order_policy
                )
            if genes.get("checklist_strictness"):
                checklist_strictness = str(
                    genes.get("checklist_strictness") or checklist_strictness
                )
            if genes.get("signoff_gate"):
                signoff_gate = str(genes.get("signoff_gate") or signoff_gate)
    except Exception:
        logger.debug("fde evidence gene reorder skipped", exc_info=True)
    plan: List[Dict[str, Any]] = []
    for i, mid in enumerate(ordered):
        sid = str(mid or "").strip()
        if not sid:
            continue
        plan.append(
            {
                "step_id": sid,
                "order": i + 1,
                "action": "complete_delivery_step",
                "order_policy": order_policy,
                "checklist_strictness": checklist_strictness,
                "signoff_gate": signoff_gate,
                "plan_status_mutated": False,
                "auto_deploy": False,
                "note": "人工在交付计划中推进；不自动改 plan status",
            }
        )
        if len(plan) >= 40:
            break
    return plan


def knowledge_target_state_summary(
    *,
    case_id: str,
    domain_id: str = "",
    reward_ema: float = 0.0,
) -> str:
    """知识案例目标态摘要（写入提案 guidance，非自动改图）。

    Args:
        case_id: 案例 id。
        domain_id: 域。
        reward_ema: 奖励。
    """
    return (
        f"目标态：审阅案例 {case_id}（域 {domain_id or '?'}，fitness/reward_ema={reward_ema:.2f}）"
        "→ 生成本体草稿提案；auto_apply=false，须人批后入图。"
    )


def propose_from_low_rated_trajectories(
    *,
    limit: int = 5,
    tenant_id: str = "",
) -> Dict[str, Any]:
    """扫描低好评轨迹，自动生成 seed_qa 待批（有 user 问句时）。

    Args:
        limit: 最多新建条数。
        tenant_id: 租户。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        create_evolution_proposal,
        list_evolution_proposals,
        STATUS_HUMAN_GATE,
    )

    traj_dir = Path(
        os.getenv("AIPLAT_TRAJECTORY_DIR") or get_aiplat_data_dir("trajectories")
    )
    created: List[str] = []
    skipped = 0
    if not traj_dir.is_dir():
        return {
            "ok": True,
            "created": [],
            "skipped": 0,
            "e5_claimed": False,
            "production_model_changed": False,
            "note": "no_traj_dir",
        }

    # 已有 seed_qa 纠偏指纹防抖
    existing_corr = set()
    for row in list_evolution_proposals(kind="seed_qa", limit=100):
        pl = row.get("payload") or {}
        c = str(pl.get("correction") or "")[:120]
        if c:
            existing_corr.add(c)

    try:
        from core.apps.digital_human.service.trajectory_collector import _iter_trajectory_files

        traj_paths = sorted(
            _iter_trajectory_files(),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except Exception:
        traj_paths = sorted(
            traj_dir.glob("*.jsonl"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    for path in traj_paths:
        if len(created) >= limit:
            break
        try:
            turns = [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        except Exception:
            logger.debug("skip traj %s", path, exc_info=True)
            continue
        last_user = ""
        for t in turns:
            if not isinstance(t, dict):
                continue
            role = str(t.get("role") or "")
            content = str(t.get("content") or "").strip()
            quality = str(t.get("quality") or "").strip().lower()
            if role == "user" and content:
                last_user = content
                continue
            if role != "assistant" or quality != "bad":
                continue
            # 优先用 gold 纠正；否则用「问句+坏答」作纠偏草稿
            corr = ""
            # look ahead not available; use bad answer as negative exemplar in correction draft
            if last_user:
                corr = f"问：{last_user[:200]}｜应避免答：{content[:200]}"
            if not corr or corr[:120] in existing_corr:
                skipped += 1
                continue
            r = create_evolution_proposal(
                kind="seed_qa",
                title="低好评会话→种子纠偏草稿",
                summary=f"自动扫描低好评轨迹 {path.stem}；待批写入种子库。",
                payload={
                    "correction": corr[:800],
                    "rating": "bad",
                    "source": "low_rated_scan",
                    "session": path.stem,
                    "auto_draft": True,
                },
                tenant_id=tenant_id,
                status=STATUS_HUMAN_GATE,
            )
            if r.get("ok"):
                created.append(str((r.get("proposal") or {}).get("id") or ""))
                existing_corr.add(corr[:120])
            else:
                skipped += 1
    return {
        "ok": True,
        "created": created,
        "skipped": skipped,
        "e5_claimed": False,
        "production_model_changed": False,
        "auto_apply": False,
    }


def ensure_platform_consultant_optimization_config() -> Dict[str, Any]:
    """确保 ``optimizations/platform_consultant.yaml`` 存在（从 workspace 种子复制）。

    Returns:
        ``{ok, path, created}``；不改 AGENT.md。
    """
    dest = Path(get_aiplat_data_dir("optimizations")) / "platform_consultant.yaml"
    created = False
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.is_file():
            # .../aiPlat-core/core/apps/digital_human/service → parents[4]=aiPlat-core
            seed = (
                Path(__file__).resolve().parents[4]
                / "workspace_seeds"
                / "optimizations"
                / "platform_consultant.yaml"
            )
            if seed.is_file():
                dest.write_text(seed.read_text(encoding="utf-8"), encoding="utf-8")
                created = True
            else:
                dest.write_text(
                    "agent_id: platform_consultant\nmax_rounds: 5\nstagnation_limit: 2\n",
                    encoding="utf-8",
                )
                created = True
        return {"ok": True, "path": str(dest), "created": created}
    except Exception as e:
        logger.debug("ensure optimization config failed", exc_info=True)
        return {"ok": False, "reason": str(e)[:120], "created": False}


async def run_platform_consultant_prompt_optimize_offline(
    *,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """离线跑 PromptOptimizer（platform_consultant）；默认 dry_run 不改 AGENT.md。

    Args:
        dry_run: True 时只确保配置并返回说明，不执行多轮优化（避免 CI/热路径重负载）。
                 False 时执行 ``PromptOptimizer.execute``（仍须人批合并 AGENT）。

    Returns:
        结果字典；``production_write`` / ``e5_claimed`` 恒 false。
    """
    cfg = ensure_platform_consultant_optimization_config()
    base = {
        "ok": bool(cfg.get("ok")),
        "agent_id": "platform_consultant",
        "config": cfg,
        "production_write": False,
        "agent_md_changed": False,
        "e5_claimed": False,
        "hot_path": False,
        "note": "offline PromptOptimizer; HUMAN_GATE required before AGENT.md merge",
    }
    if dry_run or not cfg.get("ok"):
        base["dry_run"] = True
        base["executed"] = False
        return base
    try:
        from core.harness.optimization.prompt_optimizer import PromptOptimizer

        opt = PromptOptimizer(agent_id="platform_consultant")
        result = await opt.execute()
        base["dry_run"] = False
        base["executed"] = True
        base["optimizer_result"] = result if isinstance(result, dict) else {"raw": str(result)[:500]}
        base["agent_md_changed"] = False  # 诚实锁：本入口不宣称已写生产
        return base
    except Exception as e:
        logger.warning("platform_consultant PromptOptimizer failed: %s", e)
        base["ok"] = False
        base["executed"] = False
        base["reason"] = str(e)[:160]
        return base


def optimize_pilot_genes_sandbox(genome_id: str) -> Dict[str, Any]:
    """对单试点跑短程 DE，返回最优基因草稿（沙箱，不切全局路由）。

    Args:
        genome_id: 试点 genome id。
    """
    from core.harness.evo_compute.orchestrator import run_de_es_offline
    from core.harness.evo_compute.pilots import PILOT_GENOME_IDS, register_pilot_genomes

    gid = (genome_id or "").strip()
    if gid not in PILOT_GENOME_IDS:
        return {
            "ok": False,
            "reason": "unknown_pilot_genome",
            "e5_claimed": False,
            "production_write": False,
        }
    register_pilot_genomes(persist=True)
    run = run_de_es_offline(
        genome_id=gid,
        algorithm="de",
        population_size=4,
        generations=2,
        seed=42,
    )
    top = None
    ranked = run.get("ranked_candidates") or []
    if ranked:
        top = ranked[0]
    genes = None
    if isinstance(top, dict):
        genes = top.get("genes")
        if genes is None and isinstance(top.get("candidate"), dict):
            genes = (top.get("candidate") or {}).get("genes")
    # fallback: population best
    if genes is None:
        for cand in run.get("population") or []:
            if isinstance(cand, dict) and cand.get("genes"):
                genes = cand.get("genes")
                break
    return {
        "ok": bool(run.get("ok")),
        "genome_id": gid,
        "best_genes": genes,
        "run_ok": bool(run.get("ok")),
        "production_write": False,
        "use_global_router": False,
        "e5_claimed": False,
        "e2_claimed": False,
        "note": "sandbox DE draft only; HUMAN_GATE still required",
    }
