/**
 * Gate0 / 计划旁四轮评审清单（业务/产品/技术/交付）— 非主流程阶段。
 * 勾选落本机 localStorage；上报 pageData 供顾问念「四轮未齐/已齐」。
 */
import lensesJson from './fdeReviewLenses.json';

export type ReviewLensId = 'business' | 'product' | 'tech' | 'delivery';

export type ReviewLensDef = {
  id: ReviewLensId;
  label: string;
  prompt: string;
};

export type ReviewLensState = Record<ReviewLensId, boolean>;

const STORAGE_PREFIX = 'aiplat.fde.review_lenses.v1:';

const DEFS: ReviewLensDef[] = (lensesJson.lenses || []).map((l) => ({
  id: l.id as ReviewLensId,
  label: String(l.label || ''),
  prompt: String(l.prompt || ''),
}));

export function reviewLensDefs(): ReviewLensDef[] {
  return DEFS.slice();
}

export function emptyReviewLensState(): ReviewLensState {
  return { business: false, product: false, tech: false, delivery: false };
}

function storageKey(ns: string): string {
  return `${STORAGE_PREFIX}${ns.trim()}`;
}

/** 读取客户 ns 下四轮勾选；坏数据则空。 */
export function loadReviewLensState(ns: string): ReviewLensState {
  const base = emptyReviewLensState();
  if (!ns || typeof localStorage === 'undefined') return base;
  try {
    const raw = localStorage.getItem(storageKey(ns));
    if (!raw) return base;
    const parsed = JSON.parse(raw) as Partial<ReviewLensState>;
    for (const d of DEFS) {
      if (typeof parsed[d.id] === 'boolean') base[d.id] = parsed[d.id]!;
    }
    return base;
  } catch {
    return base;
  }
}

/** 持久化四轮勾选。 */
export function saveReviewLensState(ns: string, state: ReviewLensState): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  try {
    localStorage.setItem(storageKey(ns), JSON.stringify(state));
    return true;
  } catch {
    return false;
  }
}

/** pageData 短摘要：四轮已齐 / 未齐 N 项（≤80 字）。 */
export function formatReviewLensesSummary(state: ReviewLensState): string {
  const defs = reviewLensDefs();
  const done = defs.filter((d) => state[d.id]);
  const open = defs.filter((d) => !state[d.id]);
  if (open.length === 0) return '四轮评审已齐（业务/产品/技术/交付）';
  if (done.length === 0) return '四轮评审未齐：业务、产品、技术、交付均未勾';
  const openLabels = open.map((d) => d.label).join('、');
  return `四轮评审未齐 ${open.length} 项：缺${openLabels}`.slice(0, 80);
}
