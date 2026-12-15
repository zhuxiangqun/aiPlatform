/**
 * AI-Native 生产诚实门：无签收 / 无 Eval / 三层未齐 / 无旁路 / 无采用 → 禁宣称闭环。
 */

export type AiNativeHonestyInput = {
  outcomeOwnerClaimed: boolean;
  hasScenarioEval: boolean;
  ontologyLayersClosed: boolean;
  agentWithoutEval: boolean;
  /** 旁路契约摘要；空或未见「旁路」则视为缺边界 */
  legacyBoundaryBrief?: string;
  /** 采用信号摘要；未见采用则禁宣称生产闭环 */
  adoptionBrief?: string;
};

function hasLegacyBoundary(brief?: string): boolean {
  const s = String(brief || '').trim();
  return Boolean(s) && (s.includes('旁路') || s.includes('CRM') || s.includes('ERP'));
}

function hasAdoption(brief?: string): boolean {
  const s = String(brief || '').trim();
  if (!s) return false;
  return !s.includes('未见采用') && s.includes('采用信号');
}

/**
 * 合成诚实门短句（≤120 字）。可宣称闭环须签收+Eval+三层+旁路+采用，且无「可交Agent无Eval」。
 *
 * Args:
 *   input: 签收/Eval/三层/旁路/采用/警示
 */
export function formatAiNativeHonestyGate(input: AiNativeHonestyInput): string {
  const breaks: string[] = [];
  if (!input.outcomeOwnerClaimed) breaks.push('结果签收席');
  if (!input.hasScenarioEval) breaks.push('场景Eval');
  if (!input.ontologyLayersClosed) breaks.push('三层运行时');
  if (!hasLegacyBoundary(input.legacyBoundaryBrief)) breaks.push('旁路边界');
  if (!hasAdoption(input.adoptionBrief)) breaks.push('采用证据');
  if (input.agentWithoutEval) breaks.push('可交Agent却无Eval');
  if (breaks.length === 0) {
    return 'AI-Native诚实门：可讨论受控闭环（签收·Eval·三层·旁路·采用有证据；旁路不替代主系统）';
  }
  return `禁宣称AI-Native生产闭环：缺${breaks.join('、')}`.slice(0, 120);
}

export function aiNativeMayClaimClosed(input: AiNativeHonestyInput): boolean {
  return (
    input.outcomeOwnerClaimed &&
    input.hasScenarioEval &&
    input.ontologyLayersClosed &&
    hasLegacyBoundary(input.legacyBoundaryBrief) &&
    hasAdoption(input.adoptionBrief) &&
    !input.agentWithoutEval
  );
}
