/**
 * 进化运营 Layer A：consultantGuides（跟画面一起维护）。
 * 「进化得怎么样」以本页数字为准，口令 Tool 次之。
 */
export const EVOLUTION_CONSULTANT_GUIDES = [
  {
    id: 'how_is_evolution',
    when: ['怎么样', '如何了', '现状', '进度', '多少条'],
    about: ['进化', '自进化', '台账', '待批'],
    require_any: ['怎么样', '现状', '进度', '多少', '状态'],
    exclude_when: ['扫描领域', '准备试点', '批准第'],
    answer_from: ['待批提案数', '已应用提案数', '达标目标数', '目标总数', '宣称E5', '改生产选模'],
    append:
      '以上是本页此刻数字。不宣称已达 E5，也没有改生产选模。要批准请在待批列表操作。',
  },
  {
    id: 'how_to_gate',
    when: ['怎么批', '如何批准', '在哪批准', '怎样批准', '怎么拒绝', '怎么回滚'],
    about: ['提案', '待批', '进化', '回滚'],
    require_any: ['批', '拒绝', '回滚'],
    exclude_when: ['批准第'],
    answer_from: ['待批提案数', '已应用提案数'],
    append:
      '待批在本页列表点批准或拒绝，拒绝必须填原因。只有已应用才能回滚。口令「批准第N条」需要登录。',
  },
] as const;
