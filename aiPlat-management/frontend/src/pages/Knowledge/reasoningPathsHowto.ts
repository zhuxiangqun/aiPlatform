/**
 * 推理路径「步骤答法」唯一真源（SSOT）。
 *
 * 口径：先讲 FDE 在需求/业务上该补什么，再讲画面怎么点。
 * UI 文案 / reportPageData / Layer A glossary / hard 答法包必须 import 这里，禁止平行抄写。
 *
 * 守卫：`reasoningPathsHowto.test.ts`（必含词 + 禁旧措辞）。
 */

import { STRUCTURE_FILL_RELATION_HOWTO } from './ontologyCanvasHowto';

/** 注入 pageData「推理路径怎么改」——操作题优先读这一条。 */
export const REASONING_PATHS_HOWTO =
  '推理路径=把「问题重构时怎么顺着业务对象查」写进说明书，供 FDE ③ 诊断用。'
  + '业务上：先定调查从哪个对象起、下一步应查到哪些关联对象；画面上：左侧选中那条路径，看画布上方紫框。'
  + '有「下一跳」就点它（或从链尾拖到半透明目标类）把调查链接上。'
  + '若紫框写「需求缺口：从…出发还查不到下游」：见「补关系怎么做」——先按需求补说明书里的业务关联，再回来接链。'
  + '「添加一条诊断路径」=新建一整条调查链，不是在旧链上加一步。写完点「保存（供 FDE 诊断用）」；禁止点「生成」、禁止中文关系名。';

/** 补关系（无下一跳时）— 与 structure SSOT 同文，避免平行抄写。 */
export const REASONING_PATHS_FILL_RELATION_HOWTO = STRUCTURE_FILL_RELATION_HOWTO;

/** 业务说明书 / FDE 名词解释共用正文。 */
export const REASONING_PATHS_GLOSS_MEANING =
  '业务说明书·推理路径：写清诊断调查链（从哪个业务对象查起、顺着哪些关联往下）。'
  + REASONING_PATHS_HOWTO
  + ' '
  + REASONING_PATHS_FILL_RELATION_HOWTO
  + ' 保存后回 FDE ③ 重跑诊断。';

/**
 * hard append：只补纠偏短句。
 * 正文已由 answer_from→reasoningPathHowTo（即 REASONING_PATHS_HOWTO）注入，禁止再整段复读。
 */
export const REASONING_PATHS_ADD_NODE_APPEND =
  '紫框在画布上方。没有「下一跳」=需求上该类还没写下游业务关联，按「补关系怎么做」先补说明书，不是手填关系名。';

export const REASONING_PATHS_FILL_RELATION_APPEND =
  '先按需求想清「还能查到什么对象」，再在「结构」里把这条业务关联建上；回推理路径才能接诊断链。这是补需求，不是修按钮。';

/** FDE 工作台 hard：先指路；步骤细节靠 glossary / 到业务页后的 reasoningPathHowTo。 */
export const REASONING_PATHS_ADD_NODE_APPEND_FROM_FDE =
  '去业务说明书→画布→推理路径：补的是「诊断怎么顺着业务查」。无下一跳=需求缺口，先补对象关联再接链。';

/** 页面顶栏说明（短）。 */
export const REASONING_PATHS_PANEL_HINT =
  '先想清：调查从哪起、下一步查什么对象；再在紫框接「下一跳」。没有下一跳=该类需求上还没写下游关联。保存后回 FDE 重跑诊断。';

/**
 * hard when：覆盖加节点问法。
 * 「没看到/找不到」勿进 hard——交给地图+LLM 据实况说有没有芯片。
 */
export const REASONING_PATHS_ADD_NODE_WHEN = [
  '加节点',
  '增加节点',
  '增加一个节点',
  '加一个节点',
  '加入新的节点',
  '加一步',
  '接上',
  '怎么加',
  '如何加',
  '下一跳',
  '节点',
] as const;

export const REASONING_PATHS_FILL_RELATION_WHEN = [
  '补关系',
  '先去结构',
  '结构补',
  '没有出发',
  '没有从此类',
  '需求缺口',
  '查不到下游',
  '诊断链',
  '怎么补',
  '如何补',
  '建关系',
  '什么意思',
] as const;

/** 用户在找控件/否定可见性时，禁止 hard 复读背稿。 */
export const REASONING_PATHS_ADD_NODE_EXCLUDE_WHEN = [
  '没看到',
  '看不到',
  '找不到',
  '在哪',
  '哪里',
  '哪有',
  '不存在',
  '灰的',
] as const;

export const REASONING_PATHS_ADD_NODE_ABOUT = [
  '推理路径',
  'paths',
  'reasoning',
  '路径',
  '诊断路径',
  '节点',
  '推理链',
] as const;

export const REASONING_PATHS_FILL_RELATION_ABOUT = [
  '结构',
  '补关系',
  '关系',
  '推理路径',
  '下一跳',
  '出边',
  '路径',
  '需求缺口',
] as const;

/** 答法/术语里禁止再出现的旧 UI 措辞（改画布后回归用）。 */
export const REASONING_PATHS_BANNED_PHRASES = [
  '表单不是图',
  '每行英文关系名',
  '每行写一句',
  '每行写关系名',
  '不能拖拽',
  '禁止拖拽连线',
  '匹配 TrainingProgram',
  '画布下方',
] as const;

/** 同步健康检查：答法文本必须出现的锚点（需求口径 + 操作锚点）。 */
export const REASONING_PATHS_REQUIRED_PHRASES = [
  '下一跳',
  '添加一条诊断路径',
  '保存（供 FDE 诊断用）',
  '画布上方',
  '需求缺口',
] as const;
