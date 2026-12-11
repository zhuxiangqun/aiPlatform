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
    meaning: '在客户卡片上切换当前档案；交付计划/评估域/问题重构等会跟这个客户走',
  },
  {
    term: '交付计划规矩',
    aliases: ['生成计划', '上传需求', '实施计划', '如何得到交付计划'],
    meaning:
      '问「如何得到/生成交付计划」时只答到此：选客户 → 打开「交付计划」→ 粘贴或上传需求（建议≥20字）→ 点「审阅需求」（或「重点章重评」）核对完整性/缺失 → ready 或勾选确认后点「生成计划」。审阅走 Skill srs_delivery_review，与小朱口令「审阅需求」同一内核。不依赖 hasDiagnosis、不必先跑问题重构；上传只在浏览器读入。不要把进场确认算进「出计划」；不要主动背后续页签',
  },
  {
    term: 'SRS交付前审阅',
    aliases: ['审阅需求', '重点章重评', 'srs_delivery_review', '需求审阅'],
    meaning:
      '交付计划门禁：判断正文能否当交付基准。画面按钮「审阅需求/重点章重评」，或对小朱说「审阅需求」（须随口令带上 requirement_text / 页面已载入需求）。输出 readiness/score/gaps；抽样未见≠缺失。不代写需求、不生成计划',
  },
  {
    term: '评估域三行含义',
    aliases: ['细分行业', '行业模板', '为什么模板和行业不一样', '评估域建议'],
    meaning:
      '交付计划里三行勿混：①细分行业=业务归类；②建议评估域=本单客户域（可新建）；③行业种子/模板=仅新建时克隆的本体起步包，名字可以和客户域不同。问「为什么行业和模板不一样」就答这句',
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
      '问画面怎么删/找不到删除按钮时：打开「交付计划」→「上传文件」点「清除已载入」（已用文件生成计划时绿框旁也有）。只清本页草稿与文件名，已生成计划仍在；改需求后需再点「生成计划」。原文不落盘故无服务端删文件。禁止只答「可以删」却不指路按钮',
  },
  {
    term: '本页下一步',
    aliases: ['上传后下一步', '已上传怎么办', '下面怎么做', '下一步做什么'],
    meaning:
      '问「下面/下一步怎么做」时跟本页 deliveryPlanNextStep 实况。已上传≠已出计划：无计划→点「生成计划」；有计划→先核对阶段/交付物/验收，再按需 Gate0。禁止把「下一步」直接说成立刻进场锁定；宣称边界勿默认塞进客户 Profile',
  },
  {
    term: '交付计划是否做完',
    aliases: ['计划做完了吗', '计划完成了吗', '交付计划完成度'],
    meaning:
      '已生成≠做完。问「做完了吗」时跟 deliveryPlanDoneStatus（含完成度%）；未勾完清单勿答「做完了」。清单勾完仍≠⑦签收',
  },
  {
    term: '阶段交付物验收在哪看',
    aliases: ['验收口径在哪', '交付物在哪看', '阶段在哪里看'],
    meaning:
      '在「交付计划」展开阶段：看步骤标题与 ops；页顶诚实锁对宣称边界（可「编辑诚实锁」保存，不必整份重生成）。无独立「交付物/验收」栏名；阶段步骤本身仍不能栏内补验收再保存',
  },
  {
    term: '宣称边界落点',
    aliases: ['ICC在哪一步', '宣称边界在哪个步骤', 'GP里有没有验收'],
    meaning:
      '只认阶段大纲/诚实锁/用户贴文里的字。④ POC/GP 是演示项，贴文没有「ICC/并发/通过率」等字就说本阶段无落点，禁止脑补进 GP1–3',
  },
  {
    term: '编辑诚实锁',
    aliases: ['改诚实锁', '修改宣称边界', '诚实锁能改吗'],
    meaning:
      '能改：交付计划顶栏「编辑诚实锁」→改条文→保存（不必重新生成计划）。清空后保存即删除全部诚实锁',
  },
  {
    term: 'Gate0 决策锁定',
    aliases: ['Gate0', '决策锁定', 'gate0', '进场确认'],
    meaning:
      '进场手勾四项。Profile 目前主要有部署模式；性能口径/合规授权/一期范围看计划顶栏诚实锁与 Gate0 旁「已填/已写入」。勾选=确认，不是再填一遍。问「下一步」勿跳过核对直接背本条',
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

export function fdeGlossaryPromptText(maxLen = 2800): string {
  const chain = fdeStepsSpeakChain(' → ');
  const parts: string[] = [
    '【对用户·答法边界】问如何得到交付计划：只说选客户→打开「交付计划」→贴/传需求→点「生成计划」；进场确认与后续页签仅用户追问再答，勿主动背全链。',
    `页签真名（核对用，非必念）：${chain}。少念 Gate0/圈号/手勾。域名≠客户。下列供核对：`,
  ];
  for (const e of FDE_GLOSSARY) {
    const aliases = (e.aliases || []).slice(0, 4).join('/');
    parts.push(aliases ? `${e.term}(${aliases})=${e.meaning}` : `${e.term}=${e.meaning}`);
  }
  const text = parts.join('；');
  return text.length > maxLen ? `${text.slice(0, maxLen)}…` : text;
}
