"""七域受控自进化机读目标（规格 + 可测回执）。

非目标：不宣称 E5；不自动改全局选模；测量失败诚实返回 meets=false；
不静默改 MemoryManager / ContextBus 实现。
"""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_data_dir, get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_goals")

GOAL_CONSULTANT_SFT = "consultant.sft_quality.v1"
GOAL_EVAL_COVERAGE = "eval.coverage.v1"
GOAL_FDE_EVIDENCE = "fde.evidence.v1"
GOAL_KNOWLEDGE_FITNESS = "knowledge.case_fitness.v1"
GOAL_EVO_PILOT = "evo.pilot_sandbox.v1"
GOAL_MEMORY_COMPRESSION = "memory.compression_fitness.v1"
GOAL_CONTEXT_BUS = "context.bus_layer_success.v1"

GOAL_IDS = (
    GOAL_CONSULTANT_SFT,
    GOAL_EVAL_COVERAGE,
    GOAL_FDE_EVIDENCE,
    GOAL_KNOWLEDGE_FITNESS,
    GOAL_EVO_PILOT,
    GOAL_MEMORY_COMPRESSION,
    GOAL_CONTEXT_BUS,
)

# 顾问策展好评率门限（与结构 holdout AND）
CONSULTANT_GOOD_RATE_THRESHOLD = 0.70
# 知识案例平均 reward 门限
KNOWLEDGE_FITNESS_THRESHOLD = 0.80
# 知识待批堆积告警（条）
KNOWLEDGE_PENDING_BACKLOG_MAX = 20
# 记忆压缩节省比门限（与 system_diagnostician compression_ineffective 对齐）
MEMORY_COMPRESSION_THRESHOLD = 0.30
# ContextBus 层成功率门限
CONTEXT_BUS_OK_RATE_THRESHOLD = 0.85


def _base_honesty() -> Dict[str, Any]:
    return {
        "e5_claimed": False,
        "production_model_changed": False,
        "auto_apply": False,
        "feeds_production_routing": False,
    }


def _goal_specs() -> Dict[str, Dict[str, Any]]:
    from core.apps.evaluation.evo_compute_coverage import EVAL_THRESHOLD, FDE_THRESHOLD
    from core.harness.evo_compute.pilots import PILOT_GENOME_IDS

    return {
        GOAL_CONSULTANT_SFT: {
            "goal_id": GOAL_CONSULTANT_SFT,
            "domain": "consultant",
            "title": "小朱答得怎么样",
            "description": (
                "看大家给小朱回答的好评够不够；样本够且好评过线后，"
                "才考虑用这些对话去做「精调训练」提案（仍要人批，不会偷偷改线上选模）。"
            ),
            "benefit": "达标后：可放心推进精调/绑定类提案，减少「答非所问」进入训练数据。",
            "metric": "good_rate",
            "threshold": CONSULTANT_GOOD_RATE_THRESHOLD,
            "how_measured": "trajectories quality good/(good+bad); AND structural holdout",
            "non_goals": [
                "live traffic eval",
                "auto bind best_model_for_purpose",
                "E5",
            ],
            "auto_apply": False,
        },
        GOAL_EVAL_COVERAGE: {
            "goal_id": GOAL_EVAL_COVERAGE,
            "domain": "eval",
            "title": "该测的能力测全了没",
            "description": (
                "对照「该覆盖的能力清单」，已经测到的占比。"
                "偏低说明还有大片能力没验过，不适合宣称评测已闭环。"
            ),
            "benefit": "达标后：评测盲区变少，补测提案更有针对性，减少「测了但不全」的假安心。",
            "metric": "coverage",
            "threshold": float(EVAL_THRESHOLD),
            "how_measured": "eval_inventory covered_ids/required_ids",
            "non_goals": ["auto change runs_eval policy", "E5"],
            "auto_apply": False,
        },
        GOAL_FDE_EVIDENCE: {
            "goal_id": GOAL_FDE_EVIDENCE,
            "domain": "fde",
            "title": "交付清单做到哪了",
            "description": (
                "对照客户交付步骤清单，已有证据/已完成的步骤占比。"
                "偏低说明现场交付证据还不齐，不是「系统已全自动交付」。"
            ),
            "benefit": "达标后：交付缺口清晰可跟，现场验收少靠口头「差不多做完了」。",
            "metric": "coverage",
            "threshold": float(FDE_THRESHOLD),
            "how_measured": "delivery_plan skeleton steps done vs required",
            "non_goals": ["auto mutate delivery plan status", "E5"],
            "auto_apply": False,
        },
        GOAL_KNOWLEDGE_FITNESS: {
            "goal_id": GOAL_KNOWLEDGE_FITNESS,
            "domain": "knowledge",
            "title": "沉淀的经验靠谱吗",
            "description": (
                "看高价值知识案例的平均质量，以及待审案例会不会堆太多。"
                "偏低或「还缺数据」时，说明经验库还撑不起自动入图。"
            ),
            "benefit": "达标后：高价值案例更稳，知识进化提案值得人批，减少垃圾入图风险。",
            "metric": "mean_reward_ema",
            "threshold": KNOWLEDGE_FITNESS_THRESHOLD,
            "how_measured": "mean reward_ema of high-reward cases; pending backlog alert",
            "non_goals": ["auto_apply ontology graph", "E5"],
            "auto_apply": False,
        },
        GOAL_EVO_PILOT: {
            "goal_id": GOAL_EVO_PILOT,
            "domain": "evo_pilot",
            "title": "试点试验准备好了没",
            "description": (
                "三个试点配置是否都有可回放的候选方案。"
                "只在沙箱里试，默认不会接到全局线上路由；达标 ≠ 生产最优。"
            ),
            "benefit": "达标后：沙箱里有可回放候选，敢试不敢冒充「线上已最优」。",
            "metric": "pilot_ready_ratio",
            "threshold": 1.0,
            "how_measured": "3 pilot genomes each have HUMAN_GATE|APPROVED|APPLIED proposal",
            "non_goals": [
                "production optimal claim",
                "use_global_router by default",
                "E5",
            ],
            "auto_apply": False,
            "pilot_genome_ids": list(PILOT_GENOME_IDS),
        },
        GOAL_MEMORY_COMPRESSION: {
            "goal_id": GOAL_MEMORY_COMPRESSION,
            "domain": "memory",
            "title": "记忆压缩还顶不顶用",
            "description": (
                "看 MemoryManager 近期上下文压缩能省下多少篇幅。"
                "样本太少会显示「还缺数据」；过低说明对话可能被上下文撑爆、决策变糊。"
            ),
            "benefit": (
                "达标后：长对话更不容易被无用上下文淹没；"
                "未达标时只出「记得优化压缩」的人批建议，不会偷偷改压缩默认值。"
            ),
            "metric": "compression_savings",
            "threshold": MEMORY_COMPRESSION_THRESHOLD,
            "how_measured": "mean savings from MemoryManager compression_stats last samples",
            "non_goals": [
                "auto change compression thresholds",
                "force Episodic into consultant path",
                "E5",
            ],
            "auto_apply": False,
        },
        GOAL_CONTEXT_BUS: {
            "goal_id": GOAL_CONTEXT_BUS,
            "domain": "context",
            "title": "上下文注入层成功率",
            "description": (
                "看 ContextBus 最近几次组装时，各注入层有多少标记为 ok。"
                "还没跑过组装会「还缺数据」；失败/截断多说明现场上下文灌不进去。"
            ),
            "benefit": (
                "达标后：诊断/现场评估更常拿到完整上下文层；"
                "批准提案只记建议回执，不会自动改 ContextBus 实现或 ControlProfile。"
            ),
            "metric": "layer_ok_rate",
            "threshold": CONTEXT_BUS_OK_RATE_THRESHOLD,
            "how_measured": "mean ok_rate from ContextBus diagnostics ring/jsonl",
            "non_goals": [
                "auto mutate ContextBus injectors",
                "auto change ControlProfile.context_layers",
                "E5",
            ],
            "auto_apply": False,
        },
    }


def list_evolution_goals() -> List[Dict[str, Any]]:
    """列出七域机读目标规格（只读）。

    Returns:
        goal 规格列表（含 non_goals / auto_apply=false）。
    """
    specs = _goal_specs()
    return [dict(specs[gid]) for gid in GOAL_IDS]


def get_evolution_goal(goal_id: str) -> Optional[Dict[str, Any]]:
    """按 id 取目标规格。

    Args:
        goal_id: 如 consultant.sft_quality.v1。
    """
    gid = (goal_id or "").strip()
    specs = _goal_specs()
    row = specs.get(gid)
    return dict(row) if row else None


def measure_curated_feedback_rate() -> Dict[str, Any]:
    """统计轨迹策展好评率 good/(good+bad)。

    Returns:
        good_rate / counts；无样本时 baseline_missing。
    """
    try:
        from core.apps.digital_human.service.trajectory_collector import _iter_trajectory_files

        traj_paths = _iter_trajectory_files()
    except Exception:
        traj_dir = Path(
            os.getenv("AIPLAT_TRAJECTORY_DIR") or get_aiplat_data_dir("trajectories")
        )
        traj_paths = list(traj_dir.glob("*.jsonl")) if traj_dir.is_dir() else []
    good = 0
    bad = 0
    for path in traj_paths:
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(row, dict):
                    continue
                if str(row.get("role") or "") != "assistant":
                    continue
                q = str(row.get("quality") or "").strip().lower()
                if q == "good":
                    good += 1
                elif q == "bad":
                    bad += 1
        except OSError:
            logger.debug("skip traj %s", path, exc_info=True)
            continue
    total = good + bad
    if total <= 0:
        return {
            "ok": True,
            "baseline_missing": True,
            "good_rate": 0.0,
            "good": 0,
            "bad": 0,
            "rated": 0,
        }
    return {
        "ok": True,
        "baseline_missing": False,
        "good_rate": float(good) / float(total),
        "good": good,
        "bad": bad,
        "rated": total,
    }


def _min_sft_samples() -> int:
    try:
        from core.apps.digital_human.service.consultant_sft_loop import _min_samples

        return int(_min_samples())
    except Exception:
        return 10


def _measure_consultant_sft() -> Dict[str, Any]:
    spec = get_evolution_goal(GOAL_CONSULTANT_SFT) or {}
    thr = float(spec.get("threshold") or CONSULTANT_GOOD_RATE_THRESHOLD)
    rate = measure_curated_feedback_rate()
    min_n = _min_sft_samples()
    rated = int(rate.get("rated") or 0)
    value = float(rate.get("good_rate") or 0.0)
    baseline = bool(rate.get("baseline_missing"))
    meets = (not baseline) and rated >= min_n and value >= thr
    out = {
        "ok": True,
        "goal_id": GOAL_CONSULTANT_SFT,
        "value": value,
        "meets": meets,
        "threshold": thr,
        "baseline_missing": baseline,
        "evidence": {
            "good": rate.get("good"),
            "bad": rate.get("bad"),
            "rated": rated,
            "min_samples": min_n,
        },
        **_base_honesty(),
    }
    return out


def _measure_eval_coverage() -> Dict[str, Any]:
    from core.apps.digital_human.service.domain_evolution_bridge import load_inventory_file
    from core.apps.evaluation.evo_compute_coverage import (
        EVAL_THRESHOLD,
        measure_eval_coverage_from_inventory,
    )

    inv = load_inventory_file("eval_inventory") or {}
    m = measure_eval_coverage_from_inventory(
        covered_ids=inv.get("covered_ids"),
        required_ids=inv.get("required_ids"),
    )
    value = float(m.get("coverage") or 0.0)
    thr = float(m.get("threshold") or EVAL_THRESHOLD)
    meets = bool(m.get("meets_g2_threshold")) and not bool(m.get("baseline_missing"))
    return {
        "ok": True,
        "goal_id": GOAL_EVAL_COVERAGE,
        "value": value,
        "meets": meets,
        "threshold": thr,
        "baseline_missing": bool(m.get("baseline_missing")),
        "evidence": {
            "missing_ids": list(m.get("missing_ids") or [])[:30],
            "source": m.get("source") or inv.get("source"),
        },
        **_base_honesty(),
    }


def _measure_fde_evidence() -> Dict[str, Any]:
    from core.apps.digital_human.service.domain_evolution_bridge import (
        build_fde_inventory_from_delivery_plans,
        load_inventory_file,
    )
    from core.apps.evaluation.evo_compute_coverage import (
        FDE_THRESHOLD,
        measure_fde_evidence_coverage_from_inventory,
    )

    inv = load_inventory_file("fde_inventory")
    if not inv or not inv.get("required_ids"):
        built = build_fde_inventory_from_delivery_plans()
        if built.get("ok") and built.get("required_ids"):
            inv = built
        else:
            inv = inv or {}
    m = measure_fde_evidence_coverage_from_inventory(
        covered_ids=(inv or {}).get("covered_ids"),
        required_ids=(inv or {}).get("required_ids"),
    )
    value = float(m.get("coverage") or 0.0)
    thr = float(m.get("threshold") or FDE_THRESHOLD)
    meets = bool(m.get("meets_g2_threshold")) and not bool(m.get("baseline_missing"))
    return {
        "ok": True,
        "goal_id": GOAL_FDE_EVIDENCE,
        "value": value,
        "meets": meets,
        "threshold": thr,
        "baseline_missing": bool(m.get("baseline_missing")),
        "evidence": {
            "missing_ids": list(m.get("missing_ids") or [])[:30],
            "plan_count": (inv or {}).get("plan_count"),
            "source": (inv or {}).get("source") or m.get("source"),
        },
        **_base_honesty(),
    }


def _measure_knowledge_fitness() -> Dict[str, Any]:
    from core.apps.digital_human.service.domain_evolution_bridge import (
        collect_live_knowledge_cases,
    )
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_HUMAN_GATE,
        list_evolution_proposals,
    )

    cases = collect_live_knowledge_cases(min_reward=0.0, limit=50)
    emas = [float(c.get("reward_ema") or 0.0) for c in cases if isinstance(c, dict)]
    if not emas:
        value = 0.0
        baseline = True
    else:
        value = sum(emas) / float(len(emas))
        baseline = False
    pending = list_evolution_proposals(kind="knowledge_evolve", status=STATUS_HUMAN_GATE, limit=100)
    backlog = len(pending)
    backlog_alert = backlog > KNOWLEDGE_PENDING_BACKLOG_MAX
    thr = KNOWLEDGE_FITNESS_THRESHOLD
    meets = (not baseline) and value >= thr and not backlog_alert
    return {
        "ok": True,
        "goal_id": GOAL_KNOWLEDGE_FITNESS,
        "value": value,
        "meets": meets,
        "threshold": thr,
        "baseline_missing": baseline,
        "evidence": {
            "n_cases": len(emas),
            "pending_knowledge_evolve": backlog,
            "backlog_alert": backlog_alert,
            "backlog_max": KNOWLEDGE_PENDING_BACKLOG_MAX,
        },
        **_base_honesty(),
    }


def _measure_evo_pilot() -> Dict[str, Any]:
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_APPLIED,
        STATUS_APPROVED,
        STATUS_HUMAN_GATE,
        list_evolution_proposals,
    )
    from core.harness.evo_compute.pilots import PILOT_GENOME_IDS

    ready: Dict[str, str] = {}
    for row in list_evolution_proposals(kind="pilot_config", limit=200):
        pl = row.get("payload") or {}
        gid = str(pl.get("genome_id") or "").strip()
        st = str(row.get("status") or "")
        if gid not in PILOT_GENOME_IDS:
            continue
        if st not in (STATUS_HUMAN_GATE, STATUS_APPROVED, STATUS_APPLIED):
            continue
        # 保留最高进度状态
        prev = ready.get(gid)
        rank = {STATUS_HUMAN_GATE: 1, STATUS_APPROVED: 2, STATUS_APPLIED: 3}
        if prev is None or rank.get(st, 0) >= rank.get(prev, 0):
            ready[gid] = st

    n = len(PILOT_GENOME_IDS)
    n_ready = sum(1 for g in PILOT_GENOME_IDS if g in ready)
    value = float(n_ready) / float(n) if n else 0.0
    meets = n_ready >= n and n > 0
    # 沙箱 canary 回执（可选旁证，不阻断 meets）
    canary_path = Path(get_aiplat_home()) / "evolution" / "canary_receipts.jsonl"
    canary_exists = canary_path.is_file()
    return {
        "ok": True,
        "goal_id": GOAL_EVO_PILOT,
        "value": value,
        "meets": meets,
        "threshold": 1.0,
        "baseline_missing": n_ready == 0,
        "evidence": {
            "ready": dict(ready),
            "missing": [g for g in PILOT_GENOME_IDS if g not in ready],
            "canary_receipts_present": canary_exists,
            "note": "ready≠production optimal; sandbox only",
        },
        **_base_honesty(),
    }


def _measure_memory_compression() -> Dict[str, Any]:
    """MemoryManager 压缩节省比（近样本均值）。"""
    thr = MEMORY_COMPRESSION_THRESHOLD
    try:
        from core.harness.memory.manager import get_memory_manager

        mm = get_memory_manager()
        comp = getattr(mm, "_compression", None)
        stats = list(getattr(comp, "compression_stats", None) or []) if comp else []
    except Exception as e:
        return {
            "ok": True,
            "goal_id": GOAL_MEMORY_COMPRESSION,
            "value": 0.0,
            "meets": False,
            "threshold": thr,
            "baseline_missing": True,
            "reason": f"memory_unavailable:{e}",
            "evidence": {"samples": 0},
            **_base_honesty(),
        }
    if len(stats) < 2:
        return {
            "ok": True,
            "goal_id": GOAL_MEMORY_COMPRESSION,
            "value": 0.0,
            "meets": False,
            "threshold": thr,
            "baseline_missing": True,
            "evidence": {"samples": len(stats)},
            **_base_honesty(),
        }
    window = stats[-5:]
    savings = [(b - a) / max(b, 1) for b, a in window]
    value = float(sum(savings) / len(savings))
    meets = value >= thr
    return {
        "ok": True,
        "goal_id": GOAL_MEMORY_COMPRESSION,
        "value": value,
        "meets": meets,
        "threshold": thr,
        "baseline_missing": False,
        "evidence": {
            "samples": len(stats),
            "window": len(window),
            "suggested_action": (
                "检查压缩阈值或低优先级裁剪策略"
                if not meets
                else "压缩健康，暂无需改默认策略"
            ),
        },
        **_base_honesty(),
    }


def _measure_context_bus() -> Dict[str, Any]:
    """ContextBus 最近组装层 ok 占比。"""
    thr = CONTEXT_BUS_OK_RATE_THRESHOLD
    try:
        from core.harness.knowledge.context_bus import get_context_bus_diagnostics_samples

        samples = get_context_bus_diagnostics_samples(limit=20)
    except Exception as e:
        return {
            "ok": True,
            "goal_id": GOAL_CONTEXT_BUS,
            "value": 0.0,
            "meets": False,
            "threshold": thr,
            "baseline_missing": True,
            "reason": f"context_bus_unavailable:{e}",
            "evidence": {"samples": 0},
            **_base_honesty(),
        }
    if not samples:
        return {
            "ok": True,
            "goal_id": GOAL_CONTEXT_BUS,
            "value": 0.0,
            "meets": False,
            "threshold": thr,
            "baseline_missing": True,
            "evidence": {"samples": 0},
            **_base_honesty(),
        }
    rates = []
    for s in samples:
        if not isinstance(s, dict):
            continue
        try:
            rates.append(float(s.get("ok_rate")))
        except (TypeError, ValueError):
            continue
    if not rates:
        return {
            "ok": True,
            "goal_id": GOAL_CONTEXT_BUS,
            "value": 0.0,
            "meets": False,
            "threshold": thr,
            "baseline_missing": True,
            "evidence": {"samples": len(samples)},
            **_base_honesty(),
        }
    value = float(sum(rates) / len(rates))
    meets = value >= thr
    return {
        "ok": True,
        "goal_id": GOAL_CONTEXT_BUS,
        "value": value,
        "meets": meets,
        "threshold": thr,
        "baseline_missing": False,
        "evidence": {
            "samples": len(rates),
            "suggested_action": (
                "排查 ContextBus 层 error/truncated；批准后仅记建议回执"
                if not meets
                else "注入层健康，暂无需改实现"
            ),
        },
        **_base_honesty(),
    }


_MEASURE_FN = {
    GOAL_CONSULTANT_SFT: _measure_consultant_sft,
    GOAL_EVAL_COVERAGE: _measure_eval_coverage,
    GOAL_FDE_EVIDENCE: _measure_fde_evidence,
    GOAL_KNOWLEDGE_FITNESS: _measure_knowledge_fitness,
    GOAL_EVO_PILOT: _measure_evo_pilot,
    GOAL_MEMORY_COMPRESSION: _measure_memory_compression,
    GOAL_CONTEXT_BUS: _measure_context_bus,
}


def _human_label_fields(goal_id: str) -> Dict[str, Any]:
    """附带管理端可读的中文标题、说明与收益（机读 id 仍保留）。

    Args:
        goal_id: 七域 goal id。
    """
    spec = get_evolution_goal(goal_id) or {}
    return {
        "domain": spec.get("domain"),
        "title": spec.get("title") or goal_id,
        "description": spec.get("description") or "",
        "benefit": spec.get("benefit") or "",
    }


def measure_evolution_goal(goal_id: str) -> Dict[str, Any]:
    """测量单域目标进度。

    Args:
        goal_id: 七域之一。

    Returns:
        value/meets/evidence + 诚实锁字段；未知 id 时 ok=false。
    """
    gid = (goal_id or "").strip()
    labels = _human_label_fields(gid)
    fn = _MEASURE_FN.get(gid)
    if not fn:
        return {
            "ok": False,
            "goal_id": gid,
            "reason": "unknown_goal_id",
            "meets": False,
            **labels,
            **_base_honesty(),
        }
    try:
        row = fn()
        row["measured_at"] = int(time.time())
        # 测量函数可能未带 title；统一补齐可读字段
        for k, v in labels.items():
            row.setdefault(k, v)
        return row
    except Exception as e:
        logger.debug("measure %s failed", gid, exc_info=True)
        return {
            "ok": False,
            "goal_id": gid,
            "reason": f"measure_failed:{e}",
            "value": 0.0,
            "meets": False,
            **labels,
            **_base_honesty(),
        }


def measure_all_evolution_goals() -> Dict[str, Any]:
    """测量全部七域目标。

    Returns:
        goals 列表 + 汇总 meets_count；e5_claimed 恒 false。
    """
    rows = [measure_evolution_goal(gid) for gid in GOAL_IDS]
    meets_n = sum(1 for r in rows if r.get("meets"))
    return {
        "ok": True,
        "goals": rows,
        "meets_count": meets_n,
        "total": len(rows),
        **_base_honesty(),
    }


def evolution_goals_brief_line() -> str:
    """简报一行：七域目标进度。"""
    try:
        snap = measure_all_evolution_goals()
        rows = snap.get("goals") or []
        bits: List[str] = []
        for r in rows:
            gid = str(r.get("goal_id") or "").split(".")[0][:6]
            if r.get("baseline_missing"):
                bits.append(f"{gid}:缺测")
            elif r.get("meets"):
                bits.append(f"{gid}:达")
            else:
                v = r.get("value")
                try:
                    bits.append(f"{gid}:{float(v):.0%}")
                except (TypeError, ValueError):
                    bits.append(f"{gid}:?")
        body = " ".join(bits) if bits else "(无)"
        return (
            f"七域进化目标: {snap.get('meets_count', 0)}/{snap.get('total', 0)} 达 "
            f"({body})；非 E5"
        )
    except Exception:
        logger.debug("evolution goals brief failed", exc_info=True)
        return "七域进化目标: (简报未见)"


def goal_progress_for_kind(kind: str) -> Dict[str, Any]:
    """提案 kind → 对应 goal 进度快照（写入 payload）。

    Args:
        kind: evolution proposal kind。
    """
    mapping = {
        "sft_promote": GOAL_CONSULTANT_SFT,
        "purpose_bind": GOAL_CONSULTANT_SFT,
        "eval_coverage": GOAL_EVAL_COVERAGE,
        "fde_evolve": GOAL_FDE_EVIDENCE,
        "knowledge_evolve": GOAL_KNOWLEDGE_FITNESS,
        "pilot_config": GOAL_EVO_PILOT,
        "memory_evolve": GOAL_MEMORY_COMPRESSION,
        "context_evolve": GOAL_CONTEXT_BUS,
    }
    gid = mapping.get((kind or "").strip())
    if not gid:
        return {"goal_id": None, "attached": False}
    prog = measure_evolution_goal(gid)
    return {
        "goal_id": gid,
        "attached": True,
        "value": prog.get("value"),
        "meets": prog.get("meets"),
        "threshold": prog.get("threshold"),
        "baseline_missing": prog.get("baseline_missing"),
        "e5_claimed": False,
    }
