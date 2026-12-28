/**
 * Teams 页短实况（reportPageData）。
 * 词义走知识层；定向靠 purpose + DOM，不塞 what/can/not 说明书键。
 */

/** Compact payload helper for PageDataBridge. */
export function teamsConsultantPageData(input: {
  totalTeams: number;
  hasCreateButton: boolean;
}): Record<string, unknown> {
  return {
    screen: '工作区 · Teams',
    purpose: 'Teams：新建/编辑团队流水线',
    totalTeams: input.totalTeams,
    hasCreateTeam: input.hasCreateButton,
    createTeamEntry: input.hasCreateButton
      ? '本页有「新建团队」与「对话组装」'
      : '本页未见「新建团队」按钮',
  };
}
