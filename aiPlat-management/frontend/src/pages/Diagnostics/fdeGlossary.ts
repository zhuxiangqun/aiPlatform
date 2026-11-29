/**
 * FDE 工作台 glossary — Layer A for 小朱 (XIAOZHU.md §1.2–1.4)。
 * 未上报时顾问禁止臆造本页按钮；本包把「新建客户」等入口写成可核验科目。
 */
export type FdeGlossEntry = { term: string; aliases?: string[]; meaning: string };

export const FDE_GLOSSARY: FdeGlossEntry[] = [
  {
    term: 'FDE 工作台',
    aliases: ['/diagnostics/fde', 'FDE Dashboard', '现场交付'],
    meaning:
      '现场交付工作台：先选/建客户与交付计划，再评估域、诊断、试点、部署等；不是 CRM，也不是租户/组织试点页。对用户少念①–⑧编号',
  },
  {
    term: '新建客户',
    aliases: ['新建', '新建客户 Profile', '创建客户', '客户建档', '客户 Profile'],
    meaning:
      '在「业务认知」页签右上角「新建」或空列表「新建客户」打开表单；创建的是 FDE 客户档案（名称/命名空间/行业/部署模式），不是租户页，也不是外部 CRM 客户表',
  },
  {
    term: '业务认知',
    aliases: ['①', 'customers', '客户列表'],
    meaning: '「业务认知」页签：查看/新建/编辑/删除客户档案，并「切换至此」绑定后续步骤',
  },
  {
    term: '切换至此',
    aliases: ['切换客户', '选中客户', 'switch-profile'],
    meaning: '在客户卡片上切换当前档案；交付计划/评估域/诊断等会跟这个客户走',
  },
  {
    term: '交付计划',
    aliases: ['plan', '实施计划', '生成计划', '上传需求'],
    meaning:
      '「交付计划」页签：先选用客户 → 粘贴或上传需求（建议≥20字）→ 点「生成计划」。不必先做诊断；上传只在浏览器读入；完成度不等于最后签收',
  },
  {
    term: 'Gate0 决策锁定',
    aliases: ['Gate0', '决策锁定', 'gate0', '进场确认'],
    meaning:
      '对用户请说「勾选进场确认」：计划生成后，先谈定部署方式/一期范围等，再在计划页手动勾选；没勾就不要承诺上线验收。Gate0 只是内部名',
  },
  {
    term: '应用工厂并行',
    aliases: ['factory', '应用工厂项目'],
    meaning:
      '可与诊断/试点并行：去应用工厂建最小可演示项目并手动勾选完成；不替代本页试点、打包、签收，也不代点部署审批',
  },
  {
    term: '评估域',
    aliases: ['②', 'capability', '选域', '江苏锁安', 'lock-service'],
    meaning:
      '「评估域」页签：选业务域。「江苏锁安」等是域名≠客户；当前客户看页顶。切换客户会清掉上一客户残留的域',
  },
  {
    term: '问题重构',
    aliases: ['③', 'assess', '诊断'],
    meaning: '「问题重构/诊断」页签：跑现场诊断，把表层需求翻译成深层问题与方案',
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
];

export function fdeGlossaryPromptText(maxLen = 2800): string {
  // 每条只写一次 meaning；别名缩进附在 term 后，避免 alias 全量复制把 Gate0/工厂等裁掉
  const parts: string[] = [
    '【对用户】优先说：选客户、贴需求、生成计划、勾选进场确认；少念 Gate0/①–⑧/手勾。下列供核对：',
  ];
  for (const e of FDE_GLOSSARY) {
    const aliases = (e.aliases || []).slice(0, 4).join('/');
    parts.push(aliases ? `${e.term}(${aliases})=${e.meaning}` : `${e.term}=${e.meaning}`);
  }
  const text = parts.join('；');
  return text.length > maxLen ? `${text.slice(0, maxLen)}…` : text;
}
