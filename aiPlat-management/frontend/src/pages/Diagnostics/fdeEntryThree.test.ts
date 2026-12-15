import { beforeEach, describe, expect, it } from 'vitest';
import {
  agentWithoutEntryThreeWarning,
  emptyEntryThreeDraft,
  entryThreeComplete,
  formatEntryThreeBrief,
  loadEntryThreeDraft,
  saveEntryThreeDraft,
} from './fdeEntryThree';

describe('fdeEntryThree', () => {
  const mem = new Map<string, string>();
  beforeEach(() => {
    mem.clear();
    (globalThis as any).localStorage = {
      getItem: (k: string) => mem.get(k) ?? null,
      setItem: (k: string, v: string) => mem.set(k, v),
      removeItem: (k: string) => mem.delete(k),
    };
  });

  it('empty brief honest', () => {
    expect(formatEntryThreeBrief(emptyEntryThreeDraft())).toMatch(/未见进场三问/);
    expect(entryThreeComplete(emptyEntryThreeDraft())).toBe(false);
  });

  it('persists and completes', () => {
    saveEntryThreeDraft('ns', {
      mayKnow: '仅排程与库存对象',
      whatCorrect: '主路径 10 单全过',
      mayErrTo: '不得改主账；缺货须停人',
    });
    const d = loadEntryThreeDraft('ns');
    expect(entryThreeComplete(d)).toBe(true);
    expect(formatEntryThreeBrief(d)).toMatch(/已齐/);
  });

  it('warns agent without three', () => {
    expect(agentWithoutEntryThreeWarning(true, emptyEntryThreeDraft())).toMatch(/进场三问未齐/);
    expect(
      agentWithoutEntryThreeWarning(true, {
        mayKnow: 'a',
        whatCorrect: 'b',
        mayErrTo: 'c',
      }),
    ).toBe('');
    expect(agentWithoutEntryThreeWarning(false, emptyEntryThreeDraft())).toBe('');
  });
});
