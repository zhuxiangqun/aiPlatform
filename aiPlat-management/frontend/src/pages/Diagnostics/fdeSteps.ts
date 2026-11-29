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
    label: '② 评估域',
    plain: '评估域',
    hint: '查看各域数据成熟度、可用 Skill、已知缺口；域名≠客户',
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
