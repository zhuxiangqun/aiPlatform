/**
 * 应用工厂 Layer A — 边界科目（非阶段叫法表）。
 * 流水线阶段名以页面上报的 selectedProjectPhase / 配置为准，禁止在此手写固定阶段链。
 */
export type FactoryGlossEntry = { term: string; aliases?: string[]; meaning: string };

export const FACTORY_GLOSSARY: FactoryGlossEntry[] = [
  {
    term: '应用工厂',
    aliases: ['/app/factory', '工厂'],
    meaning: '从需求到可部署应用的交付流水线；不是工作区里再建一个 Agent',
  },
  {
    term: '项目',
    aliases: ['project', 'projectCount'],
    meaning: '工厂内的一个交付项目；有阶段/状态/可能卡在人审',
  },
  {
    term: '已部署应用',
    aliases: ['deployedAppCount', '/app/apps'],
    meaning: '工厂产出已部署实例数；与工作区 Agent 数量无关',
  },
  {
    term: 'HITL',
    aliases: ['awaitingApproval', '人审', '等待审批'],
    meaning: '流水线停在等人审批/确认；需在工厂或审批入口处理，小朱不代批',
  },
  {
    term: '卡住提示',
    aliases: ['stuckHints', 'stuckHintCount'],
    meaning: '项目可能阻塞的简短提示；以页面上报为准',
  },
  {
    term: '通过率',
    aliases: ['avgPassRate', 'passRate'],
    meaning: '项目侧质量/门禁通过率摘要；不是模型 accuracy_claim',
  },
  {
    term: '阶段',
    aliases: ['stageCount', 'phase', 'selectedProjectPhase'],
    meaning:
      '流水线当前阶段以页面「当前项目阶段」实况为准（selectedProjectPhase）；阶段名来自项目配置，勿背诵固定阶段链、勿硬套业务口头禅',
  },
  {
    term: 'Agent',
    aliases: ['/workspace/agents'],
    meaning: '平台内角色；做助手去 Agent 页，做产品交付留在工厂',
  },
  {
    term: '线性流程',
    aliases: ['代码应用模式', '无分支', '无循环'],
    meaning:
      '无工具循环/分支/断点/HITL 时优先代码或脚本路径；勿为「像 Agent」硬堆编排；编排唯一走 Pipeline/ReActLoop',
  },
  {
    term: '编排唯一入口',
    aliases: ['PipelineEngine', 'ReActLoop', '第二运行时'],
    meaning:
      '生产编排只走 PipelineEngine/ReActLoop（LangGraph 仅透明化）；禁平行引入 crewai/autogen/mem0/browser-use；记忆用 MemoryManager，网页用 BrowserTest',
  },
  {
    term: 'FDE 工作台',
    aliases: ['/diagnostics/fde'],
    meaning: '现场交付工作台；与工厂流水线相关但入口不同；页签名以 FDE 画面为准',
  },
];

export function factoryGlossaryPromptText(maxLen = 1200): string {
  const parts: string[] = [
    '【对用户】应用工厂无固定「诊断/试点」式步骤链；当前阶段只念页面上报的阶段名。边界科目：',
  ];
  for (const e of FACTORY_GLOSSARY) {
    const aliases = (e.aliases || []).slice(0, 3).join('/');
    parts.push(aliases ? `${e.term}(${aliases})=${e.meaning}` : `${e.term}=${e.meaning}`);
  }
  const text = parts.join('；');
  return text.length > maxLen ? `${text.slice(0, maxLen)}…` : text;
}
