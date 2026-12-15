import { beforeEach, describe, expect, it } from 'vitest';
import {
  emptyReviewLensState,
  formatReviewLensesSummary,
  loadReviewLensState,
  saveReviewLensState,
} from './fdeReviewLenses';

describe('fdeReviewLenses', () => {
  const mem = new Map<string, string>();

  beforeEach(() => {
    mem.clear();
    (globalThis as any).localStorage = {
      getItem: (k: string) => mem.get(k) ?? null,
      setItem: (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: (k: string) => {
        mem.delete(k);
      },
    };
  });

  it('summary: all open', () => {
    expect(formatReviewLensesSummary(emptyReviewLensState())).toMatch(/四轮评审未齐/);
    expect(formatReviewLensesSummary(emptyReviewLensState())).toMatch(/业务/);
  });

  it('summary: all done', () => {
    const s = { business: true, product: true, tech: true, delivery: true };
    expect(formatReviewLensesSummary(s)).toBe('四轮评审已齐（业务/产品/技术/交付）');
  });

  it('persists per namespace', () => {
    const ns = 'cust-a';
    saveReviewLensState(ns, { ...emptyReviewLensState(), business: true, delivery: true });
    const loaded = loadReviewLensState(ns);
    expect(loaded.business).toBe(true);
    expect(loaded.delivery).toBe(true);
    expect(loaded.product).toBe(false);
    expect(formatReviewLensesSummary(loaded)).toMatch(/未齐 2/);
  });
});
