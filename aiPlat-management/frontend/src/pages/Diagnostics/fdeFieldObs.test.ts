import { beforeEach, describe, expect, it } from 'vitest';
import {
  emptyFieldObsDraft,
  formatFieldObsBrief,
  loadFieldObsDraft,
  saveFieldObsDraft,
  translationWithoutFieldObsWarn,
} from './fdeFieldObs';

describe('fdeFieldObs', () => {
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
    expect(formatFieldObsBrief(emptyFieldObsDraft())).toMatch(/未见现场观察/);
  });

  it('persists', () => {
    saveFieldObsDraft('ns', {
      ...emptyFieldObsDraft(),
      workaround: 'Excel 影子表',
      painPoint: '缺货要口头问仓管',
    });
    const d = loadFieldObsDraft('ns');
    expect(formatFieldObsBrief(d)).toMatch(/有绕开/);
    expect(formatFieldObsBrief(d)).toMatch(/有痛点/);
  });

  it('warns translation without obs', () => {
    expect(translationWithoutFieldObsWarn('translation', emptyFieldObsDraft())).toMatch(
      /现场观察/,
    );
    expect(
      translationWithoutFieldObsWarn('translation', {
        ...emptyFieldObsDraft(),
        whoWhereWhat: '仓管台',
      }),
    ).toBe('');
    expect(translationWithoutFieldObsWarn('delivery', emptyFieldObsDraft())).toBe('');
  });
});
