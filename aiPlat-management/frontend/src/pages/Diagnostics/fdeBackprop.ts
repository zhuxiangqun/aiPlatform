/**
 * 现场回灌（Delta→产品）：Context / Tool / 何时停人 / 可进生产 — 本机草稿。
 */

export type BackpropDraft = {
  contextNeeded: string;
  toolsUsed: string;
  stopForHuman: string;
  prodReadyWhen: string;
  updatedAt?: string;
};

const STORAGE_PREFIX = 'aiplat.fde.backprop.v1:';

export function emptyBackpropDraft(): BackpropDraft {
  return {
    contextNeeded: '',
    toolsUsed: '',
    stopForHuman: '',
    prodReadyWhen: '',
  };
}

function storageKey(ns: string): string {
  return `${STORAGE_PREFIX}${ns.trim()}`;
}

export function loadBackpropDraft(ns: string): BackpropDraft {
  const base = emptyBackpropDraft();
  if (!ns || typeof localStorage === 'undefined') return base;
  try {
    const raw = localStorage.getItem(storageKey(ns));
    if (!raw) return base;
    const p = JSON.parse(raw) as Partial<BackpropDraft>;
    return {
      contextNeeded: String(p.contextNeeded || '').slice(0, 800),
      toolsUsed: String(p.toolsUsed || '').slice(0, 800),
      stopForHuman: String(p.stopForHuman || '').slice(0, 800),
      prodReadyWhen: String(p.prodReadyWhen || '').slice(0, 800),
      updatedAt: p.updatedAt ? String(p.updatedAt) : undefined,
    };
  } catch {
    return base;
  }
}

export function saveBackpropDraft(ns: string, draft: BackpropDraft): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  try {
    const out: BackpropDraft = {
      contextNeeded: String(draft.contextNeeded || '').slice(0, 800),
      toolsUsed: String(draft.toolsUsed || '').slice(0, 800),
      stopForHuman: String(draft.stopForHuman || '').slice(0, 800),
      prodReadyWhen: String(draft.prodReadyWhen || '').slice(0, 800),
      updatedAt: new Date().toISOString(),
    };
    localStorage.setItem(storageKey(ns), JSON.stringify(out));
    return true;
  } catch {
    return false;
  }
}

export function backpropHasContent(d: BackpropDraft | null | undefined): boolean {
  if (!d) return false;
  return Boolean(
    d.contextNeeded.trim() ||
      d.toolsUsed.trim() ||
      d.stopForHuman.trim() ||
      d.prodReadyWhen.trim(),
  );
}

/** pageData ≤100 字。 */
export function formatBackpropBrief(d: BackpropDraft | null | undefined): string {
  if (!backpropHasContent(d)) return '未见现场回灌草稿（Context/Tool/停人/可进生产）';
  const bits = [
    d!.contextNeeded.trim() ? '有Context' : '',
    d!.toolsUsed.trim() ? '有Tool' : '',
    d!.stopForHuman.trim() ? '有停人' : '',
    d!.prodReadyWhen.trim() ? '有进产条件' : '',
  ].filter(Boolean);
  return `现场回灌：${bits.join('·')}`.slice(0, 100);
}

export type EvolveQuadFromBackprop = {
  optimizeWhat: string;
  goal: string;
  verifyHow: string;
  changeBounds: string;
};

/**
 * 现场回灌 → Evolve 四元组建议（人审后再入队；不自动提交）。
 *
 * Args:
 *   d: 回灌草稿
 */
export function suggestEvolveFromBackprop(
  d: BackpropDraft | null | undefined,
): EvolveQuadFromBackprop | null {
  if (!backpropHasContent(d)) return null;
  const ctx = (d!.contextNeeded || '').trim();
  const tools = (d!.toolsUsed || '').trim();
  const stop = (d!.stopForHuman || '').trim();
  const ready = (d!.prodReadyWhen || '').trim();
  const optimizeWhat = [ctx, tools].filter(Boolean).join(' · ').slice(0, 200);
  return {
    optimizeWhat: optimizeWhat || '（回灌未写 Context/Tool）',
    goal: (ready || '对照现场进产条件收口').slice(0, 200),
    verifyHow: (ready
      ? `场景Eval + 进产条件：${ready}`
      : '场景Eval用例全过；对照回灌进产条件'
    ).slice(0, 200),
    changeBounds: (stop
      ? `遇「${stop}」必须停人；禁无签收改生产主路径`
      : '禁无签收/无Eval改生产主路径；旁路不替代 CRM/ERP'
    ).slice(0, 200),
  };
}
