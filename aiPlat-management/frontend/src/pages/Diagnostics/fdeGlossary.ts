/**
 * FDE Layer A — 边界科目 + 由 fdeSteps SSOT 生成的页签名。
 * 步骤叫法禁止手写第二套；改画面页签只改 fdeSteps.ts。
 * 答法边界（说到哪停）写在开场白 / Gate0，不是平行叫法表。
 */
import { REASONING_PATHS_GLOSS_MEANING } from '../Knowledge/reasoningPathsHowto';
import { FDE_STEP_DEFS, fdeStepsSpeakChain } from './fdeSteps';

export type FdeGlossEntry = { term: string; aliases?: string[]; meaning: string };

/** 非页签名能推出的规矩/易混边界（不是步骤叫法表）。 */
export const FDE_BOUNDARY_GLOSSARY: FdeGlossEntry[] = [
  {
    term: 'FDE 工作台',
    aliases: ['/diagnostics/fde', 'FDE Dashboard', '现场交付'],
    meaning:
      '现场交付工作台：先选/建客户与交付计划，再按页签往下做；不是 CRM，也不是租户/组织试点页。对用户少念圈号',
  },
  {
    term: '新建客户',
    aliases: ['新建', '新建客户 Profile', '创建客户', '客户建档', '客户 Profile'],
    meaning:
      '在「业务认知」页签右上角「新建」或空列表「新建客户」打开表单；创建的是 FDE 客户档案（名称/命名空间/行业/部署模式），不是租户页，也不是外部 CRM 客户表',
  },
  {
    term: '切换至此',
    aliases: ['切换客户', '选中客户', 'switch-profile'],
    meaning: '在客户卡片上切换当前档案；交付计划/选业务域/问题重构等会跟这个客户走',
  },
  {
    term: '业务域',
    aliases: ['主本体', '评估域', '建议主本体', '已选评估域'],
    meaning:
      '用户可见统一叫业务域（建议/已选）。域≈本体资产；「本体」留给编辑器，勿说成两种东西',
  },
  {
    term: '交付计划规矩',
    aliases: ['生成计划', '上传需求', '实施计划', '如何得到交付计划'],
    meaning:
      '出计划=选客户后在「交付计划」载入需求→审阅→生成；不依赖 hasDiagnosis、不必先跑问题重构。进场确认不算「出计划」。具体按钮以本轮 DOM 地图为准',
  },
  {
    term: '规格原文不落盘',
    aliases: [
      '需求还要再传吗',
      '计划里的规格',
      '上传过还要上传吗',
      '交付计划有没有正文',
      'Vault生成域',
      '按规格生成域',
    ],
    meaning:
      '计划生成只留哈希/文件名，不存规格原文；本机 session 或有草稿。「从 Vault 生成」≠喂计划规格；要用正文走「用计划规格草稿：先建空白域」再「从文档生成」',
  },
  {
    term: '新建域插段入口',
    aliases: ['新建域', 'domain_new', '建域按钮'],
    meaning:
      '未绑域深链：计划草稿建空白域 / Vault（≠计划规格）/ Wiki。已绑可刷新跳过。勿称 Vault=喂 SRS',
  },
  {
    term: 'SRS交付前审阅',
    aliases: ['审阅需求', '重点章重评', 'srs_delivery_review', '需求审阅'],
    meaning:
      '交付计划门禁：判断正文能否当交付基准。画面按钮「审阅需求/重点章重评」，或对小朱说「审阅需求」（须随口令带上 requirement_text / 页面已载入需求）。输出 readiness/score/gaps；抽样未见≠缺失。不代写需求、不生成计划',
  },
  {
    term: '业务域三行含义',
    aliases: [
      '细分行业',
      '行业模板',
      '为什么模板和行业不一样',
      '评估域建议',
      '评估域三行含义',
      '建议评估域',
    ],
    meaning:
      '交付计划里三行勿混：①细分行业=业务归类；②建议业务域=本单客户域（可新建）；③行业种子/模板=仅新建时克隆的起步包，名字可以和客户域不同。问「为什么行业和模板不一样」就答这句',
  },
  {
    term: '推理路径',
    aliases: ['加节点', '下一跳', '诊断路径', '怎么加节点'],
    meaning: REASONING_PATHS_GLOSS_MEANING,
  },
  {
    term: '清除已载入需求',
    aliases: ['删除需求文件', '删上传', '清除上传', '怎么删文件', '删除按钮', '已载入怎么删'],
    meaning:
      '清的是本页草稿与文件名，已生成计划仍保留；原文不落盘故无服务端删文件。按钮名以 DOM 地图为准（常见「清除已载入」）',
  },
  {
    term: '交付计划是否做完',
    aliases: ['计划做完了吗', '计划完成了吗', '交付计划完成度'],
    meaning:
      '已生成≠做完。问「做完了吗」跟 deliveryPlanDoneStatus（含完成度%）；清单勾完仍≠⑦签收',
  },
  {
    term: '宣称边界落点',
    aliases: ['ICC在哪一步', '宣称边界在哪个步骤', 'GP里有没有验收'],
    meaning:
      '只认阶段大纲/诚实锁/用户贴文里的字。贴文没有「ICC/并发/通过率」等字就说本阶段无落点，禁止脑补进 GP',
  },
  {
    term: '诚实锁',
    aliases: ['宣称边界', '编辑诚实锁', '改诚实锁', '诚实锁能改吗'],
    meaning:
      '计划顶栏宣称边界条文；可编辑保存，不必整份重生成。无独立「交付物/验收」栏名',
  },
  {
    term: 'Gate0 决策锁定',
    aliases: ['Gate0', '决策锁定', 'gate0', '进场确认'],
    meaning:
      '进场手勾确认。Profile 主要有部署模式；性能/合规/一期范围看诚实锁与「已填/已写入」。勾选=确认，不是再填一遍',
  },
  {
    term: '三道能力缺口',
    aliases: [
      '翻译',
      '交付',
      '接线',
      '三道缺口',
      '缺哪一道',
      '拼组',
      '采用',
      '已上线',
      '别人在用',
    ],
    meaning:
      '叠在①–⑧上的接力视图：翻译=症状→可验收方案（先写现场观察：目击/绕开/痛点）；交付=原型→可跑可回滚；接线=行业判断→机器输入/验收。断一环前面白干。别人开始依赖才算上线——未见采用信号禁宣称已上线（⑧软门）。不是新页签/三个登录角色；小朱按主缺口换教练口吻，不代执行',
  },
  {
    term: '可编程性与场景Eval',
    aliases: [
      '可交 Agent',
      '须人判断',
      '人机接力',
      '场景 Eval',
      '什么叫变好',
      '进场三问',
      'EntryThree',
      '允许知道什么',
      'EntryTriad',
    ],
    meaning:
      '步骤旁可编程标：须人判断/人机接力/可交Agent。可交Agent须先有场景Eval与进场三问（仅EntryThree；EntryTriad未合入）。Gate0与执行工位可写。Evolve要人填四元组才入队。小朱不代执行',
  },
  {
    term: '结果签收席与现场回灌',
    aliases: ['结果签收', '签收席', 'Delta', '现场回灌', '回灌'],
    meaning:
      '拼组第三席：对客户线程业务结果负责（非只建议）。回灌卡写 Context/Tool/何时停人/可进生产条件；本机草稿，不代改代码',
  },
  {
    term: 'AI-Native三层与旁路',
    aliases: [
      '三层运行时',
      '语义层',
      '控制层',
      '服务层',
      '旁路',
      'CRM/ERP',
      '生产闭环',
      'AI-Native',
    ],
    meaning:
      '域上真探针：语义(认对象)·控制(过关/Eval/锁)·服务(动作/护栏/签收)，禁空勾已建模。旁路与 CRM/ERP 长期并存，先做跨系统决策，禁止宣称一键替代主系统。无签收/Eval/三层齐禁宣称生产闭环',
  },
  {
    term: '域名≠客户',
    aliases: ['江苏锁安', 'lock-service', '业务域显示名'],
    meaning:
      '「江苏锁安」等是业务域显示名，不是客户档案；客户列表没有同名卡就不要说「可切」。当前客户只看页顶选用与客户列表实况',
  },
  {
    term: '应用工厂并行',
    aliases: ['factory', '应用工厂项目'],
    meaning:
      '可与问题重构/验证价值并行：去应用工厂建最小可演示项目并手动勾选完成；不替代本页验证价值、打包、签收，也不代点部署审批',
  },
  {
    term: '客户 Profile',
    aliases: ['customer profile', 'namespace', '部署模式'],
    meaning:
      'FDE 客户档案：名称、命名空间、描述、行业、部署模式；勿与 CRM 客户或租户混淆',
  },
  {
    term: '客户卡片重复',
    aliases: ['两个一样的客户', '相同的两个客户', '列表重复', '出现两个客户'],
    meaning:
      '多为名称与命名空间大小写不一致时列表曾重复显示；磁盘通常一份；应只显示一张卡。不是真的建了两个客户',
  },
  {
    term: 'customerListCount',
    aliases: ['客户列表数', '共N个', 'customerListSummary'],
    meaning:
      '客户列表实况：条数与名称摘要；「当前选用」只是选中项，不等于列表只有这一家',
  },
  {
    term: '组织试点',
    aliases: ['/org/pilot', 'Org M4'],
    meaning: '组织签收准备页；与 FDE 项目签收/客户档案不是同一套流程',
  },
  {
    term: '应用工厂',
    aliases: ['/app/factory'],
    meaning: '应用交付流水线；计划里的工厂步会链到这里，但客户档案仍在 FDE「业务认知」创建',
  },
  {
    term: '扫描领域进化',
    aliases: ['领域进化扫描', '扫描三域进化'],
    meaning:
      '进化口令/浮层按钮：扫 FDE/评测/知识等缺口写入待批提案；不是问路。结果看进化运营页；已在 FDE 时不要 [ACTION:navigate:/diagnostics/fde]',
  },
];

/** @deprecated 兼容旧测试名；等于边界科目 + 由 SSOT 生成的页签条目 */
export const FDE_GLOSSARY: FdeGlossEntry[] = [
  ...FDE_BOUNDARY_GLOSSARY,
  ...FDE_STEP_DEFS.map((s) => ({
    term: s.plain,
    aliases: [s.key, s.label],
    meaning: `「${s.plain}」页签：${s.hint}`,
  })),
];

export function fdeGlossaryPromptText(maxLen = 3800): string {
  const chain = fdeStepsSpeakChain(' → ');
  const parts: string[] = [
    '【答法边界】出计划≠进场确认；勿主动背全链；域名≠客户；点法以本轮 DOM 地图为准。',
    `页签：${chain}`,
  ];
  for (const e of FDE_GLOSSARY) {
    const aliases = (e.aliases || []).slice(0, 3).join('/');
    parts.push(aliases ? `${e.term}(${aliases})=${e.meaning}` : `${e.term}=${e.meaning}`);
  }
  const text = parts.join('；');
  return text.length > maxLen ? `${text.slice(0, maxLen)}…` : text;
}
