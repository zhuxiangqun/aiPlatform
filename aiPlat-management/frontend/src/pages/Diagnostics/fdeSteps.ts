/**
 * FDE 页签真名 SSOT。
 * 顾问步骤链 / glossary 只从此生成；禁止另写「诊断/试点/部署」平行叫法表。
 */
export type FdeStepKey =
  | 'customers'
  | 'plan'
  | 'capability'
  | 'assess'
  | 'poc'
  | 'deploy'
  | 'canary'
  | 'preflight'
  | 'accept'
  | 'evolution'
  | 'rapid_insight';

export type FdeStepDef = {
  key: FdeStepKey;
  /** 画面页签文案（可含圈号） */
  label: string;
  /** 对用户口述名（无圈号；与画面一致） */
  plain: string;
  hint: string;
};

export const FDE_STEP_DEFS: readonly FdeStepDef[] = [
  {
    key: 'customers',
    label: '① 业务认知',
    plain: '业务认知',
    hint: '了解客户业务模式、痛点、关键流程；查看/新建/编辑客户档案',
  },
  {
    key: 'plan',
    label: '交付计划',
    plain: '交付计划',
    hint: '粘贴/上传需求→「生成计划」（不必先跑问题重构）；进度≠签收',
  },
  {
    key: 'capability',
    label: '② 选业务域',
    plain: '选业务域',
    hint: '为当前客户绑定业务域（建议/已选）；域名≠客户；看成熟度用专家工具',
  },
  {
    key: 'assess',
    label: '③ 问题重构',
    plain: '问题重构',
    hint: '跑现场诊断，把表层需求翻译成深层问题与方案',
  },
  {
    key: 'poc',
    label: '④ 验证价值',
    plain: '验证价值',
    hint: '行业模板 + 数据注入 → 快速验证 ROI',
  },
  {
    key: 'deploy',
    label: '⑤ 平台离线包',
    plain: '平台离线包',
    hint: '平台离线包打包（≠客户应用）；可链接 Builder 产物',
  },
  {
    key: 'canary',
    label: '⑥ 评测护栏',
    plain: '评测护栏',
    hint: '灰度发布 + 质量门禁 + 回滚预案',
  },
  {
    key: 'preflight',
    label: '⑥b 上线前检查',
    plain: '上线前检查',
    hint: '上线前安全/就绪检查',
  },
  {
    key: 'accept',
    label: '⑦ 验收移交',
    plain: '验收移交',
    hint: '签收 + 指标交接 + 移交 + 条件护航退出',
  },
  {
    key: 'evolution',
    label: '⑧ 运营监控',
    plain: '运营监控',
    hint: '运营指标 + 进化提案队列 + 反馈闭环',
  },
  {
    key: 'rapid_insight',
    label: '⑨ 快速认知',
    plain: '快速认知',
    hint: '投喂材料 → 三问认知 → 盲区修复',
  },
] as const;

/** 对用户口述的页签链（无圈号，与画面 plain 一致）。 */
export function fdeStepsSpeakChain(sep = ' → '): string {
  return FDE_STEP_DEFS.map((s) => s.plain).join(sep);
}

/** 计划驾驶舱导航：按阶段折叠页签；步骤不删，只改默认露出面。 */
export type FdePhaseId = 'setup' | 'design' | 'ship' | 'run' | 'tools';

export type FdePhaseDef = {
  id: FdePhaseId;
  label: string;
  /** 阶段内步骤（顺序固定，与主路径一致） */
  steps: readonly FdeStepKey[];
};

export const FDE_PHASE_DEFS: readonly FdePhaseDef[] = [
  {
    id: 'setup',
    label: '1. 认知与定域',
    steps: ['customers', 'plan', 'capability'],
  },
  {
    id: 'design',
    label: '2. 方案与验证',
    steps: ['assess', 'poc'],
  },
  {
    id: 'ship',
    label: '3. 上线与移交',
    // ⑥b preflight 仍在专家页签；计划驾驶舱默认露出面不塞满工具步
    steps: ['deploy', 'canary', 'accept'],
  },
  {
    id: 'run',
    label: '4. 运营',
    steps: ['evolution'],
  },
  {
    id: 'tools',
    // ⑨ 快速认知仅专家工具入口，不占计划主线阶段条
    label: '工具',
    steps: [],
  },
] as const;

const STEP_TO_PHASE: Record<FdeStepKey, FdePhaseId> = (() => {
  const m = {} as Record<FdeStepKey, FdePhaseId>;
  for (const ph of FDE_PHASE_DEFS) {
    for (const s of ph.steps) m[s] = ph.id;
  }
  // 计划露出面不含的步：仍归属正确阶段（专家页签 / 深链用）
  m.preflight = 'ship';
  m.rapid_insight = 'tools';
  return m;
})();

export function fdePhaseOf(step: FdeStepKey): FdePhaseId {
  return STEP_TO_PHASE[step] || 'setup';
}

/**
 * 计划模式下应显示的页签：当前阶段全量 + 下一步（若跨阶段）+ 当前页签。
 * 「专家工具」模式应直接用 FDE_STEP_DEFS，不经此函数裁剪。
 */
export function fdeFocusVisibleSteps(
  active: FdeStepKey,
  nextSuggested?: FdeStepKey | null,
): FdeStepKey[] {
  const phaseId = fdePhaseOf(active);
  const phase = FDE_PHASE_DEFS.find((p) => p.id === phaseId) || FDE_PHASE_DEFS[0];
  const ordered: FdeStepKey[] = [...phase.steps];
  const add = (k: FdeStepKey | null | undefined) => {
    if (!k || ordered.includes(k)) return;
    ordered.push(k);
  };
  add(active);
  add(nextSuggested || null);
  if (phaseId !== 'tools') {
    return ordered.filter((k) => fdePhaseOf(k) !== 'tools' || k === active);
  }
  return ordered;
}

/** 完整模式下「这个画面」口述：只描述当前页签，不背整条流水线。 */
export function fdeScreenForTab(tab: FdeStepKey): string {
  const step = FDE_STEP_DEFS.find((s) => s.key === tab);
  if (!step) {
    return 'FDE 工作台当前页签未识别。问「这个画面」时先看当前页签名。';
  }
  return (
    `你现在在 FDE 工作台的「${step.plain}」页（${step.label}）。` +
    `本页做什么：${step.hint}。` +
    `问「这个画面/这页做什么」时只描述本页；不要改口成整条流水线或「生成交付计划」总览，除非用户明确问整条路径/交付计划。`
  );
}
