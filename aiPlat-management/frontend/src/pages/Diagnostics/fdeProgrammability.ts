/**
 * FDE 步骤可编程性（须人判断 / 人机接力 / 可交 Agent）— 拆活可见，非新阶段。
 */
import progJson from './fdeProgrammability.json';

export type ProgrammabilityModeId =
  | 'human_judgment'
  | 'hybrid'
  | 'agent_executable';

export type ProgrammabilityMode = {
  id: ProgrammabilityModeId;
  label: string;
  one_liner: string;
};

const MODES: ProgrammabilityMode[] = (progJson.modes || []).map((m) => ({
  id: m.id as ProgrammabilityModeId,
  label: String(m.label || ''),
  one_liner: String(m.one_liner || ''),
}));

const BY_PHASE = (progJson.byPlanPhase || {}) as Record<string, string>;
const BY_TAB = (progJson.byTab || {}) as Record<string, string>;

export function programmabilityModes(): ProgrammabilityMode[] {
  return MODES.slice();
}

export function programmabilityNote(): string {
  return String(progJson.note || '').trim();
}

function modeById(id: string | undefined): ProgrammabilityMode | null {
  if (!id) return null;
  return MODES.find((m) => m.id === id) || null;
}

/** 按计划 phase 取可编程性。 */
export function programmabilityForPlanPhase(
  phaseId: string | null | undefined,
): ProgrammabilityMode | null {
  const id = String(phaseId || '').trim();
  if (!id) return null;
  return modeById(BY_PHASE[id]);
}

/** 按 FDE 页签取可编程性。 */
export function programmabilityForTab(
  tab: string | null | undefined,
): ProgrammabilityMode | null {
  const key = String(tab || '').trim();
  if (!key) return null;
  return modeById(BY_TAB[key]);
}

/**
 * 当前步可编程性摘要（pageData ≤100 字）。
 * 计划驾驶舱优先 focusPhase。
 */
export function formatProgrammabilitySummary(opts: {
  tab?: string | null;
  planPhaseId?: string | null;
  preferPlanPhase?: boolean;
}): string {
  const prefer = opts.preferPlanPhase !== false;
  const mode =
    (prefer ? programmabilityForPlanPhase(opts.planPhaseId) : null) ||
    programmabilityForTab(opts.tab) ||
    (!prefer ? programmabilityForPlanPhase(opts.planPhaseId) : null);
  if (!mode) return '';
  return `可编程性：${mode.label}（${mode.one_liner}）`.slice(0, 100);
}

/** 画面短徽章。 */
export function formatProgrammabilityBadge(mode: ProgrammabilityMode | null): string {
  if (!mode) return '';
  return `可编程：${mode.label}`;
}

/** 可交 Agent 但无 Eval 时的软警示文案。 */
export function agentWithoutEvalWarning(
  mode: ProgrammabilityMode | null,
  hasEval: boolean,
): string {
  if (!mode || mode.id !== 'agent_executable' || hasEval) return '';
  return '本步标为可交 Agent，但未见场景 Eval（测试用例/指标）— 无刹车勿自称已自动化';
}
