import { apiClient } from './apiClient';

export interface AgentCatalogItem {
  agent_id: string;
  display_name: string;
  description: string;
  agent_type: string;
  category: string;
  tags: string[];
  phase: string;
  output_artifact?: string;
  /** Agent 契约声明的上游键（可含项目基线如 prd_data） */
  input_artifacts?: string[];
  depends_on?: string[];
  hitl_phase?: string;
  protected: boolean;
  scope: string;
}

export interface AgentCatalogResponse {
  categories: Record<string, AgentCatalogItem[]>;
  total: number;
}

export interface PipelineStageConfig {
  id: string;
  agent_id: string;
  agent_name: string;
  description?: string;
  category: string;
  tags: string[];
  phase: string;
  order: number;
  hitl: boolean;
  hitl_phase: string;
  hitl_after_execute?: boolean;
  hitl_after_phase?: string;
  retry_target_id: string;
  generate_test_plan?: boolean;
  phase_description?: string;
  input_artifacts: string[];
  output_artifact: string;
  routing_rules?: { condition: string; next: string }[];
}

export interface TeamConfig {
  team_id: string;
  name: string;
  description: string;
  stages: PipelineStageConfig[];
  max_iterations: number;
  max_tokens_per_run: number;
  max_stagnation: number;
}

export interface BuilderSession {
  session_id: string;
  phase: string;
  iteration?: number;
  stepCount?: number;
  tokens_used?: number;
  tokens_budget?: number;
  error?: string;
  [key: string]: any;  // artifact keys are config-driven
}

export const builderTeamApi = {
  /** Simple list of all workspace agents (for catalog browsing) */
  listAgents: async (category?: string) => {
    const params = new URLSearchParams();
    if (category) params.set('category', category);
    const qs = params.toString();
    const resp = await apiClient.get<{ agents: AgentCatalogItem[] }>(
      `/platform/workspace/agents${qs ? '?' + qs : ''}`
    );
    const agents = (resp.agents || []).map((a) => {
      const raw = a as unknown as Record<string, unknown>;
      const agent_id = String(a.agent_id || raw.id || '').trim();
      return {
        ...a,
        agent_id,
        input_artifacts: Array.isArray(a.input_artifacts) ? a.input_artifacts : [],
        depends_on: Array.isArray(a.depends_on) ? a.depends_on : [],
      };
    });
    return { ...resp, agents };
  },

  /** Assemble a team */
  createTeam: async (data: {
    name: string;
    description: string;
    stages: PipelineStageConfig[];
    max_tokens_per_run?: number;
  }) => {
    return apiClient.post<TeamConfig>('/platform/builder/teams', data);
  },

  createDialog: async (data: {
    text: string;
    history?: { role: string; content: string }[];
    agents?: Array<Record<string, unknown>>;
  }) => {
    return apiClient.post<{
      next: 'ask' | 'draft';
      reply: string;
      questions?: string[];
      draft?: {
        name?: string;
        display_name?: string;
        description?: string;
        stages?: PipelineStageConfig[];
      };
      team_preview?: string;
      error?: string;
    }>('/platform/builder/teams/create-dialog', data);
  },

  /** List saved teams */
  listTeams: async () => {
    return apiClient.get<{ teams: TeamConfig[] }>('/platform/builder/teams');
  },

  /** Collapse duplicate teams (same name + same agent stage list) */
  dedupeTeams: async () => {
    return apiClient.post<{ ok: boolean; kept: number; removed: number; remaining: number }>(
      '/platform/builder/teams/dedupe',
      {}
    );
  },

  /** Delete a saved team */
  deleteTeam: async (teamId: string) => {
    return apiClient.delete<{ ok: boolean }>(`/platform/builder/teams/${teamId}`);
  },

  /** Update a saved team */
  updateTeam: async (teamId: string, data: {
    name: string;
    description: string;
    stages: PipelineStageConfig[];
    max_tokens_per_run?: number;
  }) => {
    return apiClient.put<TeamConfig>(`/platform/builder/teams/${teamId}`, data);
  },

  /** Run a team */
  runTeam: async (teamId: string, description: string) => {
    return apiClient.post<{ team_id: string; phase: string }>(
      `/platform/builder/teams/${teamId}/run`,
      { description }
    );
  },

  /** Manually rollback a stage */
  rollback: async (teamId: string, stageId: string) => {
    return apiClient.post<{ team_id: string; phase: string }>(`/platform/builder/projects/${teamId}/rollback/${stageId}`);
  },

  /** Get pipeline state */
  getState: async (teamId: string) => {
    return apiClient.get<{ team_id: string; phase: string; state: Record<string, unknown> }>(
      `/platform/builder/teams/${teamId}/state`
    );
  },
};

// ━━━ Project API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export interface ProjectRun {
  run_id: string;
  project_id: string;
  phase: string;
  pass_rate: number;
  tokens_used: number;
  iteration: number;
  error: string;
  started_at: string;
  finished_at: string;
}

/** F-T4: T4a friction share CTA (local learning; not team Git by default) */
export interface FrictionShareCta {
  signal?: string;
  project_id?: string;
  stage_id?: string;
  detail?: string;
  needs_confirm?: boolean;
  learning_id?: string;
  message?: string;
  ts?: number;
  contribute_default?: boolean;
}

/** F-T5: metrics-only digest slice (no raw prompts) */
export interface TeamDigestSlice {
  ok?: boolean;
  summary?: string;
  success?: boolean;
  failed?: boolean;
  phase?: string;
  friction?: { events?: number; learnings?: number; by_signal?: Record<string, number> };
  outcomes?: { total?: number; gate_events?: number };
  bloat?: { loc?: number; new_files?: number; new_deps?: number; delta_loc?: number };
  repair?: { repair_exhausted?: boolean; rounds?: number };
  style?: { output_style?: string; factory_profile?: string };
  culture?: { present?: boolean; tokens?: number };
  pull?: { commit?: string; pulled_at?: number };
  privacy?: string;
}

/** Oversight: deterministic run-level Mermaid (no LLM-invented nodes) */
export interface StructureDiagramSlice {
  schema_version?: string;
  mermaid?: string;
  layers?: Record<string, unknown>;
  node_refs?: Array<{
    id?: string;
    stage_id?: string;
    kind?: string;
    source_type?: string;
    confidence?: string;
    artifact?: string;
    href?: string;
  }>;
  source_type?: string;
  confidence?: number | string;
  hint?: string;
}

/** Oversight P1: discardable interactive evidence page (template+JSON; TTL) */
export interface EvidencePageSlice {
  schema_version?: string;
  template_id?: string;
  source_type?: string;
  confidence?: number | string;
  created_at?: string;
  expires_at?: string;
  ttl_hours?: number;
  read_only?: boolean;
  can_trigger_coding?: boolean;
  can_trigger_deploy?: boolean;
  expired?: boolean;
  html?: string;
  metrics_events?: string[];
  hint?: string;
}

export interface ProjectItem {
  project_id: string;
  name: string;
  app_name?: string;
  description: string;
  team_id: string;
  team_name: string;
  team_stages: PipelineStageConfig[];
  runs: ProjectRun[];
  created_at: string;
  updated_at: string;
}

export const projectApi = {
  list: async () => {
    return apiClient.get<{ projects: ProjectItem[]; total: number }>('/platform/builder/projects');
  },
  create: async (data: {
    name: string;
    description: string;
    team_id?: string;
    app_name?: string;
    factory_profile?: 'standard' | 'demo';
    output_style?: 'default' | 'adhd';
    writing_profile?: 'concise_v1' | 'off';
    factory_mode?: 'agent' | 'code' | 'hybrid' | '';
  }) => {
    return apiClient.post<ProjectItem>('/platform/builder/projects', data);
  },
  get: async (projectId: string) => {
    return apiClient.get<ProjectItem>(`/platform/builder/projects/${projectId}`);
  },
  delete: async (projectId: string) => {
    return apiClient.delete(`/platform/builder/projects/${projectId}`);
  },
  batchDelete: async (data: { project_ids?: string[]; pass_rate_below?: number }) => {
    return apiClient.post<{ deleted: number }>('/platform/builder/projects/batch-delete', data);
  },
  chat: async (projectId: string, message: string) => {
    return apiClient.post<{ reply: string; prd_ready: boolean; trace_id: string }>(
      `/platform/builder/projects/${projectId}/chat`, { message }
    );
  },
  getMessages: async (projectId: string) => {
    return apiClient.get<{ messages: Array<{ role: string; content: string }> }>(
      `/platform/builder/projects/${projectId}/messages`
    );
  },
  confirm: async (projectId: string, prd?: Record<string, unknown>) => {
    return apiClient.post<{ phase: string }>(`/platform/builder/projects/${projectId}/confirm`, prd ? { prd } : {});
  },
  /** F1 one-click: confirm PRD → recommend team → start pipeline */
  confirmAndBuild: async (projectId: string, prd?: Record<string, unknown>) => {
    return apiClient.post<{
      status: string;
      phase?: string;
      confirm?: Record<string, unknown>;
      team?: { recommendation?: Record<string, unknown>; plan_stages?: Array<Record<string, unknown>> };
      start?: Record<string, unknown>;
      detail?: string;
    }>(`/platform/builder/projects/${projectId}/confirm-and-build`, prd ? { prd } : {});
  },
  /** Terminal governance report for a finished / failed run (confirm → build → report). */
  runReport: async (
    projectId: string,
    body: {
      failed_stage_ids?: string[];
      test_report?: string;
      cost_used_usd?: number;
      cost_budget_usd?: number;
    } = {},
  ) => {
    return apiClient.post<Record<string, unknown>>(
      `/platform/builder/projects/${projectId}/run-report`,
      {
        failed_stage_ids: body.failed_stage_ids || [],
        test_report: body.test_report || '',
        cost_used_usd: body.cost_used_usd ?? 0,
        cost_budget_usd: body.cost_budget_usd ?? 0,
      },
    );
  },
  start: async (projectId: string) => {
    return apiClient.post<{ project_id: string; phase: string; run_id: string; state: Record<string, unknown> }>(
      `/platform/builder/projects/${projectId}/start`
    );
  },
  recommendTeam: async (projectId: string) => {
    return apiClient.post<{
      project_id: string;
      recommendation: { team_name?: string; reasoning?: string; stages: Array<Record<string, unknown>>; parse_error?: boolean; raw_reply?: string };
      trace_id: string;
    }>(`/platform/builder/projects/${projectId}/recommend-team`);
  },
  approve: async (projectId: string) => {
    return apiClient.post<{ project_id: string; phase: string }>(`/platform/builder/projects/${projectId}/approve`);
  },
  reject: async (projectId: string, feedback: string) => {
    return apiClient.post<{ project_id: string; phase: string; friction_share?: FrictionShareCta }>(
      `/platform/builder/projects/${projectId}/reject`,
      { feedback },
    );
  },
  /** F-T4: confirm regenerate friction → local learning draft */
  confirmFrictionShare: async (
    projectId: string,
    body?: { stage_id?: string; signal?: string; detail?: string },
  ) => {
    return apiClient.post<{ status: string; learning_id?: string; cta?: FrictionShareCta }>(
      `/platform/builder/projects/${projectId}/friction-share`,
      body || {},
    );
  },
  getState: async (projectId: string) => {
    return apiClient.get<{
      project_id: string;
      phase: string;
      state: Record<string, unknown>;
      runs: ProjectRun[];
      friction_share?: FrictionShareCta;
      team_digest?: TeamDigestSlice;
      structure_diagram?: StructureDiagramSlice;
      evidence_page?: EvidencePageSlice;
    }>(
      `/platform/builder/projects/${projectId}/state`
    );
  },

  /** F-T5: metrics-only digest (also increments view counter) */
  getDigest: async (projectId: string) => {
    return apiClient.get<TeamDigestSlice>(`/platform/builder/projects/${projectId}/digest`);
  },

  /** Oversight: deterministic stage Mermaid (tool_result facts) */
  getStructureDiagram: async (projectId: string) => {
    return apiClient.get<{
      status?: string;
      structure_diagram?: StructureDiagramSlice;
      source_type?: string;
    }>(`/platform/builder/projects/${projectId}/structure-diagram`);
  },

  /** Oversight P1: discardable evidence page (sandboxed HTML; TTL) */
  getEvidencePage: async (projectId: string) => {
    return apiClient.get<{
      status?: string;
      evidence_page?: EvidencePageSlice;
      evidence_metrics?: {
        counts?: Record<string, number>;
        total?: number;
        verified?: boolean;
        updated_at?: string;
      };
      source_type?: string;
      expired?: boolean;
    }>(`/platform/builder/projects/${projectId}/evidence-page`);
  },

  /** Oversight P1: persist verification metrics from sandboxed iframe (read-only) */
  recordEvidenceMetrics: async (
    projectId: string,
    events: Array<string | { event: string; [k: string]: unknown }>,
  ) => {
    return apiClient.post<{
      status?: string;
      evidence_metrics?: {
        counts?: Record<string, number>;
        total?: number;
        verified?: boolean;
      };
      verified?: boolean;
    }>(`/platform/builder/projects/${projectId}/evidence-metrics`, { events });
  },

  /** Rollback to a specific pipeline stage or PRD */
  rollback: async (projectId: string, stageId: string) => {
    return apiClient.post<{ project_id: string; phase: string }>(
      `/platform/builder/projects/${projectId}/rollback/${stageId}`
    );
  },

  startFix: async (projectId: string) => {
    return apiClient.post<{ project_id: string; phase: string }>(
      `/platform/builder/projects/${projectId}/fix`
    );
  },

  /** Regenerate a specific stage with human feedback. */
  regenerateStage: async (projectId: string, stageId: string, feedback: string) => {
    return apiClient.post<{ project_id: string; phase: string; state: Record<string, unknown> }>(
      `/platform/builder/projects/${projectId}/regenerate`,
      { stage_id: stageId, feedback }
    );
  },

  /** Resume from a stage without clearing artifacts (Platform → Core). */
  resumeFromStage: async (projectId: string, stageId: string) => {
    return apiClient.post<{ project_id?: string; phase?: string; status?: string; detail?: string }>(
      `/platform/builder/projects/${projectId}/resume/${encodeURIComponent(stageId)}`
    );
  },

  /** Deterministic one-click fix from test_report (no ReAct agent).
   *  Default freezes test_cases; pass regenerateTestCases=true to rewrite the suite.
   *  dryRun=true → 只返回归因；force=true → 低置信也按 plan 自动 regen。 */
  fixFromReport: async (
    projectId: string,
    testReport?: string,
    opts?: { regenerateTestCases?: boolean; dryRun?: boolean; force?: boolean },
  ) => {
    return apiClient.post<{
      status: string;
      mode?: string;
      fixed_stages?: number;
      total_bugs?: number;
      fix_plan?: string[];
      failed_stage_ids?: string[];
      phase?: string;
      errors?: string[];
      preserve_artifacts?: string[];
      regenerate_test_cases?: boolean;
      detail?: string;
      blame_by_bug?: Array<{
        bug_id?: string;
        owner_agent_id?: string;
        owner_label?: string;
        reason?: string;
        source?: string;
      }>;
      stage_counts?: Record<string, number>;
      recommended_from?: string;
      recommended_label?: string;
      confidence?: string;
      ambiguous?: boolean;
      ollaya_note?: string;
    }>(`/platform/builder/projects/${projectId}/fix-from-report`, {
      test_report: testReport || '',
      regenerate_test_cases: Boolean(opts?.regenerateTestCases),
      dry_run: Boolean(opts?.dryRun),
      force: Boolean(opts?.force),
    });
  },

  /** Generate root-cause hypotheses + fix plan from the decision trace graph. */
  generateHypotheses: async (projectId: string, failedStageIds: string[]) => {
    return apiClient.post<{ status: string; fix_plan: string[]; hypotheses: Array<Record<string, unknown>> }>(
      `/platform/builder/projects/${projectId}/generate-hypotheses`,
      { failed_stage_ids: failedStageIds, test_report: '' }
    );
  },

  /** Run tests (E2E smoke + repo tests) on a completed project. */
  test: async (projectId: string) => {
    return apiClient.post<{ project_id: string; all_passed: boolean; e2e_smoke: Record<string, unknown>; repo_tests: Record<string, unknown>; real_tests?: Record<string, unknown> }>(
      `/platform/builder/projects/${projectId}/test`
    );
  },

  /** 最近一次真实测试报告；从未测试过返回 null（后端 200 status=empty，避免 404 刷屏）。 */
  lastTestReport: async (projectId: string) => {
    const res = await apiClient.get<Record<string, unknown>>(
      `/platform/builder/projects/${projectId}/last-test-report`,
    );
    if (!res || (res as { status?: string }).status === 'empty') return null;
    return res;
  },
  /** Alias used by Factory list loader. */
  getLastTestReport: async (projectId: string) => {
    return projectApi.lastTestReport(projectId);
  },

  /** Phase C：hop 度量 + 跑通晋升门快照（含可解释 next_actions / multi_agent_upgrade）。 */
  getPromotion: async (projectId: string) => {
    return apiClient.get<{
      ok?: boolean;
      summary?: string;
      blockers?: string[];
      next_actions?: string[];
      checks?: Array<{ name?: string; ok?: boolean; how_to_fix?: string; missing?: string }>;
      hops?: {
        n_runs?: number;
        effective_n?: number;
        effective_success_rate?: number;
        by_failed_stage?: Record<string, number>;
      };
      policy?: string;
      manifest_mode?: string;
      evidence?: { real_tests_green?: boolean; physical_evidence?: boolean };
      multi_agent_upgrade?: {
        ok?: boolean;
        summary?: string;
        missing_criteria?: string[];
        next_actions?: string[];
        blockers?: string[];
        fix_hint?: string;
      };
    }>(`/platform/builder/projects/${projectId}/promotion`);
  },

  /** 生成 app 运行时：daemon_jobs 托管启动。 */
  runtimeLaunch: async (projectId: string) => {
    return apiClient.post<Record<string, unknown>>(`/platform/builder/projects/${projectId}/runtime/launch`);
  },

  /** 生成 app 运行时：停止（kill 会话组）。 */
  runtimeStop: async (projectId: string) => {
    return apiClient.post<Record<string, unknown>>(`/platform/builder/projects/${projectId}/runtime/stop`);
  },

  /** 生成 app 自动修复：测试失败 → LLM 修复 → 写回部署目录 → 重跑。 */
  autoRepair: async (projectId: string, maxRounds = 2) => {
    return apiClient.post<Record<string, unknown>>(
      `/platform/builder/projects/${projectId}/runtime/auto-repair`, { max_rounds: maxRounds }
    );
  },

  /** P4：列出可晋升到工作区库的资产（勾选面板）。 */
  listPromotableAssets: async (projectId: string) => {
    return apiClient.get<{
      ok?: boolean;
      items?: Array<{ kind: string; name: string; path?: string; promotable?: boolean; reason?: string }>;
      app_root?: string;
      error?: string;
    }>(`/platform/builder/projects/${projectId}/promotable-assets`);
  },

  /** 只读：本应用 Agent/Skill/Tool/MCP/Team（Workflow）清单（BOM ∪ 落盘）。 */
  assetInventory: async (projectId: string) => {
    return apiClient.get<{
      ok?: boolean;
      project_id?: string;
      app_name?: string;
      app_root?: string;
      counts?: Record<string, number>;
      items?: Array<{
        kind: string;
        name: string;
        path?: string;
        source?: string;
        bind_or_create?: string;
        label?: string;
        status?: string;
      }>;
      disk_only?: Array<{ kind: string; name: string; path?: string }>;
      disk_only_count?: number;
      asset_ssot_mode?: string;
      deploy_blocked?: boolean;
      actions?: Array<{ id: string; label: string; items?: Array<{ kind: string; name: string }> }>;
      error?: string;
    }>(`/platform/builder/projects/${projectId}/asset-inventory`);
  },

  /** §10：一键把仅落盘资产补开进 capability_bom。 */
  backfillBom: async (
    projectId: string,
    body?: { items?: Array<{ kind: string; name: string }>; app_name?: string },
  ) => {
    return apiClient.post<{
      ok: boolean;
      added?: Array<{ kind: string; name: string }>;
      skipped?: Array<{ kind: string; name: string; reason?: string }>;
      inventory?: Record<string, unknown>;
      wrote?: string;
      error?: string;
      message?: string;
    }>(`/platform/builder/projects/${projectId}/asset-inventory/backfill-bom`, body || {});
  },

  /** P4：一键晋升到 ~/.aiplat 工作区（默认 draft；可选 submit_for_review）。 */
  promoteToWorkspace: async (
    projectId: string,
    body?: {
      items?: Array<{ kind: string; name: string }>;
      submit_for_review?: boolean;
      on_conflict?: 'skip' | 'bump' | 'overwrite_draft';
      app_name?: string;
    },
  ) => {
    return apiClient.post<{
      ok: boolean;
      written?: Array<{ kind: string; name: string; dest: string; lifecycle?: string }>;
      skipped?: Array<{ kind: string; name: string; reason: string }>;
      workspace_visible?: boolean;
      audit_path?: string;
      error?: string;
      message?: string;
    }>(`/platform/builder/projects/${projectId}/promote-to-workspace`, body || {});
  },

  /** Deploy the project to aiPlat-app. F4: may return rejected_artifacts + openable. */
  deployToApp: async (projectId: string) => {
    return apiClient.post<{
      ok: boolean;
      project_id?: string;
      deploy_dir?: string;
      app_url?: string;
      openable?: boolean;
      open_reason?: string;
      rejected_count?: number;
      rejected_artifacts?: Array<{
        kind: string;
        name: string;
        path: string;
        violations: string[];
        fix_hint?: string;
      }>;
      smoke?: Record<string, unknown>;
      /** Agent 模式 deploy 后 best-effort Pi Package 导出 */
      pi_bundle?: {
        ok?: boolean;
        skipped?: boolean;
        error?: string;
        pi_bundle?: string;
        hint?: string;
        http_hint?: string;
        app_home?: string;
      };
      status?: string;
      detail?: string;
    }>(`/platform/builder/projects/${projectId}/deploy-to-app`);
  },

  /** 一键导出已部署 Agent 应用为 Pi Package（用户侧薄 Runtime）。 */
  exportPiBundle: async (projectId: string) => {
    return apiClient.post<{
      ok?: boolean;
      skipped?: boolean;
      error?: string;
      pi_bundle?: string;
      hint?: string;
      http_hint?: string;
      app_home?: string;
      project_id?: string;
      detail?: string;
    }>(`/platform/builder/projects/${projectId}/export-pi-bundle`);
  },

  /** 下载 Pi Package zip（浏览器直接拉文件）。 */
  downloadPiBundleZipUrl: (projectId: string) =>
    `/api/platform/builder/projects/${projectId}/export-pi-bundle.zip`,

  /** F4: smoke with keep_alive; returns openable. */
  runtimeSmoke: async (projectId: string, keepAlive = true) => {
    return apiClient.post<{
      smoke_passed?: boolean | null;
      openable?: boolean;
      open_reason?: string;
      skipped?: boolean;
      port?: number;
      e2e_smoke?: Record<string, unknown>;
    }>(`/platform/builder/projects/${projectId}/runtime/smoke`, { keep_alive: keepAlive });
  },

  /** Directly update PRD without PM chat re-engagement. */
  updatePrd: async (projectId: string, prd: Record<string, unknown>) => {
    return apiClient.post<{ status: string; detail: string }>(
      `/platform/builder/projects/${projectId}/update-prd`, { prd }
    );
  },

  /** L2: import existing code (zip upload or AIPLAT_HOME path) → manifest. */
  importRepo: async (projectId: string, form: FormData) => {
    return apiClient.post<{
      status: string; imported_files: number; manifest: Array<Record<string, unknown>>;
      has_tests: boolean; missing_deps: string[];
    }>(`/platform/builder/projects/${projectId}/import-repo`, form);
  },

  /** L2: imported manifest for file selection (勾选 + 修改意图). */
  listImportedFiles: async (projectId: string) => {
    return apiClient.get<{
      status: string; files: Array<{ path: string; size: number; lang: string }>;
      has_tests: boolean; missing_deps: string[]; imported_at: string; total: number;
    }>(`/platform/builder/projects/${projectId}/imported-files`);
  },

  /** L2 telemetry: skip_pytest_gate ratio — >40% triggers L3 priority alert. */
  getImportStats: async () => {
    return apiClient.get<{
      status: string; skip_gate_projects: number; total_projects: number;
      total_runs: number; skip_ratio: number; l3_priority_alert: boolean;
    }>('/platform/builder/import-stats');
  },

  /** L3: build per-file merge previews (pipeline output vs imported originals).
      L4 v1.5: optional module_id scopes the imported repo + cross-module contract check. */
  mergePreview: async (projectId: string, moduleId?: string) => {
    return apiClient.post<{
      status: string;
      previews: Array<Record<string, unknown>>;
      impact: Record<string, unknown>;
      module_id?: string;
      cross_contracts?: { ok: boolean; broken: Array<Record<string, string>>; checked: string[]; note?: string };
    }>(`/platform/builder/projects/${projectId}/merge-preview`, { module_id: moduleId || 'default' });
  },

  /** L3: stored merge previews + impact analysis. */
  listMergePreviews: async (projectId: string) => {
    return apiClient.get<{
      status: string;
      previews: Array<Record<string, unknown>>;
      impact: Record<string, unknown>;
      total: number;
    }>(`/platform/builder/projects/${projectId}/merge-previews`);
  },

  /** L3: apply approved merge previews (human review gate). */
  mergeApply: async (projectId: string, decisions: Record<string, string>) => {
    return apiClient.post<{
      status: string; applied: string[]; rejected: string[]; failed: unknown[];
      warnings: string[];
    }>(`/platform/builder/projects/${projectId}/merge-apply`, { decisions });
  },

  /** L3-P1-05: impact analysis on demand (auto-added files with reasons). */
  analyzeImpact: async (projectId: string, modifyFiles: Array<{ path: string; intent: string }>) => {
    return apiClient.post<{
      status: string;
      impact: { affected: string[]; auto_added: string[]; analysis: Record<string, string[]> };
    }>(`/platform/builder/projects/${projectId}/analyze-impact`, { modify_files: modifyFiles });
  },

  // ── L4: multi-module (plan-app-factory-l4) ──

  /** L4: declare project modules. */
  createModules: async (projectId: string, modules: Array<{ module_id: string; description: string }>) => {
    return apiClient.post<{ status: string; modules: Array<Record<string, unknown>>; total: number }>(
      `/platform/builder/projects/${projectId}/modules`, { modules }
    );
  },

  /** L4: module list (declared + implicit default). */
  listModules: async (projectId: string) => {
    return apiClient.get<{
      status: string;
      modules: Array<{ module_id: string; description: string; root: string; imported: boolean; file_count: number }>;
      total: number;
    }>(`/platform/builder/projects/${projectId}/modules`);
  },

  /** L4: import code into a named module. */
  importModuleRepo: async (projectId: string, moduleId: string, form: FormData) => {
    return apiClient.post<{
      status: string; module_id: string; imported_files: number; has_tests: boolean;
    }>(`/platform/builder/projects/${projectId}/modules/${moduleId}/import-repo`, form);
  },

  /** L4: cross-module impact analysis for a changed module. */
  crossModuleImpact: async (projectId: string, moduleId: string) => {
    return apiClient.post<{
      status: string;
      graph: Record<string, { depends_on: string[]; depended_by: string[]; evidence: Record<string, unknown> }>;
      contracts: Record<string, unknown>;
      closure: string[];
      changed_module: string;
    }>(`/platform/builder/projects/${projectId}/cross-module-impact`, { module_id: moduleId });
  },

  /** L4: orchestrate pipelines for changed modules in dependency order. */
  moduleOrchestrate: async (projectId: string, moduleIds: string[]) => {
    return apiClient.post<{
      status: string; closure: string[]; order: string[];
      results: Array<{ module_id: string; triggered?: boolean; skipped?: boolean; reason?: string; error?: string }>;
    }>(`/platform/builder/projects/${projectId}/module-orchestrate`, { module_ids: moduleIds });
  },

  // ── L4.5: DB schema migration (plan-app-factory-l45) ──

  /** L4.5: schema diff (imported vs post-merge) → migration up/down preview. */
  migrationPreview: async (projectId: string, moduleId?: string) => {
    return apiClient.post<{
      status: string;
      migration: {
        id: string; up_sql: string; down_sql: string; destructive: boolean;
        summary: Record<string, unknown>; cross_refs: Array<Record<string, string>>;
      } | null;
      has_changes: boolean; destructive?: boolean; cross_refs?: Array<Record<string, string>>;
    }>(`/platform/builder/projects/${projectId}/migration-preview`, { module_id: moduleId || 'default' });
  },

  /** L4.5: migration history + pending. */
  listMigrations: async (projectId: string) => {
    return apiClient.get<{
      status: string;
      migrations: Array<Record<string, unknown>>;
      pending: Array<Record<string, unknown>>;
      total_applied: number; total_pending: number;
    }>(`/platform/builder/projects/${projectId}/migrations`);
  },

  /** L4.5: apply pending migrations (destructive requires confirmed). */
  applyMigrations: async (projectId: string, migrationIds: string[], confirmed: boolean) => {
    return apiClient.post<{ status: string; applied: string[] }>(
      `/platform/builder/projects/${projectId}/migrations/apply`,
      { migration_ids: migrationIds, confirmed }
    );
  },

  /** L4.5: apply down script + mark rolled_back. */
  rollbackMigration: async (projectId: string, migrationId: string) => {
    return apiClient.post<{ status: string; migration_id: string; down_sql: string }>(
      `/platform/builder/projects/${projectId}/migrations/${migrationId}/rollback`
    );
  },

  // ── L5: module-level release (plan-app-factory-l5) ──

  /** L5: create versioned release from merge post-code (building → ready). */
  createRelease: async (projectId: string, moduleId?: string) => {
    return apiClient.post<{
      status: string;
      release: { version: string; status: string; pass_rate_source: string; module_id: string };
      estimated_hint?: boolean; infra_deployed?: boolean;
    }>(`/platform/builder/projects/${projectId}/release`, { module_id: moduleId || 'default' });
  },

  /** L5: release history + current pointer. */
  listReleases: async (projectId: string) => {
    return apiClient.get<{
      status: string;
      releases: Array<{ version: string; status: string; module_id: string; pass_rate_source: string; created_at: string }>;
      current: string; total: number;
    }>(`/platform/builder/projects/${projectId}/releases`);
  },

  /** L5: state transitions (canary/full/rollback). canary_weight sets routing %. */
  releaseTransition: async (projectId: string, version: string, action: 'canary' | 'full' | 'rollback', targetVersion?: string, canaryWeight?: number) => {
    return apiClient.post<{ status: string; release: Record<string, unknown> }>(
      `/platform/builder/projects/${projectId}/releases/${version}/${action}`,
      { target_version: targetVersion || '', canary_weight: canaryWeight || 0 }
    );
  },

  /** Re-run pipeline with existing PRD (e.g., after editing PRD). */
  rebuild: async (projectId: string, opts?: { forceRegenerate?: boolean }) => {
    const q = opts?.forceRegenerate ? '?force_regenerate=true' : '';
    return apiClient.post<{ status: string; detail: string; lock?: Record<string, unknown> }>(
      `/platform/builder/projects/${projectId}/rebuild${q}`
    );
  },

  /** Rollback to PRD editing phase — clears pipeline state, allows re-editing. */
  rollbackPrd: async (projectId: string) => {
    return apiClient.post<{ project_id: string; phase: string }>(
      `/platform/builder/projects/${projectId}/rollback-prd`
    );
  },

  /** Manually edit a stage's output artifact. */
  updateStageArtifact: async (projectId: string, stageId: string, content: string) => {
    return apiClient.put<{ project_id: string; stage_id: string; artifact_key: string; status: string }>(
      `/platform/builder/projects/${projectId}/stages/${stageId}/artifact`,
      { content }
    );
  },

  /** Get pipeline health report with per-stage dimensional scores. */
  getHealthReport: async (projectId: string) => {
    return apiClient.get<{
      project_id: string; overall_score: number;
      dimensions: Array<{ name: string; display_name: string; score: number; max_score: number; weight: number }>;
      stages: Array<{ stage_id: string; agent_id: string; overall_score: number; verdict: string; dimensions: Array<any> }>;
      trend: Array<{ run_id: string; score: number; timestamp: string }>;
    }>(`/platform/builder/projects/${projectId}/health-report`);
  },

  /** Upload a file for an App Factory project. Returns file reference. */
  uploadFile: async (projectId: string, formData: FormData) => {
    const resp = await fetch(`/api/platform/builder/projects/${projectId}/files/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!resp.ok) {
      const txt = await resp.text().catch(() => '');
      throw new Error(txt || `HTTP ${resp.status}`);
    }
    return resp.json();
  },
};

// ━━━ Agent Insights API ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export interface AgentInsight {
  agent_id: string;
  agent_name?: string;
  total_runs: number;
  rejection_rate: number;
  qa_rollback_rate: number;
  first_pass_rate: number;
  output_completeness: number;
  recent_runs?: { project?: string; phase?: string; pass_rate?: number; error?: string }[];
}

export const insightApi = {
  get: async (agentId: string) => {
    return apiClient.get<AgentInsight>(`/platform/builder/agent-insight/${agentId}`);
  },
  all: async () => {
    return apiClient.get<Record<string, AgentInsight>>('/platform/builder/agent-insights');
  },
  refresh: async () => {
    return apiClient.post<{ agents: number; ok: boolean }>('/platform/builder/agent-insights/refresh');
  },
};
