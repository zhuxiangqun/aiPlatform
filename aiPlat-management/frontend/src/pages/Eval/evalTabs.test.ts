import { describe, expect, it } from 'vitest';
import { EVAL_TAB_GUIDES } from './evalTabGuides';
import {
  EVAL_ADVANCED_TABS,
  EVAL_PRIMARY_TABS,
  EVAL_TABS,
  EVAL_TOOL_BUCKET_LABELS,
  evalToolTabsByBucket,
  isEvalPrimaryTab,
  isEvalToolsMenuTab,
  isEvalToolsTab,
} from './evalTabs';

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

  it('primary row is short and includes 验管道', () => {
    expect(EVAL_PRIMARY_TABS.length).toBeLessThanOrEqual(8);
    expect(EVAL_PRIMARY_TABS.some((t) => t.id === 'pipe')).toBe(true);
    expect(EVAL_PRIMARY_TABS.every((t) => t.group === 'primary')).toBe(true);
    expect(isEvalPrimaryTab('overview')).toBe(true);
    expect(isEvalPrimaryTab('xiaozhu-regression')).toBe(false);
  });

  it('short tools menu: ops + Subject Inventory + labs hub only', () => {
    expect(EVAL_ADVANCED_TABS.every((t) => t.group === 'tools' && t.bucket)).toBe(
      true,
    );
    expect(isEvalToolsTab('review')).toBe(true);
    expect(isEvalToolsTab('pipe')).toBe(false);
    expect(isEvalToolsMenuTab('labs')).toBe(true);
    expect(isEvalToolsMenuTab('p4-status')).toBe(false);
    expect(isEvalToolsMenuTab('xiaozhu-regression')).toBe(false);
    const groups = evalToolTabsByBucket();
    expect(groups.map((g) => g.bucket)).toEqual(['ops', 'subject', 'labs']);
    expect(groups[0].label).toBe(EVAL_TOOL_BUCKET_LABELS.ops);
    expect(groups.find((g) => g.bucket === 'ops')?.tabs.map((t) => t.id)).toEqual([
      'review',
      'gates',
      'typed-plan',
      'case-packs',
      'settings',
    ]);
    expect(groups.find((g) => g.bucket === 'subject')?.tabs.map((t) => t.id)).toEqual([
      'subject-regression-inventory',
    ]);
    expect(groups.find((g) => g.bucket === 'labs')?.tabs.map((t) => t.id)).toEqual([
      'labs',
    ]);
    const menuCount = groups.reduce((n, g) => n + g.tabs.length, 0);
    expect(menuCount).toBeLessThanOrEqual(8);
  });

  it('primary tab labels stay product-facing', () => {
    const labels = EVAL_PRIMARY_TABS.map((t) => t.label).join('；');
    expect(labels).toMatch(/评测 Agent|验管道|小朱|实验/);
  });
});
