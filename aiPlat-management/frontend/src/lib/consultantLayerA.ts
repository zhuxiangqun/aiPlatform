/**
 * Compact Layer A glossary packs for 小朱 (pages that already reportPageData,
 * or high-consult routes). Keep meanings short; extend per-module files when dense.
 * See XIAOZHU.md §1.2–1.4.
 *
 * 画布步骤答法：只引用 `ontologyCanvasHowto` / `reasoningPathsHowto` SSOT，禁止平行抄写。
 */

import {
  CANVAS_DRAG_GLOSS_MEANING,
  PLOT_CANVAS_GLOSS_MEANING,
  PLOT_EDIT_ABOUT,
  PLOT_EDIT_APPEND,
  PLOT_EDIT_WHEN,
  STRUCTURE_ADD_RELATION_ABOUT,
  STRUCTURE_ADD_RELATION_APPEND,
  STRUCTURE_ADD_RELATION_WHEN,
  STRUCTURE_CANVAS_GLOSS_MEANING,
} from '../pages/Knowledge/ontologyCanvasHowto';
import {
  REASONING_PATHS_ADD_NODE_ABOUT,
  REASONING_PATHS_ADD_NODE_APPEND,
  REASONING_PATHS_ADD_NODE_EXCLUDE_WHEN,
  REASONING_PATHS_ADD_NODE_WHEN,
  REASONING_PATHS_FILL_RELATION_ABOUT,
  REASONING_PATHS_FILL_RELATION_APPEND,
  REASONING_PATHS_FILL_RELATION_HOWTO,
  REASONING_PATHS_FILL_RELATION_WHEN,
  REASONING_PATHS_GLOSS_MEANING,
} from '../pages/Knowledge/reasoningPathsHowto';

export type Gloss = { term: string; aliases?: string[]; meaning: string };

function pack(entries: Gloss[], maxLen = 1100): string {
  const parts: string[] = [];
  for (const e of entries) {
    parts.push(`${e.term}=${e.meaning}`);
    for (const a of e.aliases || []) parts.push(`${a}=${e.meaning}`);
  }
  const text = parts.join('；');
  return text.length > maxLen ? `${text.slice(0, maxLen)}…` : text;
}

export const GOVERNANCE_GLOSSARY: Gloss[] = [
  { term: '治理仪表盘', aliases: ['/governance'], meaning: '策略/审批/合规健康总览；不是资产审批操作台本身' },
  { term: 'overall_health', aliases: ['整体健康'], meaning: '治理机制综合健康分或等级摘要' },
  { term: 'pending_approvals', aliases: ['待审批'], meaning: '等待处理的审批单数量；去 /approval 处理资产类' },
  { term: 'denied_calls', aliases: ['拒绝调用'], meaning: '今日被拒的受控调用次数（审计摘要）' },
  { term: 'mechanismsNeedingAttention', aliases: ['需关注机制'], meaning: '状态异常或需跟进的治理机制数' },
];

export const ALERTS_GLOSSARY: Gloss[] = [
  { term: '告警中心', aliases: ['/alerts'], meaning: '平台告警查看与分档；不代替修复中心' },
  { term: 'firingCritical', aliases: ['critical', '严重'], meaning: '正在触发的严重告警数' },
  { term: 'firingWarning', aliases: ['warning', '警告'], meaning: '正在触发的警告告警数' },
  { term: 'firingInfo', aliases: ['info'], meaning: '信息级告警数' },
  { term: 'activeTab', aliases: ['当前 Tab'], meaning: '告警中心当前查看的分栏' },
];

export const DIAGNOSTICS_GLOSSARY: Gloss[] = [
  { term: '诊断概览', aliases: ['/diagnostics'], meaning: '健康检查与诊断入口；点具体工具进子页' },
  { term: 'layerStatus', aliases: ['分层健康'], meaning: '各层健康状态摘要' },
  { term: 'unhealthyLayers', aliases: ['不健康层'], meaning: '当前不健康的分层名单' },
  { term: 'guardResult', aliases: ['架构守卫'], meaning: '架构守卫本轮 PASS/FAIL 摘要' },
  { term: 'diagRunId', aliases: ['诊断运行'], meaning: '统一诊断任务 run id（若有）' },
];

export const RUNS_GLOSSARY: Gloss[] = [
  { term: '运行记录', aliases: ['/diagnostics/runs'], meaning: 'Agent/Skill 运行历史与事件流；含失败摘要' },
  { term: 'runId', aliases: ['运行 ID'], meaning: '当前查看的运行标识' },
  { term: 'runStatus', aliases: ['运行状态'], meaning: '该次运行状态（成功/失败/进行中等）' },
  { term: 'eventCount', aliases: ['事件数'], meaning: '本运行事件条数' },
  { term: 'eventKinds', aliases: ['事件类型'], meaning: '事件 kind 汇总，不含完整 I/O' },
];

export const OBSERVABILITY_GLOSSARY: Gloss[] = [
  { term: '可观测性', aliases: ['/diagnostics/observability'], meaning: '指标/LLM/错误聚合看板' },
  { term: 'activeRuns', aliases: ['活跃运行'], meaning: '当前活跃运行数' },
  { term: 'llmCalls', aliases: ['LLM 调用'], meaning: 'LLM 调用计数摘要' },
  { term: 'llmErrorRate', aliases: ['LLM 错误率'], meaning: 'LLM 调用错误率；不是模型 accuracy' },
  { term: 'topErrors', aliases: ['高频错误'], meaning: 'Top 错误类型摘要' },
];

export const ONTOLOGY_GLOSSARY: Gloss[] = [
  {
    term: '本体编辑器',
    aliases: ['/ontology-editor', 'ontology', '高级编辑'],
    meaning:
      '业务说明书「高级编辑」深链：改类字段；状态机也可在此「保存类」。日常优先画布「情节/结构」（见统一画布 SSOT）。禁止说点「生成」保存',
  },
  {
    term: '拖拽式编辑',
    aliases: ['拖拽编辑', '状态机拖拽', '怎么拖拽', '如何拖拽'],
    meaning: CANVAS_DRAG_GLOSS_MEANING,
  },
  { term: 'domainCount', aliases: ['域数量'], meaning: '已加载域个数' },
  { term: 'selectedDomain', aliases: ['当前域'], meaning: '编辑器当前选中的 domain_id' },
  { term: 'classCount', aliases: ['类数量'], meaning: '当前域类/实体类型数' },
  { term: 'hasSchema', aliases: ['有 schema'], meaning: '当前域是否已载入 schema' },
];

export const PRODUCTION_DEPTH_GLOSSARY: Gloss[] = [
  { term: '生产深度', aliases: ['/diagnostics/production-depth'], meaning: '生产深度+架构健康自检（反思/Docker/向量/契约等）' },
  { term: 'itemNames', aliases: ['检查项'], meaning: '各检查项 id:status 摘要' },
  { term: '刷新', aliases: ['重新检查'], meaning: '重新拉取生产深度检查结果' },
];

export const EVOLUTION_STATUS_GLOSSARY: Gloss[] = [
  {
    term: '进化运营',
    aliases: ['/diagnostics/evolution-status', '自进化状态', '进化台账', '人批工作台'],
    meaning:
      '七域=答得好不好/测全没/交付齐没/经验靠谱吗/试点备好没/记忆压缩/上下文注入；有历史曲线；待批可拒、已应用可有界回滚；不宣称 E5、不改线上选模',
  },
  { term: '小朱答得怎么样', aliases: ['consultant.sft_quality.v1'], meaning: '好评够不够；够了才考虑精调训练提案（仍要人批）' },
  { term: '该测的能力测全了没', aliases: ['eval.coverage.v1'], meaning: '能力清单已测到的占比' },
  { term: '交付清单做到哪了', aliases: ['fde.evidence.v1'], meaning: '客户交付步骤证据/完成占比' },
  { term: '沉淀的经验靠谱吗', aliases: ['knowledge.case_fitness.v1'], meaning: '高价值知识案例质量与待审堆积' },
  { term: '试点试验准备好了没', aliases: ['evo.pilot_sandbox.v1'], meaning: '三试点是否都有沙箱可回放候选（≠生产最优）' },
  {
    term: '记忆压缩还顶不顶用',
    aliases: ['memory.compression_fitness.v1', 'memory_evolve'],
    meaning: 'MemoryManager 压缩节省比；未达标只出人批建议，不偷偷改压缩默认',
  },
  {
    term: '上下文注入层成功率',
    aliases: ['context.bus_layer_success.v1', 'context_evolve'],
    meaning: 'ContextBus 各层 ok 占比；批准只记回执，不改注入实现/ControlProfile',
  },
  { term: 'pendingCount', aliases: ['待批数'], meaning: 'HUMAN_GATE 待批提案数' },
  { term: 'appliedCount', aliases: ['已应用数'], meaning: '已 APPLIED、可回滚的提案数' },
  { term: 'goalMetCount', aliases: ['达标目标'], meaning: '当前测量达标的七域目标数' },
  { term: 'seriesGoalCount', aliases: ['曲线域数'], meaning: '已有历史测量点的目标数（从打开状态页起记）' },
  { term: '回滚', aliases: ['rollback', '纠偏'], meaning: 'APPLIED→ROLLED_BACK 有界撤销；不改全局选模' },
];

export const SESSIONS_GLOSSARY: Gloss[] = [
  { term: '会话管理', aliases: ['/app/sessions'], meaning: '跨渠道用户对话会话列表与结束；不是工作区 Agent 编辑页' },
  { term: 'active', aliases: ['活跃'], meaning: '会话仍在进行，可结束' },
  { term: 'ended', aliases: ['已结束'], meaning: '会话已正常结束' },
  { term: 'timeout', aliases: ['超时'], meaning: '会话因超时结束' },
  { term: 'channel_type', aliases: ['渠道'], meaning: '会话来源渠道（Telegram/Slack/WebChat/API/微信等）' },
  { term: 'message_count', aliases: ['消息数'], meaning: '该会话累计消息条数' },
  { term: '结束会话', aliases: ['end session'], meaning: '将活跃会话标记为结束；不删除历史' },
];

export const APPROVAL_GLOSSARY: Gloss[] = [
  { term: '资产审批', aliases: ['/approval'], meaning: 'Agent/Skill/Tool/MCP 等资产通过与上架；工作区「待审核」在此处理' },
  { term: '通过', aliases: ['approve', 'published'], meaning: '审批通过 → 通常变为已发布；上架另一步' },
  { term: '上架', aliases: ['list', 'listed'], meaning: '已发布后再上架 → listed，可供选用' },
  { term: '驳回', aliases: ['reject'], meaning: '驳回待审核资产，退回修改' },
  { term: 'ready', aliases: ['待审核队列'], meaning: '已提交、等待本页处理的资产' },
  { term: '运行时审批', aliases: ['/core/approvals', 'HITL'], meaning: '执行中人审，不是资产上架审批' },
];

export const KNOWLEDGE_BUSINESS_GLOSSARY: Gloss[] = [
  {
    term: '业务说明书',
    aliases: ['/knowledge/business', '业务本体'],
    meaning:
      '按需求写业务说明书：画布（结构=对象与关联 / 情节=生命周期 / 推理路径=诊断调查链）/ 从文档生成 / 手动画类 / 高级编辑；不是 FDE 客户 Profile，也不是知识库检索',
  },
  {
    term: '统一画布',
    aliases: ['tab=canvas', '画布'],
    meaning:
      '三个模式按需求分工：结构=业务对象与关联；情节=对象生命周期；推理路径=诊断时怎么顺着业务查。拖拽总览：'
      + CANVAS_DRAG_GLOSS_MEANING,
  },
  {
    term: '结构',
    aliases: ['mode=structure', 'structure', '类关系', '加关系', '新建关系'],
    meaning: STRUCTURE_CANVAS_GLOSS_MEANING,
  },
  {
    term: '补关系',
    // 别名宜少：pack 会按别名重复全文，太多会挤掉推理路径 howto 锚点
    aliases: ['为什么断了', '下一步本该查什么', '补关系怎么做'],
    meaning: REASONING_PATHS_FILL_RELATION_HOWTO,
  },
  {
    term: '情节',
    aliases: ['mode=plot', 'plot', '状态机', '保存情节', '生命周期'],
    meaning: PLOT_CANVAS_GLOSS_MEANING,
  },
  {
    term: '推理路径',
    aliases: [
      'reasoning_paths',
      'mode=paths',
      'paths',
      '诊断路径',
      '加节点',
      '增加节点',
      '加入新的节点',
      '怎么加节点',
    ],
    meaning: REASONING_PATHS_GLOSS_MEANING,
  },
  {
    term: '从文档生成',
    aliases: ['factory', 'tab=factory', '灌实例', '知识图实体'],
    meaning:
      '上传→分析→确认写知识图。问「要什么字段/资料里写什么」：只念本页 domainRequiredFieldsHint（当前域各类 required_fields）；没有该字段就说「打开说明书看各类必填」。禁止只背「对象清单/关系」空概念',
  },
  {
    term: '知识图实体要什么字段',
    aliases: [
      '要什么字段',
      '需要什么字段',
      '文档里需要什么字段',
      '资料要什么数据',
      '什么样的知识图实体资料',
      '实体资料',
    ],
    meaning:
      '按当前域类必填字段准备表头或正文。优先念 domainRequiredFieldsHint。表格式：每行一个实例，列=类名或字段名；关系用两列写清源实体名、关系、目标实体名。确认写入时实体至少要有 name/名称',
  },
  {
    term: '手动画类',
    aliases: ['domains', 'tab=domains', '结构图'],
    meaning:
      '深链结构图浏览/删脏类。日常改类关系优先画布「结构」。不是状态机，也不灌知识图实例',
  },
  {
    term: '高级编辑',
    aliases: ['editor', 'tab=editor', '/ontology-editor'],
    meaning:
      '深链改类字段；状态机也可「保存类」。日常状态机优先画布「情节」。勿把「生成」当成保存',
  },
  {
    term: '拖拽式编辑',
    aliases: ['拖拽编辑', '状态机拖拽', '怎么拖', '如何拖拽'],
    meaning: CANVAS_DRAG_GLOSS_MEANING,
  },
];

/**
 * 业务说明书答法包：只 hard 纠偏「错答会害操作」。
 * 结构/情节/推理路径步骤：append / when 必须来自各自 howto SSOT。
 */
export const KNOWLEDGE_BUSINESS_CONSULTANT_GUIDES = [
  // 字段类问题交给 platform_consultant Skill 取证（禁止 hard 念 pageData）
  {
    id: 'paths_fill_relation',
    hard: true,
    when: [...REASONING_PATHS_FILL_RELATION_WHEN],
    about: [...REASONING_PATHS_FILL_RELATION_ABOUT],
    require_any: ['补', '结构', '关系', '出发', '意思', '怎么'],
    answer_from: ['补关系怎么做', '结构怎么改'],
    append: REASONING_PATHS_FILL_RELATION_APPEND,
  },
  {
    id: 'structure_add_relation',
    hard: true,
    when: [...STRUCTURE_ADD_RELATION_WHEN],
    about: [...STRUCTURE_ADD_RELATION_ABOUT],
    require_any: ['关系', '连', '拖', '类', '结构'],
    exclude_when: ['情节', '状态机', '转移', '保存情节', '推理路径', '下一跳', '补关系'],
    answer_from: ['结构怎么改'],
    append: STRUCTURE_ADD_RELATION_APPEND,
  },
  {
    id: 'plot_edit_save',
    hard: true,
    when: [...PLOT_EDIT_WHEN],
    about: [...PLOT_EDIT_ABOUT],
    require_any: ['状态', '转移', '拖', '情节', '保存', '动作'],
    exclude_when: ['推理路径', '下一跳', '结构关系', '类关系'],
    answer_from: ['情节怎么改'],
    append: PLOT_EDIT_APPEND,
  },
  {
    id: 'paths_add_node',
    hard: true,
    when: [...REASONING_PATHS_ADD_NODE_WHEN],
    about: [...REASONING_PATHS_ADD_NODE_ABOUT],
    require_any: ['加', '节点', '一步', '下一跳', '接'],
    exclude_when: [...REASONING_PATHS_ADD_NODE_EXCLUDE_WHEN],
    answer_from: ['推理路径怎么改'],
    append: REASONING_PATHS_ADD_NODE_APPEND,
  },
  {
    id: 'paths_anti_drag_generate',
    hard: true,
    when: ['新建关系', '发明关系', '点生成', '生成保存', '点「生成」', '点"生成"', '当保存'],
    about: ['推理路径', 'paths', 'reasoning', '路径', '诊断路径'],
    require_any: ['生成', '新建', '发明', '保存'],
    answer_from: ['推理路径怎么改', '画布模式'],
    append:
      '硬纠偏：推理路径画布只能沿结构已有关系拼链，不能新建类关系；保存按钮是「保存（供 FDE 诊断用）」，禁止把「生成」当成保存。',
  },
  {
    id: 'canvas_anti_generate_as_save',
    hard: true,
    when: ['点生成', '生成保存', '点「生成」', '点"生成"', '当保存'],
    about: ['结构', '情节', '画布', '状态机', '类关系'],
    require_any: ['生成', '保存'],
    answer_from: ['结构怎么改', '情节怎么改'],
    append:
      '硬纠偏：结构保存靠关系/类弹窗确认；情节保存点「保存情节」。禁止把「生成」当成保存。',
  },
];

export const KNOWLEDGE_LIBRARY_GLOSSARY: Gloss[] = [
  {
    term: '知识库',
    aliases: ['/knowledge/library', '知识检索'],
    meaning: '检索轨：向量检索资料 / Wiki 阅读 / Vault 原始文件；不是业务本体编辑，也不是新建 FDE 客户',
  },
  { term: '检索资料', aliases: ['向量'], meaning: '向量检索页签' },
  { term: '阅读资料', aliases: ['Wiki'], meaning: 'Wiki 页阅读' },
  { term: '原始文件', aliases: ['Vault'], meaning: 'Vault 原始文件浏览' },
];

export const ORG_PILOT_GLOSSARY: Gloss[] = [
  {
    term: '组织试点',
    aliases: ['/org/pilot', 'Org 试点', 'Org M4'],
    meaning:
      'it-ops 组织目标/闸门/周 KPI 与签收准备；不是 FDE①「新建客户 Profile」，也不是多租户管理',
  },
  {
    term: '开跑',
    aliases: ['start run', 'POST /goals'],
    meaning: '通过组织目标 runs API 启动本周运行；无第二套 runner',
  },
  {
    term: 'FDE 客户 Profile',
    aliases: ['新建客户', '/diagnostics/fde'],
    meaning: '现场交付客户上下文在 FDE 工作台①业务认知创建；勿在本页找「新建客户」',
  },
];

export const governanceGlossaryText = () => pack(GOVERNANCE_GLOSSARY);
export const alertsGlossaryText = () => pack(ALERTS_GLOSSARY);
export const diagnosticsGlossaryText = () => pack(DIAGNOSTICS_GLOSSARY);
export const runsGlossaryText = () => pack(RUNS_GLOSSARY);
export const observabilityGlossaryText = () => pack(OBSERVABILITY_GLOSSARY);
export const ontologyGlossaryText = () => pack(ONTOLOGY_GLOSSARY);
export const productionDepthGlossaryText = () => pack(PRODUCTION_DEPTH_GLOSSARY);
export const evolutionStatusGlossaryText = () => pack(EVOLUTION_STATUS_GLOSSARY);
export const approvalGlossaryText = () => pack(APPROVAL_GLOSSARY);
export const sessionsGlossaryText = () => pack(SESSIONS_GLOSSARY);
/** 默认 2800：howto 字段已优先进 pageData；过短会截掉「添加一条诊断路径」等锚点。 */
export const knowledgeBusinessGlossaryText = (maxLen = 2800) =>
  pack(KNOWLEDGE_BUSINESS_GLOSSARY, maxLen);
export const knowledgeLibraryGlossaryText = () => pack(KNOWLEDGE_LIBRARY_GLOSSARY);
export const orgPilotGlossaryText = () => pack(ORG_PILOT_GLOSSARY);
