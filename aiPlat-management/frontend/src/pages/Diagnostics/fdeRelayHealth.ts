/**
 * 三道接力健康：拼组 + 四轮 + 过关/采用 合成一句（软警示，不硬拦）。
 */

export type RelayHealthInput = {
  squadSummary?: string;
  lensesSummary?: string;
  /** 当前焦点过关句；空且有计划焦点时视为断在过关 */
  passWhen?: string | null;
  hasPlanFocus?: boolean;
  adoptionBrief?: string;
};

/**
 * 合成「接力完整 / 断在X」一句（≤100 字）。
 *
 * Args:
 *   input: 拼组/四轮/过关/采用摘要
 */
export function formatRelayHealth(input: RelayHealthInput): string {
  const breaks: string[] = [];
  const squad = String(input.squadSummary || '');
  if (squad.includes('未齐') || squad.includes('缺')) breaks.push('拼组');
  const lenses = String(input.lensesSummary || '');
  if (lenses.includes('未齐') || lenses.includes('缺')) breaks.push('四轮');
  if (input.hasPlanFocus && !String(input.passWhen || '').trim()) breaks.push('过关标准');
  const adopt = String(input.adoptionBrief || '');
  if (adopt.includes('未见采用') || adopt.includes('未见')) breaks.push('采用');
  if (breaks.length === 0) {
    if (!squad && !lenses) return '接力健康：未见拼组/四轮实况（先认领或勾四轮）';
    return '接力完整（拼组·四轮·过关·采用可见）';
  }
  return `接力断在：${breaks.join('、')}`.slice(0, 100);
}

/** 采用摘要是否有真证据（非「未见」）。 */
export function hasAdoptionEvidence(brief?: string | null): boolean {
  const s = String(brief || '').trim();
  if (!s) return false;
  return !s.includes('未见采用') && s.includes('采用信号');
}

/**
 * 签收/演进段：未见采用 → 禁宣称「别人开始依赖 / 已上线」。
 *
 * Args:
 *   brief: formatAdoptionBrief 结果
 *   atDeliveryEnd: 是否在⑦⑧或签收/演进工位
 */
export function formatAdoptionGoLiveGate(
  brief: string | null | undefined,
  atDeliveryEnd: boolean,
): string {
  if (!atDeliveryEnd) return '';
  if (hasAdoptionEvidence(brief)) {
    return `采用过关：${String(brief).slice(0, 80)}`.slice(0, 100);
  }
  const why = String(brief || '未见采用证据').slice(0, 40);
  return `禁宣称已上线/别人在用：${why}`.slice(0, 100);
}

/**
 * ⑧ 使用信号 → 采用短摘要（禁止无证据假绿）。
 *
 * Args:
 *   opts.domainId: 当前域
 *   opts.usage: Evolution 使用信号对象（或 null）
 */
export function formatAdoptionBrief(opts: {
  domainId?: string | null;
  usage?: {
    status?: string;
    dau_today?: number;
    calls_today?: number;
    success_rate_today?: number | null;
    active_days_30d?: number;
    baseline_recorded?: boolean;
  } | null;
}): string {
  if (!opts.domainId) return '未见采用证据（未选业务域）';
  const us = opts.usage;
  if (!us || us.status === 'unavailable') return '未见采用证据（使用信号不可用）';
  const dau = Number(us.dau_today || 0);
  const calls = Number(us.calls_today || 0);
  const active = Number(us.active_days_30d || 0);
  const baseline = Boolean(us.baseline_recorded);
  if (dau <= 0 && calls <= 0 && active <= 0 && !baseline) {
    return '未见采用证据（无日活/调用/基线）';
  }
  const rate = us.success_rate_today;
  const ratePct = rate == null ? '—' : `${(Number(rate) * 100).toFixed(0)}%`;
  return `采用信号：日活${dau} · 调用${calls} · 成功率${ratePct} · 活跃${active}/30`.slice(
    0,
    100,
  );
}
