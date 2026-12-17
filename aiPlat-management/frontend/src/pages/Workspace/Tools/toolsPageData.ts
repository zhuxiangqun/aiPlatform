/**
 * Tools 页短实况（reportPageData）。
 * 词义走知识层；定向靠 purpose + DOM，不塞 what/can/not 说明书键。
 */

export function toolsConsultantPageData(input: {
  totalTools: number;
  statusCount: Record<string, number>;
}): Record<string, unknown> {
  return {
    screen: '应用库 · Tool',
    purpose: '应用库 Tool：原子副作用出口',
    totalTools: input.totalTools,
    statusCount: input.statusCount,
  };
}
