import { beforeEach, describe, expect, it } from 'vitest';
import {
  emptyScenarioEvalDraft,
  formatScenarioEvalBrief,
  loadScenarioEvalDraft,
  saveScenarioEvalDraft,
  scenarioEvalHasContent,
} from './fdeScenarioEval';

describe('fdeScenarioEval', () => {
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

  it('brief honest when empty', () => {
    expect(formatScenarioEvalBrief(emptyScenarioEvalDraft())).toMatch(/未见场景 Eval/);
    expect(scenarioEvalHasContent(emptyScenarioEvalDraft())).toBe(false);
  });

  it('persists and briefs', () => {
    const d = {
      casesText: 'case1\ncase2',
      metricsText: 'P95<2s',
      boundsText: '不得降召回',
    };
    saveScenarioEvalDraft('ns1', 'fde5', d);
    const loaded = loadScenarioEvalDraft('ns1', 'fde5');
    expect(scenarioEvalHasContent(loaded)).toBe(true);
    expect(formatScenarioEvalBrief(loaded)).toMatch(/用例2/);
    expect(formatScenarioEvalBrief(loaded)).toMatch(/有指标/);
  });
});
