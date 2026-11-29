import { describe, expect, it } from 'vitest';
import { evalGlossaryPromptText } from './evalGlossary';
import { EVAL_TAB_GUIDES } from './evalTabGuides';
import { EVAL_TABS } from './evalTabs';

describe('evalTabs SSOT', () => {
  it('every nav tab has a guide with matching title', () => {
    for (const t of EVAL_TABS) {
      const g = EVAL_TAB_GUIDES[t.id];
      expect(g, `missing guide for ${t.id}`).toBeTruthy();
      expect(g.title, `title drift for ${t.id}`).toBe(t.label);
    }
  });

  it('every guide id appears in EVAL_TABS', () => {
    for (const id of Object.keys(EVAL_TAB_GUIDES)) {
      expect(
        EVAL_TABS.some((t) => t.id === id),
        `orphan guide ${id}`,
      ).toBe(true);
    }
  });

  it('glossary prompt leads with UI tab labels', () => {
    const blob = evalGlossaryPromptText(2000);
    expect(blob).toMatch(/【页签真名】/);
    expect(blob).toMatch(/评测 Agent/);
    expect(blob).toMatch(/Skill 管道/);
  });
});
