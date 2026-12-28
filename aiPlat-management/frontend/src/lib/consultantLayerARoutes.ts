/**
 * Layer A 加深路由名单（与 XIAOZHU.md §1.4 对齐）。
 * CI：consultantLayerACoverage.test.ts 断言每条路由在源码中有 reportPageData(route)。
 *
 * 分级：
 * - deep：必须 reportPageData 短实况（进度/*下一步 等；不要求名词表）
 * - purpose_only：仅 PAGE_PURPOSE（全菜单已有门禁）
 */
export type LayerADeepRoute = {
  route: string;
  /** 人类可读；写入文档 */
  label: string;
  /** 期望出现 reportPageData 的文件 glob 提示（测试只校验字符串存在） */
  hint?: string;
};

/** §1.4 加深覆盖 — 新增高频页必须同步本表 + XIAOZHU.md */
export const LAYER_A_DEEP_ROUTES: LayerADeepRoute[] = [
  { route: '/eval', label: '评测中心', hint: 'evalTabs SSOT + 短实况' },
  { route: '/workspace/agents', label: 'Agent' },
  { route: '/workspace/skills', label: 'Skill' },
  { route: '/workspace/tools', label: 'Tool' },
  { route: '/workspace/mcp', label: 'MCP' },
  { route: '/workspace/teams', label: 'Teams', hint: '新建团队入口；≠工厂团队配置' },
  { route: '/app/factory', label: '应用工厂', hint: '阶段跟 selectedProjectPhase 实况；无固定叫法链' },
  { route: '/infra/models', label: '模型管理' },
  { route: '/governance', label: '治理仪表盘' },
  { route: '/alerts', label: '告警中心' },
  { route: '/diagnostics', label: '诊断概览' },
  { route: '/diagnostics/fde', label: 'FDE 工作台', hint: 'fdeSteps SSOT + pageData 短实况' },
  { route: '/diagnostics/runs', label: '运行记录' },
  { route: '/diagnostics/observability', label: '可观测性' },
  { route: '/diagnostics/production-depth', label: '生产深度' },
  { route: '/diagnostics/failure-domains', label: '失败域' },
  { route: '/diagnostics/session-harness', label: 'Session Harness' },
  { route: '/diagnostics/evolution-status', label: '进化运营', hint: 'EvolutionStatus.tsx' },
  { route: '/ontology-editor', label: '本体编辑器（可重定向到 knowledge/business?tab=editor）' },
  { route: '/approval', label: '资产审批' },
  { route: '/app/sessions', label: '会话管理' },
  // 存量回填：易与 FDE/租户混淆的高频页
  { route: '/knowledge/business', label: '业务说明书', hint: 'BusinessOntologyShell' },
  { route: '/knowledge/library', label: '知识库', hint: 'KnowledgeLibraryShell' },
  { route: '/org/pilot', label: '组织试点', hint: 'OrgPilotPage；≠ FDE 客户 Profile' },
];

export const LAYER_A_DEEP_ROUTE_PATHS: string[] = LAYER_A_DEEP_ROUTES.map((r) => r.route);
