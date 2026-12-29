/**
 * 工厂 HITL 预审卡展示纯函数（便于单测，避免 L1 文案/驳回钮误导）。
 */

export type PrereviewChoice = string | undefined;

/** L1 skipped reason → 人可读一行（区分「未配置」与「服务未就绪」）。 */
export function formatL1SkippedMessage(
  reason?: string,
  note?: string,
): string {
  const r = String(reason || '').toLowerCase();
  const n = String(note || '').trim();
  if (r === 'skip_l1') {
    return 'L1 Ollaya：补算中（刷新后可见；或尚未写完 sidecar）';
  }
  if (r === 'judge_off') {
    return 'L1 Ollaya：已关闭（AIPLAT_FACTORY_PREREVIEW_JUDGE=off）';
  }
  // 为什么：endpoint_down 含 endpoint 子串，不得误报成「未配置」
  if (
    r === 'endpoint_empty'
    || r === 'ollaya_endpoint_unconfigured'
    || r === 'unconfigured'
  ) {
    return 'L1 Ollaya：未配置 endpoint（decision_shadow.yaml / AIPLAT_DECISION_SHADOW_ENDPOINT）';
  }
  if (
    r === 'endpoint_down'
    || r.includes('endpoint_down')
    || (r.includes('down') && r.includes('endpoint'))
  ) {
    return `L1 Ollaya：服务未就绪（${n || 'endpoint_down'}；请启动 Ollaya 后刷新）`;
  }
  if (r.includes('timeout')) {
    return `L1 Ollaya：超时 — ${n || r}（刷新可重试）`;
  }
  if (r === 'error' || r.includes('drop')) {
    return `L1 Ollaya：瞬时失败 — ${n || r}（刷新可重试）`;
  }
  return `L1 Ollaya：暂无结果 — ${n || reason || 'skipped'}`;
}

/** 是否展示「可核对缺口」框（排除定性兜底 / state 缺失诊断）。 */
export function filterConcreteGapPoints(gaps?: string[]): string[] {
  if (!Array.isArray(gaps) || gaps.length === 0) return [];
  return gaps.filter((g) => {
    const s = String(g || '');
    if (!s.trim()) return false;
    if (s.includes('structured check found no')) return false;
    if (s.includes('missing or empty in state')) return false;
    return true;
  });
}

/** 「同意预审建议并驳回」仅在确有驳回/修订建议时出现。 */
export function shouldShowAdoptReject(opts: {
  hitlActions?: boolean;
  feedbackBlob?: string;
  weakL1?: boolean;
  l1Status?: string;
  l1Choice?: PrereviewChoice;
  recommendation?: PrereviewChoice;
}): boolean {
  if (!opts.hitlActions || !opts.feedbackBlob || opts.weakL1) return false;
  const l1 = String(opts.l1Choice || '').trim().toLowerCase();
  const rec = String(opts.recommendation || '').trim().toLowerCase();
  const l1Ok = String(opts.l1Status || '').trim().toLowerCase() === 'ok';
  const l1Reject = l1Ok && (l1 === 'revise' || l1 === 'reject');
  const recReject = rec === 'revise' || rec === 'reject';
  return l1Reject || recReject;
}
