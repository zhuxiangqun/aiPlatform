/**
 * 评测中心页签真名 SSOT。
 * EvalCenter 导航、EVAL_TAB_GUIDES.title、顾问 catalog 必须从此取 label；禁止平行叫法表。
 */
export type EvalTabGroup = 'primary' | 'tools';

/** 工具分组（菜单 / 枢纽），不是第三层页签墙。 */
export type EvalToolBucket = 'ops' | 'subject' | 'labs';

export type EvalTabDef = {
  id: string;
  label: string;
  group: EvalTabGroup;
  /** 仅 tools 组需要；primary 无 bucket */
  bucket?: EvalToolBucket;
  /**
   * 是否出现在顶栏「工具」短菜单。
   * false＝仍可 URL / Inventory / 实验枢纽直达，但不铺进下拉。
   * 默认 true。
   */
  inMenu?: boolean;
};

export const EVAL_TOOL_BUCKET_LABELS: Record<EvalToolBucket, string> = {
  ops: '治理与题目',
  subject: 'Subject 回归',
  labs: '实验与看板',
};

/**
 * 主路径一排：成果物 + 验管道。
 * 扩展铁律：新 runner/被测物不得往本数组加 Tab；挂 runner 注册表或 SubjectAdapter。
 */
export const EVAL_PRIMARY_TABS: readonly EvalTabDef[] = [
  { id: 'overview', label: '总览', group: 'primary' },
  { id: 'agents', label: '评测 Agent', group: 'primary' },
  { id: 'skills', label: '评测 Skill', group: 'primary' },
  { id: 'apps', label: '评测生成应用', group: 'primary' },
  { id: 'sets', label: '评测集', group: 'primary' },
  { id: 'reports', label: '报告', group: 'primary' },
  { id: 'pipe', label: '验管道', group: 'primary' },
] as const;

/** @deprecated 用 EVAL_PRIMARY_TABS（成果物段）；保留别名以免旧 import 断裂 */
export const EVAL_ARTIFACT_TABS: readonly EvalTabDef[] = EVAL_PRIMARY_TABS.filter(
  (t) => t.id !== 'pipe',
);

/** @deprecated 验管道已并入主路径；保留 id 列表给旧逻辑 */
export const EVAL_PIPE_TABS: readonly EvalTabDef[] = [
  { id: 'pipe', label: '验管道', group: 'primary' },
] as const;

/** Subject 明细：可路由，不进顶栏菜单。 */
const SUBJECT_DETAIL = {
  group: 'tools' as const,
  bucket: 'subject' as const,
  inMenu: false,
};

/** 实验明细：可路由，从「实验与看板」枢纽进入。 */
const LAB_DETAIL = {
  group: 'tools' as const,
  bucket: 'labs' as const,
  inMenu: false,
};

/**
 * 次要工具 — URL/面板仍可直达；顶栏短菜单只显示 inMenu≠false。
 * Subject / 实验明细分别收敛到 Inventory 与「实验与看板」枢纽。
 */
export const EVAL_ADVANCED_TABS: readonly EvalTabDef[] = [
  { id: 'review', label: '复核', group: 'tools', bucket: 'ops' },
  { id: 'gates', label: '门禁', group: 'tools', bucket: 'ops' },
  { id: 'typed-plan', label: '对象Plan', group: 'tools', bucket: 'ops' },
  { id: 'case-packs', label: 'Case Pack', group: 'tools', bucket: 'ops' },
  {
    id: 'case-editor',
    label: '题目维护',
    group: 'tools',
    bucket: 'ops',
    inMenu: false,
  },
  {
    id: 'method-track',
    label: 'Method轨',
    group: 'tools',
    bucket: 'ops',
    inMenu: false,
  },
  { id: 'settings', label: '设置', group: 'tools', bucket: 'ops' },
  {
    id: 'subject-regression-inventory',
    label: 'Subject Inventory',
    group: 'tools',
    bucket: 'subject',
  },
  { id: 'p1-regression', label: 'P1 Regression', ...SUBJECT_DETAIL },
  { id: 'prompt-regression', label: 'Prompt Regression', ...SUBJECT_DETAIL },
  { id: 'workflow-regression', label: 'Workflow Regression', ...SUBJECT_DETAIL },
  { id: 'model-regression', label: 'Model Regression', ...SUBJECT_DETAIL },
  { id: 'tool-regression', label: 'Tool Regression', ...SUBJECT_DETAIL },
  { id: 'session-regression', label: 'Session Regression', ...SUBJECT_DETAIL },
  { id: 'kb-regression', label: 'KB Regression', ...SUBJECT_DETAIL },
  { id: 'code-review-regression', label: 'Code Review Regression', ...SUBJECT_DETAIL },
  { id: 'xiaozhu-regression', label: '小朱配额盘', ...SUBJECT_DETAIL },
  { id: 'multi-agent-regression', label: 'Multi-Agent Regression', ...SUBJECT_DETAIL },
  { id: 'skill-regression', label: 'Skill Regression', ...SUBJECT_DETAIL },
  { id: 'generated-app-regression', label: 'Generated-App Regression', ...SUBJECT_DETAIL },
  { id: 'api-regression', label: 'API Regression', ...SUBJECT_DETAIL },
  { id: 'dataset-regression', label: 'Dataset Regression', ...SUBJECT_DETAIL },
  { id: 'system-regression', label: 'System Regression', ...SUBJECT_DETAIL },
  { id: 'labs', label: '实验与看板', group: 'tools', bucket: 'labs' },
  { id: 'p4-status', label: 'P4 Benchmark', ...LAB_DETAIL },
  { id: 'g2b', label: 'G2b', ...LAB_DETAIL },
  { id: 'preference', label: 'Preference', ...LAB_DETAIL },
  { id: 'scorecard', label: 'Scorecard', ...LAB_DETAIL },
  { id: 'evidence', label: 'Evidence', ...LAB_DETAIL },
  { id: 'worksheets', label: 'Worksheets', ...LAB_DETAIL },
  { id: 'knowledge', label: 'Knowledge', ...LAB_DETAIL },
  { id: 'prompts', label: 'Prompts', ...LAB_DETAIL },
  { id: 'arena', label: 'Arena', ...LAB_DETAIL },
  { id: 'research', label: 'P2 Research', ...LAB_DETAIL },
] as const;

export const EVAL_TABS: readonly EvalTabDef[] = [
  ...EVAL_PRIMARY_TABS,
  ...EVAL_ADVANCED_TABS,
] as const;

export type EvalTabId = (typeof EVAL_TABS)[number]['id'];

const PRIMARY_IDS = new Set(EVAL_PRIMARY_TABS.map((t) => t.id));

export function isEvalPrimaryTab(id: string): boolean {
  return PRIMARY_IDS.has(id);
}

export function isEvalToolsTab(id: string): boolean {
  return EVAL_ADVANCED_TABS.some((t) => t.id === id);
}

/** 是否出现在顶栏工具短菜单。 */
export function isEvalToolsMenuTab(id: string): boolean {
  const t = EVAL_ADVANCED_TABS.find((x) => x.id === id);
  return Boolean(t && t.inMenu !== false);
}

/** 顶栏短菜单：ops 常用 + Subject Inventory + 实验枢纽（约 7 项）。 */
export function evalToolTabsByBucket(): {
  bucket: EvalToolBucket;
  label: string;
  tabs: readonly EvalTabDef[];
}[] {
  const order: EvalToolBucket[] = ['ops', 'subject', 'labs'];
  return order
    .map((bucket) => ({
      bucket,
      label: EVAL_TOOL_BUCKET_LABELS[bucket],
      tabs: EVAL_ADVANCED_TABS.filter(
        (t) => t.bucket === bucket && t.inMenu !== false,
      ),
    }))
    .filter((g) => g.tabs.length > 0);
}

/** 对用户口述的页签真名链（与画面 label 一致）。 */
export function evalTabsSpeakChain(sep = '、'): string {
  return EVAL_TABS.map((t) => t.label).join(sep);
}

export function evalTabLabel(id: string): string | undefined {
  return EVAL_TABS.find((t) => t.id === id)?.label;
}
