import { beforeEach, describe, expect, it } from 'vitest';
import {
  emptyBackpropDraft,
  formatBackpropBrief,
  loadBackpropDraft,
  saveBackpropDraft,
  suggestEvolveFromBackprop,
} from './fdeBackprop';

describe('fdeBackprop', () => {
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
    expect(formatBackpropBrief(emptyBackpropDraft())).toMatch(/未见现场回灌/);
  });

  it('persists', () => {
    saveBackpropDraft('ns', {
      ...emptyBackpropDraft(),
      contextNeeded: '产线排程对象',
      stopForHuman: '缺货超阈值',
    });
    const d = loadBackpropDraft('ns');
    expect(formatBackpropBrief(d)).toMatch(/有Context/);
    expect(formatBackpropBrief(d)).toMatch(/有停人/);
  });

  it('suggests evolve quad from backprop', () => {
    expect(suggestEvolveFromBackprop(emptyBackpropDraft())).toBeNull();
    const sug = suggestEvolveFromBackprop({
      contextNeeded: '排程对象',
      toolsUsed: 'lookup_inventory',
      stopForHuman: '缺货超阈值',
      prodReadyWhen: 'Eval绿+签收席认领',
    });
    expect(sug?.optimizeWhat).toMatch(/排程对象/);
    expect(sug?.goal).toMatch(/Eval绿/);
    expect(sug?.changeBounds).toMatch(/缺货超阈值/);
  });
});
