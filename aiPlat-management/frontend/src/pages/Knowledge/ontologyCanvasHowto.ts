/**
 * 统一画布「结构 / 情节」步骤答法 SSOT（与 reasoningPathsHowto 同模式）。
 *
 * 口径：先讲 FDE 在需求/业务上该补什么，再讲画面怎么点。
 * UI 顶栏 / reportPageData / Layer A glossary / hard 答法包必须 import，禁止平行抄写。
 *
 * 守卫：`ontologyCanvasHowto.test.ts`。
 */

/** 注入 pageData「结构怎么改」。 */
export const STRUCTURE_CANVAS_HOWTO =
  '「结构」=把需求里的业务对象与彼此关联写进说明书（有哪些类、谁连谁）。'
  + '业务上：先对照需求确认对象与关联；画面上：顶栏点「结构」，按住类节点把手拖到另一类→弹窗起英文关系 id（如 employs，是新建不是挑已有）→保存。'
  + '「+ 类」补新业务对象；双击类可进「情节」写生命周期。权威写入域 YAML。'
  + '日常灌实例请用「从文档生成」。禁止点「生成」当保存。';

/**
 * 推理路径紫框「无下一跳」空态（FDE/需求口径；UI 与答法包共用）。
 * Args 形参由调用方代入类名。
 */
export function reasoningPathNoHopMessage(className: string): string {
  const c = (className || '').trim() || '当前业务对象';
  return (
    `需求缺口：从「${c}」出发还查不到下游业务对象，诊断调查链在这里断了。`
    + '先对照需求想清它接下来应关联什么（如合同/项目/岗位）→ 顶栏切「结构」把这条业务关联建上并保存'
    + '→ 再回「推理路径」接「下一跳」；若调查本不该从它起，就换一个需求上的起点对象。'
  );
}

/** 从推理路径「无出边」跳来时的补关系说明（先需求含义，再操作；可与 paths SSOT 交叉引用）。 */
export const STRUCTURE_FILL_RELATION_HOWTO =
  '紫框提示「需求缺口：从某对象出发还查不到下游」=说明书还没写清「诊断时从这个业务对象还能查到什么」，不是按钮坏了。'
  + 'FDE 要做的：①对照需求确认下游应关联哪些对象②顶栏切「结构」，从该对象把手拖到目标对象，弹窗起英文关系名并保存'
  + '③切回「推理路径」，左侧再点选原路径，紫框会出现「下一跳」再点它④点「保存（供 FDE 诊断用）」后回 FDE ③ 重跑诊断。'
  + '若需求上调查本不该从它起，换起点即可。禁止在路径里手填关系名，禁止把「生成」当保存。';

/** 注入 pageData「情节怎么改」。 */
export const PLOT_CANVAS_HOWTO =
  '「情节」=把需求里业务对象的生命周期写进说明书（状态怎么流转、何时触发动作）。'
  + '业务上：先定该类有哪些状态、如何转移；画面上：顶栏「情节」选类（或从结构双击），拖状态、从右把手连转移；转移可挂 action_id；改完点「保存情节」。'
  + '≠推理路径（诊断调查链）、≠知识图实例。禁止点「生成」当保存；高级编辑里的「保存类」是深链备用入口。';

export const STRUCTURE_CANVAS_GLOSS_MEANING =
  '画布·结构：按需求写清业务有哪些对象、彼此怎么关联。' + STRUCTURE_CANVAS_HOWTO;

export const PLOT_CANVAS_GLOSS_MEANING =
  '画布·情节：按需求写清业务对象生命周期（状态/转移+动作）。' + PLOT_CANVAS_HOWTO;

/** 顶栏短提示。 */
export const STRUCTURE_CANVAS_PANEL_HINT =
  '当前：按需求写业务对象与关联。把手拖线=新建关联；日常写实例请用「从文档生成」。';

export const PLOT_CANVAS_PANEL_HINT =
  '当前：按需求写对象生命周期（状态/转移）。点「保存情节」写入说明书；不是诊断调查链，也不是知识图实例。';

/** 拖拽总答法（结构 vs 情节 vs 路径一眼分清）。 */
export const CANVAS_DRAG_GLOSS_MEANING =
  '结构：按需求建业务对象关联（把手拖线）。'
  + '情节：按需求写状态流转（拖状态/连转移→「保存情节」）。'
  + '推理路径：按需求写诊断调查链（点「下一跳」，只连说明书已有关联）。'
  + '禁止把「生成」当成任一模式的保存。';

/**
 * hard append 只补纠偏；正文由 answer_from→structureHowTo / plotHowTo 注入，勿整段复读。
 */
export const STRUCTURE_ADD_RELATION_APPEND =
  '先想清需求上谁连谁，再拖线；勿把「生成」当保存。灌实例请去「从文档生成」。';

export const PLOT_EDIT_APPEND =
  '先定需求上的状态流转，再拖连；改完点「保存情节」。勿把「生成」当保存，也勿指去推理路径。';

export const STRUCTURE_ADD_RELATION_WHEN = [
  '加关系',
  '新建关系',
  '连线',
  '拖线',
  '怎么连',
  '如何连',
  '添加类',
  '加类',
  '怎么拖',
] as const;

export const STRUCTURE_ADD_RELATION_ABOUT = [
  '结构',
  'structure',
  '类关系',
  '关系',
  '类',
] as const;

export const PLOT_EDIT_WHEN = [
  '状态机',
  '加状态',
  '加转移',
  '拖节点',
  '怎么拖',
  '如何拖',
  '保存情节',
  '挂动作',
  'action_id',
] as const;

export const PLOT_EDIT_ABOUT = [
  '情节',
  'plot',
  '状态',
  '转移',
  '生命周期',
  '状态机',
] as const;

/** 旧答法禁出现（曾把日常入口说成只有高级编辑/手动画类）。 */
export const CANVAS_HOWTO_BANNED_POSITIVE = [
  '问状态机拖拽：答高级编辑',
  '问类关系结构拖拽：答手动画类',
  '生成」保存拖拽',
] as const;

export const STRUCTURE_REQUIRED_PHRASES = ['结构', '把手', '生成', '英文关系'] as const;
export const PLOT_REQUIRED_PHRASES = ['情节', '保存情节', '生成'] as const;
