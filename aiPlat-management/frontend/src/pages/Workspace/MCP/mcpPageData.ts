/**
 * MCP 页短实况（reportPageData）。
 * 词义走知识层；定向靠 purpose + DOM，不塞 what/can/not 说明书键。
 */

export function mcpConsultantPageData(input: {
  totalServers: number;
  enabled: number;
}): Record<string, unknown> {
  return {
    screen: '应用库 · MCP',
    purpose: '应用库 MCP：外部工具服务接入',
    totalServers: input.totalServers,
    enabled: input.enabled,
  };
}
