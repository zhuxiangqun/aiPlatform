/**
 * Skills 页短实况（reportPageData）。
 * 词义走知识层；定向靠 purpose + DOM，不塞 what/can/not 说明书键。
 */

/** Compact payload helper for PageDataBridge. */
export function skillsConsultantPageData(input: {
  totalSkills: number;
  statusCount: Record<string, number>;
  ready: number;
  listed: number;
  deprecated: number;
}): Record<string, unknown> {
  return {
    screen: '应用库 · Skill',
    purpose: '应用库 Skill：可复用动作与 SOP',
    totalSkills: input.totalSkills,
    statusCount: input.statusCount,
    ready: input.ready,
    listed: input.listed,
    deprecated: input.deprecated,
  };
}
