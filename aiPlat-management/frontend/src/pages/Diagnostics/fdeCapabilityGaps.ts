/**
 * FDE 三道能力缺口（翻译/交付/接线）— 叠在①–⑧上，非新阶段。
 */
import gapsJson from './fdeCapabilityGaps.json';

export type CapabilityGapId = 'translation' | 'delivery' | 'wiring';

export type CapabilityGapDef = {
  id: CapabilityGapId;
  label: string;
  one_liner: string;
  stepKeys: string[];
  planPhaseIds: string[];
};

const DEFS: CapabilityGapDef[] = (gapsJson.gaps || []).map((g) => ({
  id: g.id as CapabilityGapId,
  label: String(g.label || ''),
  one_liner: String(g.one_liner || ''),
  stepKeys: Array.isArray(g.stepKeys) ? g.stepKeys.map(String) : [],
  planPhaseIds: Array.isArray(g.planPhaseIds) ? g.planPhaseIds.map(String) : [],
}));

const BY_ID = Object.fromEntries(DEFS.map((d) => [d.id, d])) as Record<
  CapabilityGapId,
  CapabilityGapDef
>;

export function capabilityGapDefs(): CapabilityGapDef[] {
  return DEFS.slice();
}

export function capabilityRelayNote(): string {
  return String(gapsJson.relay_note || '').trim();
}

/** 按 FDE 页签取主缺口；未知页签返回 null。 */
export function gapForTab(tab: string | null | undefined): CapabilityGapDef | null {
  const key = String(tab || '').trim();
  if (!key) return null;
  return DEFS.find((d) => d.stepKeys.includes(key)) || null;
}

/** 按交付计划 phase id 取主缺口。 */
export function gapForPlanPhase(phaseId: string | null | undefined): CapabilityGapDef | null {
  const id = String(phaseId || '').trim();
  if (!id) return null;
  return DEFS.find((d) => d.planPhaseIds.includes(id)) || null;
}

/**
 * 当前主缺口短摘要（pageData / 画面一行）。
 * 计划驾驶舱优先用 focusPhase；否则用 activeTab。
 */
export function formatActiveGapSummary(opts: {
  tab?: string | null;
  planPhaseId?: string | null;
  preferPlanPhase?: boolean;
}): string {
  const prefer = opts.preferPlanPhase !== false;
  const gap =
    (prefer ? gapForPlanPhase(opts.planPhaseId) : null) ||
    gapForTab(opts.tab) ||
    (!prefer ? gapForPlanPhase(opts.planPhaseId) : null);
  if (!gap) return '';
  return `本步主缺口：${gap.label}（${gap.one_liner}）`.slice(0, 100);
}

/** 画面徽章短标签。 */
export function formatGapBadge(gap: CapabilityGapDef | null): string {
  if (!gap) return '';
  return `本步主缺口：${gap.label}`;
}

export function gapById(id: string): CapabilityGapDef | null {
  return BY_ID[id as CapabilityGapId] || null;
}
