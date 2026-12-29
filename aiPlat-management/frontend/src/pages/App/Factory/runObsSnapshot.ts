/** Factory run observability: 跑到哪 / 为何卡 (no new backend). */

/**
 * 从第一步重开流水线的唯一按钮文案（列表/详情/pageData 同串）。
 * 禁止再用「从头重跑」近义，避免顾问 wrong_scope。
 */
export const REBUILD_FROM_START_LABEL = '从头重新构建';

/** executing 打断重开：前缀「强制」+ 同一主体文案。 */
export const FORCE_REBUILD_FROM_START_LABEL = `强制${REBUILD_FROM_START_LABEL}`;

export type StageLite = {
  agent_name?: string;
  agent_id?: string;
  phase?: string;
  id?: string;
  output_artifact?: string;
  skill_name?: string;
};

export type RunObsPromotion = {
  blockers?: string[];
  next_actions?: string[];
  summary?: string;
  hops?: {
    effective_n?: number;
    effective_success_rate?: number;
    by_failed_stage?: Record<string, number>;
  };
  multi_agent_upgrade?: { fix_hint?: string; summary?: string; next_actions?: string[] };
};

export type RunObsSnapshot = {
  stageLabel: string;
  stageId: string;
  whyStuck: string;
  hopLine: string;
  canResume: boolean;
  preferRegenerate: boolean;
  /** 生成契约硬闸失败（admit/BOM）；非 L0/L1，产品态不作「重做」主路径 */
  contractDefect: boolean;
};

/** HITL wait phases — Core may emit ``paused`` or ``awaiting_approval``. */
export function isHitlWaitPhase(phase?: string | null): boolean {
  if (!phase) return false;
  return phase === 'paused' || phase === 'awaiting_approval' || phase.includes('approval');
}

/**
 * 超 token 预算熔断（cost_fuse）也会 phase=paused，但不是人审。
 * 为什么：工厂曾把「无 _hitl_* 的 paused」回退成当前阶段待审，前端工程师会突然出现审批钮。
 */
export function isBudgetFusePause(
  state?: Record<string, unknown> | null,
): boolean {
  if (!state || typeof state !== 'object') return false;
  if (state.cost_fuse_pause === true) return true;
  if (String(state.pause_reason || '') === 'cost_fuse') return true;
  const phase = String(state.phase || '');
  if (phase !== 'paused' && !phase.includes('approval')) return false;
  const hitlId = String(state._hitl_stage_id || '').trim();
  const hitlArt = String(state._hitl_output_artifact || '').trim();
  if (hitlId || hitlArt) return false;
  const used = Number(state.tokens_used || 0) || 0;
  const budget = Number(state.tokens_budget || 0) || 0;
  return budget > 0 && used >= budget;
}

/** 失败 / 取消 / 中断 — 应显示「重新构建」，不能当 executing 藏按钮。 */
export function isStoppedPhase(phase?: string | null): boolean {
  if (!phase) return false;
  return phase === 'failed' || phase === 'cancelled' || phase === 'pending';
}

/**
 * 顾问 pageData：当前相位下重建按钮在哪、是否可见。
 *
 * Args:
 *   phase: 项目/详情 phase。
 *   selected: 是否已选中项目（详情态）。
 */
export function describeRebuildActionPlacement(opts: {
  phase?: string | null;
  selected?: boolean;
}): { label: string; where: string; visible: boolean } {
  const phase = String(opts.phase || '');
  const selected = Boolean(opts.selected);
  const label = REBUILD_FROM_START_LABEL;
  if (phase === 'executing') {
    return {
      label: FORCE_REBUILD_FROM_START_LABEL,
      where: selected ? '详情进度条旁' : '项目卡片（执行中）',
      visible: true,
    };
  }
  if (isHitlWaitPhase(phase)) {
    return {
      label,
      where: selected
        ? '详情「跑到哪」→展开「其他选项（一般不用）」；列表卡片亦有同文案'
        : '项目卡片底栏',
      visible: true,
    };
  }
  if (isStoppedPhase(phase) || phase === 'incomplete') {
    return {
      label,
      where: selected
        ? '详情「跑到哪」→展开「其他选项（一般不用）」；有推荐续跑/重做时重建不占主钮'
        : '项目卡片底栏',
      visible: true,
    };
  }
  if (phase === 'done' || phase === 'team_ready') {
    return {
      label,
      where: selected ? '详情底栏 Actions' : '（选中项目后见详情底栏）',
      visible: selected,
    };
  }
  return { label, where: '（当前相位无重建入口）', visible: false };
}

/** 卡点是否为测真执行阶段（报告修复优先于「跑到哪」重做）。 */
export function isTrueTestStage(
  stage: StageLite | null | undefined,
  stageId?: string,
): boolean {
  const sid = String(stageId || stage?.id || stage?.agent_id || '')
    .trim()
    .toLowerCase();
  const art = String(stage?.output_artifact || '').trim().toLowerCase();
  const skill = String(stage?.skill_name || '').trim().toLowerCase();
  if (art === 'test_report' || art === 'testreport') return true;
  if (skill === 'test_executor') return true;
  if (sid.includes('test_executor') || sid.includes('test_report')) return true;
  return false;
}

/**
 * 工厂主操作归属：同一时刻只应亮一个主按钮。
 *
 * - pipeline：卡在测真之前（缺 FILE / 合同阻断等）→ 只处理「跑到哪」
 * - report：测真已出带 Bug 结论 → 只处理报告卡归因/改写
 * - none：无主修复入口
 */
export function factoryPrimaryOwner(opts: {
  phase?: string | null;
  runObs: RunObsSnapshot | null;
  stages: StageLite[];
  hasTestReportBugs: boolean;
}): 'pipeline' | 'report' | 'none' {
  const phase = String(opts.phase || '');
  const stuck =
    isStoppedPhase(phase)
    || phase === 'incomplete'
    || isHitlWaitPhase(phase);
  const stage = opts.runObs?.stageId
    ? matchStageByKey(opts.stages, opts.runObs.stageId)
    : null;
  const atTest = isTrueTestStage(stage, opts.runObs?.stageId || '');
  // 流水线卡在测真之前 → 报告卡只读（可能是上一轮残留）
  if (stuck && opts.runObs?.stageId && !atTest && phase !== 'done') {
    return 'pipeline';
  }
  if (opts.hasTestReportBugs && (phase === 'done' || phase === 'incomplete' || atTest)) {
    return 'report';
  }
  if (stuck && opts.runObs?.stageId) return 'pipeline';
  if (opts.hasTestReportBugs) return 'report';
  return 'none';
}

/** 与后端 `_finalize_hitl_if_terminal` 对齐：仅明确测真通过才算真 done。 */
const _APPROVED_TEST_RECS = new Set([
  'APPROVED',
  'PASS',
  'CONDITIONAL',
  'CONDITIONAL_APPROVAL',
]);

/**
 * 从 test_report 取出 recommendation（支持 raw_output JSON）。
 *
 * Args:
 *   tr: state.test_report 对象；非对象时返回空串。
 */
export function testReportRecommendation(
  tr: Record<string, unknown> | null | undefined,
): string {
  if (!tr || typeof tr !== 'object') return '';
  const raw = tr.raw_output;
  if (typeof raw === 'string' && raw.trim().startsWith('{')) {
    try {
      const parsed = JSON.parse(raw) as { recommendation?: unknown };
      return String(parsed?.recommendation || '').toUpperCase();
    } catch {
      return '';
    }
  }
  if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
    return String((raw as { recommendation?: unknown }).recommendation || '').toUpperCase();
  }
  return String(tr.recommendation || '').toUpperCase();
}

/**
 * 列表/详情展示用阶段归一。
 * 假 done（仍挂 HITL / 无测真通过）→ paused 或 incomplete；禁止映射 failed（否则底栏「执行失败」）。
 */
export function normalizeFactoryListPhase(
  phase: string | null | undefined,
  state?: Record<string, unknown> | null,
): string {
  const p = String(phase || '');
  if (p !== 'done') return p;
  const st = state && typeof state === 'object' ? state : {};
  const hitlLeft = String(
    st._hitl_output_artifact || st._hitl_stage_id || '',
  ).trim();
  if (hitlLeft || isHitlWaitPhase(String(st.phase || ''))) {
    return 'paused';
  }
  const tr = (st.test_report || st.testReport) as Record<string, unknown> | undefined;
  const rec = testReportRecommendation(tr);
  return _APPROVED_TEST_RECS.has(rec) ? 'done' : 'incomplete';
}

export function matchStageByKey(stages: StageLite[], key: string): StageLite | null {
  const k = String(key || '').trim();
  if (!k) return null;
  return (
    stages.find(
      (s) =>
        s.id === k
        || s.agent_id === k
        || s.output_artifact === k
        || s.skill_name === k,
    ) || null
  );
}

export type ProgressLite = {
  stage?: string;
  status?: string;
  backend?: string;
  current_step?: number;
  elapsed_sec?: number;
  error?: string;
} | null;

/**
 * Resolve which team stage is currently executing.
 * Prefer _progress.stage (artifact / skill / id); fall back to _current_stage_idx.
 */
export function resolveExecutingStage(
  stages: StageLite[],
  progress: ProgressLite,
  currentStageIdx?: number | null,
): { stage: StageLite | null; index: number; label: string } {
  const fromProgress =
    progress?.status === 'running' || progress?.status === 'timeout'
      ? matchStageByKey(stages, String(progress?.stage || ''))
      : null;
  let index = -1;
  let stage: StageLite | null = fromProgress;
  if (stage) {
    index = stages.indexOf(stage);
  } else if (
    typeof currentStageIdx === 'number'
    && currentStageIdx >= 0
    && currentStageIdx < stages.length
  ) {
    index = currentStageIdx;
    stage = stages[index] || null;
  }
  const label = String(
    stage?.agent_name || stage?.agent_id || stage?.id || progress?.stage || '',
  ).trim();
  return { stage, index, label };
}

/** HITL 暂停提示：用当前阶段名，禁止写死「测试经理」。 */
export function formatHitlWaitingHint(stageLabel?: string | null): string {
  const label = String(stageLabel || '').trim() || '当前阶段';
  return (
    `人审暂停：请先在「${label}」产出上点「✅ 审批通过」放行；`
    + '仅点「从这里继续」常会再次停在同一阶段'
  );
}

/** 顶部 HITL 条：中段人审 ≠ 测真完成后部署。 */
export function formatHitlBannerHint(stageLabel?: string | null): string {
  const label = String(stageLabel || '').trim() || '当前阶段';
  return `等待审批 — 请先确认「${label}」产出，再点「✅ 审批通过」继续`;
}

/** Header / footer line while phase=executing. */
export function formatExecutingHeadline(
  stages: StageLite[],
  progress: ProgressLite,
  currentStageIdx?: number | null,
  elapsedSec?: number,
): string {
  const { label } = resolveExecutingStage(stages, progress, currentStageIdx);
  const step =
    progress?.status === 'running' && Number(progress?.current_step || 0) > 0
      ? ` (Step ${progress!.current_step})`
      : '';
  const elapsed =
    typeof elapsedSec === 'number' && elapsedSec >= 0 ? `... ${elapsedSec}s` : '...';
  if (label) return `${label} 执行中${step}${elapsed}`;
  return `Pipeline 执行中${elapsed}`;
}

/** Derive 跑到哪 / 为何卡 from pipeline state + promotion. */
export function buildRunObsSnapshot(
  state: Record<string, unknown> | null | undefined,
  stages: StageLite[],
  promotion: RunObsPromotion | null,
): RunObsSnapshot {
  const rawPhase = String(state?.phase || '');
  // 为什么：后端假 done（无测真通过）在列表已归一为 incomplete；obs 必须同源，
  // 否则 canResume=false 且 preferRegenerate=false → 「从这里重做」整块不渲染。
  const phase = normalizeFactoryListPhase(rawPhase, state);
  const hops = promotion?.hops;
  const failed = hops?.by_failed_stage || {};
  const topFail = Object.entries(failed).sort((a, b) => b[1] - a[1])[0];

  // Prefer Core HITL id (resume/regenerate match s.id | output_artifact); then idx; then hop top-fail; then last artifact.
  const hitlId = String(state?._hitl_stage_id || '').trim();
  const idxRaw = state?._current_stage_idx;
  const idx = typeof idxRaw === 'number' && idxRaw >= 0 ? idxRaw : -1;
  const progress = state?._progress;
  const progressStage =
    progress && typeof progress === 'object'
      ? String((progress as { stage?: unknown }).stage || '').trim()
      : '';
  // 为什么：incomplete（假 done）也要能定位卡点阶段，否则只能推「从头重新构建」。
  const incompleteOrStopped = phase === 'incomplete' || isStoppedPhase(phase);
  const active =
    matchStageByKey(stages, hitlId)
    || (idx >= 0 && idx < stages.length ? stages[idx] : null)
    || (incompleteOrStopped && progressStage ? matchStageByKey(stages, progressStage) : null)
    || (incompleteOrStopped && topFail ? matchStageByKey(stages, topFail[0]) : null)
    || [...stages].reverse().find((s) => s.output_artifact)
    || null;

  const stageId = String(
    (active && (active.id || active.agent_id || active.output_artifact))
    || hitlId
    || (topFail && isStoppedPhase(phase) ? topFail[0] : '')
    || '',
  );
  const stageLabel =
    (active?.agent_name || active?.agent_id || active?.id
      || (idx >= 0 ? `阶段 ${idx + 1}` : stageId || '尚未进入阶段')) as string;

  const handoffBucket = (state?._handoff && typeof state._handoff === 'object')
    ? (state._handoff as Record<string, unknown>)
    : {};
  const artKey = String(active?.output_artifact || '');
  let handoff: Record<string, unknown> | null = null;
  if (artKey && handoffBucket[artKey] && typeof handoffBucket[artKey] === 'object') {
    handoff = handoffBucket[artKey] as Record<string, unknown>;
  } else {
    const vals = Object.values(handoffBucket).filter((v) => v && typeof v === 'object') as Record<string, unknown>[];
    handoff = vals.length ? vals[vals.length - 1] : null;
  }

  const next = String(handoff?.next || '').trim();
  const issues = Array.isArray(handoff?.known_issues)
    ? (handoff!.known_issues as unknown[]).map(String).filter(Boolean)
    : [];
  // 为什么：multi_agent「N≥20/0.8」是厂级晋升口径，不是本阶段 HITL/失败原因；
  // 混进 whyStuck 会被顾问当成「卡点原文」念，续跑两次也像原地踏步。
  const looksLikePromotionGate = (s: string) =>
    /N\s*[≥>=]\s*20|成功率\s*[≥>=]\s*0\.8|有效\s*hop/.test(s);
  const upgradeHint = String(
    promotion?.multi_agent_upgrade?.fix_hint
    || (promotion?.multi_agent_upgrade?.next_actions || [])[0]
    || '',
  ).trim();
  const runThroughWhy = String(
    (promotion?.next_actions || [])[0]
    || (promotion?.blockers || [])[0]
    || (promotion?.summary || '')
    || '',
  ).trim();
  // failed / incomplete：优先 state.error / 产物 error（如 No model available），禁止晋升门槛顶替
  let failHint = String(state?.error || state?._last_action_reason || '').trim();
  if (!failHint && artKey && state?.[artKey] && typeof state[artKey] === 'object') {
    const art = state[artKey] as Record<string, unknown>;
    const te = String(art.error || art.raw_output || '').trim();
    // 短错误文案才当 failHint；长 raw_output 多半是正常产物正文
    if (te && te.length <= 200 && /error|fail|timeout|不可用|unavailable|no model/i.test(te)) {
      failHint = te;
    } else if (te && te.length <= 120) {
      failHint = te;
    }
  }

  let whyStuck = '';
  if (next) {
    whyStuck = next;
  } else if (issues.length) {
    whyStuck = `已知问题：${issues.slice(0, 2).join('；')}`;
  } else if (isBudgetFusePause(state as Record<string, unknown>)) {
    const used = Number(state.tokens_used || 0) || 0;
    const budget = Number(state.tokens_budget || 0) || 0;
    whyStuck = (
      `Token 预算用完了：已用 ${used} / 上限 ${budget}（不是等人审批）。`
      + '请点「提高预算并继续」——系统会自动抬高上限再接着跑；只点「继续」以前会立刻再停。'
    );
  } else if (isHitlWaitPhase(phase)) {
    whyStuck = formatHitlWaitingHint(stageLabel);
  } else if (incompleteOrStopped && failHint) {
    whyStuck = failHint;
  } else if (incompleteOrStopped && runThroughWhy && !looksLikePromotionGate(runThroughWhy)) {
    whyStuck = runThroughWhy;
  } else if (phase === 'cancelled') {
    whyStuck = '已取消：点「从头重新构建」重开流水线；勿与仍在跑的旧测试叠跑';
  } else if (phase === 'incomplete') {
    whyStuck = '流水线未跑完：优先「从这里继续」保留已有产物；「从头重新构建」会从第一步重跑';
  } else if (isStoppedPhase(phase)) {
    whyStuck = '阶段失败：点「从这里重做」重跑本阶段；厂级 hop 门槛不是本卡点';
  } else if (phase === 'done' && upgradeHint) {
    // 仅完成态才展示 multi_agent 晋升提示（与「本阶段卡住」解耦）
    whyStuck = upgradeHint;
  } else if (phase === 'done' && runThroughWhy && !looksLikePromotionGate(runThroughWhy)) {
    whyStuck = runThroughWhy;
  } else if (phase === 'done') {
    // 为什么：跑完常无 handoff.next；勿显示「尚无交接」像还在卡住
    whyStuck = '流水线已跑完：可在下方「阶段产出」查看结果；阶段 token/模型见进度表';
  } else {
    whyStuck = '尚无交接 next（可打开阶段产出或部署日志）';
  }

  const n = hops?.effective_n ?? 0;
  let hopLine = '尚无 hop 样本';
  if (n > 0) {
    const rate = hops?.effective_success_rate;
    const pct = typeof rate === 'number' ? `${Math.round(rate * 100)}%` : '—';
    hopLine = `有效 hop N=${n} · 成功率 ${pct}`
      + (topFail ? ` · 常失败阶段 ${topFail[0]}×${topFail[1]}` : '');
  }
  // 晋升门槛另起一行，禁止并入 whyStuck
  if (phase === 'done' && n === 0 && upgradeHint) {
    hopLine = `${hopLine} · 厂级晋升另计（非本阶段卡点）`;
  }

  // 为什么：cancelled 文案推「从头重新构建」；若 canResume=true，UI 会误亮「继续」。
  const canResume = Boolean(stageId) && phase !== 'cancelled' && (
    phase === 'failed'
    || phase === 'pending'
    || isHitlWaitPhase(phase)
    || phase === 'paused'
    || phase === 'incomplete'
  );
  // 契约硬败 = 生成 Agent 缺陷；产品「重做」只留给 L0/L1，不把 contract 抬成主 CTA
  const contractDefect = /contract\s*blocking|bom_product_mismatch|bom_orphan|GENERATION_CONTRACT|upstream\s*id\s*coverage|UPSTREAM_COVERAGE/i.test(
    `${failHint}\n${whyStuck}`,
  ) || Boolean(
    state && typeof state === 'object'
      && (
        (state as Record<string, unknown>)._generation_contract_defect
        || (state as Record<string, unknown>)._upstream_coverage_defect
      ),
  );
  // 为什么：failed + 超时/模型错若仍 preferResume，主钮「继续」与「改为重做」像重复且选错默认。
  // incomplete 仍优先续跑（假 done、产物可保留）；cancelled 只推重建不进重做。
  const preferRegenerate =
    !contractDefect
    && phase !== 'incomplete'
    && phase !== 'cancelled'
    && (
      Boolean(next || issues.length)
      || (phase === 'failed' && Boolean(failHint))
    );

  return { stageLabel, stageId, whyStuck, hopLine, canResume, preferRegenerate, contractDefect };
}

/**
 * 「跑到哪」按钮唯一决策点：同一时刻最多一个主钮，对立动作/重建进「其他选项」。
 *
 * Args:
 *   phase: 归一后的工厂 phase。
 *   runObs: buildRunObsSnapshot 结果。
 *   primaryOwner: factoryPrimaryOwner 结果。
 *   budgetFused: Token 熔断（不是人审）。
 */
export type RunObsPrimaryAction = 'resume' | 'regenerate' | 'rebuild' | null;

export type RunObsActionPlan = {
  /** hitl：只提示去待审卡；pipeline：阶段续跑/重做；report_redirect：测真卡主修 */
  mode: 'hitl' | 'pipeline' | 'report_redirect' | 'rebuild_only';
  primary: RunObsPrimaryAction;
  /** 主钮旁不展示；折叠「其他选项」里的对立动作 */
  altResume: boolean;
  altRegenerate: boolean;
  /** 折叠里放「从头重新构建」（主钮已是 rebuild 时为 false，避免双钮） */
  rebuildInOther: boolean;
};

export function resolveRunObsActions(opts: {
  phase?: string | null;
  runObs: RunObsSnapshot;
  primaryOwner: 'pipeline' | 'report' | 'none';
  budgetFused?: boolean;
}): RunObsActionPlan {
  const phase = String(opts.phase || '');
  const budgetFused = Boolean(opts.budgetFused);
  const obs = opts.runObs;

  // 预算熔断也是 paused，但不能走人审提示（审批无效）
  if (isHitlWaitPhase(phase) && !budgetFused) {
    return {
      mode: 'hitl',
      primary: null,
      altResume: false,
      altRegenerate: false,
      rebuildInOther: true,
    };
  }

  if (phase === 'done') {
    return {
      mode: 'rebuild_only',
      primary: 'rebuild',
      altResume: false,
      altRegenerate: false,
      rebuildInOther: false,
    };
  }

  if (opts.primaryOwner === 'report') {
    return {
      mode: 'report_redirect',
      primary: 'rebuild',
      altResume: false,
      altRegenerate: false,
      rebuildInOther: false,
    };
  }

  if (opts.primaryOwner !== 'pipeline' && !budgetFused) {
    return {
      mode: 'rebuild_only',
      primary: 'rebuild',
      altResume: false,
      altRegenerate: false,
      rebuildInOther: false,
    };
  }

  if (obs.contractDefect) {
    return {
      mode: 'pipeline',
      primary: 'rebuild',
      altResume: false,
      altRegenerate: false,
      rebuildInOther: false,
    };
  }

  // 熔断：必须抬预算再续跑；重做/重建收折
  if (budgetFused && obs.stageId && obs.canResume) {
    return {
      mode: 'pipeline',
      primary: 'resume',
      altResume: false,
      altRegenerate: Boolean(obs.stageId),
      rebuildInOther: true,
    };
  }

  if (obs.stageId && obs.preferRegenerate) {
    return {
      mode: 'pipeline',
      primary: 'regenerate',
      altResume: Boolean(obs.canResume),
      altRegenerate: false,
      rebuildInOther: true,
    };
  }

  if (obs.stageId && obs.canResume) {
    return {
      mode: 'pipeline',
      primary: 'resume',
      altResume: false,
      altRegenerate: true,
      rebuildInOther: true,
    };
  }

  return {
    mode: 'pipeline',
    primary: 'rebuild',
    altResume: false,
    altRegenerate: false,
    rebuildInOther: false,
  };
}

export type StageTokenEntry = {
  tokens?: number;
  prompt?: number;
  completion?: number;
  model?: string;
  estimated?: boolean;
};

export type RunTokenObs = {
  used: number;
  budget: number;
  costUsd: number;
  byStage: Record<string, StageTokenEntry>;
};

/** Compact integer (12345 → 12.3k). */
export function formatTokenCount(n: number): string {
  const v = Number(n) || 0;
  if (v >= 1_000_000) return `${(v / 1_000_000).toFixed(1)}M`;
  if (v >= 10_000) return `${Math.round(v / 1000)}k`;
  if (v >= 1000) return `${(v / 1000).toFixed(1)}k`;
  return String(Math.round(v));
}

export function extractRunTokenObs(state: Record<string, unknown> | null | undefined): RunTokenObs {
  const used = Number(state?.tokens_used || 0) || 0;
  const budget = Number(state?.tokens_budget || 0) || 0;
  const costUsd = Number(state?.cost_used_usd || 0) || 0;
  const raw = state?.stage_tokens;
  const byStage: Record<string, StageTokenEntry> = {};
  if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
    for (const [k, v] of Object.entries(raw as Record<string, unknown>)) {
      if (v && typeof v === 'object') {
        const e = v as StageTokenEntry;
        byStage[k] = {
          tokens: Number(e.tokens || 0) || 0,
          prompt: Number(e.prompt || 0) || 0,
          completion: Number(e.completion || 0) || 0,
          model: e.model ? String(e.model) : undefined,
          estimated: Boolean(e.estimated),
        };
      } else if (typeof v === 'number') {
        byStage[k] = { tokens: v };
      }
    }
  }
  return { used, budget, costUsd, byStage };
}

export function lookupStageTokens(stage: StageLite | null | undefined, byStage: Record<string, StageTokenEntry>): StageTokenEntry | null {
  if (!stage || !byStage) return null;
  const candidates: StageTokenEntry[] = [];
  for (const k of [stage.id, stage.skill_name, stage.output_artifact, stage.agent_id]) {
    const key = String(k || '').trim();
    if (key && byStage[key]) candidates.push(byStage[key]);
  }
  // 为什么：ledger 有时按 skill/进度名入账，与 stage.id 不完全相等
  const hints = [stage.agent_id, stage.skill_name, stage.id, stage.output_artifact]
    .map((x) => String(x || '').trim().toLowerCase())
    .filter(Boolean);
  if (hints.length) {
    for (const [k, v] of Object.entries(byStage)) {
      const low = String(k || '').toLowerCase();
      if (!low || !v) continue;
      if (hints.some((h) => low === h || low.includes(h) || h.includes(low))) {
        candidates.push(v);
      }
    }
  }
  if (!candidates.length) return null;
  // 同阶段多别名取 tokens 最大的那条（镜像键常落后于 skill 主键）
  return candidates.reduce((best, cur) =>
    (Number(cur.tokens) || 0) > (Number(best.tokens) || 0) ? cur : best
  );
}

/** 按团队阶段对 byStage 去重求和（与各行展示一致，避免别名键重复计）。 */
export function sumStageTokenObs(
  stages: StageLite[] | null | undefined,
  byStage: Record<string, StageTokenEntry>,
): number {
  if (!stages?.length || !byStage) return 0;
  let total = 0;
  for (const s of stages) {
    const e = lookupStageTokens(s, byStage);
    if (e?.tokens) total += e.tokens;
  }
  return total;
}

/** Header line: 本 run 12.3k tok · 约 $0.02 */
export function formatRunTokenLine(
  obs: RunTokenObs | null | undefined,
  stages?: StageLite[] | null,
): string {
  if (!obs || (obs.used <= 0 && Object.keys(obs.byStage).length === 0)) {
    return '本 run tokens：暂无计量（旧 run 可能未落库）';
  }
  // 为什么：tokens_used 曾因别名键未去重虚高（8.4k×3+14k×4≈95k）；有阶段表时合计必须与各行一致
  const fromStages = sumStageTokenObs(stages, obs.byStage);
  const used = fromStages > 0 ? fromStages : obs.used;
  const budget = obs.budget > 0 ? ` / ${formatTokenCount(obs.budget)}` : '';
  const cost = obs.costUsd > 0 ? ` · 约 $${obs.costUsd.toFixed(3)}` : '';
  const est = Object.values(obs.byStage).some((e) => e.estimated) ? '（含估算）' : '';
  return `本 run ${formatTokenCount(used)} tok${budget}${cost}${est}`;
}

export function formatStageTokenHint(entry: StageTokenEntry | null | undefined): string {
  if (!entry) return '';
  const model = entry.model ? ` ${entry.model}` : '';
  if (!entry.tokens) {
    // HITL 刚暂停时用量可能尚未入账，至少展示模型名
    return model.trim();
  }
  const est = entry.estimated ? '~' : '';
  return `${est}${formatTokenCount(entry.tokens)} tok${model}`;
}

/** Short line for Factory project cards (failed / HITL). */
export function formatCardStuckHint(snap: RunObsSnapshot, maxLen = 56): string {
  const base = `${snap.stageLabel}: ${snap.whyStuck}`.replace(/\s+/g, ' ').trim();
  if (!base || base.startsWith('尚未进入阶段')) return '';
  if (base.length <= maxLen) return base;
  return `${base.slice(0, Math.max(1, maxLen - 1))}…`;
}
