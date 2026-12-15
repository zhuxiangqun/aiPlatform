/**
 * 客户场景 Eval 草稿 — 绑 namespace+步骤；本机 localStorage。
 * 「什么叫变好」先写清楚，再谈交 Agent / Evolve。
 */

export type ScenarioEvalDraft = {
  /** 机判/验收用例，每行一条 */
  casesText: string;
  /** 指标与阈值，短句 */
  metricsText: string;
  /** 可接受边界 / 不可回归项 */
  boundsText: string;
  updatedAt?: string;
};

const STORAGE_PREFIX = 'aiplat.fde.scenario_eval.v1:';

export function emptyScenarioEvalDraft(): ScenarioEvalDraft {
  return { casesText: '', metricsText: '', boundsText: '' };
}

function storageKey(ns: string, stepKey: string): string {
  return `${STORAGE_PREFIX}${ns.trim()}::${String(stepKey || 'global').trim()}`;
}

/** 读取某客户某步（或 global）的 Eval 草稿。 */
export function loadScenarioEvalDraft(ns: string, stepKey = 'global'): ScenarioEvalDraft {
  const base = emptyScenarioEvalDraft();
  if (!ns || typeof localStorage === 'undefined') return base;
  try {
    const raw = localStorage.getItem(storageKey(ns, stepKey));
    if (!raw) return base;
    const parsed = JSON.parse(raw) as Partial<ScenarioEvalDraft>;
    return {
      casesText: String(parsed.casesText || '').slice(0, 2000),
      metricsText: String(parsed.metricsText || '').slice(0, 500),
      boundsText: String(parsed.boundsText || '').slice(0, 500),
      updatedAt: parsed.updatedAt ? String(parsed.updatedAt) : undefined,
    };
  } catch {
    return base;
  }
}

/** 持久化 Eval 草稿。 */
export function saveScenarioEvalDraft(
  ns: string,
  stepKey: string,
  draft: ScenarioEvalDraft,
): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  try {
    const out: ScenarioEvalDraft = {
      casesText: String(draft.casesText || '').slice(0, 2000),
      metricsText: String(draft.metricsText || '').slice(0, 500),
      boundsText: String(draft.boundsText || '').slice(0, 500),
      updatedAt: new Date().toISOString(),
    };
    localStorage.setItem(storageKey(ns, stepKey), JSON.stringify(out));
    return true;
  } catch {
    return false;
  }
}

export function scenarioEvalHasContent(draft: ScenarioEvalDraft | null | undefined): boolean {
  if (!draft) return false;
  return Boolean(
    draft.casesText.trim() || draft.metricsText.trim() || draft.boundsText.trim(),
  );
}

/** pageData 短摘要（≤100 字）；无内容则诚实未见。 */
export function formatScenarioEvalBrief(
  draft: ScenarioEvalDraft | null | undefined,
  stepLabel?: string,
): string {
  if (!scenarioEvalHasContent(draft)) {
    return stepLabel
      ? `未见场景 Eval（${stepLabel}）`
      : '未见场景 Eval（无用例/指标/边界）';
  }
  const nCases = String(draft!.casesText || '')
    .split(/\n/)
    .map((l) => l.trim())
    .filter(Boolean).length;
  const hasM = Boolean(draft!.metricsText.trim());
  const hasB = Boolean(draft!.boundsText.trim());
  const parts = [`用例${nCases}条`];
  if (hasM) parts.push('有指标');
  if (hasB) parts.push('有边界');
  return `场景 Eval：${parts.join('·')}`.slice(0, 100);
}
