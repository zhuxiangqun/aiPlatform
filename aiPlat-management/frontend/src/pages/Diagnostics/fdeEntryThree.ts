/**
 * 进场三问草稿（正式名 EntryThree）— Palantir：有书面答案再交 Agent。
 * 允许知道什么 / 什么算正确 / 允许错到哪。本机 localStorage。
 * EntryTriad 未合入、勿当平行实现；术语见 fdeGlossary「进场三问」。
 */

export type EntryThreeDraft = {
  /** 允许知道什么（Context / 数据范围） */
  mayKnow: string;
  /** 什么结果算正确 */
  whatCorrect: string;
  /** 允许错到哪（不可越界） */
  mayErrTo: string;
  updatedAt?: string;
};

const STORAGE_PREFIX = 'aiplat.fde.entry_three.v1:';

export function emptyEntryThreeDraft(): EntryThreeDraft {
  return { mayKnow: '', whatCorrect: '', mayErrTo: '' };
}

function storageKey(ns: string): string {
  return `${STORAGE_PREFIX}${ns.trim()}`;
}

export function loadEntryThreeDraft(ns: string): EntryThreeDraft {
  const base = emptyEntryThreeDraft();
  if (!ns || typeof localStorage === 'undefined') return base;
  try {
    const raw = localStorage.getItem(storageKey(ns));
    if (!raw) return base;
    const p = JSON.parse(raw) as Partial<EntryThreeDraft>;
    return {
      mayKnow: String(p.mayKnow || '').slice(0, 800),
      whatCorrect: String(p.whatCorrect || '').slice(0, 800),
      mayErrTo: String(p.mayErrTo || '').slice(0, 800),
      updatedAt: p.updatedAt ? String(p.updatedAt) : undefined,
    };
  } catch {
    return base;
  }
}

export function saveEntryThreeDraft(ns: string, draft: EntryThreeDraft): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  try {
    const out: EntryThreeDraft = {
      mayKnow: String(draft.mayKnow || '').slice(0, 800),
      whatCorrect: String(draft.whatCorrect || '').slice(0, 800),
      mayErrTo: String(draft.mayErrTo || '').slice(0, 800),
      updatedAt: new Date().toISOString(),
    };
    localStorage.setItem(storageKey(ns), JSON.stringify(out));
    return true;
  } catch {
    return false;
  }
}

/** 三问是否都有书面答案。 */
export function entryThreeComplete(d: EntryThreeDraft | null | undefined): boolean {
  if (!d) return false;
  return Boolean(d.mayKnow.trim() && d.whatCorrect.trim() && d.mayErrTo.trim());
}

export function entryThreeHasAny(d: EntryThreeDraft | null | undefined): boolean {
  if (!d) return false;
  return Boolean(d.mayKnow.trim() || d.whatCorrect.trim() || d.mayErrTo.trim());
}

/** pageData ≤100 字。 */
export function formatEntryThreeBrief(d: EntryThreeDraft | null | undefined): string {
  if (!entryThreeHasAny(d)) return '未见进场三问书面答案（知什么/算正确/错到哪）';
  if (entryThreeComplete(d)) return '进场三问已齐（知什么·算正确·错到哪）';
  const miss: string[] = [];
  if (!d!.mayKnow.trim()) miss.push('知什么');
  if (!d!.whatCorrect.trim()) miss.push('算正确');
  if (!d!.mayErrTo.trim()) miss.push('错到哪');
  return `进场三问未齐：缺${miss.join('、')}`.slice(0, 100);
}

/**
 * 可交 Agent 但三问未齐 → 软警示。
 *
 * Args:
 *   isAgentExecutable: 本步标为可交 Agent
 *   draft: 三问草稿
 */
export function agentWithoutEntryThreeWarning(
  isAgentExecutable: boolean,
  draft: EntryThreeDraft | null | undefined,
): string {
  if (!isAgentExecutable) return '';
  if (entryThreeComplete(draft)) return '';
  return '本步标为可交 Agent，但进场三问未齐（允许知道什么/什么算正确/允许错到哪）— 有书面答案再进场';
}
