/**
 * Agents 页短实况（reportPageData）。
 * 词义走知识层；定向靠 purpose + DOM，不塞 what/can/not 说明书键。
 */

/** Compact payload helper for PageDataBridge. */
export function agentsConsultantPageData(input: {
  totalAgents: number;
  statusCount: Record<string, number>;
  running: number;
  ready: number;
  error: number;
}): Record<string, unknown> {
  return {
    screen: '应用库 · Agent',
    purpose: '应用库 Agent：角色注册与生命周期',
    totalAgents: input.totalAgents,
    statusCount: input.statusCount,
    running: input.running,
    ready: input.ready,
    error: input.error,
  };
}
