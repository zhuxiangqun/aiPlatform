/**
 * FDE 工作台 Layer A：小朱 consultantGuides（跟画面一起维护）。
 * 管线只认通用协议，不内置「交付计划」特判。
 *
 * 「下一步」用 intent: next_step 绑 deliveryPlanNextStep 实况，
 * 不靠「上传/文件/已载入」关键词穷举。
 *
 * 推理路径加节点：hard 只指路 + SSOT 短句；步骤细节在业务说明书页。
 */
import {
  REASONING_PATHS_ADD_NODE_ABOUT,
  REASONING_PATHS_ADD_NODE_APPEND_FROM_FDE,
  REASONING_PATHS_ADD_NODE_EXCLUDE_WHEN,
  REASONING_PATHS_ADD_NODE_WHEN,
} from '../Knowledge/reasoningPathsHowto';

export const FDE_CONSULTANT_GUIDES = [
  {
    id: 'clear_uploaded_requirement',
    when: ['删除', '清除', '删掉', '去掉', '移除', '没有看到', '找不到', '哪有'],
    about: ['需求文件', '已上传', '已载入', '上传', '删除按钮', '文件'],
    require_any: ['删', '清除', '按钮', '怎么', '如何', '画面'],
    answer_from: ['清除已载入需求怎么做'],
    append:
      '先指路「清除已载入」按钮，再补一句：清草稿不影响已生成计划。不要只复述「可以删/留底」却不说点哪里。',
  },
  {
    id: 'delivery_plan_done',
    when: ['做完', '完成了', '完成了吗', '做完了吗', '好了吗', '结束了吗'],
    about: ['交付计划', '计划', '实施计划'],
    require_any: ['做完', '完成', '好了', '结束'],
    exclude_when: ['如何得到', '如何生成', '怎么得到'],
    answer_from: ['交付计划是否做完', '交付计划下一步'],
    append:
      '已生成≠做完。禁止仅因「已有交付计划」就答「做完了」；必须以「交付计划是否做完」实况（含完成度%）为准。',
  },
  {
    id: 'where_phases_acceptance',
    when: ['哪里看', '在哪里', '哪看', '在哪看', '怎么看', '从哪看'],
    about: ['阶段', '交付物', '验收', '口径', '宣称', 'ICC', '并发'],
    require_any: ['哪', '怎么看', '阶段', '交付物', '验收'],
    answer_from: ['阶段交付物验收在哪看', '宣称边界落点怎么核', '诚实锁怎么改'],
    append:
      '诚实说画面结构：展开阶段看步骤与 ops；无「交付物/验收」独立栏。宣称边界改顶栏诚实锁即可。勿说「在阶段里补验收再保存」——本页无该编辑入口。',
  },
  {
    id: 'claim_in_which_step',
    when: ['哪个步骤', '哪一步', '分别在', '落在哪', '在哪一项', '具体说'],
    about: ['验收', '宣称', '口径', 'ICC', '并发', '授权', '通过率', '步骤', 'GP'],
    require_any: ['哪', '分别', '具体', '步骤', 'GP', '项'],
    answer_from: ['宣称边界落点怎么核', '交付计划阶段大纲', '交付计划诚实锁'],
    append:
      '只根据阶段大纲/诚实锁/用户贴文里出现的标题作答。贴文没有宣称边界关键字就说「这段没有落点」，禁止编造「在 GP1/GP2 里」。',
  },
  {
    id: 'edit_honesty_locks',
    when: ['能改', '可以改', '怎么改', '如何改', '修改', '编辑', '改一下', '改掉'],
    about: ['诚实锁', '宣称边界', '宣称'],
    require_any: ['改', '编辑', '修改'],
    answer_from: ['诚实锁怎么改', '交付计划诚实锁'],
    append:
      '能改：指顶栏「编辑诚实锁」→改条文→保存，不必重新生成计划。不要说「只能重跑生成」或「不能改」。',
  },
  {
    id: 'get_delivery_plan',
    when: [
      '如何得到',
      '如何生成',
      '怎么得到',
      '怎样得到',
      '如何出',
      '怎么出',
      '如何通过',
      '怎样通过',
      '得到一个',
      '得到一份',
      '得到以个',
      '出一个',
      '出一份',
    ],
    about: ['交付计划', '生成计划', '实施计划'],
    exclude_when: ['已经生成', '已生成', '正确吗', '对不对', '下一步', '下面'],
    answer_from: ['生成计划怎么做'],
    append: '进场确认是计划生成之后的锁定，你这句问的是出计划，生成即可。后续页签等你追问再讲。域名显示名不是客户，勿把域名当可切客户。',
  },
  {
    id: 'after_delivery_plan',
    when: ['正确吗', '对不对', '合不合理', '靠谱吗'],
    require_about: ['交付计划', '计划'],
    require_any: ['正确', '对不对', '合不合理', '靠谱'],
    answer_from: ['交付计划下一步', '进场确认怎么做'],
    append: '计划对不对要对照本页阶段与需求要点。我不能替你签发「计划正确」，请你在计划区核对覆盖是否够。',
  },
  {
    id: 'page_next_step',
    intent: 'next_step',
    exclude_when: ['删除', '清除', '删掉', '去掉', '移除', '如何得到', '如何生成', '怎么得到'],
    answer_from: ['交付计划下一步'],
    append:
      '只按本页「交付计划下一步」实况指路。有计划时先核对计划，再谈 Gate0；不要把「下一步」直接说成「立刻进场锁定」。宣称边界/验收口径进计划阶段，勿默认塞进客户 Profile。',
  },
  {
    id: 'paths_add_node',
    hard: true,
    when: [...REASONING_PATHS_ADD_NODE_WHEN],
    about: [...REASONING_PATHS_ADD_NODE_ABOUT],
    require_any: ['加', '节点', '一步', '下一跳', '接', '推理'],
    exclude_when: [...REASONING_PATHS_ADD_NODE_EXCLUDE_WHEN],
    answer_from: ['推理路径怎么改'],
    append: REASONING_PATHS_ADD_NODE_APPEND_FROM_FDE,
  },
] as const;
