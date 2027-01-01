"""受控演化计算底座（Phase 0–3 最小切片）。

职责：
  - Genome Registry / Candidate 状态机 / Fitness / Sandbox
  - 预算与安全边界 / 夹具回放 / G0–G2 出口就绪
  - DE/ES、GA、覆盖探针、冻结回归门
  - AIS 异常检测（先检测不修复）/ GP 强类型 DSL / G3 出口就绪
  - 生产加深 D1：活源摘要 / 候选台账 / 只读 Canary 探针
  - 生产加深 D2：版本化 holdout 分区
  - 生产加深 D3：SkillRouter Canary 切流/观察/回滚（默认沙箱）
  - 生产加深 D4：活台账 HITL 100% + 已测 L4/缓释签批包
  - PSO 离线基线对照（非主算法）

非目标：
  - 不写生产配置、不采生产流量、不宣称 E2/L4/认证
  - 夜间 Skill 流水线见同包 ``evolution_engine``（原根文件，F2-3 迁入）
  - 套件绿 ≠ Gate 宣称完成；AIS 不自动修复；GP 不生成核心代码
  - D3 默认沙箱路由器；``use_global_router`` 才触达全局并标 production_write
  - D4 ``d4_signed`` ≠ ``g3_complete`` / E2
  - PSO 仅基线对照，不宣称优于 DE/ES
"""

from core.harness.evo_compute.ais import (
    default_ais_event_fixture,
    default_antibody_signatures,
    detect_anomalies,
)
from core.harness.evo_compute.budget import (
    approve_budget,
    check_budget,
    default_budget_policy,
    get_budget_policy,
    set_budget_policy,
)
from core.harness.evo_compute.fitness import fitness_vector_fields, rank_candidates
from core.harness.evo_compute.ga import run_ga_offline
from core.harness.evo_compute.genome_registry import (
    get_genome,
    list_genomes,
    register_genome,
)
from core.harness.evo_compute.gp import (
    default_seed_program,
    reject_core_code_payload,
    run_gp_offline,
    validate_dsl_program,
)
from core.harness.evo_compute.human_gate_audit import (
    audit_human_gate_coverage,
    audit_human_gate_from_ledger,
    default_full_coverage_fixture,
)
from core.harness.evo_compute.candidate_ledger import (
    list_production_path_candidates,
    record_human_gate_decision,
)
from core.harness.evo_compute.canary_bridge import (
    observe_evo_canary,
    request_evo_canary_cutover,
    rollback_evo_canary,
    run_evo_canary_cutover_rollback_cycle,
)
from core.harness.evo_compute.live_sources import (
    levels_from_baseline_loops,
    probe_canary_rollout,
    summarize_live_eval_coverage,
    summarize_live_fde_coverage,
)
from core.harness.evo_compute.loops_l4 import build_loops_l4_assessment_report
from core.harness.evo_compute.orchestrator import run_de_es_offline
from core.harness.evo_compute.pso import compare_pso_vs_de_es, run_pso_offline
from core.harness.evo_compute.pilots import (
    list_pilot_genome_ids,
    pilot_genome_specs,
    register_pilot_genomes,
)
from core.harness.evo_compute.skill_assembly import (
    build_consultant_skill_assembly,
    build_factory_agent_skill_assembly,
    build_skill_assembly,
)
from core.harness.evo_compute.replay import (
    aggregate_partition_metrics,
    default_replay_fixture,
    replay_candidate_offline,
)
from core.harness.evo_compute.safety import (
    default_safety_boundary,
    evaluate_safety_readiness,
    get_safety_boundary,
    sign_safety_boundary,
)
from core.harness.evo_compute.sandbox import evaluate_candidate_offline
from core.harness.evo_compute.status import (
    CANDIDATE_STATUSES,
    advance_candidate_status,
    expire_approved_candidate,
    map_legacy_reject,
    supersede_approved_candidate,
)
from core.harness.evo_compute.lineage_store import (
    append_lineage_edges,
    lineage_ops_summary,
    list_lineage,
)
from core.harness.evo_compute.ais_journal import (
    ais_ops_summary,
    list_ais_detections,
    record_ais_detection,
)
from core.harness.evo_compute.honesty import honesty_locks, with_honesty_locks
from core.harness.evo_compute.ports import ports_contract_summary
from core.harness.evo_compute.stub_host import StubHostAdapter
from core.harness.evo_compute.core_approval import (
    assert_core_ready_documented,
    get_evo_core_approval_status,
)
# F2-78/80/82/84: suite/exit/deepen_signoff/regression 已迁 apps；惰性再导出防环
_SUITE_EXPORTS = frozenset({
    "evaluate_evo_compute_g0_gate",
    "evaluate_evo_compute_g1_gate",
    "evaluate_evo_compute_g2_gate",
    "evaluate_evo_compute_g2_slice2_gate",
    "evaluate_evo_compute_g2_slice3_gate",
    "evaluate_evo_compute_g3_gate",
    "evaluate_evo_compute_g3_slice2_gate",
    "evaluate_evo_compute_g3_slice3_gate",
    "evaluate_evo_compute_production_deepen_slice1_gate",
    "evaluate_evo_compute_production_deepen_slice2_gate",
    "evaluate_evo_compute_production_deepen_slice3_gate",
    "evaluate_evo_compute_production_deepen_slice4_gate",
    "evaluate_evo_compute_production_deepen_slice5_gate",
    "evaluate_evo_compute_pso_baseline_gate",
    "run_evo_compute_g0_suite",
    "run_evo_compute_g0_slice2_suite",
    "run_evo_compute_g1_slice2_suite",
    "run_evo_compute_g1_suite",
    "run_evo_compute_g2_slice2_suite",
    "run_evo_compute_g2_slice3_suite",
    "run_evo_compute_g2_suite",
    "run_evo_compute_g3_suite",
    "run_evo_compute_g3_slice2_suite",
    "run_evo_compute_g3_slice3_suite",
    "run_evo_compute_production_deepen_slice1_suite",
    "run_evo_compute_production_deepen_slice2_suite",
    "run_evo_compute_production_deepen_slice3_suite",
    "run_evo_compute_production_deepen_slice4_suite",
    "run_evo_compute_production_deepen_slice5_suite",
    "run_evo_compute_pso_baseline_suite",
})
_EXIT_READINESS_EXPORTS = frozenset({
    "evaluate_g0_exit_readiness",
    "evaluate_g1_exit_readiness",
    "evaluate_g2_exit_readiness",
    "evaluate_g3_exit_readiness",
})
_DEEPEN_SIGNOFF_EXPORTS = frozenset({
    "clear_d4_signoff_for_tests",
    "collect_production_deepen_d4_pack",
    "evaluate_production_deepen_d4_readiness",
    "get_production_deepen_d4_signoff",
    "sign_production_deepen_d4",
})
_REGRESSION_EXPORTS = frozenset({
    "REGRESSION_DATASET_VERSION",
    "default_adversarial_cases",
    "default_regression_set",
    "evaluate_regression_case",
    "run_regression_gate",
})
_HOLDOUT_DATASET_EXPORTS = frozenset({
    "HOLDOUT_DATASET_VERSION",
    "default_pilot_holdout_seed",
    "install_pilot_holdout_seeds",
    "load_holdout_partition",
    "partition_fingerprint",
    "score_genes_on_holdout_batches",
})
# holdout/battery/negatives/drill 已迁 apps；惰性避免环
_HOLDOUT_EXPORTS = frozenset({"compare_holdout", "resolve_claim_eligible"})
_BATTERY_EXPORTS = frozenset({"run_pilot_de_es_battery"})
_NEGATIVES_EXPORTS = frozenset({
    "run_evo_system_negatives_suite",
    "evaluate_evo_system_negatives_gate",
})
_DRILL_EXPORTS = frozenset({"run_human_gate_canary_rollback_drill"})
# baseline/coverage/deepen_closeout：原顶层直导 apps；改惰性经 CoreFacade（F2）
_BASELINE_EXPORTS = frozenset({
    "evaluate_closed_loop_baseline_gate",
    "measure_closed_loop_baseline",
    "run_closed_loop_baseline_suite",
})
_COVERAGE_EXPORTS = frozenset({
    "coverage_from_baseline_kpi",
    "coverage_ratio_from_capability_report",
    "coverage_ratio_from_inventory",
    "default_g2_eval_inventory_fixture",
    "default_g2_fde_inventory_fixture",
    "measure_eval_coverage",
    "measure_eval_coverage_from_capability_report",
    "measure_eval_coverage_from_inventory",
    "measure_fde_evidence_coverage",
    "measure_fde_evidence_coverage_from_inventory",
})
_DEEPEN_CLOSEOUT_EXPORTS = frozenset({
    "collect_production_deepen_track_closeout",
    "evaluate_production_deepen_track_closeout",
})


def __getattr__(name: str):
    """惰性导出已迁 apps 的 evo 评测面（经 CoreFacade，禁 AST 直导 apps）。

    Args:
        name: 属性名。
    """
    # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）。包 init 勿顶层拉 facade。
    if name in _BASELINE_EXPORTS or name in _COVERAGE_EXPORTS or name in _DEEPEN_CLOSEOUT_EXPORTS:
        from core.api import core_facade as _facade

        return getattr(_facade, name)
    if name in _SUITE_EXPORTS:
        from core.api.core_facade import evo_compute_suite as _suite

        return getattr(_suite, name)
    if name in _EXIT_READINESS_EXPORTS:
        from core.api.core_facade import evo_compute_exit_readiness as _exit

        return getattr(_exit, name)
    if name in _DEEPEN_SIGNOFF_EXPORTS:
        from core.api.core_facade import evo_compute_deepen_signoff as _d4

        return getattr(_d4, name)
    if name in _REGRESSION_EXPORTS:
        from core.api.core_facade import evo_compute_regression as _reg

        return getattr(_reg, name)
    if name in _HOLDOUT_DATASET_EXPORTS:
        from core.api.core_facade import evo_compute_holdout_dataset as _hd

        return getattr(_hd, name)
    if name in _HOLDOUT_EXPORTS:
        from core.api.core_facade import evo_compute_holdout as _ho

        return getattr(_ho, name)
    if name in _BATTERY_EXPORTS:
        from core.api.core_facade import evo_compute_battery as _bat

        return getattr(_bat, name)
    if name in _NEGATIVES_EXPORTS:
        from core.api.core_facade import evo_compute_negatives_suite as _neg

        return getattr(_neg, name)
    if name in _DRILL_EXPORTS:
        from core.api.core_facade import evo_compute_drill as _dr

        return getattr(_dr, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "CANDIDATE_STATUSES",
    "advance_candidate_status",
    "aggregate_partition_metrics",
    "ais_ops_summary",
    "append_lineage_edges",
    "approve_budget",
    "StubHostAdapter",
    "expire_approved_candidate",
    "assert_core_ready_documented",
    "get_evo_core_approval_status",
    "honesty_locks",
    "ports_contract_summary",
    "supersede_approved_candidate",
    "with_honesty_locks",
    "audit_human_gate_coverage",
    "audit_human_gate_from_ledger",
    "build_loops_l4_assessment_report",
    "check_budget",
    "compare_holdout",
    "fitness_vector_fields",
    "resolve_claim_eligible",
    "default_ais_event_fixture",
    "default_antibody_signatures",
    "default_budget_policy",
    "default_full_coverage_fixture",
    "default_replay_fixture",
    "default_safety_boundary",
    "default_seed_program",
    "detect_anomalies",
    "lineage_ops_summary",
    "list_ais_detections",
    "list_lineage",
    "map_legacy_reject",
    "record_ais_detection",
    "evaluate_candidate_offline",
    "evaluate_closed_loop_baseline_gate",
    "evaluate_evo_compute_g0_gate",
    "evaluate_evo_compute_g1_gate",
    "coverage_from_baseline_kpi",
    "coverage_ratio_from_capability_report",
    "coverage_ratio_from_inventory",
    "default_g2_eval_inventory_fixture",
    "default_g2_fde_inventory_fixture",
    "evaluate_evo_compute_g2_gate",
    "REGRESSION_DATASET_VERSION",
    "default_adversarial_cases",
    "default_regression_set",
    "evaluate_evo_compute_g2_slice2_gate",
    "evaluate_evo_compute_g2_slice3_gate",
    "evaluate_evo_compute_g3_gate",
    "evaluate_evo_compute_g3_slice2_gate",
    "evaluate_evo_compute_g3_slice3_gate",
    "evaluate_evo_compute_production_deepen_slice1_gate",
    "evaluate_evo_compute_production_deepen_slice2_gate",
    "evaluate_evo_compute_production_deepen_slice3_gate",
    "evaluate_evo_compute_production_deepen_slice4_gate",
    "evaluate_evo_compute_production_deepen_slice5_gate",
    "evaluate_evo_compute_pso_baseline_gate",
    "compare_pso_vs_de_es",
    "run_pso_offline",
    "evaluate_g0_exit_readiness",
    "collect_production_deepen_d4_pack",
    "evaluate_production_deepen_d4_readiness",
    "get_production_deepen_d4_signoff",
    "sign_production_deepen_d4",
    "collect_production_deepen_track_closeout",
    "evaluate_production_deepen_track_closeout",
    "observe_evo_canary",
    "request_evo_canary_cutover",
    "rollback_evo_canary",
    "run_evo_canary_cutover_rollback_cycle",
    "HOLDOUT_DATASET_VERSION",
    "default_pilot_holdout_seed",
    "install_pilot_holdout_seeds",
    "load_holdout_partition",
    "partition_fingerprint",
    "score_genes_on_holdout_batches",
    "evaluate_g1_exit_readiness",
    "evaluate_g2_exit_readiness",
    "evaluate_g3_exit_readiness",
    "evaluate_safety_readiness",
    "get_budget_policy",
    "get_genome",
    "get_safety_boundary",
    "levels_from_baseline_loops",
    "list_genomes",
    "list_pilot_genome_ids",
    "build_skill_assembly",
    "build_consultant_skill_assembly",
    "build_factory_agent_skill_assembly",
    "list_production_path_candidates",
    "measure_closed_loop_baseline",
    "measure_eval_coverage",
    "measure_eval_coverage_from_capability_report",
    "measure_eval_coverage_from_inventory",
    "measure_fde_evidence_coverage",
    "measure_fde_evidence_coverage_from_inventory",
    "pilot_genome_specs",
    "probe_canary_rollout",
    "rank_candidates",
    "record_human_gate_decision",
    "register_genome",
    "register_pilot_genomes",
    "reject_core_code_payload",
    "replay_candidate_offline",
    "run_closed_loop_baseline_suite",
    "run_de_es_offline",
    "run_evo_compute_g0_suite",
    "run_evo_compute_g1_slice2_suite",
    "run_evo_compute_g1_suite",
    "run_evo_compute_g2_slice2_suite",
    "run_evo_compute_g2_slice3_suite",
    "run_evo_compute_g2_suite",
    "run_evo_compute_g3_suite",
    "run_evo_compute_g3_slice2_suite",
    "run_evo_compute_g3_slice3_suite",
    "run_evo_compute_production_deepen_slice1_suite",
    "run_evo_compute_production_deepen_slice2_suite",
    "run_evo_compute_production_deepen_slice3_suite",
    "run_evo_compute_production_deepen_slice4_suite",
    "run_evo_compute_production_deepen_slice5_suite",
    "run_evo_compute_pso_baseline_suite",
    "run_ga_offline",
    "run_gp_offline",
    "run_human_gate_canary_rollback_drill",
    "run_pilot_de_es_battery",
    "run_regression_gate",
    "set_budget_policy",
    "sign_safety_boundary",
    "summarize_live_eval_coverage",
    "summarize_live_fde_coverage",
    "validate_dsl_program",
]
