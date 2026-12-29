import { describe, expect, it } from 'vitest';
import {
  buildRunObsSnapshot,
  describeRebuildActionPlacement,
  extractRunTokenObs,
  factoryPrimaryOwner,
  FORCE_REBUILD_FROM_START_LABEL,
  formatCardStuckHint,
  formatExecutingHeadline,
  formatHitlBannerHint,
  formatHitlWaitingHint,
  formatRunTokenLine,
  formatStageTokenHint,
  formatTokenCount,
  isBudgetFusePause,
  isHitlWaitPhase,
  isStoppedPhase,
  isTrueTestStage,
  lookupStageTokens,
  sumStageTokenObs,
  matchStageByKey,
  normalizeFactoryListPhase,
  REBUILD_FROM_START_LABEL,
  resolveExecutingStage,
  resolveRunObsActions,
  type RunObsSnapshot,
  type StageLite,
} from './runObsSnapshot';

const stages: StageLite[] = [
  { id: 's1', agent_id: 'architect', agent_name: '架构师', output_artifact: 'architecture', skill_name: 'architecture_design' },
  { id: 's2', agent_id: 'coder', agent_name: '程序员', output_artifact: 'code', skill_name: 'code_generation' },
  { id: 's3', agent_id: 'qa', agent_name: '测试', output_artifact: 'test_report', skill_name: 'test_executor' },
];

describe('rebuild action copy SSOT', () => {
  it('uses 从头重新构建 only (no 从头重跑 synonym)', () => {
    expect(REBUILD_FROM_START_LABEL).toBe('从头重新构建');
    expect(FORCE_REBUILD_FROM_START_LABEL).toBe('强制从头重新构建');
    expect(REBUILD_FROM_START_LABEL.includes('从头重跑')).toBe(false);
  });

  it('describeRebuildActionPlacement: HITL detail → 其他选项', () => {
    const p = describeRebuildActionPlacement({ phase: 'paused', selected: true });
    expect(p.label).toBe(REBUILD_FROM_START_LABEL);
    expect(p.visible).toBe(true);
    expect(p.where).toMatch(/其他选项/);
  });

  it('describeRebuildActionPlacement: list card when not selected', () => {
    const p = describeRebuildActionPlacement({ phase: 'failed', selected: false });
    expect(p.label).toBe(REBUILD_FROM_START_LABEL);
    expect(p.where).toMatch(/项目卡片/);
  });

  it('describeRebuildActionPlacement: failed detail → 其他选项（重建不占主钮）', () => {
    const p = describeRebuildActionPlacement({ phase: 'failed', selected: true });
    expect(p.label).toBe(REBUILD_FROM_START_LABEL);
    expect(p.where).toMatch(/其他选项/);
  });
});

describe('isHitlWaitPhase', () => {
  it('matches paused / awaiting_approval / *approval*', () => {
    expect(isHitlWaitPhase('paused')).toBe(true);
    expect(isHitlWaitPhase('awaiting_approval')).toBe(true);
    expect(isHitlWaitPhase('awaiting_human_approval')).toBe(true);
    expect(isHitlWaitPhase('failed')).toBe(false);
    expect(isHitlWaitPhase(null)).toBe(false);
  });
});

describe('factoryPrimaryOwner', () => {
  const stuckObs: RunObsSnapshot = {
    stageLabel: 'Agent 工程师',
    stageId: 'agent_engineer',
    whyStuck: 'skill_routing key missing SKILL.md',
    hopLine: '',
    canResume: false,
    preferRegenerate: true,
    contractDefect: false,
  };
  const stagesWithAe: StageLite[] = [
    ...stages.slice(0, 2),
    { id: 'ae', agent_id: 'agent_engineer', agent_name: 'Agent 工程师', output_artifact: 'agent_app' },
    stages[2],
  ];

  it('pipeline owns when stuck before true-test', () => {
    expect(isTrueTestStage(stagesWithAe[2], 'agent_engineer')).toBe(false);
    expect(
      factoryPrimaryOwner({
        phase: 'failed',
        runObs: stuckObs,
        stages: stagesWithAe,
        hasTestReportBugs: true,
      }),
    ).toBe('pipeline');
  });

  it('report owns when incomplete with bugs at test stage', () => {
    const testObs: RunObsSnapshot = {
      ...stuckObs,
      stageId: 'qa',
      stageLabel: '测试',
    };
    expect(
      factoryPrimaryOwner({
        phase: 'incomplete',
        runObs: testObs,
        stages,
        hasTestReportBugs: true,
      }),
    ).toBe('report');
  });
});

describe('isBudgetFusePause', () => {
  it('detects over-budget paused without HITL fields', () => {
    expect(
      isBudgetFusePause({
        phase: 'paused',
        tokens_used: 59073,
        tokens_budget: 50000,
      }),
    ).toBe(true);
    expect(
      isBudgetFusePause({
        phase: 'paused',
        cost_fuse_pause: true,
      }),
    ).toBe(true);
  });

  it('does not treat real HITL as budget fuse', () => {
    expect(
      isBudgetFusePause({
        phase: 'paused',
        tokens_used: 60000,
        tokens_budget: 50000,
        _hitl_output_artifact: 'prd',
      }),
    ).toBe(false);
  });
});

describe('isStoppedPhase', () => {
  it('treats failed / cancelled / pending as stopped (rebuild-visible)', () => {
    expect(isStoppedPhase('failed')).toBe(true);
    expect(isStoppedPhase('cancelled')).toBe(true);
    expect(isStoppedPhase('pending')).toBe(true);
    expect(isStoppedPhase('executing')).toBe(false);
    expect(isStoppedPhase(null)).toBe(false);
  });
});

describe('normalizeFactoryListPhase', () => {
  it('keeps non-done phases', () => {
    expect(normalizeFactoryListPhase('paused', {})).toBe('paused');
    expect(normalizeFactoryListPhase('failed', {})).toBe('failed');
    expect(normalizeFactoryListPhase('executing', null)).toBe('executing');
  });

  it('maps done + HITL leftovers to paused', () => {
    expect(
      normalizeFactoryListPhase('done', { _hitl_stage_id: 'architect', _hitl_output_artifact: 'architecture' }),
    ).toBe('paused');
  });

  it('maps done without approved test_report to incomplete (not failed)', () => {
    expect(normalizeFactoryListPhase('done', {})).toBe('incomplete');
    expect(normalizeFactoryListPhase('done', { test_report: {} })).toBe('incomplete');
    expect(
      normalizeFactoryListPhase('done', {
        test_report: { raw_output: '{"recommendation":"REJECTED","meta":{"pass_rate":10}}' },
      }),
    ).toBe('incomplete');
    // 有 body 但无 recommendation 仍是假 done（videosense: pass_rate=0）
    expect(
      normalizeFactoryListPhase('done', {
        test_report: { raw_output: '{"meta":{"pass_rate":0}}' },
      }),
    ).toBe('incomplete');
  });

  it('keeps done only when recommendation is approved', () => {
    expect(
      normalizeFactoryListPhase('done', {
        test_report: { raw_output: '{"recommendation":"APPROVED","meta":{"pass_rate":90}}' },
      }),
    ).toBe('done');
    expect(
      normalizeFactoryListPhase('done', {
        test_report: { recommendation: 'CONDITIONAL_APPROVAL' },
      }),
    ).toBe('done');
  });
});

describe('matchStageByKey', () => {
  it('matches id, agent_id, output_artifact, or skill_name', () => {
    expect(matchStageByKey(stages, 's2')?.agent_name).toBe('程序员');
    expect(matchStageByKey(stages, 'qa')?.id).toBe('s3');
    expect(matchStageByKey(stages, 'architecture')?.id).toBe('s1');
    expect(matchStageByKey(stages, 'code_generation')?.agent_name).toBe('程序员');
    expect(matchStageByKey(stages, '')).toBeNull();
  });
});

describe('resolveExecutingStage', () => {
  it('matches _progress.stage skill_name when artifact key absent', () => {
    const r = resolveExecutingStage(
      stages,
      { status: 'running', stage: 'code_generation', backend: 'agent' },
      0,
    );
    expect(r.index).toBe(1);
    expect(r.label).toBe('程序员');
  });

  it('falls back to _current_stage_idx when progress stage unknown', () => {
    const r = resolveExecutingStage(
      stages,
      { status: 'running', stage: 'unknown_skill' },
      2,
    );
    expect(r.index).toBe(2);
    expect(r.label).toBe('测试');
  });

  it('falls back to idx when _progress missing', () => {
    const r = resolveExecutingStage(stages, null, 1);
    expect(r.index).toBe(1);
    expect(r.label).toBe('程序员');
  });
});

describe('run token obs', () => {
  it('formats compact counts and looks up by skill_name', () => {
    expect(formatTokenCount(12345)).toBe('12k');
    const obs = extractRunTokenObs({
      tokens_used: 1500,
      tokens_budget: 100000,
      cost_used_usd: 0.02,
      stage_tokens: {
        s1: { tokens: 900, model: 'deepseek-chat' },
      },
    });
    expect(formatRunTokenLine(obs)).toContain('1.5k tok');
    expect(formatRunTokenLine(obs)).toContain('$0.020');
    const hit = lookupStageTokens(stages[0], obs.byStage);
    expect(formatStageTokenHint(hit)).toContain('900 tok');
    expect(formatStageTokenHint(hit)).toContain('deepseek-chat');
  });

  it('prefers deduped stage sum when tokens_used lags', () => {
    const obs = extractRunTokenObs({
      tokens_used: 58676,
      tokens_budget: 100000,
      stage_tokens: {
        s1: { tokens: 10000 },
        architecture: { tokens: 13000 },
        // aliases must not double-count
        canvas_node_2: { tokens: 13000 },
        agent_app: { tokens: 20000 },
        app_page_generation: { tokens: 28000 },
      },
    });
    const team: StageLite[] = [
      { id: 's1', agent_id: 'pm', skill_name: 'requirement_analysis', output_artifact: 'prd', agent_name: 'PM' },
      {
        id: 'canvas_node_2',
        agent_id: 'arch',
        skill_name: 'architecture_design',
        output_artifact: 'architecture',
        agent_name: 'Arch',
      },
      { id: 'n3', agent_id: 'ae', skill_name: 'agent_engineering', output_artifact: 'agent_app', agent_name: 'AE' },
      { id: 'n4', agent_id: 'fe', skill_name: 'app_page_generation', output_artifact: 'frontend_pages', agent_name: 'FE' },
    ];
    expect(sumStageTokenObs(team, obs.byStage)).toBe(10000 + 13000 + 20000 + 28000);
    expect(formatRunTokenLine(obs, team)).toContain('71k tok');
    expect(formatRunTokenLine(obs, team)).toContain('/ 100k');
  });

  it('ignores alias-inflated tokens_used (8.4k×3+14k×4 ≠ footer)', () => {
    const obs = extractRunTokenObs({
      tokens_used: 95433,
      tokens_budget: 500000,
      stage_tokens: {
        requirement_analysis: { tokens: 15755, model: 'deepseek-chat' },
        canvas_node_1: { tokens: 8450, model: 'deepseek-chat' },
        prd: { tokens: 8450, model: 'deepseek-chat' },
        pm_agent: { tokens: 8450, model: 'deepseek-chat' },
        architecture_design: { tokens: 13582, model: 'deepseek-chat' },
        canvas_node_2: { tokens: 13582, model: 'deepseek-chat' },
        architecture: { tokens: 13582, model: 'deepseek-chat' },
        architect_agent: { tokens: 13582, model: 'deepseek-chat' },
      },
    });
    const team: StageLite[] = [
      {
        id: 'canvas_node_1',
        agent_id: 'pm_agent',
        skill_name: 'requirement_analysis',
        output_artifact: 'prd',
        agent_name: '产品经理',
      },
      {
        id: 'canvas_node_2',
        agent_id: 'architect_agent',
        skill_name: 'architecture_design',
        output_artifact: 'architecture',
        agent_name: '系统架构师',
      },
      {
        id: 'canvas_node_3',
        agent_id: 'agent_engineer',
        skill_name: 'agent_engineering',
        output_artifact: 'agent_app',
        agent_name: 'Agent 工程师',
      },
    ];
    // 同阶段取 max：PM 15.7k（skill）+ Arch 13.5k，不含未跑的 AE
    expect(sumStageTokenObs(team, obs.byStage)).toBe(15755 + 13582);
    const line = formatRunTokenLine(obs, team);
    expect(line).toContain('29k tok');
    expect(line).not.toContain('95k');
    expect(lookupStageTokens(team[0], obs.byStage)?.tokens).toBe(15755);
  });

  it('empty state shows 暂无计量', () => {
    expect(formatRunTokenLine(extractRunTokenObs({}))).toContain('暂无计量');
  });
});

describe('formatExecutingHeadline', () => {
  it('shows agent label instead of generic Pipeline', () => {
    expect(
      formatExecutingHeadline(
        stages,
        { status: 'running', stage: 'architecture' },
        0,
        10,
      ),
    ).toBe('架构师 执行中... 10s');
  });
});

describe('buildRunObsSnapshot stage resolve', () => {
  it('prefers _hitl_stage_id over _current_stage_idx', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'paused', _hitl_stage_id: 's3', _current_stage_idx: 0 },
      stages,
      null,
    );
    expect(snap.stageId).toBe('s3');
    expect(snap.stageLabel).toBe('测试');
    expect(snap.canResume).toBe(true);
  });

  it('on failed falls back to hop by_failed_stage top key', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'failed', _current_stage_idx: -1 },
      stages,
      {
        hops: {
          effective_n: 12,
          effective_success_rate: 0.25,
          by_failed_stage: { code: 5, architecture: 1 },
        },
      },
    );
    expect(snap.stageId).toBe('s2');
    expect(snap.stageLabel).toBe('程序员');
    expect(snap.hopLine).toContain('N=12');
    expect(snap.hopLine).toContain('code×5');
    expect(snap.canResume).toBe(true);
  });

  it('incomplete surfaces state.error and enables resume (not preferRegenerate)', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'incomplete',
        _current_stage_idx: 1,
        error: 'Model error: No model available for sys_llm_generate',
        _progress: { stage: 'code_generation', status: 'running' },
        code: { raw_output: 'Model error: No model available for sys_llm_generate' },
      },
      stages,
      null,
    );
    expect(snap.stageId).toBe('s2');
    expect(snap.stageLabel).toBe('程序员');
    expect(snap.whyStuck).toContain('No model available');
    expect(snap.canResume).toBe(true);
    expect(snap.preferRegenerate).toBe(false);
  });

  it('fake done + contract blocking → incomplete semantics; contractDefect, not preferRegenerate', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'done',
        _current_stage_idx: 2,
        error: 'agent_app contract blocking: bom_product_mismatch:task_status_aggregation',
        _progress: { stage: 'agent_engineering', status: 'failed', backend: 'quality_gate' },
        agent_app: { raw_output: '## FILE: x' },
      },
      [
        { id: 's1', agent_name: '产品经理', agent_id: 'pm', output_artifact: 'prd' },
        { id: 's2', agent_name: '架构师', agent_id: 'arch', output_artifact: 'architecture' },
        { id: 's3', agent_name: 'Agent 工程师', agent_id: 'ae', output_artifact: 'agent_app' },
      ],
      null,
    );
    expect(snap.stageId).toBe('s3');
    expect(snap.canResume).toBe(true);
    expect(snap.contractDefect).toBe(true);
    expect(snap.preferRegenerate).toBe(false);
    expect(snap.whyStuck).toMatch(/bom_product_mismatch|contract blocking/i);
  });

  it('prefers handoff.next for whyStuck and preferRegenerate', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'failed',
        _current_stage_idx: 1,
        _handoff: {
          code: { next: '补齐 API 鉴权', known_issues: ['缺 JWT'] },
        },
      },
      stages,
      { next_actions: ['忽略我'], summary: 'summary' },
    );
    expect(snap.whyStuck).toBe('补齐 API 鉴权');
    expect(snap.preferRegenerate).toBe(true);
  });

  it('failed + model timeout → preferRegenerate (not resume-as-primary)', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'failed',
        _current_stage_idx: 1,
        error: 'Model error: operation timed out after 180.0s',
      },
      stages,
      null,
    );
    expect(snap.whyStuck).toContain('timed out');
    expect(snap.canResume).toBe(true);
    expect(snap.preferRegenerate).toBe(true);
    expect(snap.contractDefect).toBe(false);
  });

  it('uses multi_agent_upgrade.fix_hint only when phase is done', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'done',
        _current_stage_idx: 2,
        // 真 done：须带 approved 测报，否则归一成 incomplete
        test_report: { recommendation: 'APPROVED' },
      },
      stages,
      {
        multi_agent_upgrade: {
          fix_hint: '五条 AND 通过 0/5；先补 orthogonal_subtasks',
          next_actions: ['列子任务'],
        },
      },
    );
    expect(snap.whyStuck).toContain('orthogonal_subtasks');
    expect(snap.canResume).toBe(false);
  });

  it('done without handoff.next does not look stuck on 尚无交接', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'done',
        _current_stage_idx: 2,
        test_report: { recommendation: 'APPROVED' },
      },
      stages,
      null,
    );
    expect(snap.whyStuck).toMatch(/流水线已跑完/);
    expect(snap.whyStuck).not.toMatch(/尚无交接/);
    expect(snap.canResume).toBe(false);
  });

  it('paused HITL must not use N≥20 upgrade hint as whyStuck', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'paused', _hitl_stage_id: 's3', _current_stage_idx: 2 },
      stages,
      {
        hops: { effective_n: 0 },
        multi_agent_upgrade: {
          fix_hint: '继续有效 hop 至 N≥20、成功率≥0.8，且每次失败带 failed_stage',
        },
        next_actions: ['继续有效 hop 至 N≥20'],
      },
    );
    expect(snap.stageLabel).toBe('测试');
    expect(snap.whyStuck).toContain('审批通过');
    expect(snap.whyStuck).toContain('测试');
    expect(snap.whyStuck).not.toContain('测试经理');
    expect(snap.whyStuck).not.toMatch(/N≥20|0\.8/);
    expect(snap.hopLine).toContain('尚无 hop');
    expect(snap.canResume).toBe(true);
  });

  it('architect HITL names the architect stage, not test manager', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'paused', _hitl_stage_id: 's1', _current_stage_idx: 0 },
      stages,
      null,
    );
    expect(snap.stageLabel).toBe('架构师');
    expect(snap.whyStuck).toBe(formatHitlWaitingHint('架构师'));
    expect(snap.whyStuck).not.toMatch(/测试经理|测真/);
    expect(formatHitlBannerHint('系统架构师')).toContain('系统架构师');
    expect(formatHitlBannerHint('系统架构师')).not.toMatch(/测真/);
  });

  it('failed prefers test_executor_timeout over promotion N≥20 next_actions', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'failed',
        _current_stage_idx: 2,
        test_report: { raw_output: 'test_executor_timeout', elapsed_sec: 90 },
      },
      stages,
      {
        next_actions: ['继续有效 hop 至 N≥20，成功率≥0.8，且每次失败带 failed_stage'],
      },
    );
    expect(snap.stageLabel).toBe('测试');
    expect(snap.whyStuck).toBe('test_executor_timeout');
    expect(snap.whyStuck).not.toMatch(/N≥20|0\.8/);
    expect(snap.canResume).toBe(true);
  });

  it('cancelled disables canResume (rebuild-only) and rebuild-oriented whyStuck', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'cancelled', _current_stage_idx: 2 },
      stages,
      null,
    );
    expect(snap.stageLabel).toBe('测试');
    expect(snap.canResume).toBe(false);
    expect(snap.preferRegenerate).toBe(false);
    expect(snap.whyStuck).toMatch(/已取消|重新构建/);
  });
});

describe('resolveRunObsActions', () => {
  const baseObs: RunObsSnapshot = {
    stageLabel: 'Agent 工程师',
    stageId: 'ae',
    whyStuck: 'Model error: timed out',
    hopLine: '',
    canResume: true,
    preferRegenerate: true,
    contractDefect: false,
  };

  it('HITL: no primary; rebuild only in 其他选项', () => {
    const p = resolveRunObsActions({
      phase: 'paused',
      runObs: baseObs,
      primaryOwner: 'pipeline',
      budgetFused: false,
    });
    expect(p.mode).toBe('hitl');
    expect(p.primary).toBeNull();
    expect(p.rebuildInOther).toBe(true);
    expect(p.altResume).toBe(false);
  });

  it('budget fuse: not HITL tip; primary=resume (raise budget)', () => {
    const p = resolveRunObsActions({
      phase: 'paused',
      runObs: { ...baseObs, preferRegenerate: false },
      primaryOwner: 'pipeline',
      budgetFused: true,
    });
    expect(p.mode).toBe('pipeline');
    expect(p.primary).toBe('resume');
    expect(p.altRegenerate).toBe(true);
    expect(p.rebuildInOther).toBe(true);
  });

  it('failed+preferRegenerate: primary regenerate; rebuild in other (not twin primary)', () => {
    const p = resolveRunObsActions({
      phase: 'failed',
      runObs: baseObs,
      primaryOwner: 'pipeline',
    });
    expect(p.primary).toBe('regenerate');
    expect(p.altResume).toBe(true);
    expect(p.rebuildInOther).toBe(true);
  });

  it('contractDefect: single rebuild primary, no duplicate in other', () => {
    const p = resolveRunObsActions({
      phase: 'incomplete',
      runObs: { ...baseObs, preferRegenerate: false, contractDefect: true },
      primaryOwner: 'pipeline',
    });
    expect(p.primary).toBe('rebuild');
    expect(p.rebuildInOther).toBe(false);
    expect(p.altResume).toBe(false);
    expect(p.altRegenerate).toBe(false);
  });

  it('report owner: redirect copy + rebuild secondary', () => {
    const p = resolveRunObsActions({
      phase: 'incomplete',
      runObs: { ...baseObs, stageId: 'qa', preferRegenerate: false },
      primaryOwner: 'report',
    });
    expect(p.mode).toBe('report_redirect');
    expect(p.primary).toBe('rebuild');
  });

  it('cancelled: rebuild only', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'cancelled', _current_stage_idx: 1 },
      stages,
      null,
    );
    const p = resolveRunObsActions({
      phase: 'cancelled',
      runObs: snap,
      primaryOwner: 'pipeline',
    });
    expect(p.primary).toBe('rebuild');
    expect(p.rebuildInOther).toBe(false);
  });
});

describe('formatCardStuckHint', () => {
  it('prefixes stageLabel and truncates', () => {
    const snap = buildRunObsSnapshot(
      {
        phase: 'failed',
        _current_stage_idx: 1,
        _handoff: {
          code: {
            next: '补齐一段很长很长很长很长很长很长很长很长很长很长很长的鉴权与错误处理说明以便截断展示',
          },
        },
      },
      stages,
      null,
    );
    const hint = formatCardStuckHint(snap, 40);
    expect(hint.startsWith('程序员:')).toBe(true);
    expect(hint.endsWith('…')).toBe(true);
    expect(hint.length).toBeLessThanOrEqual(40);
  });
});
