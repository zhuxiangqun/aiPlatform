/**
 * 评测中心页签真名 SSOT。
 * EvalCenter 导航、EVAL_TAB_GUIDES.title、顾问 catalog 必须从此取 label；禁止平行叫法表。
 */
export type EvalTabGroup = 'artifact' | 'pipe' | 'advanced';

export type EvalTabDef = {
  id: string;
  label: string;
  group: EvalTabGroup;
};

/** 成果物评测 / 题目与报告 — 主路径 */
export const EVAL_ARTIFACT_TABS: readonly EvalTabDef[] = [
  { id: 'overview', label: '总览', group: 'artifact' },
  { id: 'agents', label: '评测 Agent', group: 'artifact' },
  { id: 'skills', label: '评测 Skill', group: 'artifact' },
  { id: 'apps', label: '评测生成应用', group: 'artifact' },
  { id: 'sets', label: '评测集', group: 'artifact' },
  { id: 'reports', label: '报告', group: 'artifact' },
] as const;

/** 评测管道自检 — 不是在考产品 */
export const EVAL_PIPE_TABS: readonly EvalTabDef[] = [
  { id: 'code-review', label: 'Code-review', group: 'pipe' },
  { id: 'session', label: 'Session', group: 'pipe' },
  { id: 'skill', label: 'Skill 管道', group: 'pipe' },
] as const;

export const EVAL_ADVANCED_TABS: readonly EvalTabDef[] = [
  { id: 'review', label: '复核', group: 'advanced' },
  { id: 'gates', label: '门禁', group: 'advanced' },
  { id: 'typed-plan', label: '对象Plan', group: 'advanced' },
  { id: 'case-packs', label: 'Case Pack', group: 'advanced' },
  { id: 'case-editor', label: '题目维护', group: 'advanced' },
  { id: 'method-track', label: 'Method轨', group: 'advanced' },
  { id: 'p1-regression', label: 'P1 Regression', group: 'advanced' },
  { id: 'subject-regression-inventory', label: 'Subject Inventory', group: 'advanced' },
  { id: 'prompt-regression', label: 'Prompt Regression', group: 'advanced' },
  { id: 'workflow-regression', label: 'Workflow Regression', group: 'advanced' },
  { id: 'model-regression', label: 'Model Regression', group: 'advanced' },
  { id: 'tool-regression', label: 'Tool Regression', group: 'advanced' },
  { id: 'session-regression', label: 'Session Regression', group: 'advanced' },
  { id: 'kb-regression', label: 'KB Regression', group: 'advanced' },
  { id: 'code-review-regression', label: 'Code Review Regression', group: 'advanced' },
  { id: 'multi-agent-regression', label: 'Multi-Agent Regression', group: 'advanced' },
  { id: 'skill-regression', label: 'Skill Regression', group: 'advanced' },
  { id: 'generated-app-regression', label: 'Generated-App Regression', group: 'advanced' },
  { id: 'api-regression', label: 'API Regression', group: 'advanced' },
  { id: 'dataset-regression', label: 'Dataset Regression', group: 'advanced' },
  { id: 'system-regression', label: 'System Regression', group: 'advanced' },
  { id: 'p4-status', label: 'P4 Benchmark', group: 'advanced' },
  { id: 'g2b', label: 'G2b', group: 'advanced' },
  { id: 'preference', label: 'Preference', group: 'advanced' },
  { id: 'scorecard', label: 'Scorecard', group: 'advanced' },
  { id: 'evidence', label: 'Evidence', group: 'advanced' },
  { id: 'worksheets', label: 'Worksheets', group: 'advanced' },
  { id: 'knowledge', label: 'Knowledge', group: 'advanced' },
  { id: 'prompts', label: 'Prompts', group: 'advanced' },
  { id: 'arena', label: 'Arena', group: 'advanced' },
  { id: 'research', label: 'P2 Research', group: 'advanced' },
  { id: 'settings', label: '设置', group: 'advanced' },
] as const;

export const EVAL_TABS: readonly EvalTabDef[] = [
  ...EVAL_ARTIFACT_TABS,
  ...EVAL_PIPE_TABS,
  ...EVAL_ADVANCED_TABS,
] as const;

export type EvalTabId = (typeof EVAL_TABS)[number]['id'];

/** 对用户口述的页签真名链（与画面 label 一致）。 */
export function evalTabsSpeakChain(sep = '、'): string {
  return EVAL_TABS.map((t) => t.label).join(sep);
}

export function evalTabLabel(id: string): string | undefined {
  return EVAL_TABS.find((t) => t.id === id)?.label;
}
