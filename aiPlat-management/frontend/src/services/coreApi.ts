/**
 * Core API 客户端 - Agent, Skill, Memory, Knowledge, Harness
 */

import { apiClient } from './apiClient';
import { withSkillExecuteDefaults } from '../utils/skillExecute';

// ==================== Agent API ====================

export interface AgentCompat {
  tier?: string;
  schedulable?: boolean;
  chat_ok?: boolean;
  full_ok?: boolean;
  ui_state?: string;
  upgrade?: { recommended?: string; auto_generated_artifacts?: string[] };
  issues?: Array<{ code?: string; severity?: string; message?: string }>;
}

export interface Agent {
  id: string;
  name: string;
  display_name?: string;
  agent_type: string;
  status: string;
  runtime_state?: string;
  is_shell?: boolean;
  description?: string;
  category?: string;
  tags?: string[];
  phase?: string;
  skills?: string[];
  tools?: string[];
  metadata: Record<string, unknown>;
  /** Phase B: COMPAT.yaml honesty (现在就能用 / 还差几步 / 不能用) */
  compat?: AgentCompat;
}

export interface AgentListResponse {
  agents: Agent[];
  total: number;
  limit: number;
  offset: number;
}

// ── Models (for agent editor dropdowns) ──
export const modelsApi = {
  list: async () => {
    return apiClient.get<{
      models: { name: string; provider: string; capabilities?: string[]; type?: string; enabled?: boolean }[];
      by_provider: Record<string, { name: string; provider: string; capabilities?: string[]; type?: string }[]>;
    }>('/core/models');
  },
};

export const agentApi = {
  list: async (params?: { agent_type?: string; status?: string; limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.agent_type) query.set('agent_type', params.agent_type);
    if (params?.status) query.set('status', params.status);
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<AgentListResponse>(`/core/agents${qs ? '?' + qs : ''}`);
  },

  get: async (agentId: string) => {
    return apiClient.get<Agent>(`/core/agents/${agentId}`);
  },

  getSop: async (agentId: string) => {
    return apiClient.get<{ agent_id: string; agent_md?: string; sop: string }>(`/core/agents/${agentId}/sop`);
  },

  getVersions: async (agentId: string) => {
    return apiClient.get<{ agent_id: string; versions: { version: string; status: string; created_at: string; changes: string }[] }>(`/core/agents/${agentId}/versions`);
  },

  rollbackVersion: async (agentId: string, version: string) => {
    return apiClient.post<{ status: string; version: string }>(`/core/agents/${agentId}/versions/${version}/rollback`, {});
  },

  create: async (data: { name: string; agent_type: string; config?: Record<string, unknown>; skills?: string[]; tools?: string[] }) => {
    return apiClient.post<{ id: string; status: string; name: string }>('/core/agents', data);
  },

  update: async (agentId: string, data: { name?: string; status?: string; config?: Record<string, unknown>; skills?: string[]; tools?: string[]; mcp_ids?: string[]; workflow_ids?: string[]; agent_ids?: string[]; metadata?: Record<string, unknown> }) => {
    return apiClient.put<{ status: string; id: string }>(`/core/agents/${agentId}`, data);
  },

  delete: async (agentId: string) => {
    return apiClient.delete<{ status: string; id: string }>(`/core/agents/${agentId}`);
  },

  start: async (agentId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/agents/${agentId}/start`);
  },

  stop: async (agentId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/agents/${agentId}/stop`);
  },

  execute: async (agentId: string, data: { messages?: unknown[]; input?: unknown; context?: Record<string, unknown>; options?: { toolset?: string; force_react?: boolean; loop_engine?: string }; config?: Record<string, unknown> }) => {
    return apiClient.post<{ execution_id: string; status: string; output?: unknown; error?: string; duration_ms?: number; metadata?: Record<string, unknown>; quality_review?: Record<string, unknown> }>(`/core/agents/${agentId}/execute`, data);
  },

  reviewOutput: async (
    agentId: string,
    data: { input?: unknown; output?: unknown; status?: string; execution_id?: string; run_id?: string; prefer_embedded?: boolean } = {},
  ) => {
    return apiClient.post<Record<string, unknown>>(`/core/agents/${agentId}/review-output`, data);
  },

  getHistory: async (agentId: string) => {
    return apiClient.get<{ history: unknown[]; total: number }>(`/core/agents/${agentId}/history`);
  },

  getSkills: async (agentId: string) => {
    return apiClient.get<{ skills: { skill_id: string; skill_name: string; skill_type: string; call_count: number; success_rate: number }[]; skill_ids: string[]; total: number }>(`/core/agents/${agentId}/skills`);
  },

  bindSkills: async (agentId: string, skillIds: string[]) => {
    return apiClient.post<{ status: string; skill_ids: string[] }>(`/core/agents/${agentId}/skills`, { skill_ids: skillIds });
  },

  unbindSkill: async (agentId: string, skillId: string) => {
    return apiClient.delete<{ status: string }>(`/core/agents/${agentId}/skills/${skillId}`);
  },

  getTools: async (agentId: string) => {
    return apiClient.get<{ tools: { tool_id: string; tool_name: string; tool_type: string; call_count: number; success_rate: number }[]; tool_ids: string[]; total: number }>(`/core/agents/${agentId}/tools`);
  },

  bindTools: async (agentId: string, toolIds: string[]) => {
    return apiClient.post<{ status: string; tool_ids: string[] }>(`/core/agents/${agentId}/tools`, { tool_ids: toolIds });
  },

  unbindTool: async (agentId: string, toolId: string) => {
    return apiClient.delete<{ status: string }>(`/core/agents/${agentId}/tools/${toolId}`);
  },
};

export const workspaceAgentApi = {
  list: async (params?: { agent_type?: string; status?: string; limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.agent_type) query.set('type', params.agent_type);
    if (params?.status) query.set('status', params.status);
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<AgentListResponse>(`/core/workspace/agents${qs ? '?' + qs : ''}`);
  },

  create: async (data: { name: string; agent_type: string; config?: Record<string, unknown>; skills?: string[]; tools?: string[]; mcp_ids?: string[]; workflow_ids?: string[]; agent_ids?: string[]; memory_config?: Record<string, unknown>; metadata?: Record<string, unknown>; trigger_conditions?: string[]; permissions?: string[]; reuse_equivalent?: boolean }) => {
    return apiClient.post<{ id: string; status: string; name: string }>('/core/workspace/agents', data);
  },

  dedupe: async () => {
    return apiClient.post<{
      ok: boolean;
      kept: number;
      removed: string[];
      removed_count: number;
      remaining: number;
    }>('/core/workspace/agents/dedupe');
  },

  createDialog: async (data: { text: string; history?: { role: string; content: string }[] }) => {
    return apiClient.post<{
      next: 'ask' | 'draft';
      reply: string;
      questions?: string[];
      draft?: Record<string, unknown>;
      agent_md_preview?: string;
      error?: string;
    }>('/core/workspace/agents/create-dialog', data);
  },

  autoFill: async (data: { name: string; description: string; async_mode?: boolean }) => {
    return apiClient.post<{
      agent_type: string; config: Record<string, unknown>;
      skills: string[]; tools: string[]; mcp_ids: string[]; agent_ids: string[];
      memory_config: Record<string, unknown>; sop_text: string; reasoning: string;
      workflow_ids: string[]; trigger_conditions: string[];
      permissions: string[];
      task_id?: string; status?: string;
    }>('/core/workspace/agents/auto-fill', data);
  },

  pollAutoFill: async (taskId: string) => {
    return apiClient.get<{
      task_id: string; status: string;
      result: any; error: string;
    }>(`/core/workspace/agents/auto-fill/${taskId}`);
  },

  classify: async (data: { message: string; agent_id?: string }) => {
    return apiClient.post<{
      intent: string; confidence: number; confidence_level: string;
      primary_route: { kind: string; target: string; score: number; reason: string };
      suggested_routes: Array<{ kind: string; target: string; score: number; reason: string }>;
      entities: Record<string, unknown>;
      reason: string; should_clarify: boolean; clarification_prompt: string;
      suggested_skill_ids: string[]; suggested_tool_ids: string[];
    }>('/core/workspace/routing/classify', data);
  },

  audit: async (
    agentId: string,
    draft?: { sop_body?: string; system_prompt?: string },
  ) => {
    const body =
      draft && (draft.sop_body != null || draft.system_prompt != null)
        ? {
            ...(draft.sop_body != null ? { sop_body: draft.sop_body } : {}),
            ...(draft.system_prompt != null ? { system_prompt: draft.system_prompt } : {}),
          }
        : {};
    return apiClient.post<{
      agent_id: string;
      issues: Array<{
        severity: string; category: string; field: string;
        current?: string; message: string; suggestion?: string;
        fix_available?: boolean;
        fix?: { type: string; from?: string; to?: string; tool?: string };
      }>;
      summary: { errors: number; warnings: number; info: number; total: number; health: string };
    }>(`/core/workspace/agents/${encodeURIComponent(agentId)}/audit`, body);
  },

  importDetect: async (data: { url?: string; file_content?: string }) => {
    return apiClient.post<{
      detected_name: string; detected_description: string; agent_type: string;
      skills: string[]; tools: string[]; mcp_ids: string[];
      sop_body: string; display_name: string; config: Record<string, unknown>;
      reasoning: string; error?: string;
      trigger_conditions?: string[]; agent_ids?: string[]; permissions?: unknown[];
    }>('/core/workspace/agents/import-detect', data);
  },

  autoFillWithRole: async (data: { name: string; description: string; role_definition: Record<string, unknown>; async_mode?: boolean }) => {
    return apiClient.post<{
      agent_type: string; config: Record<string, unknown>;
      skills: string[]; tools: string[]; mcp_ids: string[]; agent_ids: string[];
      memory_config: Record<string, unknown>; sop_text: string; reasoning: string;
      workflow_ids: string[]; trigger_conditions: string[];
      task_id?: string; status?: string;
    }>('/core/workspace/agents/auto-fill', data);
  },

  generateRoleDefinition: async (data: { name: string; description: string; async_mode?: boolean }) => {
    return apiClient.post<{
      role_name: string; responsibilities: string[]; scenarios: string[];
      required_capabilities: string[]; workflow_hint: string; reasoning: string;
      task_id?: string; status?: string;
    }>('/core/workspace/agents/generate-role-definition', data);
  },

  pollRoleDefinition: async (taskId: string) => {
    return apiClient.get<{
      task_id: string; status: string;
      result: {
        role_name: string; responsibilities: string[]; scenarios: string[];
        required_capabilities: string[]; workflow_hint: string; reasoning: string;
      };
      error: string;
    }>(`/core/workspace/agents/generate-role-definition/${taskId}`);
  },

  submitForReview: async (agentId: string) => {
    return apiClient.post<{ status: string; agent_id: string; new_status: string; governance: string; lint: Record<string, unknown> }>(`/core/workspace/agents/${agentId}/submit-for-review`);
  },

  delete: async (agentId: string) => {
    return apiClient.delete<{ status: string; id: string }>(`/core/workspace/agents/${agentId}`);
  },

  deprecate: async (agentId: string) => {
    return apiClient.put<{ status: string; id: string }>(`/core/workspace/agents/${agentId}`, { status: 'deprecated' });
  },

  restore: async (agentId: string) => {
    return apiClient.put<{ status: string; id: string }>(`/core/workspace/agents/${agentId}`, { status: 'draft' });
  },

  start: async (agentId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/workspace/agents/${agentId}/start`);
  },

  stop: async (agentId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/workspace/agents/${agentId}/stop`);
  },

  get: async (agentId: string) => {
    return apiClient.get<Agent>(`/core/workspace/agents/${agentId}`);
  },

  toggleEnabled: async (agentId: string) => {
    return apiClient.post<{ agent_id: string; enabled: boolean }>(`/core/workspace/agents/${agentId}/toggle-enabled`);
  },

  listSeeds: async () => {
    return apiClient.get<{ seeds: { id: string; name: string; description: string; category: string; tags: string[]; installed: boolean }[]; total: number }>('/core/workspace/agents/seeds');
  },

  installSeed: async (seedId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/workspace/agents/seeds/${encodeURIComponent(seedId)}/install`);
  },

  enable: async (agentId: string) => {
    return apiClient.post<{ status: string; approval_request_id?: string; change_id?: string }>(`/core/workspace/agents/${agentId}/enable`);
  },

  sign: async (agentId: string, data: { private_key: string }) => {
    return apiClient.post<{ status: string; bundle_sha256: string; version: string; signature: string }>(`/core/workspace/agents/${agentId}/sign`, data);
  },

  /** 工作区 Agent → Pi 薄包（厂外交付；复用 builder export）。 */
  exportPiBundle: async (agentId: string) => {
    return apiClient.post<{
      ok?: boolean;
      agent_id?: string;
      project_id?: string;
      pi_bundle?: string;
      hint?: string;
      http_hint?: string;
      skills?: string[];
      skills_missing?: string[];
      error?: string;
    }>(`/platform/builder/workspace-agents/${encodeURIComponent(agentId)}/export-pi-bundle`);
  },

  downloadPiBundleZipUrl: (agentId: string) =>
    `/api/platform/builder/workspace-agents/${encodeURIComponent(agentId)}/export-pi-bundle.zip`,

  update: async (agentId: string, data: { name?: string; status?: string; config?: Record<string, unknown>; skills?: string[]; tools?: string[]; mcp_ids?: string[]; workflow_ids?: string[]; agent_ids?: string[]; memory_config?: Record<string, unknown>; metadata?: Record<string, unknown> }) => {
    return apiClient.put<{ status: string; id: string }>(`/core/workspace/agents/${agentId}`, data);
  },

  getSop: async (agentId: string) => {
    return apiClient.get<{ agent_id: string; agent_md?: string; sop: string }>(`/core/workspace/agents/${agentId}/sop`);
  },

  updateSop: async (agentId: string, sop: string) => {
    return apiClient.put<{ status: string; id: string }>(`/core/workspace/agents/${agentId}/sop`, { sop });
  },

  getExecutionHelp: async (agentId: string) => {
    return apiClient.get<{
      agent_id: string;
      help_markdown: string;
      examples: Array<{ title: string; content: string }>;
      input_schema?: Record<string, unknown> | null;
      default_input?: string;
    }>(`/core/workspace/agents/${agentId}/execution-help`);
  },

  generateExecutionExamples: async (
    agentId: string,
    data?: { persist?: boolean; refine_hint?: string },
  ) => {
    return apiClient.post<{
      status: string;
      agent_id: string;
      examples: Array<{ title: string; content: string }>;
      model?: string;
      source?: string;
      warning?: string;
      persisted?: boolean;
    }>(`/core/workspace/agents/${agentId}/generate-execution-examples`, data || {});
  },

  execute: async (
    agentId: string,
    data: { messages?: unknown[]; input?: unknown; context?: Record<string, unknown>; options?: { toolset?: string; force_react?: boolean; loop_engine?: string }; config?: Record<string, unknown> },
    opts?: { timeoutMs?: number; signal?: AbortSignal },
  ) => {
    // Stream accept must return run_id quickly; long hangs mean Core is wedged.
    return apiClient.post<{ execution_id: string; status: string; output?: unknown; error?: string; duration_ms?: number; metadata?: Record<string, unknown>; quality_review?: Record<string, unknown>; run_id?: string; ok?: boolean }>(
      `/core/workspace/agents/${agentId}/execute`,
      data,
      { timeoutMs: opts?.timeoutMs ?? 45_000, signal: opts?.signal },
    );
  },

  reviewOutput: async (
    agentId: string,
    data: { input?: unknown; output?: unknown; status?: string; execution_id?: string; run_id?: string; prefer_embedded?: boolean } = {},
  ) => {
    return apiClient.post<Record<string, unknown>>(`/core/workspace/agents/${agentId}/review-output`, data);
  },

  getSkills: async (agentId: string) => {
    return apiClient.get<{ skills: { skill_id: string; skill_name: string; skill_type: string; call_count: number; success_rate: number }[]; skill_ids: string[]; total: number }>(`/core/workspace/agents/${agentId}/skills`);
  },

  bindSkills: async (agentId: string, skillIds: string[]) => {
    return apiClient.post<{ status: string; skill_ids: string[] }>(`/core/workspace/agents/${agentId}/skills`, { skill_ids: skillIds });
  },

  unbindSkill: async (agentId: string, skillId: string) => {
    return apiClient.delete<{ status: string }>(`/core/workspace/agents/${agentId}/skills/${skillId}`);
  },

  getTools: async (agentId: string) => {
    return apiClient.get<{ tools: { tool_id: string; tool_name: string; tool_type: string; call_count: number; success_rate: number }[]; tool_ids: string[]; total: number }>(`/core/workspace/agents/${agentId}/tools`);
  },

  bindTools: async (agentId: string, toolIds: string[]) => {
    return apiClient.post<{ status: string; tool_ids: string[] }>(`/core/workspace/agents/${agentId}/tools`, { tool_ids: toolIds });
  },

  unbindTool: async (agentId: string, toolId: string) => {
    return apiClient.delete<{ status: string }>(`/core/workspace/agents/${agentId}/tools/${toolId}`);
  },

  getHistory: async (agentId: string, params?: { limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<{ history: any[]; total: number }>(`/core/workspace/agents/${agentId}/history${qs ? '?' + qs : ''}`);
  },

  getVersions: async (agentId: string) => {
    return apiClient.get<{ agent_id: string; versions: { version: string; status: string; created_at: string; changes: string }[] }>(`/core/workspace/agents/${agentId}/versions`);
  },

  createVersion: async (agentId: string, changes: string) => {
    return apiClient.post<{ version: string; status: string; created_at: string; changes: string }>(`/core/workspace/agents/${agentId}/versions`, { changes });
  },

  rollbackVersion: async (agentId: string, version: string) => {
    return apiClient.post<{ status: string; version: string }>(`/core/workspace/agents/${agentId}/versions/${version}/rollback`, {});
  },
};

// ==================== Prompt Templates (platformization MVP) ====================

export type PromptTemplateRow = {
  template_id: string;
  name: string;
  version: string;
  template?: string;
  metadata_json?: string;
  created_at?: number;
  updated_at?: number;
};

export const promptApi = {
  list: async (params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ total: number; items: PromptTemplateRow[] }>(`/core/prompts${qs ? `?${qs}` : ''}`);
  },
  get: async (templateId: string) => {
    return apiClient.get<PromptTemplateRow>(`/core/prompts/${encodeURIComponent(templateId)}`);
  },
  versions: async (templateId: string, params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ total: number; items: Array<Record<string, any>> }>(`/core/prompts/${encodeURIComponent(templateId)}/versions${qs ? `?${qs}` : ''}`);
  },
  diff: async (templateId: string, params: { from_version?: string; to_version?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.from_version) q.set('from_version', params.from_version);
    if (params.to_version) q.set('to_version', params.to_version);
    const qs = q.toString();
    return apiClient.get<any>(`/core/prompts/${encodeURIComponent(templateId)}/diff${qs ? `?${qs}` : ''}`);
  },
  resolve: async (templateId: string, params: { tenant_id?: string; user_id?: string; session_id?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.user_id) q.set('user_id', params.user_id);
    if (params.session_id) q.set('session_id', params.session_id);
    const qs = q.toString();
    return apiClient.get<any>(`/core/prompts/${encodeURIComponent(templateId)}/resolve${qs ? `?${qs}` : ''}`);
  },
  upsert: async (body: Record<string, any>) => {
    return apiClient.post<any>('/core/prompts', body);
  },
  rollback: async (templateId: string, body: Record<string, any>) => {
    return apiClient.post<any>(`/core/prompts/${encodeURIComponent(templateId)}/rollback`, body);
  },
  release: async (templateId: string, body: Record<string, any>) => {
    return apiClient.post<any>(`/core/prompts/${encodeURIComponent(templateId)}/release`, body);
  },
  rollbackRelease: async (templateId: string, body: Record<string, any>) => {
    return apiClient.post<any>(`/core/prompts/${encodeURIComponent(templateId)}/release/rollback`, body);
  },
  delete: async (templateId: string, params: { require_approval?: boolean; approval_request_id?: string; details?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.require_approval != null) q.set('require_approval', params.require_approval ? 'true' : 'false');
    if (params.approval_request_id) q.set('approval_request_id', params.approval_request_id);
    if (params.details) q.set('details', params.details);
    const qs = q.toString();
    return apiClient.delete<any>(`/core/prompts/${encodeURIComponent(templateId)}${qs ? `?${qs}` : ''}`);
  },
  seed: async (role?: string) => {
    return apiClient.post<any>('/core/prompts/seed', role ? { role } : {});
  },
};

// ==================== Prompt App Templates ====================

export const promptAppApi = {
  list: (params?: { category?: string; status?: string; limit?: number; offset?: number }) => {
    const q = new URLSearchParams();
    if (params?.category) q.set('category', params.category);
    if (params?.status) q.set('status', params.status);
    if (params?.limit) q.set('limit', String(params.limit));
    if (params?.offset) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<any>(`/core/prompts/app/templates${qs ? '?' + qs : ''}`);
  },
  get: (id: string) =>
    apiClient.get<any>(`/core/prompts/app/templates/${encodeURIComponent(id)}`),
  create: (body: any) =>
    apiClient.post<any>('/core/prompts/app/templates', body),
  update: (id: string, body: any) =>
    apiClient.put<any>(`/core/prompts/app/templates/${encodeURIComponent(id)}`, body),
  delete: (id: string) =>
    apiClient.delete<any>(`/core/prompts/app/templates/${encodeURIComponent(id)}`),
  copy: (id: string) =>
    apiClient.post<any>(`/core/prompts/app/templates/${encodeURIComponent(id)}/copy`),
  preview: (id: string, body: { variables: any; model: string }) =>
    apiClient.post<any>(`/core/prompts/app/templates/${encodeURIComponent(id)}/preview`, body),
  optimize: (body: { prompt: string; template_id?: string; model: string }) =>
    apiClient.post<any>('/core/prompts/app/optimize', body),
  run: (body: { template_id?: string; instance_id?: string; variables: any; model: string }) =>
    apiClient.post<any>('/core/prompts/app/run', body),
  categories: () =>
    apiClient.get<string[]>('/core/prompts/app/categories'),
  createCategory: (body: { name: string; display_order?: number }) =>
    apiClient.post<any>('/core/prompts/app/categories', body),
  seed: () => apiClient.post<any>('/core/prompts/app/seed', {}),
  listInstances: () => apiClient.get<any>('/core/prompts/app/instances'),
  createInstance: (body: any) => apiClient.post<any>('/core/prompts/app/instances', body),
  updateInstance: (id: string, body: any) => apiClient.put<any>(`/core/prompts/app/instances/${encodeURIComponent(id)}`, body),
  deleteInstance: (id: string) => apiClient.delete<any>(`/core/prompts/app/instances/${encodeURIComponent(id)}`),
  signTemplate: (templateId: string, data: { private_key: string; version?: string }) =>
    apiClient.post<{ status: string; bundle_sha256: string; version: string; signature: string }>(`/core/prompts/app/templates/${encodeURIComponent(templateId)}/sign`, data),
  deleteTemplate: (id: string) =>
    apiClient.delete<any>(`/core/prompts/app/templates/${encodeURIComponent(id)}`),
};

export const promptEvalApi = {
  listTestCases: (templateId?: string) => {
    const q = templateId ? `?template_id=${encodeURIComponent(templateId)}` : '';
    return apiClient.get<any>(`/core/prompts/eval/test-cases${q}`);
  },
  createTestCase: (body: any) =>
    apiClient.post<any>('/core/prompts/eval/test-cases', body),
  deleteTestCase: (id: string) =>
    apiClient.delete<any>(`/core/prompts/eval/test-cases/${encodeURIComponent(id)}`),
  createRun: (body: any) =>
    apiClient.post<any>('/core/prompts/eval/runs', body),
  listRuns: (templateId?: string) => {
    const q = templateId ? `?template_id=${encodeURIComponent(templateId)}` : '';
    return apiClient.get<any>(`/core/prompts/eval/runs${q}`);
  },
  getRun: (id: string) =>
    apiClient.get<any>(`/core/prompts/eval/runs/${encodeURIComponent(id)}`),
};

export const promptOptimizeApi = {
  run: (body: { prompt: string; model: string }) =>
    apiClient.post<any>('/core/prompts/optimize', body),
};

// ==================== Learning / Releases / Approvals (Phase 6) ====================

export interface LearningArtifact {
  artifact_id: string;
  kind: string;
  target_type: string;
  target_id: string;
  version: string;
  status: string;
  trace_id?: string | null;
  run_id?: string | null;
  payload: Record<string, unknown>;
  metadata: Record<string, unknown>;
  created_at?: number | string;
}

export interface LearningArtifactListResponse {
  items: LearningArtifact[];
  total: number;
  limit: number;
  offset: number;
}

export const learningApi = {
  listArtifacts: async (params: {
    target_type?: string;
    target_id?: string;
    kind?: string;
    status?: string;
    trace_id?: string;
    run_id?: string;
    limit?: number;
    offset?: number;
  } = {}) => {
    const q = new URLSearchParams();
    if (params.target_type) q.set('target_type', params.target_type);
    if (params.target_id) q.set('target_id', params.target_id);
    if (params.kind) q.set('kind', params.kind);
    if (params.status) q.set('status', params.status);
    if (params.trace_id) q.set('trace_id', params.trace_id);
    if (params.run_id) q.set('run_id', params.run_id);
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<LearningArtifactListResponse>(`/core/learning/artifacts${qs ? `?${qs}` : ''}`);
  },

  getArtifact: async (artifactId: string) => {
    return apiClient.get<LearningArtifact>(`/core/learning/artifacts/${artifactId}`);
  },

  setArtifactStatus: async (artifactId: string, status: string, metadata_update: Record<string, unknown> = {}) => {
    return apiClient.post<{ status: string; artifact_id: string; new_status: string }>(`/core/learning/artifacts/${artifactId}/status`, {
      status,
      metadata_update,
    });
  },

  publishCandidate: async (candidateId: string, payload: Record<string, unknown>) => {
    return apiClient.post<any>(`/core/learning/releases/${candidateId}/publish`, payload);
  },

  rollbackCandidate: async (candidateId: string, payload: Record<string, unknown>) => {
    return apiClient.post<any>(`/core/learning/releases/${candidateId}/rollback`, payload);
  },

  expireReleases: async (payload: Record<string, unknown> = {}) => {
    return apiClient.post<any>(`/core/learning/releases/expire`, payload);
  },

  autoRollbackRegression: async (payload: Record<string, unknown>) => {
    return apiClient.post<any>(`/core/learning/auto-rollback/regression`, payload);
  },

  cleanupRollbackApprovals: async (payload: Record<string, unknown> = {}) => {
    return apiClient.post<any>(`/core/learning/approvals/cleanup-rollback-approvals`, payload);
  },

  autocaptureToPromptRevision: async (payload: {
    artifact_id: string;
    patch?: { prepend?: string; append?: string };
    priority?: number;
    exclusive_group?: string;
    create_release_candidate?: boolean;
    summary?: string;
  }) => {
    return apiClient.post<any>(`/core/learning/autocapture/to_prompt_revision`, payload as any);
  },

  listRollouts: async (params: { target_type?: string; target_id?: string; limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.target_type) q.set('target_type', params.target_type);
    if (params.target_id) q.set('target_id', params.target_id);
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<any>(`/core/learning/rollouts${qs ? `?${qs}` : ''}`);
  },

  upsertRollout: async (payload: Record<string, unknown>) => {
    return apiClient.put<any>(`/core/learning/rollouts`, payload);
  },

  deleteRollout: async (params: { target_type: string; target_id: string }) => {
    const q = new URLSearchParams();
    q.set('target_type', params.target_type);
    q.set('target_id', params.target_id);
    return apiClient.delete<any>(`/core/learning/rollouts?${q.toString()}`);
  },

  addMetricSnapshot: async (candidateId: string, payload: Record<string, unknown>) => {
    return apiClient.post<any>(`/core/learning/releases/${encodeURIComponent(candidateId)}/metrics/snapshots`, payload);
  },

  listMetricSnapshots: async (
    candidateId: string,
    params: { metric_key?: string; limit?: number; offset?: number } = {}
  ) => {
    const q = new URLSearchParams();
    if (params.metric_key) q.set('metric_key', params.metric_key);
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<any>(`/core/learning/releases/${encodeURIComponent(candidateId)}/metrics/snapshots${qs ? `?${qs}` : ''}`);
  },
};

export interface ApprovalRequestSummary {
  request_id: string;
  user_id: string;
  operation: string;
  status: string;
  rule_id?: string | null;
  rule_type?: string | null;
  change_id?: string | null;
  change_links?: Record<string, unknown> | null;
  created_at?: string;
  expires_at?: string | null;
  metadata?: Record<string, unknown>;
  related_counts?: Record<string, unknown>;
}

export interface ApprovalExemptionItem {
  exemption_id: string;
  tool_pattern: string;
  approved_by: string;
  expires_at: string;
  rationale?: string;
  tenant_id?: string;
  actor_id?: string;
  revoked?: boolean;
}

export const approvalsApi = {
  listPending: async (params: { user_id?: string; limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.user_id) q.set('user_id', params.user_id);
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    q.set('order_by', 'created_at');
    q.set('order_dir', 'asc');
    return apiClient.get<{ items: ApprovalRequestSummary[]; total: number }>(`/core/approvals/pending?${q.toString()}`);
  },

  get: async (requestId: string) => {
    return apiClient.get<any>(`/core/approvals/${requestId}`);
  },

  approve: async (requestId: string, approved_by: string, comments: string = '') => {
    return apiClient.post<any>(`/core/approvals/${requestId}/approve`, { approved_by, comments });
  },

  reject: async (requestId: string, rejected_by: string, comments: string = '') => {
    return apiClient.post<any>(`/core/approvals/${requestId}/reject`, { rejected_by, comments });
  },

  replay: async (requestId: string, payload: Record<string, unknown> = {}) => {
    return apiClient.post<any>(`/platform/approvals/${requestId}/replay`, payload as any);
  },

  listExemptions: async (params: { active_only?: boolean } = {}) => {
    const q = new URLSearchParams();
    if (params.active_only) q.set('active_only', 'true');
    const qs = q.toString();
    return apiClient.get<{ status: string; items: ApprovalExemptionItem[]; total: number }>(
      `/platform/approvals/exemptions${qs ? `?${qs}` : ''}`,
    );
  },

  upsertExemption: async (body: {
    tool_pattern: string;
    expires_at: string;
    rationale: string;
    exemption_id?: string;
    tenant_id?: string;
    actor_id?: string;
  }) => {
    return apiClient.post<{ status: string; item: ApprovalExemptionItem }>(
      `/platform/approvals/exemptions`,
      body as any,
    );
  },

  revokeExemption: async (exemptionId: string) => {
    return apiClient.post<{ status: string; item?: ApprovalExemptionItem }>(
      `/platform/approvals/exemptions/${encodeURIComponent(exemptionId)}/revoke`,
      {} as any,
    );
  },
};

// ==================== MCP API ====================

export interface McpCompat {
  tier?: string;
  schedulable?: boolean;
  ui_state?: string;
  upgrade?: { recommended?: string; auto_generated_artifacts?: string[] };
  issues?: Array<{ code?: string; severity?: string; message?: string }>;
  connection_status?: string;
}

export interface McpServer {
  name: string;
  enabled: boolean;
  status?: string;  // draft | ready | published | listed | deprecated
  transport?: string;
  url?: string;
  command?: string;
  args?: string[];
  auth?: Record<string, unknown>;
  allowed_tools?: string[];
  metadata?: Record<string, unknown>;
  source?: string;  // "internal" = 本地工作台工具, "external" = 外部 MCP Server
  /** Phase C: COMPAT.yaml honesty */
  compat?: McpCompat;
}

export interface McpServerListResponse {
  servers: McpServer[];
}

export const mcpApi = {
  listServers: async () => {
    return apiClient.get<McpServerListResponse>('/core/mcp/servers');
  },

  enableServer: async (serverName: string) => {
    return apiClient.post<{ status: string }>(`/core/mcp/servers/${serverName}/enable`, {});
  },

  disableServer: async (serverName: string) => {
    return apiClient.post<{ status: string }>(`/core/mcp/servers/${serverName}/disable`, {});
  },

  reloadServers: async () => {
    return apiClient.post<{ status: string; servers: string[] }>('/core/mcp/servers/reload', {});
  },

  signServer: async (serverName: string, data: { private_key: string; version?: string }) => {
    return apiClient.post<{ status: string; bundle_sha256: string; version: string; signature: string }>(`/core/mcp/servers/${serverName}/sign`, data);
  },

  listSeeds: async () => {
    return apiClient.get<{ seeds: { id: string; name: string; transport: string; description: string; installed: boolean }[]; total: number }>('/core/mcp/servers/seeds');
  },

  installSeed: async (seedId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/mcp/servers/seeds/${encodeURIComponent(seedId)}/install`);
  },
};

export const workspaceMcpApi = {
  listServers: async () => {
    return apiClient.get<McpServerListResponse>('/core/workspace/mcp/servers');
  },

  getServer: async (serverName: string) => {
    return apiClient.get<McpServer>(`/core/workspace/mcp/servers/${serverName}`);
  },

  discoverTools: async (serverName: string, params?: { timeout_seconds?: number }) => {
    const query = new URLSearchParams();
    if (params?.timeout_seconds) query.set('timeout_seconds', String(params.timeout_seconds));
    const qs = query.toString();
    return apiClient.get<{ tools: { name: string; description?: string; input_schema?: Record<string, unknown> }[]; total: number }>(
      `/core/workspace/mcp/servers/${serverName}/tools${qs ? '?' + qs : ''}`
    );
  },

  policyCheck: async (serverName: string) => {
    return apiClient.get<{ env: string; server_name: string; transport: string; ok: boolean; reason?: string; details?: any }>(
      `/core/workspace/mcp/servers/${serverName}/policy-check`
    );
  },

  upsertServer: async (payload: McpServer) => {
    return apiClient.post<{ status: string; server?: { name: string; enabled: boolean } }>('/core/workspace/mcp/servers', payload as any);
  },

  autoFill: async (data: { name: string; description: string }) => {
    return apiClient.post<{
      transport?: string;
      url?: string;
      command?: string;
      args?: unknown[];
      allowed_tools?: string[];
      auth?: unknown;
      metadata?: Record<string, unknown>;
      error?: string;
    }>('/core/workspace/mcp/servers/auto-fill', data);
  },

  createDialog: async (data: { text: string; history?: { role: string; content: string }[] }) => {
    return apiClient.post<{
      next: 'ask' | 'draft';
      reply: string;
      questions?: string[];
      draft?: Record<string, unknown>;
      mcp_preview?: string;
      error?: string;
    }>('/core/workspace/mcp/servers/create-dialog', data);
  },

  updateServer: async (serverName: string, payload: Partial<McpServer>) => {
    return apiClient.put<{ status: string; server?: { name: string; enabled: boolean } }>(`/core/workspace/mcp/servers/${serverName}`, payload as any);
  },

  enableServer: async (serverName: string) => {
    return apiClient.post<{ status: string }>(`/core/workspace/mcp/servers/${serverName}/enable`, {});
  },

  disableServer: async (serverName: string) => {
    return apiClient.post<{ status: string }>(`/core/workspace/mcp/servers/${serverName}/disable`, {});
  },

  submitForReview: async (serverName: string) => {
    return apiClient.post<{ status: string; lint: Record<string, unknown> }>(`/core/workspace/mcp/servers/${serverName}/submit-for-review`);
  },

  audit: async (serverName: string) => {
    return apiClient.post<{
      server_name: string;
      issues: Array<{
        severity: string; category: string; field?: string; message: string;
        suggestion?: string; fix_available?: boolean; fix?: { type: string; [k: string]: unknown };
      }>;
      summary: { errors: number; warnings: number; info: number; total: number; health: string };
    }>(`/core/workspace/mcp/servers/${encodeURIComponent(serverName)}/audit`);
  },

  reloadServers: async () => {
    return apiClient.post<{ status: string; servers: string[] }>('/core/workspace/mcp/servers/reload', {});
  },

  createFromTemplate: async (template: string, data: { name: string; description?: string }) => {
    return apiClient.post<{ status: string; name: string; template: string }>(
      `/core/workspace/mcp/templates/${template}/create`, data as any
    );
  },

  deleteServer: async (serverName: string) => {
    return apiClient.delete<{ status: string; name: string }>(`/core/workspace/mcp/servers/${serverName}`);
  },

  listGatedTools: async (serverName: string) => {
    return apiClient.get<{
      ok?: boolean;
      tier?: string;
      ui_state?: string;
      pending_confirm?: string[];
      confirmed_tools?: string[];
      tools?: Array<{
        name: string;
        risk_level?: string;
        confirmed?: boolean;
        needs_confirm?: boolean;
        approval_required_effective?: boolean;
      }>;
      note?: string;
    }>(`/core/workspace/mcp/servers/${encodeURIComponent(serverName)}/gated-tools`);
  },

  confirmGatedTool: async (serverName: string, toolName: string) => {
    return apiClient.post<{ ok?: boolean; tool?: string; confirmed_tools?: string[] }>(
      `/core/workspace/mcp/servers/${encodeURIComponent(serverName)}/gated-tools/${encodeURIComponent(toolName)}/confirm`,
      {}
    );
  },

  revokeGatedTool: async (serverName: string, toolName: string) => {
    return apiClient.post<{ ok?: boolean; tool?: string; confirmed_tools?: string[] }>(
      `/core/workspace/mcp/servers/${encodeURIComponent(serverName)}/gated-tools/${encodeURIComponent(toolName)}/revoke`,
      {}
    );
  },
};

// ==================== Package / Plugin API ====================

export const packageApi = {
  listWorkspace: async () => {
    return apiClient.get<{ items: any[]; total: number }>('/core/workspace/packages');
  },
  listMarketplace: async () => {
    return apiClient.get<{ packages: any[]; total: number }>('/core/packages');
  },
  get: async (name: string) => {
    return apiClient.get<any>(`/core/workspace/packages/${name}`);
  },
  install: async (name: string, opts?: { allow_overwrite?: boolean }) => {
    return apiClient.post<{ status: string; record: any }>(`/core/workspace/packages/${name}/install`, opts || {});
  },
  uninstall: async (name: string, opts?: { keep_modified?: boolean }) => {
    return apiClient.post<{ status: string; result: any }>(`/core/workspace/packages/${name}/uninstall`, opts || {});
  },
  getVersions: async (name: string) => {
    return apiClient.get<{ versions: any[]; total: number }>(`/core/packages/${name}/versions`);
  },
};

// ==================== Skill API ====================

/** Unified skill categories — single source of truth for all skill forms */
export const SKILL_CATEGORIES = [
  "general", "execution", "retrieval", "analysis", "generation", "transformation",
  "reasoning", "coding", "search", "tool", "communication",
] as const;

/** Human-readable meaning for each category (wizard / create forms). */
export const SKILL_CATEGORY_HELP: Record<(typeof SKILL_CATEGORIES)[number], string> = {
  general: "通用：不好归入其他类，或覆盖多类能力时的默认分类",
  execution: "执行：调用工具/脚本/命令完成动作（改文件、跑任务、发请求等）",
  retrieval: "检索：从知识库/文档/资料中查找并整理证据后回答",
  analysis: "分析：基于已有信息做诊断、对比、归因、评估与建议",
  generation: "生成：产出新内容（文案、报告、大纲、幻灯片、代码草稿等）",
  transformation: "转换：格式/结构变换或抽取（JSON↔Markdown、表格整理、字段映射）",
  reasoning: "推理：多步规划、决策、推演（偏思考链，不一定写文件）",
  coding: "编码：写/改/审代码、补测试、修缺陷等工程向任务",
  search: "搜索：偏外部/开放域检索（网页、公开信息），区别于内部 knowledge retrieval",
  tool: "工具封装：把某个 Tool/API 包装成可复用 Skill（薄编排层）",
  communication: "沟通：客服对话、通知文案、会议纪要、对外回复等交互向",
};

export const SKILL_CATEGORY_OPTIONS = SKILL_CATEGORIES.map((v) => ({
  value: v,
  label: `${v} — ${SKILL_CATEGORY_HELP[v].split("：")[0] || v}`,
}));

export interface SkillCompat {
  tier?: string;
  schedulable?: boolean;
  ui_state?: string;
  upgrade?: { recommended?: string; auto_generated_artifacts?: string[] };
  issues?: Array<{ code?: string; severity?: string; message?: string }>;
}

export interface Skill {
  id: string;
  name: string;
  category: string;
  description?: string;
  enabled: boolean;
  config?: Record<string, unknown>;
  input_schema?: Record<string, unknown>;
  output_schema?: Record<string, unknown>;
  type?: string;
  status?: string;
  metadata?: Record<string, unknown>;
  lint?: { risk_level: string; error_count: number; warning_count: number; blocked: boolean };
  /** Phase A: COMPAT.yaml honesty (现在就能用 / 还差几步 / 不能用) */
  compat?: SkillCompat;
}

export interface SkillDetail {
  id: string;
  name: string;
  type?: string;
  category?: string;
  description?: string;
  enabled: boolean;
  status?: string;
  config?: Record<string, unknown>;
  input_schema?: Record<string, unknown>;
  output_schema?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
}

export interface SkillListResponse {
  skills: Skill[];
  total: number;
  limit: number;
  offset: number;
}

export const skillApi = {
  list: async (params?: { category?: string; status?: string; enabled_only?: boolean; limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.category) query.set('category', params.category);
    if (params?.status) query.set('status', params.status);
    if (params?.enabled_only) query.set('enabled_only', 'true');
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<SkillListResponse>(`/core/skills${qs ? '?' + qs : ''}`);
  },

  get: async (skillId: string) => {
    return apiClient.get<SkillDetail>(`/core/skills/${skillId}`);
  },

  getSop: async (skillId: string) => {
    return apiClient.get<{ skill_id: string; skill_md?: string; sop: string }>(`/core/skills/${skillId}/sop`);
  },

  create: async (data: { name: string; description: string; category?: string }) => {
    return apiClient.post<{ id: string; status: string }>('/core/skills', data);
  },

  update: async (skillId: string, data: Record<string, unknown>) => {
    return apiClient.put<{ status: string }>(`/core/skills/${skillId}`, data);
  },

  delete: async (skillId: string, params?: { delete_files?: boolean }) => {
    const qs = params?.delete_files ? '?delete_files=true' : '';
    return apiClient.delete<{ status: string }>(`/core/skills/${skillId}${qs}`);
  },

  enable: async (skillId: string) => {
    return apiClient.post<{ status: string }>(`/core/skills/${skillId}/enable`);
  },

  disable: async (skillId: string) => {
    return apiClient.post<{ status: string }>(`/core/skills/${skillId}/disable`);
  },

  restore: async (skillId: string) => {
    return apiClient.post<{ status: string }>(`/core/skills/${skillId}/restore`);
  },

  execute: async (skillId: string, data: { input?: Record<string, unknown>; context?: Record<string, unknown>; options?: { toolset?: string }; config?: Record<string, unknown> } = {}) => {
    return apiClient.post<{ execution_id: string; run_id: string; trace_id?: string; ok: boolean; status: string; output?: unknown; error?: any; duration_ms?: number; tokens?: { prompt_tokens?: number; completion_tokens?: number; total_tokens?: number }; quality_review?: Record<string, unknown> }>(
      `/core/skills/${skillId}/execute`,
      withSkillExecuteDefaults(data),
    );
  },

  /** Post-run product quality (stream complete path). Runtime ok ≠ content ok. */
  reviewOutput: async (
    skillId: string,
    data: { input?: unknown; output?: unknown; status?: string; execution_id?: string; run_id?: string; prefer_embedded?: boolean } = {},
  ) => {
    return apiClient.post<Record<string, unknown>>(`/core/skills/${skillId}/review-output`, data);
  },

  /** Append quality SOP iron-laws into SKILL.md (idempotent). */
  applyQualityFix: async (
    skillId: string,
    data: { issue_codes?: string[]; fix_ids?: string[] } = {},
  ) => {
    return apiClient.post<{
      status: string;
      applied?: string[];
      skipped?: string[];
      message?: string;
      path?: string;
      error?: string;
    }>(`/core/skills/${skillId}/apply-quality-fix`, data);
  },

  lint: async (skillId: string) => {
    return apiClient.get<{ skill_id: string; lint: any; fixes?: any[]; fix_summary?: any }>(`/core/skills/${skillId}/lint`);
  },

  applyLintFix: async (skillId: string, body: { fix_ids?: string[]; issue_codes?: string[]; dry_run?: boolean } = {}) => {
    return apiClient.post<any>(`/core/skills/${skillId}/apply-lint-fix`, body as any);
  },

  getExecutionHelp: async (skillId: string) => {
    return apiClient.get<{
      skill_id: string;
      help_markdown: string;
      examples: Array<{ title: string; content: string }>;
      input_schema?: Record<string, unknown> | null;
      default_input?: string;
      timeout?: number;
    }>(`/core/skills/${skillId}/execution-help`);
  },

  generateExecutionExamples: async (
    skillId: string,
    data?: { persist?: boolean; refine_hint?: string },
  ) => {
    return apiClient.post<{
      status: string;
      skill_id: string;
      examples: Array<{ title: string; content: string }>;
      model?: string;
      source?: string;
      warning?: string;
      persisted?: boolean;
    }>(`/core/skills/${skillId}/generate-execution-examples`, data || {});
  },

  lintConflicts: async (params: { threshold?: number; min_overlap?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.threshold !== undefined) q.set('threshold', String(params.threshold));
    if (params.min_overlap !== undefined) q.set('min_overlap', String(params.min_overlap));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<{ status: string; items: any[]; total: number }>(`/core/skills/meta/lint-conflicts?${q.toString()}`);
  },

  skillMetrics: async (params: { since_hours?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<{ status: string; items: any[]; total: number; since_hours: number }>(`/core/skills/observability/skill-metrics?${q.toString()}`);
  },

  routingFunnel: async (params: { since_hours?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<{ status: string; items: any[]; total: number; since_hours: number }>(`/core/skills/observability/routing-funnel?${q.toString()}`);
  },

  routingExplain: async (params: { since_hours?: number; limit?: number; skill_id?: string; selected_kind?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    if (params.skill_id) q.set('skill_id', params.skill_id);
    if (params.selected_kind) q.set('selected_kind', params.selected_kind);
    return apiClient.get<{ status: string; items: any[]; total: number; since_hours: number }>(`/core/skills/observability/routing-explain?${q.toString()}`);
  },

  routingReplay: async (params: { routing_decision_id: string; since_hours?: number; limit?: number } ) => {
    const q = new URLSearchParams();
    q.set('routing_decision_id', params.routing_decision_id);
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<any>(`/core/skills/observability/routing-replay?${q.toString()}`);
  },

  routingMetrics: async (params: { since_hours?: number; bucket_minutes?: number; skill_id?: string; coding_policy_profile?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.bucket_minutes !== undefined) q.set('bucket_minutes', String(params.bucket_minutes));
    if (params.skill_id) q.set('skill_id', params.skill_id);
    if (params.coding_policy_profile) q.set('coding_policy_profile', params.coding_policy_profile);
    return apiClient.get<any>(`/core/skills/observability/routing-metrics?${q.toString()}`);
  },

  routingMetricTags: async () => {
    return apiClient.get<any>(`/core/skills/observability/routing-metrics/tags`);
  },
};

export const workspaceSkillApi = {
  list: async (params?: { category?: string; status?: string; enabled_only?: boolean; include_lint?: boolean; limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.category) query.set('category', params.category);
    if (params?.status) query.set('status', params.status);
    if (params?.enabled_only) query.set('enabled_only', 'true');
    if (params?.include_lint) query.set('include_lint', 'true');
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<SkillListResponse>(`/core/workspace/skills${qs ? '?' + qs : ''}`);
  },

  create: async (data: {
    name: string;
    skill_id?: string;
    display_name?: string;
    description: string;
    category: string;
    version?: string;
    status?: string;
    skill_kind?: string;
    execution_type?: string;
    permissions?: string[];
    trigger_conditions?: string[];
    decision_tree?: any[];
    resources?: Record<string, unknown>;
    input_schema?: Record<string, unknown>;
    output_schema?: Record<string, unknown>;
    config?: Record<string, unknown>;
    template?: string;
    sop?: string;
    metadata?: Record<string, unknown>;
  }) => {
    return apiClient.post<{ id: string; status: string; lint?: any }>(`/core/workspace/skills`, data);
  },

  get: async (skillId: string) => {
    return apiClient.get<SkillDetail>(`/core/workspace/skills/${skillId}`);
  },

  update: async (skillId: string, data: Record<string, unknown>) => {
    return apiClient.put<{ status: string; id: string; lint?: any }>(`/core/workspace/skills/${skillId}`, data);
  },

  enable: async (skillId: string) => {
    return apiClient.post<{ status: string; lint?: any; lint_summary?: any }>(`/core/workspace/skills/${skillId}/enable`);
  },

  /** §5.4 升格预览：草稿摘要 / 权限 / SOP 差异 */
  handlerDraftPreview: async (skillId: string) => {
    return apiClient.get<{
      status: string;
      skill_id: string;
      ok?: boolean;
      draft_summary?: string;
      draft_preview?: string;
      draft_sha256_16?: string;
      permissions?: string[];
      sop_excerpt?: string;
      sop_vs_draft?: string[];
      execution_type?: string;
      compat?: { tier?: string; ui_state?: string; schedulable?: boolean };
    }>(`/core/workspace/skills/${skillId}/handler-draft-preview`);
  },

  /** Phase A §5.4: promote handler.py.draft → handler.py */
  enableHandlerDraft: async (skillId: string, body: { permissions?: string[] } = {}) => {
    return apiClient.post<{
      status: string;
      skill_id: string;
      tier?: string;
      schedulable?: boolean;
      ok?: boolean;
      draft_sha256?: string;
      permissions_at_enable?: string[];
      permissions_updated?: boolean;
    }>(`/core/workspace/skills/${skillId}/enable-handler-draft`, body);
  },

  /** §5.4 丢弃草稿，继续 prompt */
  discardHandlerDraft: async (skillId: string) => {
    return apiClient.post<{ status: string; skill_id: string; ok?: boolean; discarded?: boolean }>(
      `/core/workspace/skills/${skillId}/discard-handler-draft`,
      {},
    );
  },

  /** §5.4 可选试跑：静态 compile + execute */
  handlerDraftDryRun: async (skillId: string) => {
    return apiClient.post<{
      status: string;
      skill_id: string;
      ok?: boolean;
      compile_ok?: boolean;
      has_execute?: boolean;
      error?: string;
      errors?: string[];
    }>(`/core/workspace/skills/${skillId}/handler-draft-dry-run`, {});
  },

  disable: async (skillId: string) => {
    return apiClient.post<{ status: string }>(`/core/workspace/skills/${skillId}/disable`);
  },

  restore: async (skillId: string) => {
    return apiClient.post<{ status: string }>(`/core/workspace/skills/${skillId}/restore`);
  },

  sign: async (skillId: string, data: { private_key: string }) => {
    return apiClient.post<{ status: string; bundle_sha256: string; version: string; signature: string }>(`/core/workspace/skills/${skillId}/sign`, data);
  },

  submitForReview: async (skillId: string) => {
    return apiClient.post<{ status: string; skill_id: string; new_status: string; governance: string; lint: Record<string, unknown> }>(`/core/workspace/skills/${skillId}/submit-for-review`);
  },

  delete: async (skillId: string, opts?: { delete_files?: boolean }) => {
    const query = new URLSearchParams();
    if (opts?.delete_files) query.set('delete_files', 'true');
    const qs = query.toString();
    return apiClient.delete<{ status: string }>(`/core/workspace/skills/${skillId}${qs ? '?' + qs : ''}`);
  },

  execute: async (skillId: string, data: { input?: Record<string, unknown>; context?: Record<string, unknown>; options?: { toolset?: string }; config?: Record<string, unknown> } = {}) => {
    return apiClient.post<{ execution_id: string; run_id: string; trace_id?: string; ok: boolean; status: string; output?: unknown; error?: any; duration_ms?: number; tokens?: { prompt_tokens?: number; completion_tokens?: number; total_tokens?: number }; quality_review?: Record<string, unknown> }>(
      `/core/workspace/skills/${skillId}/execute`,
      withSkillExecuteDefaults(data),
    );
  },

  reviewOutput: async (
    skillId: string,
    data: { input?: unknown; output?: unknown; status?: string; execution_id?: string; run_id?: string } = {},
  ) => {
    return apiClient.post<Record<string, unknown>>(`/core/workspace/skills/${skillId}/review-output`, data);
  },

  applyQualityFix: async (
    skillId: string,
    data: { issue_codes?: string[]; fix_ids?: string[] } = {},
  ) => {
    return apiClient.post<{
      status: string;
      applied?: string[];
      skipped?: string[];
      message?: string;
      path?: string;
      error?: string;
    }>(`/core/workspace/skills/${skillId}/apply-quality-fix`, data);
  },

  getExecutionHelp: async (skillId: string) => {
    return apiClient.get<{
      skill_id: string;
      help_markdown: string;
      examples: Array<{ title: string; content: string }>;
      input_schema?: Record<string, unknown> | null;
      /** First recommended test case; UI auto-fills on open */
      default_input?: string;
    }>(`/core/workspace/skills/${skillId}/execution-help`);
  },

  generateExecutionExamples: async (
    skillId: string,
    data?: { persist?: boolean; refine_hint?: string },
  ) => {
    return apiClient.post<{
      status: string;
      skill_id: string;
      examples: Array<{ title: string; content: string }>;
      model?: string;
      source?: string;
      warning?: string;
      persisted?: boolean;
    }>(`/core/workspace/skills/${skillId}/generate-execution-examples`, data || {});
  },

  getSkillMarkdown: async (skillId: string) => {
    return apiClient.get<{ skill_id: string; path: string; content: string }>(`/core/workspace/skills/${skillId}/skill-md`);
  },

  updateSkillMarkdown: async (skillId: string, data: { mode?: 'replace_body' | 'replace_all'; body?: string; content?: string }) => {
    return apiClient.put<{ status: string; skill_id: string; path: string; lint?: any }>(`/core/workspace/skills/${skillId}/skill-md`, data as any);
  },

  reload: async (skillId: string) => {
    return apiClient.post<{ status: string; skill_id: string }>(`/core/workspace/skills/${skillId}/reload`, {});
  },

  governancePreview: async (data: { skill_kind?: string; permissions?: string[]; config?: Record<string, unknown>; tenant_id?: string; actor_id?: string; session_id?: string }) => {
    return apiClient.post<{
      scope: string;
      skill_kind: string;
      risk_level: string;
      requires_confirmation: boolean;
      approval?: any;
      hints?: string[];
      permission_details?: Record<string, any>;
      recommendations?: any;
    }>(
      `/core/workspace/skills/governance-preview`,
      data as any
    );
  },

  permissionsCatalog: async () => {
    return apiClient.get<{ scope: string; items: any[]; default_permissions?: string[]; version?: string; source?: string; tenant_id?: string; channel?: string }>(
      `/core/workspace/skills/meta/permissions-catalog`
    );
  },

  skillSpecV2Schema: async () => {
    return apiClient.get<{ schema: any; version: string; source?: string; tenant_id?: string; channel?: string }>(`/core/workspace/skills/meta/skill-spec-v2-schema`);
  },

  configRegistryStatus: async (params: { asset_type: string; scope?: string; tenant_id?: string; channel?: string }) => {
    const q = new URLSearchParams();
    q.set('asset_type', params.asset_type);
    if (params.scope) q.set('scope', params.scope);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.channel) q.set('channel', params.channel);
    return apiClient.get<{ status: string; published: any; tenant_id: string; channel: string; scope: string; asset_type: string }>(
      `/core/workspace/skills/meta/config-registry/status?${q.toString()}`
    );
  },

  configRegistryVersions: async (params: { asset_type: string; scope?: string; tenant_id?: string; limit?: number; offset?: number }) => {
    const q = new URLSearchParams();
    q.set('asset_type', params.asset_type);
    if (params.scope) q.set('scope', params.scope);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    if (params.offset !== undefined) q.set('offset', String(params.offset));
    return apiClient.get<{ status: string; items: any[]; limit: number; offset: number; tenant_id: string; scope: string; asset_type: string }>(
      `/core/workspace/skills/meta/config-registry/versions?${q.toString()}`
    );
  },

  configRegistryAsset: async (params: { asset_type: string; scope?: string; tenant_id?: string; version: string }) => {
    const q = new URLSearchParams();
    q.set('asset_type', params.asset_type);
    if (params.scope) q.set('scope', params.scope);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    q.set('version', params.version);
    return apiClient.get<{ status: string; item: any; tenant_id: string; scope: string; asset_type: string }>(
      `/core/workspace/skills/meta/config-registry/asset?${q.toString()}`
    );
  },

  configRegistryPublish: async (params: { asset_type: string; scope?: string; tenant_id?: string; channel?: string }, body: { version?: string; payload?: any; note?: string; confirm_phrase?: string } = {}) => {
    const q = new URLSearchParams();
    q.set('asset_type', params.asset_type);
    if (params.scope) q.set('scope', params.scope);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.channel) q.set('channel', params.channel);
    return apiClient.post<{ status: string; version: string; tenant_id: string; channel: string; scope: string; asset_type: string }>(
      `/core/workspace/skills/meta/config-registry/publish?${q.toString()}`,
      body
    );
  },

  configRegistryRollback: async (params: { asset_type: string; scope?: string; tenant_id?: string; channel?: string }) => {
    const q = new URLSearchParams();
    q.set('asset_type', params.asset_type);
    if (params.scope) q.set('scope', params.scope);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.channel) q.set('channel', params.channel);
    return apiClient.post<{ status: string; version: string | null; tenant_id: string; channel: string; scope: string; asset_type: string }>(
      `/core/workspace/skills/meta/config-registry/rollback?${q.toString()}`,
      {}
    );
  },

  configRegistryDiff: async (params: { asset_type: string; scope?: string; tenant_id?: string; channel?: string; from_ref?: string; to_version: string }) => {
    const q = new URLSearchParams();
    q.set('asset_type', params.asset_type);
    if (params.scope) q.set('scope', params.scope);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.channel) q.set('channel', params.channel);
    if (params.from_ref) q.set('from_ref', params.from_ref);
    q.set('to_version', params.to_version);
    return apiClient.get<{ status: string; assessment: any; diff: string; from_version?: string | null; to_version: string }>(
      `/core/workspace/skills/meta/config-registry/diff?${q.toString()}`
    );
  },

  lint: async (skillId: string) => {
    return apiClient.get<{ skill_id: string; lint: any; fixes?: any[]; fix_summary?: any }>(`/core/workspace/skills/${skillId}/lint`);
  },

  audit: async (skillId: string) => {
    return apiClient.post<{
      skill_id: string;
      issues: Array<{
        severity: string; category: string; field?: string; message: string;
        suggestion?: string; fix_available?: boolean; fix?: { type: string; fix_id?: string };
      }>;
      summary: { errors: number; warnings: number; info: number; total: number; health: string };
    }>(`/core/workspace/skills/${encodeURIComponent(skillId)}/audit`);
  },

  applyLintFix: async (skillId: string, body: { fix_ids?: string[]; issue_codes?: string[]; dry_run?: boolean } = {}) => {
    return apiClient.post<any>(`/core/workspace/skills/${skillId}/apply-lint-fix`, body as any);
  },

  lintConflicts: async (params: { threshold?: number; min_overlap?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.threshold !== undefined) q.set('threshold', String(params.threshold));
    if (params.min_overlap !== undefined) q.set('min_overlap', String(params.min_overlap));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<{ status: string; items: any[]; total: number }>(`/core/workspace/skills/meta/lint-conflicts?${q.toString()}`);
  },

  skillMetrics: async (params: { since_hours?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<{ status: string; items: any[]; total: number; since_hours: number }>(`/core/workspace/skills/observability/skill-metrics?${q.toString()}`);
  },

  routingFunnel: async (params: { since_hours?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<{ status: string; items: any[]; total: number; since_hours: number }>(`/core/workspace/skills/observability/routing-funnel?${q.toString()}`);
  },

  routingExplain: async (params: { since_hours?: number; limit?: number; skill_id?: string; selected_kind?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    if (params.skill_id) q.set('skill_id', params.skill_id);
    if (params.selected_kind) q.set('selected_kind', params.selected_kind);
    return apiClient.get<{ status: string; items: any[]; total: number; since_hours: number }>(`/core/workspace/skills/observability/routing-explain?${q.toString()}`);
  },

  routingReplay: async (params: { routing_decision_id: string; since_hours?: number; limit?: number }) => {
    const q = new URLSearchParams();
    q.set('routing_decision_id', params.routing_decision_id);
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    return apiClient.get<any>(`/core/workspace/skills/observability/routing-replay?${q.toString()}`);
  },

  routingMetrics: async (params: { since_hours?: number; bucket_minutes?: number; skill_id?: string; coding_policy_profile?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.since_hours !== undefined) q.set('since_hours', String(params.since_hours));
    if (params.bucket_minutes !== undefined) q.set('bucket_minutes', String(params.bucket_minutes));
    if (params.skill_id) q.set('skill_id', params.skill_id);
    if (params.coding_policy_profile) q.set('coding_policy_profile', params.coding_policy_profile);
    return apiClient.get<any>(`/core/workspace/skills/observability/routing-metrics?${q.toString()}`);
  },

  routingMetricTags: async () => {
    return apiClient.get<any>(`/core/workspace/skills/observability/routing-metrics/tags`);
  },

  listExecutions: async (skillId: string, params?: { limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<{ executions: any[]; total: number }>(`/core/workspace/skills/${skillId}/executions${qs ? '?' + qs : ''}`);
  },

  getVersions: async (skillId: string) => {
    return apiClient.get<{ versions: { version: string; is_active: boolean }[] }>(`/core/workspace/skills/${skillId}/versions`);
  },

  getActiveVersion: async (skillId: string) => {
    return apiClient.get<{ skill_id: string; active_version: string | null }>(`/core/workspace/skills/${skillId}/active-version`);
  },

  rollbackVersion: async (skillId: string, version: string) => {
    return apiClient.post<{ status: string; active_version: string | null }>(`/core/workspace/skills/${skillId}/versions/${version}/rollback`, {});
  },

  listSeeds: async () => {
    return apiClient.get<{ seeds: { id: string; name: string; description: string; category: string; installed: boolean }[]; total: number }>('/core/workspace/skills/seeds');
  },

  installSeed: async (seedId: string) => {
    return apiClient.post<{ status: string; id: string }>(`/core/workspace/skills/seeds/${encodeURIComponent(seedId)}/install`);
  },

  signAll: async (data: { private_key: string }) => {
    return apiClient.post<{ total: number; signed: number; failed: number; results: { skill_id: string; status: string }[] }>('/core/workspace/skills/sign-all', data);
  },

  autoFill: async (data: { name: string; description: string; refine_hint?: string }) => {
    return apiClient.post<{ name: string; display_name: string; description: string; category: string; version: string; skill_kind: string; permissions: string[]; trigger_conditions: string[]; input_schema: any; output_schema: any; config?: Record<string, unknown>; sop: string; error?: string }>('/core/workspace/skills/auto-fill', data);
  },

  createDialog: async (data: { text: string; history?: { role: string; content: string }[] }) => {
    return apiClient.post<{
      next: 'ask' | 'draft';
      reply: string;
      questions?: string[];
      draft?: Record<string, any>;
      skill_md_preview?: string;
      error?: string;
    }>('/core/workspace/skills/create-dialog', data);
  },

  importDetect: async (data: { url?: string; file_content?: string; sop_body?: string; name?: string; description?: string }) => {
    return apiClient.post<{
      tools?: string[]; execution_type?: string; timeout?: number;
      category?: string; capabilities?: string[]; trigger_keywords?: string[];
      reasoning?: string; detected_name?: string; detected_description?: string;
      display_name?: string; sop_body?: string;
      input_schema?: Record<string, unknown>; output_schema?: Record<string, unknown>;
      permissions?: unknown[]; trigger_conditions?: string[];
      error?: string;
    }>('/core/workspace/skills/import-detect', data);
  },
};

// ==================== Workspace Skill Installer (Open-source skills) ====================

export type WorkspaceSkillInstallerSourceType = 'git' | 'path' | 'zip';

export type WorkspaceSkillInstallerPlan = {
  source: Record<string, unknown>;
  detected_subdir?: string | null;
  skills: Array<{
    skill_id: string;
    name: string;
    description?: string;
    version?: string;
    kind?: string;
    runtime?: string;
    entrypoint?: string;
    permissions?: string[];
    limits_ok?: boolean;
    limits_error?: string | null;
  }>;
  warnings?: string[];
  plan_id?: string;
  plan_expires_at?: number;
  planned_skills_digest?: string;
};

export const workspaceSkillInstallerApi = {
  resolveHead: async (url: string) => {
    return apiClient.post<{ status: string; url: string; head_sha: string }>(`/core/workspace/skills/installer/resolve-head`, { url });
  },
  plan: async (data: {
    scope?: 'workspace';
    source_type: WorkspaceSkillInstallerSourceType;
    url?: string;
    ref?: string;
    path?: string;
    subdir?: string;
    auto_detect_subdir?: boolean;
    allow_overwrite?: boolean;
    skill_id?: string;
    metadata?: Record<string, unknown>;
  }) => {
    return apiClient.post<WorkspaceSkillInstallerPlan>(`/core/workspace/skills/installer/plan`, { scope: 'workspace', ...data });
  },

  install: async (data: {
    scope?: 'workspace';
    source_type: WorkspaceSkillInstallerSourceType;
    url?: string;
    ref?: string;
    path?: string;
    subdir?: string;
    auto_detect_subdir?: boolean;
    allow_overwrite?: boolean;
    skill_id?: string;
    metadata?: Record<string, unknown>;
    // guards:
    confirm?: boolean;
    plan_id?: string;
    require_approval?: boolean;
    approval_request_id?: string;
    details?: string;
  }) => {
    return apiClient.post<{ status: string; installed?: string[]; skipped?: any[]; base?: string }>(`/core/workspace/skills/installer/install`, { scope: 'workspace', ...data });
  },

  update: async (skillId: string, data?: { scope?: 'workspace'; ref?: string; metadata?: Record<string, unknown> }) => {
    return apiClient.post<{ status: string; installed?: string[]; skipped?: any[]; base?: string }>(`/core/workspace/skills/installer/update/${encodeURIComponent(skillId)}`, {
      scope: 'workspace',
      ...(data || {}),
    });
  },

  uninstall: async (skillId: string, params?: { delete_files?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.delete_files) q.set('delete_files', 'true');
    const qs = q.toString();
    return apiClient.post<{ status: string; skill_id: string; deleted: boolean }>(
      `/core/workspace/skills/installer/uninstall/${encodeURIComponent(skillId)}${qs ? `?${qs}` : ''}`,
      {}
    );
  },

  catalog: async (params?: { category?: string; query?: string }) => {
    const q = new URLSearchParams();
    if (params?.category) q.set('category', params.category);
    if (params?.query) q.set('query', params.query);
    const qs = q.toString();
    return apiClient.get<{ catalog: any[]; source: string; total: number }>(
      `/core/workspace/skills/installer/catalog${qs ? '?' + qs : ''}`
    );
  },

  uploadPlan: async (file: File, params?: { subdir?: string; skill_id?: string; auto_detect_subdir?: boolean }) => {
    const fd = new FormData();
    fd.append('file', file);
    if (params?.subdir) fd.append('subdir', params.subdir);
    if (params?.skill_id) fd.append('skill_id', params.skill_id);
    if (params?.auto_detect_subdir != null) fd.append('auto_detect_subdir', String(params.auto_detect_subdir));
    const res = await fetch('/api/core/workspace/skills/installer/upload-plan', { method: 'POST', body: fd });
    if (!res.ok) { const err = await res.json().catch(() => ({})); throw new Error((err as any).detail || 'upload plan failed'); }
    return res.json() as Promise<WorkspaceSkillInstallerPlan & { status: string }>;
  },

  uploadInstall: async (file: File, params?: { subdir?: string; skill_id?: string; auto_detect_subdir?: boolean; allow_overwrite?: boolean; plan_id?: string }) => {
    const fd = new FormData();
    fd.append('file', file);
    if (params?.subdir) fd.append('subdir', params.subdir);
    if (params?.skill_id) fd.append('skill_id', params.skill_id);
    if (params?.auto_detect_subdir != null) fd.append('auto_detect_subdir', String(params.auto_detect_subdir));
    if (params?.allow_overwrite != null) fd.append('allow_overwrite', String(params.allow_overwrite));
    if (params?.plan_id) fd.append('plan_id', params.plan_id);
    const res = await fetch('/api/core/workspace/skills/installer/upload-install', { method: 'POST', body: fd });
    if (!res.ok) { const err = await res.json().catch(() => ({})); throw new Error((err as any).detail || 'upload install failed'); }
    return res.json() as Promise<{ status: string; installed?: string[] }>;
  },
};

// ==================== Jobs / Cron (Roadmap-3) ====================

export interface Job {
  id: string;
  name: string;
  enabled: boolean;
  cron: string;
  timezone?: string | null;
  kind: 'agent' | 'skill' | 'tool' | 'graph' | string;
  target_id: string;
  user_id?: string | null;
  session_id?: string | null;
  payload?: Record<string, unknown>;
  options?: Record<string, unknown>;
  delivery?: Record<string, unknown>;
  last_run_at?: number | null;
  next_run_at?: number | null;
  lock_until?: number | null;
  lock_owner?: string | null;
  created_at?: number | null;
  updated_at?: number | null;
}

export interface JobRun {
  id: string;
  job_id: string;
  scheduled_for?: number | null;
  started_at?: number | null;
  finished_at?: number | null;
  status: string;
  trace_id?: string | null;
  run_id?: string | null;
  error?: string | null;
  result?: any;
  created_at?: number | null;
}

export interface JobDeliveryDLQItem {
  id: string;
  job_id: string;
  run_id?: string | null;
  url?: string | null;
  delivery?: any;
  payload?: any;
  attempts: number;
  error?: string | null;
  status: 'pending' | 'resolved' | string;
  created_at?: number | null;
  resolved_at?: number | null;
}

export const jobApi = {
  list: async (params: { limit?: number; offset?: number; enabled?: boolean } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    if (params.enabled != null) q.set('enabled', params.enabled ? 'true' : 'false');
    const qs = q.toString();
    return apiClient.get<{ items: Job[]; total: number; limit: number; offset: number }>(`/core/jobs${qs ? `?${qs}` : ''}`);
  },

  create: async (data: {
    name: string;
    kind: string;
    target_id: string;
    cron: string;
    enabled?: boolean;
    timezone?: string | null;
    user_id?: string | null;
    session_id?: string | null;
    payload?: Record<string, unknown>;
    options?: Record<string, unknown>;
    delivery?: Record<string, unknown>;
  }) => {
    return apiClient.post<Job>(`/core/jobs`, data);
  },

  get: async (jobId: string) => {
    return apiClient.get<Job>(`/core/jobs/${jobId}`);
  },

  update: async (jobId: string, data: Record<string, unknown>) => {
    return apiClient.put<Job>(`/core/jobs/${jobId}`, data);
  },

  delete: async (jobId: string) => {
    return apiClient.delete<{ status: string; job_id: string }>(`/core/jobs/${jobId}`);
  },

  enable: async (jobId: string) => {
    return apiClient.post<Job>(`/core/jobs/${jobId}/enable`, {});
  },

  disable: async (jobId: string) => {
    return apiClient.post<Job>(`/core/jobs/${jobId}/disable`, {});
  },

  runNow: async (jobId: string) => {
    return apiClient.post<any>(`/core/jobs/${jobId}/run`, {});
  },

  listRuns: async (jobId: string, params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ items: JobRun[]; total: number; limit: number; offset: number }>(`/core/jobs/${jobId}/runs${qs ? `?${qs}` : ''}`);
  },

  listDLQ: async (params: { status?: string; job_id?: string; limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    if (params.status) q.set('status', params.status);
    if (params.job_id) q.set('job_id', params.job_id);
    const qs = q.toString();
    return apiClient.get<{ items: JobDeliveryDLQItem[]; total: number; limit: number; offset: number }>(`/core/jobs/dlq${qs ? `?${qs}` : ''}`);
  },

  retryDLQ: async (dlqId: string) => {
    return apiClient.post<any>(`/core/jobs/dlq/${dlqId}/retry`, {});
  },

  deleteDLQ: async (dlqId: string) => {
    return apiClient.delete<{ status: string; dlq_id: string }>(`/core/jobs/dlq/${dlqId}`);
  },
};

// ==================== Gateway Admin API (pairings / tokens) ====================

export interface GatewayPairing {
  id: string;
  channel: string;
  channel_user_id: string;
  user_id: string;
  session_id?: string | null;
  tenant_id?: string | null;
  metadata?: any;
  created_at?: number | null;
  updated_at?: number | null;
}

export interface GatewayToken {
  id: string;
  name: string;
  tenant_id?: string | null;
  enabled: boolean | number;
  created_at?: number | null;
  metadata?: any;
}

export const gatewayAdminApi = {
  listPairings: async (params: { limit?: number; offset?: number; channel?: string; user_id?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    if (params.channel) q.set('channel', params.channel);
    if (params.user_id) q.set('user_id', params.user_id);
    const qs = q.toString();
    return apiClient.get<{ items: GatewayPairing[]; total: number; limit: number; offset: number }>(`/core/gateway/pairings${qs ? `?${qs}` : ''}`);
  },
  upsertPairing: async (data: { channel: string; channel_user_id: string; user_id: string; session_id?: string; tenant_id?: string; metadata?: any }) => {
    return apiClient.post<GatewayPairing>(`/core/gateway/pairings`, data);
  },
  deletePairing: async (params: { channel: string; channel_user_id: string }) => {
    const q = new URLSearchParams();
    q.set('channel', params.channel);
    q.set('channel_user_id', params.channel_user_id);
    return apiClient.delete<{ status: string }>(`/core/gateway/pairings?${q.toString()}`);
  },
  listTokens: async (params: { limit?: number; offset?: number; enabled?: boolean } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    if (params.enabled != null) q.set('enabled', params.enabled ? 'true' : 'false');
    const qs = q.toString();
    return apiClient.get<{ items: GatewayToken[]; total: number; limit: number; offset: number }>(`/core/gateway/tokens${qs ? `?${qs}` : ''}`);
  },
  createToken: async (data: { name: string; token: string; tenant_id?: string; enabled?: boolean; metadata?: any }) => {
    return apiClient.post<GatewayToken>(`/core/gateway/tokens`, data);
  },
  deleteToken: async (tokenId: string) => {
    return apiClient.delete<{ status: string; token_id: string }>(`/core/gateway/tokens/${tokenId}`);
  },
};

// ==================== Quota / Usage (PR-12/14 ops) ====================

export interface TenantQuotaSnapshot {
  tenant_id: string;
  version: number;
  quota: any;
  updated_at?: number | null;
}

export interface TenantUsageItem {
  tenant_id: string;
  day: string;
  metric_key: string;
  value: number;
  updated_at?: number | null;
}

export const quotaApi = {
  getSnapshot: async (tenantId: string) => {
    const q = new URLSearchParams({ tenant_id: tenantId });
    return apiClient.get<TenantQuotaSnapshot>(`/core/quota/snapshot?${q.toString()}`);
  },
  getUsage: async (params: { tenant_id: string; day_start?: string; day_end?: string; metric_key?: string; limit?: number; offset?: number }) => {
    const q = new URLSearchParams();
    q.set('tenant_id', params.tenant_id);
    if (params.day_start) q.set('day_start', params.day_start);
    if (params.day_end) q.set('day_end', params.day_end);
    if (params.metric_key) q.set('metric_key', params.metric_key);
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    return apiClient.get<{ items: TenantUsageItem[]; total: number; limit: number; offset: number }>(`/core/quota/usage?${q.toString()}`);
  },
};

// ==================== Gateway Delivery DLQ (PR-12 connectors) ====================

export interface GatewayDeliveryDLQItem {
  id: string;
  connector: string;
  tenant_id?: string | null;
  run_id?: string | null;
  url?: string | null;
  payload?: any;
  attempts: number;
  error?: string | null;
  status: 'pending' | 'resolved' | string;
  created_at?: number | null;
  resolved_at?: number | null;
}

export const gatewayDlqApi = {
  list: async (params: { status?: string; connector?: string; tenant_id?: string; limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.status) q.set('status', params.status);
    if (params.connector) q.set('connector', params.connector);
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ items: GatewayDeliveryDLQItem[]; total: number; limit: number; offset: number }>(`/core/gateway/dlq${qs ? `?${qs}` : ''}`);
  },
  retry: async (dlqId: string) => {
    return apiClient.post<any>(`/core/gateway/dlq/${dlqId}/retry`, {});
  },
  delete: async (dlqId: string) => {
    return apiClient.delete<{ status: string; dlq_id: string }>(`/core/gateway/dlq/${dlqId}`);
  },
};

// ==================== Ops actions (PR-14) ====================

export const opsApi = {
  prune: async (body: { now_ts?: number } = {}) => {
    return apiClient.post<{ ok: boolean; deleted?: any }>(`/core/ops/prune`, body);
  },
};

// ==================== Plugins (P0 standardization) ====================

export interface PluginRecord {
  tenant_id: string;
  plugin_id: string;
  name?: string | null;
  version?: string | null;
  enabled: number;
  manifest?: any;
  metadata?: any;
  created_at?: number | null;
  updated_at?: number | null;
}

export const pluginApi = {
  list: async () => apiClient.get<{ items: PluginRecord[] }>(`/core/plugins`),
  upsert: async (manifest: any, enabled: boolean) => apiClient.put<{ status: string; plugin: PluginRecord }>(`/core/plugins`, { manifest, enabled }),
  setEnabled: async (pluginId: string, enabled: boolean) =>
    apiClient.post<{ status: string; plugin_id: string; enabled: boolean }>(`/core/plugins/${pluginId}/enable`, { enabled }),
  versions: async (pluginId: string, limit = 50, offset = 0) =>
    apiClient.get<{ items: any[]; total: number; limit: number; offset: number }>(`/core/plugins/${pluginId}/versions?limit=${limit}&offset=${offset}`),
  rollback: async (pluginId: string, version: string) =>
    apiClient.post<{ status: string; plugin: PluginRecord }>(`/core/plugins/${pluginId}/rollback`, { version }),
};

// ==================== Memory API ====================

export interface MemorySession {
  session_id: string;
  metadata: Record<string, unknown>;
  created_at: string | null;
  updated_at: string | null;
}

export interface MemoryMessage {
  role: string;
  content: string;
  timestamp?: string | null;
}

export interface MemorySessionDetail {
  session_id: string;
  messages: MemoryMessage[];
  metadata: Record<string, unknown>;
  message_count: number;
}

export interface MemorySearchResult {
  session_id: string;
  role: string;
  content: string;
  score?: number;
}

export interface SessionListResponse {
  sessions: MemorySession[];
  total: number;
}

export const memoryApi = {
  listSessions: async (params?: { limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<SessionListResponse>(`/core/memory/sessions${qs ? '?' + qs : ''}`);
  },

  createSession: async (data?: { session_id?: string; metadata?: Record<string, unknown> }) => {
    return apiClient.post<{ session_id: string; status: string }>('/core/memory/sessions', data || {});
  },

  getSession: async (sessionId: string) => {
    return apiClient.get<MemorySessionDetail>(`/core/memory/sessions/${sessionId}`);
  },

  deleteSession: async (sessionId: string) => {
    return apiClient.delete<{ status: string; session_id: string }>(`/core/memory/sessions/${sessionId}`);
  },

  addMessage: async (sessionId: string, data: { role: string; content: string }) => {
    return apiClient.post<{ status: string; message: MemoryMessage }>(`/core/memory/sessions/${sessionId}/messages`, data);
  },

  search: async (query: string, limit?: number) => {
    return apiClient.post<{ results: MemorySearchResult[]; total: number }>('/core/memory/search', { query, limit: limit || 10 });
  },

  // Roadmap-4: Long-term memory
  addLongTerm: async (data: { user_id?: string; key?: string; content: string; metadata?: Record<string, unknown> }) => {
    return apiClient.post<{ id: string; user_id: string; key?: string | null; content: string; metadata?: Record<string, unknown>; created_at?: number }>(
      '/core/memory/longterm',
      data,
    );
  },

  searchLongTerm: async (data: { user_id?: string; query: string; limit?: number }) => {
    return apiClient.post<{ items: LongTermMemoryItem[]; total: number }>('/core/memory/longterm/search', {
      user_id: data.user_id,
      query: data.query,
      limit: data.limit ?? 10,
    });
  },

  // Phase 40: CRUD for long-term memories
  listLongTerm: async (params?: { user_id?: string; limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.user_id) query.set('user_id', params.user_id);
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<{ items: LongTermMemoryItem[]; total: number }>(`/core/memory/longterm${qs ? '?' + qs : ''}`);
  },

  updateLongTerm: async (memoryId: string, data: { content?: string; key?: string; metadata?: Record<string, unknown> }) => {
    return apiClient.put<LongTermMemoryItem>(`/core/memory/longterm/${memoryId}`, data);
  },

  deleteLongTerm: async (memoryId: string) => {
    return apiClient.delete<{ deleted: boolean; memory_id: string }>(`/core/memory/longterm/${memoryId}`);
  },

  // Phase 40: Memory rules (meta-cognition)
  getRules: async () => {
    return apiClient.get<{
      ignore_greetings: boolean;
      capture_errors: boolean;
      ignore_patterns: string[];
      capture_patterns: string[];
    }>('/core/memory/rules');
  },

  updateRules: async (data: {
    ignore_greetings?: boolean;
    capture_errors?: boolean;
    ignore_patterns?: string[];
    capture_patterns?: string[];
  }) => {
    return apiClient.put<Record<string, unknown>>('/core/memory/rules', data);
  },

  exportAll: async () => {
    return apiClient.get<{ version: string; exported_at: string; memory: any; stats?: any }>('/core/memory/export');
  },

  importFrom: async (data: { data: any; merge?: boolean }) => {
    return apiClient.post<{ status: string; summary: any }>('/core/memory/import', data);
  },

  validateImport: async (data: { data: any }) => {
    return apiClient.post<{ valid: boolean; version: string; preview: any; warnings: string[] }>('/core/memory/import/validate', data);
  },

  inspect: async (namespace?: string) => {
    const qs = namespace ? `?namespace=${encodeURIComponent(namespace)}` : '';
    return apiClient.get<any>(`/core/memory/inspect${qs}`);
  },

  // Phase 40: Semantic memory management
  searchSemantic: async (data: { query: string; limit?: number }) => {
    return apiClient.post<{ items: SemanticMemoryItem[]; total: number }>('/core/memory/semantic/search', data);
  },

  forgetSemantic: async (key: string) => {
    return apiClient.delete<{ deleted: boolean; key: string }>(`/core/memory/semantic/${key}`);
  },

  recoverSemantic: async (key: string) => {
    return apiClient.post<{ recovered: boolean; key: string }>(`/core/memory/semantic/${key}/recover`);
  },

  /** Team Brain — Hivemind-style shared solutions Auto-Recall */
  getTeamBrain: async (query?: string, limit?: number) => {
    const params = new URLSearchParams();
    if (query) params.set('query', query);
    if (limit) params.set('limit', String(limit));
    const qs = params.toString();
    return apiClient.get<{
      status: string;
      query: string;
      items: Array<Record<string, unknown>>;
      total: number;
      stats: Record<string, unknown>;
    }>(`/core/memory/team-brain${qs ? '?' + qs : ''}`);
  },

  publishTeamBrain: async (data: {
    title: string;
    summary: string;
    keywords?: string[];
    source_agent?: string;
  }) => {
    return apiClient.post<{ status: string; learning: Record<string, unknown> }>(
      '/core/memory/team-brain',
      data,
    );
  },

  /** IDE/Cursor capture → Team Brain; may include governed_handoff to Factory */
  ideCapture: async (data: {
    prompt: string;
    result?: string;
    tools?: string[];
    tags?: string[];
    success?: boolean;
    source?: string;
    session_id?: string;
    write_wiki?: boolean;
  }) => {
    return apiClient.post<{
      status: string;
      ok?: boolean;
      action?: string;
      governed_handoff?: {
        kind?: string;
        route?: string;
        label?: string;
        matched?: string;
        hint?: string;
      } | null;
      learning?: Record<string, unknown>;
      reason?: string;
    }>('/core/memory/ide-capture', data);
  },
};

// ==================== Skill Packs API (Roadmap-4) ====================

export interface SkillPack {
  id: string;
  name: string;
  description?: string | null;
  manifest: Record<string, unknown>;
  created_at?: number | null;
  updated_at?: number | null;
}

export interface SkillPackVersion {
  id: string;
  pack_id: string;
  version: string;
  manifest: Record<string, unknown>;
  created_at?: number | null;
}

export interface SkillPackInstall {
  id: string;
  pack_id: string;
  version?: string | null;
  scope: string;
  installed_at?: number | null;
  metadata?: Record<string, unknown>;
}

export interface LongTermMemoryItem {
  id: string;
  user_id: string;
  key?: string | null;
  content: string;
  metadata?: Record<string, unknown>;
  created_at?: number | null;
  source_tag?: string;
  trust_weight?: number;
  provenance?: string;
  relevance_decay?: number;
}

export interface SemanticMemoryItem {
  key: string;
  content: string;
  metadata?: Record<string, unknown>;
  access_count?: number;
  is_deleted?: boolean;
  source_tag?: string;
  trust_weight?: number;
  provenance?: string;
  created_at?: string | null;
}

export const skillPackApi = {
  list: async (params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ items: SkillPack[]; total: number; limit: number; offset: number }>(`/core/skill-packs${qs ? `?${qs}` : ''}`);
  },

  create: async (data: { name: string; description?: string; manifest?: Record<string, unknown> }) => {
    return apiClient.post<SkillPack>('/core/skill-packs', data);
  },

  get: async (packId: string) => {
    return apiClient.get<SkillPack>(`/core/skill-packs/${packId}`);
  },

  update: async (packId: string, data: { name?: string; description?: string | null; manifest?: Record<string, unknown> }) => {
    return apiClient.put<SkillPack>(`/core/skill-packs/${packId}`, data);
  },

  delete: async (packId: string) => {
    return apiClient.delete<{ status: string; id: string }>(`/core/skill-packs/${packId}`);
  },

  publish: async (packId: string, version: string) => {
    return apiClient.post<SkillPackVersion>(`/core/skill-packs/${packId}/publish`, { version });
  },

  listVersions: async (packId: string, params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ items: SkillPackVersion[]; total: number; limit: number; offset: number }>(
      `/core/skill-packs/${packId}/versions${qs ? `?${qs}` : ''}`,
    );
  },

  install: async (packId: string, data: { version?: string; scope?: 'engine' | 'workspace'; metadata?: Record<string, unknown> }) => {
    return apiClient.post<{
      install: SkillPackInstall;
      applied: { skill_id: string; status: string; reason?: string }[];
      change_id?: string;
      links?: any;
    }>(
      `/core/skill-packs/${packId}/install`,
      {
        version: data.version,
        scope: data.scope || 'workspace',
        metadata: data.metadata || {},
      },
    );
  },

  listInstalls: async (params: { scope?: string; limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.scope) q.set('scope', String(params.scope));
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ items: SkillPackInstall[]; total: number; limit: number; offset: number }>(`/core/skill-packs/installs${qs ? `?${qs}` : ''}`);
  },
};

// ==================== Knowledge API ====================

export const knowledgeApi = {
  listCollections: async () => {
    return apiClient.get<{ collections: unknown[]; total: number }>('/core/knowledge/collections');
  },

  createCollection: async (data: { name: string; description?: string }) => {
    return apiClient.post<{ collection_id: string; status: string }>('/core/knowledge/collections', data);
  },

  deleteCollection: async (collectionId: string) => {
    return apiClient.delete<{ status: string; collection_id: string }>(`/core/knowledge/collections/${collectionId}`);
  },

  search: async (query: string, limit?: number) => {
    return apiClient.post<{ results: unknown[]; total: number }>('/core/knowledge/search', { query, limit: limit || 10 });
  },
};

// ==================== Tool API ====================

export interface ToolCompat {
  tier?: string;
  schedulable?: boolean;
  ui_state?: string;
  upgrade?: { recommended?: string; auto_generated_artifacts?: string[] };
  issues?: Array<{ code?: string; severity?: string; message?: string }>;
}

export interface ToolInfo {
  name: string;
  description?: string;
  category?: string;
  scope?: 'engine' | 'workspace';
  protected?: boolean;
  status?: string;
  enabled?: boolean;
  available?: boolean;
  unavailable_reason?: string;
  config?: Record<string, unknown>;
  parameters?: Record<string, unknown>;
  provenance?: {
    scope?: string;
    tool_path?: string;
    signature?: string;
    signature_verified?: boolean;
    signature_key_id?: string;
  };
  stats?: {
    call_count: number;
    success_count: number;
    error_count: number;
    total_latency: number;
    avg_latency: number;
  };
  /** Phase C: COMPAT sidecar honesty */
  compat?: ToolCompat;
}

export interface ToolListResponse {
  tools: ToolInfo[];
  total: number;
}

export const toolApi = {
  list: async (params?: { category?: string; limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.category) query.set('category', params.category);
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<ToolListResponse>(`/core/tools${qs ? '?' + qs : ''}`);
  },

  get: async (toolName: string) => {
    return apiClient.get<ToolInfo>(`/core/tools/${toolName}`);
  },

  getStats: async () => {
    return apiClient.get<Record<string, ToolInfo['stats']>>('/core/tools/stats');
  },

  execute: async (
    toolName: string,
    params: Record<string, unknown>,
    opts?: { toolset?: string; context?: Record<string, unknown>; session_id?: string; user_id?: string }
  ) => {
    return apiClient.post<{
      output?: unknown;
      error?: string | { code?: string; message?: string; detail?: any };
      success?: boolean;
      ok?: boolean;
      status?: string;
      latency?: number;
      duration_ms?: number;
      run_id?: string;
      execution_id?: string;
      trace_id?: string;
    }>(`/core/tools/${toolName}/execute`, {
      input: params,
      options: opts?.toolset ? { toolset: opts.toolset } : undefined,
      context: opts?.context,
      session_id: opts?.session_id,
      user_id: opts?.user_id,
    });
  },

  updateConfig: async (toolName: string, config: Record<string, unknown>) => {
    return apiClient.put<{ status: string }>(`/core/tools/${toolName}`, { config });
  },

  updateStatus: async (toolName: string, status: string) => {
    return apiClient.put<{ ok?: boolean; status: string; name: string }>(`/core/tools/${encodeURIComponent(toolName)}`, { status });
  },

  submitForReview: async (toolName: string) => {
    return apiClient.post<{ status: string; name: string; new_status: string }>(
      `/core/tools/${encodeURIComponent(toolName)}/submit-for-review`,
      {}
    );
  },

  audit: async (toolName: string) => {
    return apiClient.post<{
      tool_name: string;
      issues: Array<{
        severity: string; category: string; field?: string; message: string;
        suggestion?: string; fix_available?: boolean; fix?: { type: string; [k: string]: unknown };
      }>;
      summary: { errors: number; warnings: number; info: number; total: number; health: string };
    }>(`/core/tools/${encodeURIComponent(toolName)}/audit`);
  },

  sign: async (toolName: string, data: { private_key: string; version?: string }) => {
    return apiClient.post<{ status: string; bundle_sha256: string; version: string; signature: string }>(`/core/tools/${toolName}/sign`, data);
  },

  create: async (data: { name: string; description?: string; code: string }) => {
    return apiClient.post<{ status: string; name: string; path: string }>('/core/tools', data);
  },

  autoFill: async (data: { name: string; description: string }) => {
    return apiClient.post<{ code: string; warning?: string; error?: string }>('/core/tools/auto-fill', data);
  },

  createDialog: async (data: { text: string; history?: { role: string; content: string }[] }) => {
    return apiClient.post<{
      next: 'ask' | 'draft';
      reply: string;
      questions?: string[];
      draft?: Record<string, unknown>;
      tool_code_preview?: string;
      error?: string;
    }>('/core/tools/create-dialog', data);
  },

  deleteTool: async (toolName: string) => {
    return apiClient.delete<{ status: string; name: string }>(`/core/tools/${encodeURIComponent(toolName)}`);
  },
};

// ==================== Workspace Tool API ====================

export const workspaceToolApi = {
  list: async (params?: { limit?: number; offset?: number }) => {
    const query = new URLSearchParams();
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return apiClient.get<{ tools: ToolInfo[]; total: number }>(`/core/workspace/tools${qs ? '?' + qs : ''}`);
  },

  delete: async (toolName: string) => {
    return apiClient.delete<{ status: string; name: string }>(`/core/workspace/tools/${encodeURIComponent(toolName)}`);
  },

  update: async (toolName: string, data: { description?: string; category?: string }) => {
    return apiClient.put<{ status: string; name: string }>(`/core/workspace/tools/${encodeURIComponent(toolName)}`, data);
  },

  sign: async (toolName: string, data: { private_key: string }) => {
    return apiClient.post<{ status: string }>(`/core/workspace/tools/${encodeURIComponent(toolName)}/sign`, data);
  },

  create: async (data: { name: string; description?: string; code: string; as_draft?: boolean; import_mode?: boolean }) => {
    return apiClient.post<{ status: string; name: string; path: string; compat?: ToolCompat }>('/core/workspace/tools', data);
  },

  implDraftPreview: async (toolName: string) => {
    return apiClient.get<{
      status: string;
      name: string;
      ok?: boolean;
      draft_summary?: string;
      draft_preview?: string;
      draft_sha256_16?: string;
      has_tool_def?: boolean;
      risk_hints?: string[];
      sop_vs_draft?: string[];
      compat?: ToolCompat;
    }>(`/core/workspace/tools/${encodeURIComponent(toolName)}/impl-draft-preview`);
  },

  implDraftDryRun: async (toolName: string) => {
    return apiClient.post<{
      status: string;
      name: string;
      ok?: boolean;
      compile_ok?: boolean;
      has_tool_def?: boolean;
      error?: string;
      errors?: string[];
    }>(`/core/workspace/tools/${encodeURIComponent(toolName)}/impl-draft-dry-run`, {});
  },

  discardImplDraft: async (toolName: string) => {
    return apiClient.post<{ status: string; name: string; ok?: boolean; discarded?: boolean }>(
      `/core/workspace/tools/${encodeURIComponent(toolName)}/discard-impl-draft`,
      {},
    );
  },

  enableImplDraft: async (toolName: string) => {
    return apiClient.post<{
      status: string;
      name: string;
      ok?: boolean;
      tier?: string;
      schedulable?: boolean;
      draft_sha256?: string;
      compat?: ToolCompat;
    }>(`/core/workspace/tools/${encodeURIComponent(toolName)}/enable-impl-draft`, {});
  },

  getSource: async (toolName: string) => {
    return apiClient.get<{ name: string; path: string; source: string; description: string; category: string }>(
      `/core/workspace/tools/${encodeURIComponent(toolName)}/source`
    );
  },

  updateSource: async (toolName: string, data: { source: string }) => {
    return apiClient.put<{ status: string; name: string }>(
      `/core/workspace/tools/${encodeURIComponent(toolName)}/source`,
      data
    );
  },

  reload: async (toolName: string) => {
    return apiClient.post<{ status: string; name: string }>(
      `/core/workspace/tools/${encodeURIComponent(toolName)}/reload`
    );
  },
};

// ==================== Harness API ====================

export const harnessApi = {
  getStatus: async () => {
    return apiClient.get<{ status: string; agents: number }>('/core/harness/status');
  },

  getConfig: async () => {
    return apiClient.get<{ config: Record<string, unknown> }>('/core/harness/config');
  },

  getMetrics: async () => {
    return apiClient.get<{ metrics: Record<string, unknown> }>('/core/harness/metrics');
  },
};

// ==================== Runs API (Platform execution contract) ====================

export interface RunSummary {
  ok?: boolean;
  run_id: string;
  kind?: string;
  target_type?: string;
  target_id?: string;
  trace_id?: string | null;
  status?: string;
  legacy_status?: string;
  output?: unknown;
  start_time?: number | null;
  end_time?: number | null;
  error_code?: string | null;
  error_message?: string | null;
  error?: { code?: string; message?: string; detail?: Record<string, unknown> | null } | null;
  user_id?: string | null;
  session_id?: string | null;
  tenant_id?: string | null;
}

export interface RunEvent {
  seq: number;
  type: string;
  created_at?: number;
  trace_id?: string | null;
  tenant_id?: string | null;
  payload?: Record<string, unknown>;
}

export const runApi = {
  get: async (runId: string) => {
    return apiClient.get<RunSummary>(`/core/runs/${encodeURIComponent(runId)}`);
  },
  listEvents: async (runId: string, params: { after_seq?: number; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.after_seq != null) q.set('after_seq', String(params.after_seq));
    if (params.limit != null) q.set('limit', String(params.limit));
    const qs = q.toString();
    return apiClient.get<{ items: RunEvent[]; after_seq: number; last_seq: number }>(
      `/core/runs/${encodeURIComponent(runId)}/events${qs ? `?${qs}` : ''}`
    );
  },
  wait: async (runId: string, params: { timeout_ms?: number; after_seq?: number } = {}) => {
    return apiClient.post<{ run: RunSummary; events: RunEvent[]; after_seq: number; last_seq: number; done: boolean }>(
      `/core/runs/${encodeURIComponent(runId)}/wait`,
      {
        timeout_ms: params.timeout_ms ?? 30000,
        after_seq: params.after_seq ?? 0,
      }
    );
  },
  cancel: async (runId: string, body: { reason?: string } = {}) => {
    return apiClient.post<{ status: string; run_id: string; cancelled_queued?: boolean }>(
      `/core/runs/${encodeURIComponent(runId)}/cancel`,
      body
    );
  },
  retry: async (runId: string) => {
    return apiClient.post<any>(`/core/runs/${encodeURIComponent(runId)}/retry`, {});
  },
  undo: async (runId: string, body: { reason?: string } = {}) => {
    return apiClient.post<any>(`/core/runs/${encodeURIComponent(runId)}/undo`, body);
  },
  getLatestEvaluation: async (runId: string) => {
    return apiClient.get<{ status: string; item: any | null }>(`/core/runs/${encodeURIComponent(runId)}/evaluation/latest`);
  },
  getLatestRunState: async (runId: string) => {
    return apiClient.get<{ status: string; item: any | null }>(`/core/runs/${encodeURIComponent(runId)}/state/latest`);
  },
  getLatestInvestigate: async (runId: string) => {
    return apiClient.get<{ status: string; item: any | null }>(`/core/runs/${encodeURIComponent(runId)}/investigate/latest`);
  },
  autoInvestigate: async (runId: string) => {
    return apiClient.post<{ status: string; artifact_id: string; report: any }>(
      `/core/runs/${encodeURIComponent(runId)}/investigate/auto`,
      {}
    );
  },
  upsertRunState: async (runId: string, body: { state: Record<string, unknown>; lock?: boolean }) => {
    return apiClient.post<{ status: string; artifact_id: string; state: any }>(`/core/runs/${encodeURIComponent(runId)}/state`, body);
  },
  submitEvaluation: async (
    runId: string,
    body: { evaluator?: string; report: Record<string, unknown>; thresholds?: Record<string, unknown>; enforce_gate?: boolean }
  ) => {
    return apiClient.post<{ status: string; artifact_id: string; report: any }>(`/core/runs/${encodeURIComponent(runId)}/evaluate`, body);
  },
  autoEvaluate: async (
    runId: string,
    body: {
      evaluator?: string;
      thresholds?: Record<string, unknown>;
      enforce_gate?: boolean;
      extra?: Record<string, unknown>;
      project_id?: string;
      url?: string;
      steps?: Array<{ tool: string; args?: Record<string, unknown> }>;
      policy?: Record<string, unknown>;
      expected_tags?: string[];
      tag_expectations?: Record<string, unknown>;
      tag_template?: string;
    } = {}
  ) => {
    return apiClient.post<{ status: string; artifact_id: string; report: any; raw?: string }>(`/core/runs/${encodeURIComponent(runId)}/evaluate/auto`, body);
  },
  getLatestEvaluationPolicy: async () => {
    return apiClient.get<{ status: string; item: any | null }>(`/core/evaluation/policy/latest`);
  },
  upsertEvaluationPolicy: async (policy: Record<string, unknown>) => {
    return apiClient.post<{ status: string; artifact_id: string; policy: any }>(`/core/evaluation/policy`, { policy });
  },
  getLatestScopedEvaluationPolicy: async (scopeId: string) => {
    return apiClient.get<{ status: string; item: any | null; merged?: any }>(`/core/scopes/${encodeURIComponent(scopeId)}/evaluation/policy/latest`);
  },
  upsertScopedEvaluationPolicy: async (scopeId: string, policy: Record<string, unknown>, mode: 'merge' | 'replace' = 'merge') => {
    return apiClient.post<{ status: string; artifact_id: string; policy: any; change_id?: string; links?: any }>(
      `/core/scopes/${encodeURIComponent(scopeId)}/evaluation/policy`,
      { policy, mode }
    );
  },
};

// ==================== Audit API (enterprise governance) ====================

export interface AuditLogEntry {
  id: number;
  tenant_id?: string | null;
  actor_id?: string | null;
  actor_role?: string | null;
  action: string;
  resource_type?: string | null;
  resource_id?: string | null;
  request_id?: string | null;
  change_id?: string | null;
  run_id?: string | null;
  trace_id?: string | null;
  status?: string | null;
  detail?: Record<string, unknown>;
  created_at: number;
}

/** Unique Core path: scoring_dimensions + eval_metric/eval_runner (eval_engineer). */
export const agentEvalApi = {
  /** 单位成功账单样例（须配置 AIPLAT_EVAL_LLM_COST_PER_1K；422=单价门未过）。 */
  unitSuccessBillSample: async () => {
    return apiClient.get<{ data?: Record<string, unknown> }>(
      '/platform/apps/eval/unit-success-bill-sample',
    );
  },
  inspect: async (agentId: string) => {
    return apiClient.get<{
      agent_id: string;
      found: boolean;
      has_scoring?: boolean;
      has_eval_files?: boolean;
      complete?: boolean;
      trace_count?: number;
      scoring_dimensions?: Array<{ name?: string; weight?: number; description?: string }>;
      eval_dir?: string;
      last_action?: { action?: string; message?: string; at?: string } | null;
      message?: string;
    }>(`/core/entropy/eval/${encodeURIComponent(agentId)}`);
  },
  generate: async (agentId: string, force = false) => {
    const q = force ? '?force=true' : '';
    return apiClient.post<Record<string, unknown>>(
      `/core/entropy/eval/generate/${encodeURIComponent(agentId)}${q}`,
      {},
    );
  },
  listExamSets: async () => {
    return apiClient.get<{
      items: Array<{
        set_id: string;
        category?: string;
        description?: string;
        tasks?: number;
      }>;
      total?: number;
    }>('/core/evaluation/sets');
  },
  /** From-zero exam: bind paper tasks to agent_id; live executes agent. */
  runExam: async (body: {
    agent_id: string;
    set_id: string;
    live?: boolean;
    max_tasks?: number;
  }) => {
    return apiClient.post<{
      ok?: boolean;
      error?: string;
      message?: string;
      composite_score?: number;
      grade?: string;
      total_tasks?: number;
      live?: boolean;
      accuracy_claim?: boolean;
      gate_pass?: boolean;
      safety_veto?: boolean;
      run_id?: string;
      model?: string;
      agent_version?: string;
      code_revision?: string;
      runtime_tier?: string;
      runtime_claim?: boolean;
      runtime_claim_reason?: string;
      attributable_report?: Record<string, unknown>;
      match_report?: Record<string, unknown>;
      target_contract?: Record<string, unknown>;
      evaluation_plan?: Record<string, unknown>;
      plan_id?: string;
      eval_profile_source?: string;
    }>('/core/evaluation/exam', body, { timeoutMs: 600_000 });
  },
  /** P2/P3 Evaluation Plan: selected vs not_applicable vs deferred special. */
  compilePlan: async (body: {
    agent_id?: string;
    object_id?: string;
    object_type?: string;
    set_ids?: string[];
    purpose?: string[];
    include_special?: boolean;
    live?: boolean;
    capabilities?: string[];
    tools?: string[];
    permissions?: string[];
    roles?: string[];
    eval_profile?: Record<string, unknown>;
  }) => {
    return apiClient.post<{
      ok?: boolean;
      error?: string;
      object_type?: string;
      eval_profile_source?: string | null;
      plan?: {
        plan_id?: string;
        schema?: string;
        selected_cases?: Array<{
          set_id?: string;
          pack?: string;
          status?: string;
          reasons?: string[];
        }>;
        excluded_cases?: Array<{
          set_id?: string;
          status?: string;
          reasons?: string[];
          pack?: string;
        }>;
        counts?: Record<string, number>;
        sample_manifest?: Array<{
          case_id?: string;
          hash?: string;
          set_id?: string;
          pack_id?: string;
          pack_version?: string;
        }>;
        manifest_hash?: string;
        execution_fingerprint?: string;
        coverage?: {
          cases?: number;
          sets?: Record<string, { pack_id?: string; n_cases?: number }>;
          manifest_cases_after_sample?: number;
        };
        honesty?: string;
        target_contract?: Record<string, unknown>;
        eval_profile_source?: string | null;
      };
      target_contract?: Record<string, unknown>;
      accuracy_claim?: boolean;
    }>('/core/evaluation/compile-plan', body);
  },
  /** Typed Plan-chain exam: prompt|workflow|model|dataset (≠ page prompt_eval / KB). */
  typedPlanExam: async (
    objectType: 'prompt' | 'workflow' | 'model' | 'dataset',
    body: {
      object_id?: string;
      set_ids?: string[];
      purpose?: string[];
      include_special?: boolean;
      live?: boolean;
      model?: string;
      max_tasks_per_set?: number;
    },
  ) => {
    return apiClient.post<Record<string, unknown>>(
      `/core/evaluation/${objectType}-plan-exam`,
      body,
      { timeoutMs: 600_000 },
    );
  },
  /** System combination Plan exam + runtime_parts. */
  systemPlanExam: async (body: {
    object_id?: string;
    parts?: Array<{ object_type: string; object_id?: string; set_ids?: string[] }>;
    live?: boolean;
    model?: string;
    max_tasks_per_set?: number;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/system-plan-exam',
      body,
      { timeoutMs: 600_000 },
    );
  },
  /** L5 claims gate check (default authorize false → claims stay false). */
  claimsGate: async (body: {
    evidence?: Record<string, unknown>;
    explicit_authorize?: boolean;
  }) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/claims-gate', body);
  },
  /** Case Pack factory coverage inventory (claim closed). */
  casePackCoverage: async () => {
    return apiClient.get<Record<string, unknown>>('/core/evaluation/case-packs/coverage');
  },
  casePackDraft: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/draft', body);
  },
  casePackEnqueueReview: async (body: {
    pack_id: string;
    version: string;
    notes?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/enqueue-review',
      body,
    );
  },
  casePackReviewQueue: async (statuses?: string) => {
    const q = statuses?.trim()
      ? `?statuses=${encodeURIComponent(statuses.trim())}`
      : '';
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/case-packs/review-queue${q}`,
    );
  },
  casePackReview: async (body: {
    pack_id: string;
    version: string;
    decision: 'approve' | 'reject' | string;
    reviewer?: string;
    notes?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/review', body);
  },
  casePackFreeze: async (body: {
    pack_id: string;
    version: string;
    frozen_by?: string;
    notes?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/freeze', body);
  },
  /** P1: seed agent.capability → draft → approve → freeze (claim=false). */
  casePackPromoteAgentCapability: async (body?: {
    reviewer?: string;
    frozen_by?: string;
    pack_id?: string;
    version?: string;
    notes?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/promote-agent-capability',
      body || {},
    );
  },
  /** Subject seed bank → content_purpose_ok → freeze (claim=false). Pass all=true to batch. */
  casePackPromoteSubjectCapability: async (body: {
    subject_kind?: string;
    all?: boolean;
    reviewer?: string;
    frozen_by?: string;
    pack_id?: string;
    version?: string;
    notes?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/promote-subject-capability',
      body,
    );
  },
  /** ADR P1: content_purpose_ok audit (optional subject_kind). */
  contentPurposeOk: async (subjectKind?: string) => {
    const q = subjectKind?.trim()
      ? `?subject_kind=${encodeURIComponent(subjectKind.trim())}`
      : '';
    return apiClient.get<Record<string, unknown>>(
      `/platform/apps/eval/store/content-purpose-ok${q}`,
    );
  },
  /** ADR P2: Subject Suite Profile discovery inventory. */
  subjectSuiteProfiles: async () => {
    return apiClient.get<Record<string, unknown>>(
      '/platform/apps/eval/store/subject-suite-profiles',
    );
  },
  /** Case Editor: read-only repo seed browse. */
  caseEditorSeedList: async (capabilityId?: string) => {
    const q = capabilityId?.trim()
      ? `?capability_id=${encodeURIComponent(capabilityId.trim())}`
      : '';
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/case-packs/seed-cases${q}`,
    );
  },
  caseEditorSeedGet: async (caseId: string) => {
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/case-packs/seed-cases/${encodeURIComponent(caseId)}`,
    );
  },
  /** Case Editor: open workspace draft (from seeds or bump frozen). */
  caseEditorOpen: async (body?: {
    pack_id?: string;
    version?: string;
    bump_if_frozen?: boolean;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/editor/open',
      body || {},
    );
  },
  caseEditorList: async (opts?: {
    pack_id?: string;
    version?: string;
    capability_id?: string;
  }) => {
    const params = new URLSearchParams();
    if (opts?.pack_id) params.set('pack_id', opts.pack_id);
    if (opts?.version) params.set('version', opts.version);
    if (opts?.capability_id) params.set('capability_id', opts.capability_id);
    const q = params.toString() ? `?${params.toString()}` : '';
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/case-packs/editor/cases${q}`,
    );
  },
  caseEditorGet: async (
    caseId: string,
    opts?: { pack_id?: string; version?: string },
  ) => {
    const params = new URLSearchParams();
    if (opts?.pack_id) params.set('pack_id', opts.pack_id);
    if (opts?.version) params.set('version', opts.version);
    const q = params.toString() ? `?${params.toString()}` : '';
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/case-packs/editor/cases/${encodeURIComponent(caseId)}${q}`,
    );
  },
  caseEditorUpsert: async (body: {
    pack_id?: string;
    version?: string;
    case: Record<string, unknown>;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/editor/upsert',
      body,
    );
  },
  caseEditorDelete: async (body: {
    pack_id?: string;
    version?: string;
    case_id: string;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/editor/delete',
      body,
    );
  },
  /** Built-in Suite Profiles (agent.regression.v1). */
  casePackSuiteProfiles: async () => {
    return apiClient.get<Record<string, unknown>>(
      '/core/evaluation/case-packs/suite-profiles',
    );
  },
  /** P2: Profile quotas → Plan v2 sample_manifest. */
  casePackCompileSuiteProfile: async (body?: {
    profile_id?: string;
    profile?: Record<string, unknown>;
    object_id?: string;
    object_version?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/compile-suite-profile',
      body || {},
    );
  },
  /** Post-P4: execute only sample_manifest from Suite Profile Plan. */
  casePackRunSuiteProfile: async (body?: {
    profile_id?: string;
    profile?: Record<string, unknown>;
    live?: boolean;
    model?: string;
    run_key?: string;
    max_cases?: number;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/run-suite-profile',
      body || {},
    );
  },
  /** §8.4 capability coverage heatmap. */
  casePackCapabilityHeatmap: async (body?: {
    profile_id?: string;
    profile?: Record<string, unknown>;
    exam?: Record<string, unknown>;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/capability-heatmap',
      body || {},
    );
  },
  /** P5 pre-gate: §8.5 relative completeness (certification_eligible always false). */
  casePackCertificationReadiness: async (body?: {
    profile_id?: string;
    pack_kind?: string;
    pack_status?: string;
    judge_agreement?: Record<string, unknown>;
    judge_threshold?: number;
    compile_plan?: boolean;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/certification-readiness',
      body || {},
    );
  },
  /** P3: capability have/need/gap inventory. */
  casePackCapabilityCoverage: async (body?: {
    profile_id?: string;
    profile?: Record<string, unknown>;
    min_per_capability?: number;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/capability-coverage',
      body || {},
    );
  },
  /** P3: coverage-driven fill (dry by default; apply expands draft). */
  casePackCoverageFill: async (body?: {
    pack_id?: string;
    version?: string;
    profile_id?: string;
    min_per_capability?: number;
    method?: 'mutation' | 'template' | string;
    seed?: string;
    apply?: boolean;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/coverage-fill',
      body || {},
    );
  },
  /** P4: benchmark readiness (coverage + holdout compile). */
  casePackBenchmarkReadiness: async (body?: {
    min_per_capability?: number;
    compile_plan?: boolean;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/benchmark-readiness',
      body || {},
    );
  },
  /** P4: open judge calibration ticket for capability bank. */
  casePackOpenCapabilityJudgeCalibration: async (body?: {
    pack_id?: string;
    version?: string;
    sample_n?: number;
    notes?: string;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/open-capability-judge-calibration',
      body || {},
    );
  },
  /** P4: engineering judge agreement gate (always report_only). */
  casePackJudgeCalibrationGate: async (body?: {
    ticket_id?: string;
    threshold?: number;
    ratings?: Array<Record<string, unknown>>;
  }) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/judge-calibration-gate',
      body || {},
    );
  },
  casePackExpand: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/expand', body);
  },
  casePackBump: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/bump', body);
  },
  casePackHoldout: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/holdout', body);
  },
  casePackMutate: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>('/core/evaluation/case-packs/mutate', body);
  },
  casePackFromTrace: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/from-trace',
      body,
    );
  },
  casePackLlmCandidates: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/llm-candidates',
      body,
    );
  },
  casePackProposeDifficulty: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/propose-difficulty',
      body,
    );
  },
  casePackJudgeCalibrationTicket: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/judge-calibration-ticket',
      body,
    );
  },
  casePackCalibrateDifficulty: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/calibrate-difficulty',
      body,
    );
  },
  casePackJudgeCalibrationRatings: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/judge-calibration-ratings',
      body,
    );
  },
  casePackJudgeCalibrationClose: async (body: Record<string, unknown>) => {
    return apiClient.post<Record<string, unknown>>(
      '/core/evaluation/case-packs/judge-calibration-close',
      body,
    );
  },
  casePackJudgeCalibrationGet: async (ticketId: string) => {
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/case-packs/judge-calibration-ticket/${encodeURIComponent(ticketId)}`,
    );
  },
  /** Explicit config.eval_profile or derived skill/tool capability hints. */
  resolveEvalProfile: async (body: { agent_id: string }) => {
    return apiClient.post<{
      ok?: boolean;
      error?: string;
      agent_id?: string;
      eval_profile?: Record<string, unknown>;
      honesty?: string;
      accuracy_claim?: boolean;
    }>('/core/evaluation/resolve-eval-profile', body);
  },
  /** Attributable + publish conclusion (safety veto; variance uses history). */
  attributableReport: async (agentId: string, limit = 5, setId = '') => {
    const q = new URLSearchParams();
    q.set('limit', String(limit));
    if (setId.trim()) q.set('set_id', setId.trim());
    return apiClient.get<Record<string, unknown>>(
      `/core/evaluation/agents/${encodeURIComponent(agentId)}/attributable-report?${q}`,
    );
  },
  /** External http_chat_pull targets (current named workspace). */
  listExternalTargets: async () => {
    return apiClient.get<{
      ok?: boolean;
      items?: Array<{
        target_id: string;
        label?: string;
        base_url?: string;
        path?: string;
        agent_id?: string;
        response_mode?: string;
      }>;
      total?: number;
      honesty?: string;
    }>('/core/evaluation/external-targets');
  },
  upsertExternalTarget: async (body: {
    target_id: string;
    label?: string;
    base_url: string;
    path?: string;
    auth_header_name?: string;
    auth_secret_env?: string;
    timeout_ms?: number;
    response_mode?: string;
  }) => {
    return apiClient.post<{
      ok?: boolean;
      error?: string;
      target?: Record<string, unknown>;
    }>('/core/evaluation/external-targets', body);
  },
  runExternalExam: async (body: {
    target_id: string;
    set_id: string;
    live?: boolean;
    max_tasks?: number;
  }) => {
    return apiClient.post<{
      ok?: boolean;
      error?: string;
      message?: string;
      agent_id?: string;
      target_id?: string;
      composite_score?: number;
      grade?: string;
      total_tasks?: number;
      live?: boolean;
      accuracy_claim?: boolean;
      honesty?: string;
      attributable_report?: Record<string, unknown>;
    }>('/core/evaluation/external-exam', body, { timeoutMs: 600_000 });
  },
  /** Generated-app Pi delivery smoke (offline structural or live pi CLI). */
  runGeneratedAppPiSmoke: async (body: {
    source?: 'sample' | 'project' | 'path';
    project_id?: string;
    app_home?: string;
    live?: boolean;
    model?: string;
    timeout_s?: number;
  } = {}) => {
    return apiClient.post<{
      ok?: boolean;
      error?: string;
      msg?: string;
      source?: string;
      project_id?: string;
      app_home?: string;
      pi_bundle?: string;
      live?: boolean;
      runtime_tier?: string;
      runtime_claim?: boolean;
      runtime_claim_reason?: string;
      accuracy_claim?: boolean;
      honesty?: string;
      structural?: { ok?: boolean; errors?: string[] };
      pi_cli?: Record<string, unknown>;
      model?: string;
    }>('/core/evaluation/generated-app-pi-smoke', body, {
      timeoutMs: 180_000,
    });
  },
};

/** Skill suite artifact eval (platform skill_evals) — not pipe fixture. */
export const skillEvalApi = {
  listSuites: async (params: { limit?: number; offset?: number; tenant_id?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    const qs = q.toString();
    return apiClient.get<{
      data?: {
        items?: Array<Record<string, unknown>>;
        total?: number;
      };
      items?: Array<Record<string, unknown>>;
      total?: number;
    }>(`/platform/apps/eval/skill-evals/suites${qs ? `?${qs}` : ''}`);
  },
  preflight: async (params: {
    tenant_id?: string;
    eval_kind?: string;
    mode?: string;
  } = {}) => {
    const q = new URLSearchParams();
    if (params.tenant_id) q.set('tenant_id', params.tenant_id);
    if (params.eval_kind) q.set('eval_kind', params.eval_kind);
    if (params.mode) q.set('mode', params.mode);
    const qs = q.toString();
    const res = await apiClient.get<{
      data?: {
        ok?: boolean;
        checks?: Record<string, unknown>;
        blockers?: string[];
        hints?: string[];
        honesty?: string;
        runtime_tier?: string;
        runtime_claim?: boolean;
        runtime_claim_reason?: string;
      };
    }>(`/platform/apps/eval/skill-evals/preflight${qs ? `?${qs}` : ''}`);
    return (
      (res as { data?: Record<string, unknown> })?.data ||
      (res as Record<string, unknown>)
    );
  },
  /** Idempotent seed builtin_trigger_demo (Eval Skills empty-state). */
  ensureBuiltinSuites: async (body: { tenant_id?: string } = {}) => {
    const res = await apiClient.post<{
      data?: {
        status?: string;
        created?: boolean;
        suite_id?: string;
        suite?: Record<string, unknown>;
        accuracy_claim?: boolean;
      };
      status?: string;
      created?: boolean;
      suite_id?: string;
      error?: string;
    }>('/platform/apps/eval/skill-evals/suites/ensure-builtin', body);
    const data = (res as { data?: Record<string, unknown> })?.data;
    if (data && typeof data === 'object') {
      return data as {
        status?: string;
        created?: boolean;
        suite_id?: string;
        suite?: Record<string, unknown>;
        accuracy_claim?: boolean;
      };
    }
    return res as {
      status?: string;
      created?: boolean;
      suite_id?: string;
      suite?: Record<string, unknown>;
      accuracy_claim?: boolean;
    };
  },
  upsertSuite: async (body: Record<string, unknown>) => {
    return apiClient.post<{
      status?: string;
      suite?: Record<string, unknown>;
      error?: string;
    }>('/platform/apps/eval/skill-evals/suites', body);
  },
  runSuite: async (
    suiteId: string,
    body: { eval_kind?: string; mode?: string; max_cases?: number } = {},
  ) => {
    const res = await apiClient.post<{
      data?: {
        status?: string;
        run_id?: string;
        run?: Record<string, unknown>;
        result?: Record<string, unknown>;
        error?: string;
        runtime_tier?: string;
        runtime_claim?: boolean;
        runtime_claim_reason?: string;
        accuracy_claim?: boolean;
      };
      status?: string;
      run_id?: string;
      error?: string;
      detail?: unknown;
      runtime_tier?: string;
      runtime_claim?: boolean;
      runtime_claim_reason?: string;
    }>(
      `/platform/apps/eval/skill-evals/suites/${encodeURIComponent(suiteId)}/run`,
      body,
      { timeoutMs: 600_000 },
    );
    const data = (res as { data?: Record<string, unknown> })?.data;
    if (data && typeof data === 'object') {
      return data as {
        status?: string;
        run_id?: string;
        run?: Record<string, unknown>;
        result?: Record<string, unknown>;
        error?: string;
        runtime_tier?: string;
        runtime_claim?: boolean;
        runtime_claim_reason?: string;
        accuracy_claim?: boolean;
      };
    }
    return res as {
      status?: string;
      run_id?: string;
      run?: Record<string, unknown>;
      result?: Record<string, unknown>;
      error?: string;
      runtime_tier?: string;
      runtime_claim?: boolean;
      runtime_claim_reason?: string;
      accuracy_claim?: boolean;
    };
  },
  getRun: async (runId: string) => {
    return apiClient.get<Record<string, unknown>>(
      `/platform/apps/eval/skill-evals/runs/${encodeURIComponent(runId)}`,
    );
  },
  listResults: async (runId: string, params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{
      data?: { items?: Array<Record<string, unknown>>; total?: number };
      items?: Array<Record<string, unknown>>;
      total?: number;
    }>(
      `/platform/apps/eval/skill-evals/runs/${encodeURIComponent(runId)}/results${qs ? `?${qs}` : ''}`,
    );
  },
};

export const auditApi = {
  listLogs: async (params: {
    tenant_id?: string;
    actor_id?: string;
    action?: string;
    resource_type?: string;
    resource_id?: string;
    request_id?: string;
    change_id?: string;
    run_id?: string;
    trace_id?: string;
    status?: string;
    created_after?: number;
    created_before?: number;
    limit?: number;
    offset?: number;
  } = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v == null) return;
      q.set(k, String(v));
    });
    const qs = q.toString();
    return apiClient.get<{ items: AuditLogEntry[]; total: number; limit: number; offset: number }>(`/audit/logs${qs ? `?${qs}` : ''}`);
  },
};

// ==================== Tenant Policies API (policy-as-code) ====================

export interface TenantPolicy {
  tenant_id: string;
  version: number;
  policy: Record<string, unknown>;
  updated_at: number;
  change_id?: string;
  links?: Record<string, unknown>;
}

export const policyApi = {
  listTenants: async (params: { limit?: number; offset?: number } = {}) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set('limit', String(params.limit));
    if (params.offset != null) q.set('offset', String(params.offset));
    const qs = q.toString();
    return apiClient.get<{ items: TenantPolicy[]; total: number; limit: number; offset: number }>(`/policies/tenants${qs ? `?${qs}` : ''}`);
  },
  getTenant: async (tenantId: string) => {
    return apiClient.get<TenantPolicy>(`/policies/tenants/${encodeURIComponent(tenantId)}`);
  },
  upsertTenant: async (tenantId: string, data: { policy: Record<string, unknown>; version?: number; actor_id?: string }) => {
    return apiClient.put<TenantPolicy>(`/policies/tenants/${encodeURIComponent(tenantId)}`, data);
  },
  evaluateTool: async (tenantId: string, toolName: string) => {
    const q = new URLSearchParams({ tool_name: toolName });
    return apiClient.get<{ tenant_id: string; tool_name: string; decision: string; policy_version?: number; matched_rule?: string | null }>(
      `/policies/tenants/${encodeURIComponent(tenantId)}/evaluate-tool?${q.toString()}`
    );
  },
  evaluate: async (body: {
    tenant_id?: string;
    actor_id?: string;
    actor_role?: string;
    kind: 'tool' | 'mcp_server';
    tool_name?: string;
    tool_args?: Record<string, unknown>;
    server_name?: string;
    transport?: string;
    server_metadata?: Record<string, unknown>;
  }) => {
    return apiClient.post<any>(`/policies/evaluate`, body as any);
  },
};

// ==================== Gate Policies API (productization Phase 1) ====================

export type GatePolicyItem = {
  policy_id: string;
  name?: string;
  description?: string;
  config?: Record<string, unknown>;
  created_at?: number;
  updated_at?: number;
};

export const gatePolicyApi = {
  list: async () => {
    return apiClient.get<{ status: string; default_id?: string; items: GatePolicyItem[] }>(`/platform/governance/gate-policies`);
  },
  bootstrap: async (params: { force?: boolean } = {}) => {
    const q = new URLSearchParams();
    if (params.force != null) q.set('force', params.force ? 'true' : 'false');
    const qs = q.toString();
    return apiClient.post<any>(`/platform/governance/gate-policies/bootstrap${qs ? `?${qs}` : ''}`, {});
  },
  get: async (policyId: string) => {
    return apiClient.get<{ status: string; item: GatePolicyItem; default_id?: string }>(`/platform/governance/gate-policies/${encodeURIComponent(policyId)}`);
  },
  versions: async (policyId: string) => {
    return apiClient.get<{ status: string; policy_id: string; current_version: number; revisions: any[] }>(
      `/platform/governance/gate-policies/${encodeURIComponent(policyId)}/versions`
    );
  },
  rollback: async (policyId: string, version: number) => {
    return apiClient.post<any>(`/platform/governance/gate-policies/${encodeURIComponent(policyId)}/rollback`, { version });
  },
  propose: async (policyId: string, body: { config: any; name?: string; description?: string; set_default?: boolean; require_approval?: boolean }) => {
    return apiClient.post<any>(`/platform/governance/gate-policies/${encodeURIComponent(policyId)}/propose`, body as any);
  },
  applyChange: async (changeId: string, body: { approval_request_id?: string } = {}) => {
    return apiClient.post<any>(`/platform/governance/gate-policies/changes/${encodeURIComponent(changeId)}/apply`, body as any);
  },
  upsert: async (policyId: string, item: Partial<GatePolicyItem>, params: { set_default?: boolean } = {}) => {
    return apiClient.put<{ status: string; item: GatePolicyItem; default_id?: string }>(`/platform/governance/gate-policies/${encodeURIComponent(policyId)}`, {
      ...item,
      set_default: params.set_default,
    } as any);
  },
  remove: async (policyId: string) => {
    return apiClient.delete<{ status: string; deleted: string; default_id?: string }>(`/platform/governance/gate-policies/${encodeURIComponent(policyId)}`);
  },
};

// ── Variables API ──
export const variablesApi = {
  list: async (scope?: string) => {
    const qs = scope ? `?scope=${scope}` : '';
    return apiClient.get<{ variables: { id: string; name: string; value: string; scope: string; description: string }[]; total: number }>(`/core/variables${qs}`);
  },
  create: async (data: { name: string; value?: string; scope?: string; description?: string }) => {
    return apiClient.post('/core/variables', data);
  },
  update: async (id: string, data: { name?: string; value?: string; scope?: string; description?: string }) => {
    return apiClient.put(`/core/variables/${id}`, data);
  },
  delete: async (id: string) => {
    return apiClient.delete(`/core/variables/${id}`);
  },
};

// ── Credentials API ──
export const credentialsApi = {
  list: async () => {
    return apiClient.get<{ credentials: { id: string; name: string; key: string; provider: string; tool_name: string }[]; total: number }>(`/core/credentials`);
  },
  create: async (data: { name: string; key: string; provider?: string; tool_name?: string }) => {
    return apiClient.post('/core/credentials', data);
  },
  get: async (id: string, reveal?: boolean) => {
    const qs = reveal ? '?reveal=true' : '';
    return apiClient.get(`/core/credentials/${id}${qs}`);
  },
  update: async (id: string, data: { name?: string; key?: string; provider?: string; tool_name?: string }) => {
    return apiClient.put(`/core/credentials/${id}`, data);
  },
  delete: async (id: string) => {
    return apiClient.delete(`/core/credentials/${id}`);
  },
};

// ── Workflow Templates API ──
export const workflowTemplateApi = {
  list: async () => {
    return apiClient.get<{ templates: { name: string; label: string; description: string; stage_count: number; updated_at: string }[]; total: number }>('/core/workflow/templates');
  },
  save: async (data: { name: string; description?: string; stages: any[] }) => {
    return apiClient.post<{ status: string; name: string; version: string }>('/core/workflow/templates', data);
  },
  load: async (name: string) => {
    return apiClient.get<{ name: string; description: string; stages: any[]; version: string }>(`/core/workflow/templates/${name}`);
  },
  delete: async (name: string) => {
    return apiClient.delete(`/core/workflow/templates/${name}`);
  },
};

export const workflowApi = {
  list: async () => {
    return apiClient.get<{ workflows: any[]; total: number }>('/platform/workflows');
  },
  get: async (id: string) => {
    return apiClient.get<any>(`/platform/workflows/${id}`);
  },
  audit: async (id: string) => {
    return apiClient.post<{
      workflow_id: string;
      issues: Array<{
        severity: string; category: string; field?: string; message: string;
        suggestion?: string; fix_available?: boolean; fix?: { type: string; [k: string]: unknown };
      }>;
      summary: { errors: number; warnings: number; info: number; total: number; health: string };
    }>(`/platform/workflows/${encodeURIComponent(id)}/audit`);
  },
  create: async (data: { name: string; description?: string; nodes?: any[]; edges?: any[]; reuse_equivalent?: boolean }) => {
    return apiClient.post<any>('/platform/workflows', data);
  },
  dedupe: async () => {
    return apiClient.post<{ kept: number; removed: string[]; removed_count: number }>('/platform/workflows/dedupe');
  },
  update: async (id: string, data: { name?: string; description?: string; nodes?: any[]; edges?: any[] }) => {
    return apiClient.put<any>(`/platform/workflows/${id}`, data);
  },
  delete: async (id: string) => {
    return apiClient.delete(`/platform/workflows/${id}`);
  },
  execute: async (id: string, data?: { name?: string }) => {
    return apiClient.post<any>(`/platform/workflows/${id}/execute`, data || {});
  },
  getRuns: async (id: string) => {
    return apiClient.get<{ runs: any[]; total: number }>(`/platform/workflows/${id}/runs`);
  },
  getRunState: async (projectId: string) => {
    return apiClient.get<any>(`/platform/builder/projects/${projectId}/state`);
  },
  getLatestEvent: async (runId: string) => {
    return apiClient.get<{ event: any }>(`/platform/workflows/runs/${runId}/events/latest`);
  },
  listEvents: async (runId: string) => {
    return apiClient.get<{ events: any[]; total: number }>(`/platform/workflows/runs/${runId}/events`);
  },
  publishVersion: async (id: string, data?: { name?: string }) => {
    return apiClient.post<any>(`/platform/workflows/${id}/publish`, data || {});
  },
  submitForReview: async (nameOrId: string) => {
    return apiClient.post<{ status: string; lint: Record<string, unknown> }>(`/core/workflow/templates/${nameOrId}/submit-for-review`);
  },
  listVersions: async (id: string) => {
    return apiClient.get<{ versions: any[]; total: number; latest_version: number }>(`/platform/workflows/${id}/versions`);
  },
  restoreVersion: async (id: string, versionId: string) => {
    return apiClient.post<any>(`/platform/workflows/${id}/restore/${versionId}`);
  },
  stopRun: async (workflowId: string, projectId: string) => {
    return apiClient.post<any>(`/platform/workflows/${workflowId}/stop`, { project_id: projectId });
  },
  toggleEnabled: async (id: string) => {
    return apiClient.post<any>(`/platform/workflows/${id}/toggle-enabled`);
  },
  sign: async (id: string, data: { private_key: string; version?: string }) => {
    return apiClient.post<{ status: string; bundle_sha256: string; version: string; signature: string }>(`/platform/workflows/${id}/sign`, data);
  },
};

export const appApi = {
  list: async () => {
    return apiClient.get<{ apps: any[] }>('/platform/apps');
  },
  get: async (id: string) => {
    return apiClient.get<any>(`/platform/apps/${id}`);
  },
  create: async (data: { name: string; workflow_id: string; mode?: string; description?: string }) => {
    return apiClient.post<any>('/platform/apps', data);
  },
  delete: async (id: string) => {
    return apiClient.delete(`/platform/apps/${id}`);
  },
  chat: async (id: string, message: string) => {
    return apiClient.post<any>(`/platform/apps/${id}/chat`, { message });
  },
  run: async (id: string, input: string) => {
    return apiClient.post<any>(`/platform/apps/${id}/run`, { input });
  },
};

// ── Packages API ──
export const packagesApi = {
  list: async () => {
    return apiClient.get<{ packages: { name: string; versions: number; installed: boolean }[]; total: number }>('/core/packages');
  },
  listVersions: async (pkgName: string) => {
    return apiClient.get<{ versions: { version: string; created_at: number; size: number; hash: string }[] }>(`/core/packages/${pkgName}/versions`);
  },
  publish: async (pkgName: string, data: { source_path: string }) => {
    return apiClient.post<{ status: string; version: string }>(`/core/packages/${pkgName}/publish`, data);
  },
  install: async (pkgName: string, data: { version?: string }) => {
    return apiClient.post<{ status: string; output: any }>(`/core/packages/${pkgName}/install`, data);
  },
  uninstall: async (pkgName: string) => {
    return apiClient.post<{ status: string }>(`/core/packages/${pkgName}/uninstall`, {});
  },
  listInstalls: async () => {
    return apiClient.get<{ installs: { name: string; version: string; installed_at: number }[] }>('/core/packages/installs');
  },
};

// ── Overview API ──
export const overviewApi = {
  /** GET /api/core/overview[?refresh=true] */
  getOverview: async (refresh = false) => {
    const qs = refresh ? '?refresh=true' : '';
    return apiClient.get<any>(`/core/overview${qs}`);
  },

  /** GET /api/core/knowledge-graph/stats */
  getKnowledgeGraphStats: async () => {
    return apiClient.get<any>('/core/knowledge-graph/stats');
  },

  /** GET /api/core/diagnostics/history */
  getDiagnosticsHistory: async () => {
    return apiClient.get<any>('/core/diagnostics/history');
  },

  /** GET /api/core/diagnostics/summary */
  getDiagnosticsSummary: async () => {
    return apiClient.get<any>('/core/diagnostics/summary');
  },
};

// ── Fine-tuning API ───────────────────────────────────────────────────

export const finetuneApi = {
  // Datasets
  listDatasets: async (params?: { limit?: number; offset?: number }) => {
    const qs = params ? `?${new URLSearchParams(params as any).toString()}` : '';
    return apiClient.get<{ datasets: any[]; total: number }>(`/core/finetune/datasets${qs}`);
  },
  createDataset: async (data: { name: string; description?: string }) => {
    return apiClient.post<any>('/core/finetune/datasets', data);
  },
  getDataset: async (id: string) => apiClient.get<any>(`/core/finetune/datasets/${id}`),
  updateDataset: async (id: string, data: { name?: string; description?: string }) => {
    return apiClient.put<any>(`/core/finetune/datasets/${id}`, data);
  },
  deleteDataset: async (id: string) => apiClient.delete<any>(`/core/finetune/datasets/${id}`),
  importDataset: async (id: string, content: string, fileName: string) => {
    return apiClient.post<any>(`/core/finetune/datasets/${id}/import`, { content, file_name: fileName });
  },
  previewDataset: async (id: string, limit?: number) => {
    return apiClient.get<any>(`/core/finetune/datasets/${id}/preview?limit=${limit || 20}`);
  },

  // Jobs
  listJobs: async (params?: { limit?: number; offset?: number }) => {
    const qs = params ? `?${new URLSearchParams(params as any).toString()}` : '';
    return apiClient.get<{ jobs: any[]; total: number }>(`/core/finetune/jobs${qs}`);
  },
  createJob: async (data: { base_model: string; dataset_id: string; provider?: string; template?: string; custom_name?: string; hyperparams?: Record<string, unknown> }) => {
    return apiClient.post<any>('/core/finetune/jobs', data);
  },
  getJob: async (id: string) => apiClient.get<any>(`/core/finetune/jobs/${id}`),
  cancelJob: async (id: string) => apiClient.delete<any>(`/core/finetune/jobs/${id}`),

  // Providers
  listProviders: async () => apiClient.get<{ providers: any[] }>('/core/finetune/providers'),
};

// ── File checkpoints (Hermes Layer 1: physical safety net) ──
export const checkpointApi = {
  list: async (params?: { session_id?: string; path?: string }) => {
    const qs = new URLSearchParams();
    if (params?.session_id) qs.set('session_id', params.session_id);
    if (params?.path) qs.set('path', params.path);
    const query = qs.toString();
    return apiClient.get<{ session_id: string; count: number; items: any[] }>(
      `/platform/execution/file-checkpoints${query ? '?' + query : ''}`);
  },
  get: async (checkpointId: string, session_id?: string) => {
    const qs = session_id ? `?session_id=${encodeURIComponent(session_id)}` : '';
    return apiClient.get<any>(`/platform/execution/file-checkpoints/${checkpointId}${qs}`);
  },
  restore: async (checkpointId: string, session_id?: string) => {
    const qs = session_id ? `?session_id=${encodeURIComponent(session_id)}` : '';
    return apiClient.post<any>(`/platform/execution/file-checkpoints/${checkpointId}/restore${qs}`, {});
  },
};
