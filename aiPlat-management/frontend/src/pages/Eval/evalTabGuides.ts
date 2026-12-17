/**
 * Plain-language guides for Eval Center tabs (local-first; honesty intact).
 * 页签真名 SSOT: ./evalTabs.ts。词义走知识层，不维护平行名词表。
 * title 必须与 evalTabs.label 一致（有测试门禁）。
 */
import { EVAL_TABS, evalTabLabel } from './evalTabs';

export type EvalTabGuide = {
  title: string;
  /** Plain: what this tab is for */
  what: string;
  /** Optional: why the feature exists (product intent) */
  why?: string;
  /** What you can do here / which buttons */
  can: string;
  /** What NOT to claim from this tab */
  not: string;
};

export const EVAL_TAB_GUIDES: Record<string, EvalTabGuide> = {
  overview: {
    title: '总览',
    what: '主路径＝成果物 + 验管道；Subject / 实验是枢纽；「更多」里是复核门禁等治理面。',
    why: '混在一起会以为管道 runner 在评产品；其实那些是自检。扩展靠 SubjectAdapter / Case Pack，不加新 Tab。',
    can: '点卡片进 Agent / Skill / 生成应用 / 验管道；快捷条进复核/门禁/Case Pack/Subject/实验。',
    not: '管道 succeeded ≠ 产品已评准。',
  },
  labs: {
    title: '实验与看板',
    what: 'P4 / G2b / Arena / Evidence 等实验面入口；不堆在顶栏下拉。',
    why: '低频实验与日常成果物评测分开，避免导航墙。',
    can: '点卡片进入各实验面板；题目维护 / Method轨也挂在本页「其它治理」。',
    not: '实验绿 ≠ 准确率 / 外部授权。',
  },
  sets: {
    title: '评测集',
    what: '维护评测题目/样本集合（Core EvalStore：新建 set、追加 task、导入黄金集）。',
    can: '创建 set、向选中 set 追加 task、导入 code-review-gold / Bootstrap E3。',
    not: '有评测集 ≠ 已经证明模型准；尚无画面改删已有条目。',
  },
  review: {
    title: '复核',
    what: '人工标定/裁决题目标签（G2a 工程校准）。',
    can: '处理待复核项；必要时锁定 v0 黄金集。',
    not: '单人复核没有一致性 κ；lock-v0 只锁本地黄金集，不是准确率。',
  },
  gates: {
    title: '门禁',
    what: '本机「过不过」的工程门（gate_claim）。',
    can: '跑/查看本地门禁结果，用于开发自检。',
    not: '本机门禁通过 ≠ 外部/staging/生产已授权。',
  },
  'typed-plan': {
    title: '对象Plan',
    what:
      '通用对象 Plan 链：prompt/workflow/model/dataset/system 的 *-plan-exam，以及 L5 claims_gate 门槛核对。',
    why: 'Object Contract §0.8 Runner 与 §0.9 解禁门禁的操作面；与 Agent 冒烟 / 页面 Prompts 分列。',
    can:
      '选对象类型跑 dry/live Plan exam；填写范围字段核对 claims_gate（默认不解禁；可本机镜像或调 API）。',
    not:
      'Plan exam 绿 ≠ 准确率；fixture dry ≠ 真实宿主；勾选 explicit_authorize 也不自动改正式报告 claim。',
  },
  'case-packs': {
    title: 'Case Pack',
    what: '工作区 Case Pack 工厂：草稿扩题、人审、freeze、version++、coverage、变异/trace/holdout、LLM 候选、校准闭环。',
    why: 'Plan v2 的题库载体；frozen 保可比，L3 generated/trace 保发现，均默认不可 claim。',
    can: '选档含各 Subject smoke/regression/benchmark；Compile Profile / Run dry / 一键 Compile+Run dry；draft→review→freeze；holdout；coverage/heatmap/fill 与 P4/P5 readiness。',
    not: 'freeze ≠ 准确率；校准 ≠ accuracy_claim；generated/trace 不可 freeze 入 claim；Profile exam ≠ claim。',
  },
  'case-editor': {
    title: '题目维护',
    what: '能力题库编辑器：只读浏览 repo seeds；在命名工作区 draft pack 上增删改 case（含 test_purpose）。',
    why: '题目是评测一等资产，应可在管理端维护，而不是改 Python。',
    can: 'Open draft（种子→draft / frozen→bump）；列表筛选；JSON 编辑 upsert/delete；再走 Case Pack 人审/freeze。',
    not: '不直接改 git seeds；freeze ≠ 准确率；A3–A5/A8/A9 仍不可写入 in-scope。',
  },
  reports: {
    title: '报告',
    what: '查看已落库的评测报告与趋势（只读为主）。',
    can: '对照同版本报告、查证据摘要。',
    not: '报告分数默认不能写成 accuracy；跨版本分数不可直接比。',
  },
  'method-track': {
    title: 'Method轨',
    what: 'Arena / G2b / S1 方法目录——强制与 SubjectAdapter 分离（ADR）。',
    can: '查看方法轨种类、诚实声明，以及已注册 Subject 对照。',
    not: '方法不等于对象类型；不可升 Subject / OBJECT_TYPES，也不宣称 accuracy。',
  },
  'subject-regression-inventory': {
    title: 'Subject Inventory',
    what: 'Subject 回归总入口：配额/draft/profile 矩阵；各 *Regression 面板从这里点进去，不堆在顶栏下拉。',
    can: '一眼看齐/缺口、content_purpose_ready、profile_complete、workspace_promoted、last_exam；Promote；点行进各 Subject 面；Compile+Exam dry / live·smoke·4。',
    not: '总览齐 ≠ claim；dry/live·smoke ≠ accuracy / Certification；last_exam 绿 ≠ 可宣称；Arena/G2b/S1 不在此表。',
  },
  'p1-regression': {
    title: 'P1 Regression',
    what: 'agent.regression.v1 就绪盘点：配额是否齐、人审 purpose_ok/freeze 是否挡住 profile_complete。',
    can: '看 review 分布、按能力 draft 清单、checklist/blockers；深链到 Case Pack / 题目维护。',
    not: '配额齐 ≠ 已冻结；清单样本 ≠ 全量审完；Promote/freeze ≠ accuracy / Certification。',
  },
  'prompt-regression': {
    title: 'Prompt Regression',
    what: 'prompt.regression.v1 题库配额盘点（PROMPT_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / Prompts / Agent P1。',
    not: '配额齐 ≠ live Prompt 准确率；fixture 词面通过 ≠ claim；pack draft ≠ Certification。',
  },
  'workflow-regression': {
    title: 'Workflow Regression',
    what: 'workflow.regression.v1 题库配额盘点（WORKFLOW_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Prompt Regression。',
    not: '配额齐 ≠ live Workflow 准确率；fixture 词面通过 ≠ claim；pack draft ≠ Certification。',
  },
  'model-regression': {
    title: 'Model Regression',
    what: 'model.regression.v1 题库配额盘点（MODEL_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Workflow Regression。',
    not: '配额齐 ≠ live Model 准确率；fixture 词面通过 ≠ claim；pack draft ≠ Certification。',
  },
  'tool-regression': {
    title: 'Tool Regression',
    what: 'tool.regression.v1 题库配额盘点（TOOL_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Model Regression。',
    not: '配额齐 ≠ live tools / real MCP；mock tool_trace 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'session-regression': {
    title: 'Session Regression',
    what: 'session.regression.v1 题库配额盘点（SESSION_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Model Regression。',
    not: '配额齐 ≠ 长程 Agent 记忆；fixture 多轮 exact ≠ claim；pack draft ≠ Certification。',
  },
  'kb-regression': {
    title: 'KB Regression',
    what: 'kb.regression.v1 题库配额盘点（KB_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Tool Regression。',
    not: '配额齐 ≠ live RAG 准确率；fixture hits 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'code-review-regression': {
    title: 'Code Review Regression',
    what: 'code_review.regression.v1 题库配额盘点（CODE_REVIEW_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Tool Regression。',
    not: '配额齐 ≠ live autoreview 准确率；fixture findings/gold 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'multi-agent-regression': {
    title: 'Multi-Agent Regression',
    what: 'multi_agent.regression.v1 题库配额盘点（MULTI_AGENT_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Session Regression。',
    not: '配额齐 ≠ live multi_agent runtime；fixture handoff 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'skill-regression': {
    title: 'Skill Regression',
    what: 'skill.regression.v1 题库配额盘点（SKILL_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 评测 Skill / Prompt Regression。',
    not: '配额齐 ≠ live core_skill_execute；lexical fixture 通过 ≠ claim；≠ EvalSkillsPanel skill_evals 准确率；pack draft ≠ Certification。',
  },
  'generated-app-regression': {
    title: 'Generated-App Regression',
    what: 'generated_app.regression.v1 题库配额盘点（GENERATED_APP_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 评测生成应用 / Skill Regression。',
    not: '配额齐 ≠ live Pi host / runs_eval；lexical fixture 通过 ≠ claim；≠ EvalGeneratedAppsPanel 准确率；pack draft ≠ Certification。',
  },
  'api-regression': {
    title: 'API Regression',
    what: 'api.regression.v1 题库配额盘点（API_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Generated-App Regression。',
    not: '配额齐 ≠ live external_pull / chat_pull；lexical fixture 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'dataset-regression': {
    title: 'Dataset Regression',
    what: 'dataset.regression.v1 题库配额盘点（DATASET_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / API Regression。',
    not: '配额齐 ≠ typed Plan dataset_assert / fixture_table；lexical fixture 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'system-regression': {
    title: 'System Regression',
    what: 'system.regression.v1 题库配额盘点（SYSTEM_V1_CAPS×5）与 draft 人审清单。',
    can: '看各能力 have/quota、review 分布、draft 样本；深链 Case Pack / 对象 Plan / Dataset Regression。',
    not: '配额齐 ≠ system_plan_ops / mixed runtime_parts；lexical fixture 通过 ≠ claim；pack draft ≠ Certification。',
  },
  'p4-status': {
    title: 'P4 Benchmark',
    what: 'agent.benchmark.v1 配额/holdout 与 judge 工程条（agreement）诚实快照。',
    can: '看 benchmark 配额是否齐、holdout 规模、judge bar；深链 Case Pack / P1。',
    not: '配额齐 ≠ accuracy；工程条达标 ≠ claim；ADR §6.2 阈值仍待业主拍板。',
  },
  g2b: {
    title: 'G2b',
    what: '双人盲标一致性（κ）收口面板——看标注员是否彼此一致。',
    can: '查看 scoped n=100 的 κ/通过率等汇总。',
    not: 'κ 是「人与人是否一致」，不是「模型准不准」。',
  },
  preference: {
    title: 'Preference',
    what: '偏好对（A/B 哪边更好）的汇总，偏产品口味而非对错题。',
    can: '查看偏好对数量与报告事实。',
    not: '偏好胜出 ≠ 准确率，也不替代 G2b。',
  },
  scorecard: {
    title: 'Scorecard',
    what: '能力成熟度打分卡（功能覆盖/证据是否齐）。',
    can: '看各项工程能力是否达到本地门槛。',
    not: '高分不等于 accuracy；功能分 ≠ 模型准。',
  },
  evidence: {
    title: 'Evidence',
    what: '证据树/审计清单：材料齐不齐。',
    can: '核对缺什么证据、哪些条目已就位。',
    not: '证据齐全 ≠ 准确率宣称。',
  },
  worksheets: {
    title: 'Worksheets',
    what: '给人填的工作表/发卷预览（人工标注用）。',
    can: '生成或预览空白包、发卷说明。',
    not: '空白包本身不算 κ，也不算准确率。',
  },
  agents: {
    title: '评测 Agent',
    what:
      '评测对象＝命名工作区本机 Agent，或外部拉模式 HTTP 目标（对话文本）。框架三层：维度（8 维+专项切片）/ 方法 / 结论。',
    why: '成果物入口之一；讨论「评什么」8 维较全，可发布方案还需判分可靠性、长程与线上证据。',
    can:
      '本机：选用例集预检/正式评测/本地标准冒烟；冒烟矩阵 fail/warn→待处理清单点「去单卷看」；外部：登记目标→预检/live 拉；看可归因与本工作区历史（ext:{id}）。问错误原因时优先看本页 smokeIssue*，勿默认跳 /diagnostics/runs。',
    not:
      '外部拉工具序(IN_ORDER) ≠ 副作用充分；≠ 本机 ReAct；覆盖现状 ≠ 评测充分；工程分 ≠ 可发布；≠ 准确率认证；≠ Skill/生成应用；冒烟维度告警 ≠ 平台 runs 执行失败。',
  },
  skills: {
    title: '评测 Skill',
    what: '评测对象＝已登记的 Skill suite（platform skill_evals）。选 suite → 跑 → 看 run/results。',
    why: '与 Agent 同级的成果物入口；评触发/质量套件，不是 Docker fixture。',
    can: '刷新 suite 列表；跑 heuristic suite；查看 metrics 与 case 结果表。',
    not: '≠ 验管道「Skill 管道」fixture；无 suite 时需先 API upsert；成功 ≠ 准确率认证。',
  },
  apps: {
    title: '评测生成应用',
    what: '评测对象＝生成应用某次 Run（run_id）。走 runs_eval：最新评测 / 自动评测。',
    why: '与 Agent 同级的成果物入口；身份权威是 run_id，不是 Agent 榜。',
    can: '粘贴 run_id；可选 project_id；查看 latest 或触发 autoEvaluate。',
    not: '≠ Agent 工程分；≠ 管道自检；报告字段随 runs_eval 原生形状，非可归因 v0。',
  },
  knowledge: {
    title: 'Knowledge',
    what: '知识库检索类评测（kb_rag）。',
    can: '在 Job 平面 enqueue；或跳转知识库管理页。',
    not: '样本库空会失败；结果仍非 accuracy。',
  },
  prompts: {
    title: 'Prompts',
    what: 'Prompt 模板版本对比评测。',
    can: '指定两版模板 enqueue；或打开模板管理。',
    not: 'A 版分数高于 B ≠ 业务已验证准确。',
  },
  pipe: {
    title: '验管道',
    what:
      '管道自检：下拉选 runner（Code-review / 小朱答法 / Session / Skill…）。多是 match-only/fixture，不评产品准确率。',
    why:
      '扩展只改 runner 注册表，不加主路径 Tab。',
    can:
      '选 runner → Run match-only / Enqueue。小朱答法金标另有 Run live smoke 与「小朱配额盘」链。',
    not:
      '管道绿 ≠ 产品已评准；match-only ≠ 热路径准；≠准确率。',
  },
  'xiaozhu-regression': {
    title: '小朱配额盘',
    what:
      '小朱 Subject 配额（XIAOZHU_V1_CAPS×5）+ fixture/live；从 Subject Inventory 进入，不是顶栏总闸。',
    why:
      '配额权威面。日常：验管道选「小朱答法金标」即可 match-only / live smoke。',
    can:
      '看 have/quota/gaps；Run fixture smoke / Run live smoke（claim=false）。',
    not:
      '配额齐 ≠ live 通；live smoke 绿 ≠ 准确率；claim/cert 恒 false。',
  },
  arena: {
    title: 'Arena',
    what: '两个回答比长短的烟雾测试（length smoke），不是质量裁判。',
    why: '先确认 Arena runner / 盲评展示链路能 enqueue，再谈真质量对比。',
    can: 'Enqueue 看 job 是否成功；盲评结果只作证据展示。',
    not: '更长/胜出 ≠ 质量更好；不打开质量门禁。',
  },
  research: {
    title: 'P2 Research',
    what: '上下文 / 记忆持久化 / 自学习 三项工程 fixture 门。',
    can: '分别 Enqueue，确认本机门禁脚本对应路径可跑。',
    not: '不等于生产 Memory 写回或自学习已授权上线。',
  },
  settings: {
    title: '设置',
    what: 'G2c 等本地评测设置与自洽报告开关。',
    can: '查看/触发本地设置项（仍受诚实约束）。',
    not: '改设置不会把 accuracy_claim 变成 true。',
  },
};

/**
 * 评测中心 → 小朱 pageData：只报短事实（词义走知识层）。
 * what/can/why/not 留在 EvalTabGuide UI；定向靠 purpose + DOM，不靠说明书键。
 */
export function evalConsultantPageData(input: {
  tabId: string;
  upstreamMode?: string | null;
  accuracyClaim?: boolean;
  g2aReady?: boolean;
  v0Locked?: boolean;
  pending?: number | null;
  setsCount?: number;
  gatesCount?: number;
  selectedRunner?: string | null;
  runnerTitle?: string | null;
}): Record<string, unknown> {
  const g = EVAL_TAB_GUIDES[input.tabId];
  const uiLabel = evalTabLabel(input.tabId) || g?.title || input.tabId;
  // 小朱配额盘只在相关上下文进顾问目录，免「评什么都看见小朱」
  const catalog = EVAL_TABS.filter((t) => {
    if (t.id !== 'xiaozhu-regression') return true;
    return input.tabId === 'xiaozhu-regression' || input.selectedRunner === 'xiaozhu_answer_gold';
  })
    .map((t) => t.label)
    .join('、');
  const runnerId = String(input.selectedRunner || '').trim();
  const runnerTitle = String(input.runnerTitle || '').trim();
  return {
    route: '/eval',
    screen: '评测中心',
    purpose: `评测中心 · ${uiLabel}`,
    selectedTab: input.tabId,
    tabTitle: uiLabel,
    honesty:
      'accuracy_claim=false；κ≠准确率；gate≠外部授权；fixture≠真实准确',
    upstream: input.upstreamMode || 'unknown',
    accuracyClaim: String(Boolean(input.accuracyClaim)),
    g2aReady: String(Boolean(input.g2aReady)),
    v0Locked: String(Boolean(input.v0Locked)),
    pending: input.pending ?? '—',
    setsGates: `${input.setsCount ?? 0}/${input.gatesCount ?? 0}`,
    ...(runnerId ? { selectedRunner: runnerId } : {}),
    ...(runnerTitle ? { runnerTitle } : {}),
    guideCatalog: catalog.slice(0, 600),
  };
}
