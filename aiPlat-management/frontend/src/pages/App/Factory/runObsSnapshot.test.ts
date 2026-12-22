import { describe, expect, it } from 'vitest';
import {
  buildRunObsSnapshot,
  extractRunTokenObs,
  formatCardStuckHint,
  formatExecutingHeadline,
  formatHitlBannerHint,
  formatHitlWaitingHint,
  formatRunTokenLine,
  formatStageTokenHint,
  formatTokenCount,
  isHitlWaitPhase,
  isStoppedPhase,
  lookupStageTokens,
  matchStageByKey,
  normalizeFactoryListPhase,
  resolveExecutingStage,
  type StageLite,
} from './runObsSnapshot';

const stages: StageLite[] = [
  { id: 's1', agent_id: 'architect', agent_name: '架构师', output_artifact: 'architecture', skill_name: 'architecture_design' },
  { id: 's2', agent_id: 'coder', agent_name: '程序员', output_artifact: 'code', skill_name: 'code_generation' },
  { id: 's3', agent_id: 'qa', agent_name: '测试', output_artifact: 'test_report', skill_name: 'test_executor' },
];

describe('isHitlWaitPhase', () => {
  it('matches paused / awaiting_approval / *approval*', () => {
    expect(isHitlWaitPhase('paused')).toBe(true);
    expect(isHitlWaitPhase('awaiting_approval')).toBe(true);
    expect(isHitlWaitPhase('awaiting_human_approval')).toBe(true);
    expect(isHitlWaitPhase('failed')).toBe(false);
    expect(isHitlWaitPhase(null)).toBe(false);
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

  it('uses multi_agent_upgrade.fix_hint only when phase is done', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'done', _current_stage_idx: 2 },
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

  it('cancelled keeps canResume and rebuild-oriented whyStuck', () => {
    const snap = buildRunObsSnapshot(
      { phase: 'cancelled', _current_stage_idx: 2 },
      stages,
      null,
    );
    expect(snap.stageLabel).toBe('测试');
    expect(snap.canResume).toBe(true);
    expect(snap.whyStuck).toMatch(/已取消|重新构建/);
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
