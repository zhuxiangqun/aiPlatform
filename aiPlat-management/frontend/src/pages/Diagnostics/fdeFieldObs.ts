/**
 * 现场观察草稿 — 坐旁边看「绕开系统」；喂翻译/接线，非代执行。
 * 本机 localStorage。
 */

export type FieldObsDraft = {
  /** 目击：谁、在哪、做什么 */
  whoWhereWhat: string;
  /** 绕开系统 / 影子流程 */
  workaround: string;
  /** 痛点 / 何时卡住 */
  painPoint: string;
  /** 可写成验收的一句（喂判断席） */
  acceptHint: string;
  updatedAt?: string;
};

const STORAGE_PREFIX = 'aiplat.fde.field_obs.v1:';

export function emptyFieldObsDraft(): FieldObsDraft {
  return {
    whoWhereWhat: '',
    workaround: '',
    painPoint: '',
    acceptHint: '',
  };
}

function storageKey(ns: string): string {
  return `${STORAGE_PREFIX}${ns.trim()}`;
}

export function loadFieldObsDraft(ns: string): FieldObsDraft {
  const base = emptyFieldObsDraft();
  if (!ns || typeof localStorage === 'undefined') return base;
  try {
    const raw = localStorage.getItem(storageKey(ns));
    if (!raw) return base;
    const p = JSON.parse(raw) as Partial<FieldObsDraft>;
    return {
      whoWhereWhat: String(p.whoWhereWhat || '').slice(0, 800),
      workaround: String(p.workaround || '').slice(0, 800),
      painPoint: String(p.painPoint || '').slice(0, 800),
      acceptHint: String(p.acceptHint || '').slice(0, 500),
      updatedAt: p.updatedAt ? String(p.updatedAt) : undefined,
    };
  } catch {
    return base;
  }
}

export function saveFieldObsDraft(ns: string, draft: FieldObsDraft): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  try {
    const out: FieldObsDraft = {
      whoWhereWhat: String(draft.whoWhereWhat || '').slice(0, 800),
      workaround: String(draft.workaround || '').slice(0, 800),
      painPoint: String(draft.painPoint || '').slice(0, 800),
      acceptHint: String(draft.acceptHint || '').slice(0, 500),
      updatedAt: new Date().toISOString(),
    };
    localStorage.setItem(storageKey(ns), JSON.stringify(out));
    return true;
  } catch {
    return false;
  }
}

export function fieldObsHasContent(d: FieldObsDraft | null | undefined): boolean {
  if (!d) return false;
  return Boolean(
    d.whoWhereWhat.trim() ||
      d.workaround.trim() ||
      d.painPoint.trim() ||
      d.acceptHint.trim(),
  );
}

/** pageData ≤100 字。 */
export function formatFieldObsBrief(d: FieldObsDraft | null | undefined): string {
  if (!fieldObsHasContent(d)) return '未见现场观察草稿（谁在哪做/绕开/痛点/验收句）';
  const bits = [
    d!.whoWhereWhat.trim() ? '有目击' : '',
    d!.workaround.trim() ? '有绕开' : '',
    d!.painPoint.trim() ? '有痛点' : '',
    d!.acceptHint.trim() ? '有验收句' : '',
  ].filter(Boolean);
  return `现场观察：${bits.join('·')}`.slice(0, 100);
}

/**
 * 翻译工位软提示：主缺口是翻译且无现场观察 → 提醒先坐旁边看。
 *
 * Args:
 *   gapId: 当前主缺口
 *   draft: 观察草稿
 */
export function translationWithoutFieldObsWarn(
  gapId: string | null | undefined,
  draft: FieldObsDraft | null | undefined,
): string {
  if (String(gapId || '') !== 'translation') return '';
  if (fieldObsHasContent(draft)) return '';
  return '本步主缺口是翻译，但未见现场观察（绕开系统/痛点目击）— 先坐旁边看再写方案';
}
