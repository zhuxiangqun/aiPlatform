import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowLeft, Plus, Send, Loader2, Clock, CheckCircle, XCircle, ExternalLink, BarChart3, Trash2, Play, RefreshCw, FileText, Wrench } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { projectApi, builderTeamApi, appApi, type ProjectItem, type ProjectRun } from '../../../services';
import { reportPageData, clearPageData } from '../../../lib/pageDataBridge';
import { Card, CardContent, Button, Textarea, toast } from '../../../components/ui';
import { toastGateError } from '../../../components/ui';
import { DeliveryTiersHint } from '../../../components/Builder/DeliveryTiersHint';
import type { BuilderSession } from '../../../services';
import {
  buildRunObsSnapshot,
  describeRebuildActionPlacement,
  extractRunTokenObs,
  FORCE_REBUILD_FROM_START_LABEL,
  formatCardStuckHint,
  formatExecutingHeadline,
  formatHitlBannerHint,
  formatRunTokenLine,
  formatStageTokenHint,
  lookupStageTokens,
  isBudgetFusePause,
  isHitlWaitPhase,
  isStoppedPhase,
  factoryPrimaryOwner,
  normalizeFactoryListPhase,
  REBUILD_FROM_START_LABEL,
  resolveExecutingStage,
  resolveRunObsActions,
  type RunObsSnapshot,
  type RunTokenObs,
  type StageLite,
} from './runObsSnapshot';
import {
  humanizeBlameReason,
  humanizeTrueTestBugTitle,
  humanizeTrueTestFix,
  humanizeTrueTestReason,
  summarizeBlameReasonsForAgent,
} from './trueTestPlain';
import {
  filterConcreteGapPoints,
  formatL1SkippedMessage,
  shouldShowAdoptReject,
} from './prereviewPanelHelpers';

/** 测试报告表格格：理由/建议/标题用大白话（兼容旧报告机器码）。 */
function formatTestReportCell(colKey: string, value: unknown): string {
  if (value == null) return '';
  if (colKey === 'reason') return humanizeTrueTestReason(value);
  if (colKey === 'suggested_fix') return humanizeTrueTestFix(value);
  if (colKey === 'title') return humanizeTrueTestBugTitle(value);
  if (Array.isArray(value)) return value.join(', ');
  return String(value);
}

// ── Simple inline chat (replaces crashing ChatWidget) ──
const InlineChat: React.FC<{
  projectId: string;
  initialMessage?: string;
  onPhaseChange?: (phase: string) => void;
  agentMode?: boolean;
  agentName?: string;
  /** PRD 已确认时默认折叠对话史，避免长 PRD 草稿占满屏 */
  defaultCollapsed?: boolean;
}> = ({ projectId, initialMessage, onPhaseChange, agentMode, agentName, defaultCollapsed = false }) => {
  const [messages, setMessages] = useState<{ role: string; content: string }[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [autoSent, setAutoSent] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [collapsed, setCollapsed] = useState(defaultCollapsed);
  const bottomRef = React.useRef<HTMLDivElement>(null);

  useEffect(() => {
    setCollapsed(defaultCollapsed);
  }, [defaultCollapsed, projectId]);

  // Load existing messages from backend on mount
  useEffect(() => {
    (async () => {
      try {
        const resp = await projectApi.getMessages(projectId);
        const msgs = (resp as any)?.messages || [];
        if (msgs.length > 0) {
          setMessages(msgs);
          setAutoSent(true); // Prevent auto-send when history exists
        }
      } catch { /* ignore, will auto-send */ }
      setLoaded(true);
    })();
  }, [projectId]);

  const send = useCallback(async (msg: string) => {
    if (!msg.trim()) return;
    setSending(true);
    setMessages(prev => [...prev, { role: 'user', content: msg }]);
    try {
      const resp = await projectApi.chat(projectId, msg);
      setMessages(prev => [...prev, { role: 'assistant', content: resp.reply || '(no response)' }]);
      if (resp.prd_ready && onPhaseChange) onPhaseChange('prd_ready');
    } catch {
      setMessages(prev => [...prev, { role: 'assistant', content: '发送失败，请重试' }]);
    } finally { setSending(false); }
  }, [projectId, onPhaseChange]);

  // Auto-send initial message — only when no existing history
  useEffect(() => {
    if (loaded && initialMessage && !autoSent && messages.length === 0) {
      setAutoSent(true);
      send(initialMessage);
    }
  }, [loaded, initialMessage, autoSent, messages.length, send]);

  // Scroll chat to bottom on new messages — deferred to rAF + direct scrollTop
  // (smooth scrollIntoView right after commit forces a synchronous reflow).
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const prevMsgLenRef = useRef(messages.length);
  useEffect(() => {
    const prevLen = prevMsgLenRef.current;
    prevMsgLenRef.current = messages.length;
    if (messages.length <= prevLen) return;
    const raf = requestAnimationFrame(() => {
      const el = scrollContainerRef.current;
      if (el) el.scrollTop = el.scrollHeight;
    });
    return () => cancelAnimationFrame(raf);
  }, [messages.length]);

  const handleSend = () => {
    const m = input.trim();
    if (m) {
      setInput('');
      if (collapsed) setCollapsed(false);
      send(m);
    }
  };

  const n = messages.length;
  const headerLabel = agentMode ? (agentName || '对话') : 'PM 需求对话';

  return (
    <div className="flex flex-col">
      <button
        type="button"
        onClick={() => setCollapsed((c) => !c)}
        className="flex items-center gap-2 w-full px-3 py-2 text-left border-b border-dark-border hover:bg-dark-hover/40 transition-colors"
      >
        <span className="text-xs font-medium text-gray-300">{headerLabel}</span>
        <span className="text-[10px] text-gray-500">
          {n > 0 ? `${n} 条` : '尚未开始'}
          {defaultCollapsed ? ' · PRD 已确认，展开可继续改需求' : ''}
        </span>
        <span className="ml-auto text-[10px] text-gray-500">{collapsed ? '展开' : '收起'}</span>
      </button>
      {!collapsed && (
        <>
          <div ref={scrollContainerRef} className="flex-1 overflow-y-auto p-3 space-y-2 min-h-[120px] max-h-[280px]">
            {messages.map((m, i) => (
              <div key={i} className={`p-2 rounded text-sm ${m.role === 'assistant' ? 'bg-primary/10 border border-primary/20 text-gray-200' : 'bg-dark-card border border-dark-border text-gray-300'}`}>
                <div className="text-[10px] text-gray-500 mb-1">{m.role === 'assistant' ? (agentMode ? agentName : 'AI PM') : '你'}</div>
                {/* 为什么：PM 常回整份 PRD，单条限制高度，完整内容看上方「PRD 已确认」全屏 */}
                <div className="whitespace-pre-wrap break-words max-h-[96px] overflow-y-auto text-xs">{m.content}</div>
              </div>
            ))}
            {sending && <div className="flex items-center gap-2 text-xs text-gray-500"><Loader2 className="w-3 h-3 animate-spin" />思考中...</div>}
            <div ref={bottomRef} />
          </div>
          <div className="p-2 border-t border-dark-border flex gap-2">
            <Textarea value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); } }} placeholder={agentMode ? `使用 ${agentName}...` : '输入需求...'} rows={2} className="flex-1 text-xs" />
            <Button variant="primary" onClick={handleSend} loading={sending} icon={<Send className="w-3 h-3" />} />
          </div>
        </>
      )}
    </div>
  );
};

// ── Document schemas (shared with backend YAML) ──
type ColDef = { key: string; label: string; width?: string; type?: string };
type TableDef = { key: string; title: string; columns: ColDef[] };
type SectionDef = { key: string; title: string; type?: string };
type ListDef = { key: string; title: string };
type StatDef = { key: string; label: string; color?: string; format?: string };
type DocSchema = {
  title_field?: string; overview_field?: string; scope_badge?: string; title?: string;
  tables?: TableDef[]; sections?: SectionDef[]; lists?: ListDef[]; stat_blocks?: StatDef[];
  /** Sections rendered after overview / before tables (chapter docs) */
  preface_sections?: SectionDef[];
  /** Lists rendered after overview / before tables */
  preface_lists?: ListDef[];
};

const SCHEMAS: Record<string, DocSchema> = {
  prd: {
    title_field: "title", overview_field: "description",
    tables: [
      { key: "functional_requirements", title: "功能需求", columns: [
        { key: "id", label: "ID", width: "100px" },
        { key: "name", label: "名称", width: "160px" },
        { key: "description", label: "描述" },
        { key: "priority", label: "优先级", type: "badge" },
        { key: "acceptance_criteria", label: "验收标准", type: "ac_list" },
      ]},
      { key: "user_stories", title: "用户故事", columns: [
        { key: "id", label: "ID", width: "100px" },
        { key: "story", label: "描述" },
        { key: "priority", label: "优先级", type: "badge" },
        { key: "related_fr", label: "关联FR" },
      ]},
    ],
    lists: [{ key: "constraints", title: "技术约束" }],
  },
  architecture: {
    title_field: "title", overview_field: "overview",
    tables: [
      { key: "components", title: "组件清单", columns: [
        { key: "name", label: "组件名" }, { key: "layer", label: "层级", type: "badge" },
        { key: "tech", label: "技术栈" }, { key: "responsibility", label: "职责", width: "300px" },
      ]},
      { key: "api_design", title: "API 设计", columns: [
        { key: "method", label: "方法", type: "method_badge" }, { key: "path", label: "路径" },
        { key: "description", label: "说明" },
      ]},
    ],
    sections: [
      { key: "database_schema", title: "数据库设计", type: "code" }, { key: "deployment", title: "部署方案" },
      { key: "security", title: "安全设计" }, { key: "performance", title: "性能优化" },
    ],
  },
  /** Agent-mode architecture design document (chapter-style, not raw config dump) */
  architecture_agent: {
    title_field: "title", overview_field: "overview",
    preface_sections: [
      { key: "context", title: "0. 上下文与问题" },
    ],
    preface_lists: [
      { key: "goals", title: "架构目标" },
      { key: "non_goals", title: "非目标（本期不做）" },
    ],
    tables: [
      { key: "design_decisions", title: "1. 架构决策", columns: [
        { key: "id", label: "ID", width: "80px" },
        { key: "decision", label: "决策", width: "160px" },
        { key: "rationale", label: "理由" },
        { key: "alternatives", label: "备选", width: "140px" },
        { key: "consequences", label: "后果", width: "140px" },
      ]},
      { key: "agents", title: "2. Agent 职责划分", columns: [
        { key: "name", label: "Agent ID", width: "140px" },
        { key: "display_name", label: "名称", width: "120px" },
        { key: "role", label: "角色", type: "badge", width: "100px" },
        { key: "responsibility", label: "职责" },
        { key: "skills", label: "Skills", width: "180px" },
      ]},
    ],
    sections: [
      { key: "data_flow", title: "3. 端到端数据流" },
      { key: "error_handling", title: "4. 错误处理与降级" },
      { key: "security", title: "5. 安全与边界" },
      { key: "quality_attributes", title: "6. 质量属性" },
      { key: "skill_routing", title: "附录 · 技能路由表", type: "code" },
    ],
  },
  test: {
    title: "测试报告",
    tables: [{ key: "test_cases", title: "测试用例", columns: [
      { key: "id", label: "ID", width: "120px" }, { key: "user_story", label: "User Story" },
      { key: "description", label: "描述" }, { key: "risk_level", label: "风险", type: "risk" },
      { key: "test_type", label: "类型" },
    ]}],
    sections: [{ key: "test_log", title: "执行日志", type: "code" }],
  },
  qa: {
    title: "Agent 对话测试",
    tables: [{ key: "test_questions", title: "对话测试用例", columns: [
      { key: "id", label: "ID", width: "90px" },
      { key: "ac_ref", label: "验收标准", width: "110px" },
      { key: "category", label: "分类", type: "category" },
      { key: "question", label: "测试问题" },
      { key: "min_expectation", label: "最低期望" },
    ]}],
  },
  frontend: {
    title_field: "app_title", overview_field: "app_name",
    tables: [{ key: "stages", title: "页面阶段", columns: [
      { key: "id", label: "ID", width: "120px" },
      { key: "title", label: "标题" },
      { key: "skill", label: "Skill" },
      { key: "component", label: "组件", type: "badge" },
    ]}],
    lists: [
      { key: "auth_required_stages", title: "需认证的阶段" },
    ],
  },
  test_report: {
    title: "测试报告",
    title_field: "header.project",
    overview_field: "recommendation",
    scope_badge: "meta.pass_rate",
    tables: [
      { key: "test_results", title: "测试结果", columns: [
        { key: "id", label: "ID", width: "80px" },
        { key: "ac_ref", label: "FR", width: "70px" },
        { key: "category", label: "类型", type: "category" },
        { key: "question", label: "测试问题" },
        { key: "min_expectation", label: "预期", width: "180px" },
        { key: "result", label: "结果", type: "test_result_badge" },
        { key: "is_bug", label: "Bug?", type: "bug_badge" },
        { key: "score", label: "评分", width: "50px" },
        { key: "reason", label: "理由", width: "220px" },
      ]},
      { key: "bug_summary.bugs", title: "Bug 清单", columns: [
        { key: "id", label: "ID", width: "90px" },
        { key: "severity", label: "严重度", type: "badge" },
        { key: "title", label: "标题" },
        { key: "FR", label: "关联FR", width: "70px" },
        { key: "suggested_fix", label: "修复建议", width: "250px" },
      ]},
      { key: "quality_analysis.functional_coverage.by_fr", title: "功能覆盖率", columns: [
        { key: "fr", label: "FR", width: "80px" },
        { key: "ac_total", label: "AC总数", width: "60px" },
        { key: "ac_covered", label: "已覆盖", width: "60px" },
        { key: "coverage_pct", label: "覆盖率", width: "70px" },
      ]},
    ],
    sections: [
      { key: "quality_analysis.functional_coverage.overview", title: "覆盖总览", type: "text" },
      { key: "quality_analysis.case_quality.assessment", title: "用例质量评估", type: "text" },
    ],
    lists: [
      { key: "quality_analysis.risk_assessment.high_risk", title: "🔴 高风险" },
      { key: "quality_analysis.risk_assessment.medium_risk", title: "🟡 中风险" },
      { key: "quality_analysis.risk_assessment.low_risk", title: "🟢 低风险" },
      { key: "improvements", title: "改进建议" },
    ],
    stat_blocks: [
      { key: "meta.passed", label: "通过" },
      { key: "meta.failed", label: "失败" },
      { key: "meta.warnings", label: "警告" },
      { key: "bug_summary.total_bugs", label: "Bug" },
    ],
  },
};

const formatBadge = (v: string, type: string) => {
  if (type === 'risk' || type === 'badge' || type === 'priority') {
    const low = (v || '').toLowerCase();
    const color = low === 'high' ? 'bg-red-500/20 text-red-300' : low === 'medium' ? 'bg-amber-500/20 text-amber-300' : low === 'standard' ? 'bg-blue-500/20 text-blue-300' : 'bg-dark-hover text-gray-400';
    return <span className={`px-1.5 py-0.5 rounded text-[10px] ${color}`}>{v}</span>;
  }
  if (type === 'category') {
    const colors: Record<string,string> = { happy_path:'bg-green-500/20 text-green-300', exception:'bg-red-500/20 text-red-300', boundary:'bg-amber-500/20 text-amber-300' };
    const labels: Record<string,string> = { happy_path:'正常流程', exception:'异常流程', boundary:'边界测试' };
    return <span className={`px-1.5 py-0.5 rounded text-[10px] ${colors[v]||'bg-dark-hover text-gray-400'}`}>{labels[v]||v}</span>;
  }
  if (type === 'bug_badge') {
    return v ? <span className="px-1.5 py-0.5 rounded text-[10px] bg-red-500/20 text-red-300">🐛 Bug</span>
             : <span className="px-1.5 py-0.5 rounded text-[10px] text-gray-500">—</span>;
  }
  if (type === 'test_result_badge') {
    const colors: Record<string,string> = { PASS:'bg-green-500/20 text-green-300', FAIL:'bg-red-500/20 text-red-300', WARNING:'bg-amber-500/20 text-amber-300' };
    return <span className={`px-1.5 py-0.5 rounded text-[10px] ${colors[v]||'bg-dark-hover text-gray-400'}`}>{v}</span>;
  }
  if (type === 'method_badge') {
    const colors: Record<string,string>={GET:'bg-blue-500/20 text-blue-300',POST:'bg-green-500/20 text-green-300',PUT:'bg-amber-500/20 text-amber-300',DELETE:'bg-red-500/20 text-red-300'};
    return <span className={`px-1 rounded text-[10px] font-mono ${colors[v]||'bg-dark-hover text-gray-400'}`}>{v}</span>;
  }
  if (type === 'ac_list' && Array.isArray(v)) return <>{v.map((a:string,i:number)=><div key={i} className="text-[11px] text-gray-400">· {a}</div>)}</>;
  if (type === 'code') {
    const text = typeof v === 'string' ? v : JSON.stringify(v, null, 2);
    return <pre className="text-xs text-gray-300 font-mono whitespace-pre-wrap">{text}</pre>;
  }
  if (Array.isArray(v)) return <>{v.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join(', ')}</>;
  if (v && typeof v === 'object') return <pre className="text-xs text-gray-300 font-mono whitespace-pre-wrap">{JSON.stringify(v, null, 2)}</pre>;
  return <>{v}</>;
};

const renderSectionBlock = (s: SectionDef, data: Record<string, unknown>, get: (obj: any, path: string) => any) => {
  const v = get(data, s.key);
  if (v == null || v === '') return null;
  const body = s.type === 'code'
    ? <pre className="text-xs text-gray-300 font-mono whitespace-pre-wrap">{typeof v === 'string' ? v : JSON.stringify(v, null, 2)}</pre>
    : <div className="text-gray-400 text-xs leading-relaxed whitespace-pre-wrap">{typeof v === 'string' ? v : JSON.stringify(v, null, 2)}</div>;
  return <div key={s.key}><h2 className="text-base font-semibold text-gray-100 mb-2 border-b border-dark-border pb-1">{s.title}</h2>{body}</div>;
};

const renderListBlock = (l: ListDef, data: Record<string, unknown>, get: (obj: any, path: string) => any) => {
  const items = (get(data, l.key) || []) as any[];
  if (!items.length) return null;
  const priorities: Record<string,string> = { MUST_FIX:'text-red-400', SHOULD_FIX:'text-amber-400', NICE_TO_HAVE:'text-blue-400' };
  const plainItem = (raw: unknown) =>
    l.key === 'improvements' ? humanizeTrueTestFix(raw) : String(raw ?? '');
  return <div key={l.key}><h2 className="text-base font-semibold text-gray-100 mb-2 border-b border-dark-border pb-1">{l.title}</h2><ul className="list-disc pl-5 space-y-0.5 text-gray-400 text-xs">{items.map((c:any,i:number)=><li key={i}>{typeof c==='string' ? plainItem(c) : c.item ? <><span className={priorities[c.priority]||''}>[{c.priority}]</span> {plainItem(c.item)} {c.ref ? <span className="text-gray-600">({c.ref})</span> : ''}</> : String(c)}</li>)}</ul></div>;
};

// ── Generic DataDocument — schema-driven renderer ──
const DataDocument: React.FC<{ data: Record<string, unknown>; schema: DocSchema }> = ({ data, schema }) => {
  const _get = (obj: any, path: string): any => {
    if (!path.includes('.')) return obj?.[path];
    return path.split('.').reduce((o, k) => (o != null ? o[k] : undefined), obj);
  };
  const title = (schema.title_field ? _get(data, schema.title_field) : schema.title) as string || '';
  const recLabels: Record<string, string> = { CONDITIONAL_APPROVAL: '有条件通过', APPROVED: '已通过', REJECTED: '已拒绝' };
  const overview = (() => {
    const raw = schema.overview_field ? (_get(data, schema.overview_field) as string) : '';
    if (schema.overview_field === 'recommendation') {
      return recLabels[raw] || raw;
    }
    return raw;
  })();
  const scope = schema.scope_badge ? (_get(data, schema.scope_badge) as any) : '';
  const scopeLabel = schema.scope_badge === 'meta.pass_rate' ? `通过率 ${scope}%` : (typeof scope === 'number' ? `${scope}%` : scope);
  return (
    <div className="space-y-5 text-sm text-gray-200">
      {title && <div><h1 className="text-xl font-bold text-gray-100 mb-1">{title}</h1>{scope != null && scope !== '' && <span className="text-xs px-2 py-0.5 rounded bg-blue-500/20 text-blue-300">{scopeLabel}</span>}</div>}
      {overview && <p className="text-gray-400 leading-relaxed whitespace-pre-wrap">{overview}</p>}
      {(schema.preface_sections || []).map((s) => renderSectionBlock(s, data, _get))}
      {(schema.preface_lists || []).map((l) => renderListBlock(l, data, _get))}
      {(schema.tables || []).map((t: TableDef) => {
        const rows = (_get(data, t.key) || []) as any[];
        if (!rows.length) return null;
        const isTestReport =
          t.key === 'test_results' || t.key === 'bug_summary.bugs';
        return <div key={t.key}><h2 className="text-base font-semibold text-gray-100 mb-2 border-b border-dark-border pb-1">{t.title} ({rows.length})</h2>
          <table className="w-full text-xs border-collapse"><thead><tr className="bg-dark-hover">{t.columns.map((c: ColDef) => (<th key={c.key} className="p-2 text-left border border-dark-border" style={{width:c.width}}>{c.label}</th>))}</tr></thead>
          <tbody>{rows.map((r: any, i: number) => (<tr key={i} className="border border-dark-border">{t.columns.map((c: ColDef) => (<td key={c.key} className="p-2 border border-dark-border">{c.type ? formatBadge(r[c.key], c.type) : <>{isTestReport ? formatTestReportCell(c.key, r[c.key]) : (Array.isArray(r[c.key]) ? r[c.key].join(', ') : (r[c.key]?.toString()||''))}</>}</td>))}</tr>))}</tbody></table></div>;
      })}
      {(schema.lists || []).map((l: ListDef) => renderListBlock(l, data, _get))}
      {(schema.sections || []).map((s: SectionDef) => renderSectionBlock(s, data, _get))}
      {(schema.stat_blocks || []).length > 0 && (
        <div className="flex gap-3 flex-wrap">
          {schema.stat_blocks.map((sb: any) => {
            const val = _get(data, sb.key);
            return val != null ? (
              <div key={sb.key} className="px-3 py-1.5 rounded bg-dark-hover text-xs">
                <span className="text-gray-500">{sb.label}: </span>
                <span className="text-gray-200 font-medium">{String(val)}</span>
              </div>
            ) : null;
          })}
        </div>
      )}
    </div>
  );
};

// ── Fullscreen content viewer (schema-driven) ──
/** Escape bare " inside JSON string values (LLM 常写 违背"如实展示"). */
function escapeBareQuotesInJsonStrings(text: string): string {
  let out = '';
  let inStr = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (!inStr) {
      out += ch;
      if (ch === '"') inStr = true;
      continue;
    }
    if (ch === '\\') {
      out += ch;
      if (i + 1 < text.length) {
        out += text[i + 1];
        i++;
      }
      continue;
    }
    if (ch === '"') {
      let j = i + 1;
      while (j < text.length && ' \t\r\n'.includes(text[j])) j++;
      if (j >= text.length || ',}]:'.includes(text[j])) {
        out += ch;
        inStr = false;
      } else {
        out += '\\"';
      }
      continue;
    }
    out += ch;
  }
  return out;
}

function parseFactoryJsonLoose(content: string): any | null {
  const raw = String(content || '');
  const tryParse = (s: string) => {
    try { return JSON.parse(s); } catch { return null; }
  };
  let parsed = tryParse(raw);
  if (parsed) return parsed;
  const jStart = raw.indexOf('{');
  const jEnd = raw.lastIndexOf('}');
  const slice = jStart >= 0 && jEnd > jStart ? raw.slice(jStart, jEnd + 1) : '';
  if (slice) {
    parsed = tryParse(slice) || tryParse(escapeBareQuotesInJsonStrings(slice));
    if (parsed) return parsed;
  }
  return tryParse(escapeBareQuotesInJsonStrings(raw));
}

const FullscreenView: React.FC<{
  open: boolean; title: string; content: string; onClose: () => void
}> = ({ open, title, content, onClose }) => {
  if (!open) return null;
  let parsed: any = null; let schema: DocSchema | undefined;
  parsed = parseFactoryJsonLoose(content);
  if (parsed) {
    // Normalize simplified PRD format (string arrays → objects)
    if (parsed.functional_requirements?.length > 0 && typeof parsed.functional_requirements[0] === 'string') {
      parsed.functional_requirements = parsed.functional_requirements.map((s: string, i: number) => ({
        id: `FR-${String(i+1).padStart(3,'0')}`, name: s, description: '', priority: '', acceptance_criteria: [],
      }));
    }
    if (parsed.user_stories?.length > 0 && typeof parsed.user_stories[0] === 'string') {
      parsed.user_stories = parsed.user_stories.map((s: string, i: number) => ({
        id: `US-${String(i+1).padStart(3,'0')}`, story: s, priority: '', related_fr: '',
      }));
    }
    // Normalize QA test_questions (string arrays → objects)
    if (parsed.test_questions?.length > 0 && typeof parsed.test_questions[0] === 'string') {
      parsed.test_questions = parsed.test_questions.map((s: string, i: number) => ({
        id: `AQ-${String(i+1).padStart(3,'0')}`, ac_ref: '', category: '', question: s, min_expectation: '',
      }));
    }
    // 为什么：有 FR 无 US 的 PRD 也必须走白话 schema，不能掉进 JSON dump
    if (parsed.user_stories || parsed.functional_requirements) schema = SCHEMAS.prd;
    else if (parsed.agents || parsed.architecture_mode === 'agent' || parsed.document_type === 'architecture_design') schema = SCHEMAS.architecture_agent;
    else if (parsed.components) schema = SCHEMAS.architecture;
    else if (parsed.test_questions) schema = SCHEMAS.qa;
    else if (parsed.test_results || (parsed.header?.report_id)) schema = SCHEMAS.test_report;
    else if (parsed.test_cases) schema = SCHEMAS.test;
    else if (parsed.stages || parsed.app_name) schema = SCHEMAS.frontend;  // app_page.json format
  }
  return (
    <div className="fixed inset-0 bg-black/80 z-[60] flex flex-col" onClick={onClose}>
      <div className="flex items-center justify-between p-3 border-b border-dark-border bg-dark-card flex-shrink-0" onClick={e => e.stopPropagation()}>
        <h3 className="text-sm font-bold text-gray-200">{title}</h3>
        <button onClick={onClose} className="p-1.5 rounded hover:bg-dark-hover text-gray-400 hover:text-gray-200 transition-colors text-lg">✕</button>
      </div>
      <div className="flex-1 overflow-y-auto p-6 bg-dark-card max-w-4xl mx-auto w-full" onClick={e => e.stopPropagation()}>
        {schema && parsed ? <DataDocument data={parsed} schema={schema} /> :
         content.includes('## FILE:') ? (
          <pre className="text-xs text-gray-200 font-mono whitespace-pre-wrap break-all">{content}</pre>
        ) : parsed ? (
          <pre className="text-xs text-gray-200 font-mono whitespace-pre-wrap break-all">{JSON.stringify(parsed, null, 2)}</pre>
        ) : (
          <ReactMarkdown remarkPlugins={[remarkGfm]} className="prose prose-invert max-w-none text-gray-200">
            {content}
          </ReactMarkdown>
        )}
      </div>
    </div>
  );
};

// ── Stage output helpers (module-scope; used by poll / mount / HITL refresh) ──

/** 单个 stage 可能写出的 state 键（output_artifact 优先，兼 skill/id）。 */
function keysForStage(s: {
  output_artifact?: string;
  skill_name?: string;
  id?: string;
  agent_id?: string;
}): string[] {
  const out: string[] = [];
  for (const k of [s.output_artifact, s.skill_name, s.id, s.agent_id]) {
    const t = String(k || '').trim();
    if (t && !out.includes(t)) out.push(t);
  }
  return out;
}

/**
 * 按「阶段下标」渐进揭示产物（禁止用膨胀后的 key 列表下标！）。
 * stageOutputKeys 会为每阶段塞入 skill/id，若用 key 下标会把 keepIdx 截在前几项，
 * 导致前端程序员/测试经理等已完成阶段在「阶段产出」里消失。
 */
function applyProgressiveOutputs(
  outputs: Record<string, any>,
  currentStageIdx: number,
  stages: Array<{
    output_artifact?: string;
    skill_name?: string;
    id?: string;
    agent_id?: string;
  }>,
  /** HITL 暂停时必须保留正在审批的产物键，避免用户看不到审什么 */
  forceKeys: string[] = [],
): Record<string, any> {
  const list = stages || [];
  if (!list.length) {
    const filtered: Record<string, any> = {};
    for (const fk of forceKeys) {
      if (fk && outputs[fk] != null) filtered[fk] = outputs[fk];
    }
    return filtered;
  }
  let keepStage = Math.min(Math.max(0, currentStageIdx), list.length - 1);
  for (let i = 0; i < list.length; i++) {
    for (const k of keysForStage(list[i])) {
      const v = outputs[k];
      if (
        v != null
        && (typeof v !== 'object'
          || v.raw_output
          || v.test_results
          || v.files
          || Object.keys(v).length > 0)
      ) {
        keepStage = Math.max(keepStage, i);
        break;
      }
    }
  }
  for (const fk of forceKeys) {
    const t = String(fk || '').trim();
    if (!t) continue;
    const i = list.findIndex((s) => keysForStage(s).includes(t));
    if (i >= 0) keepStage = Math.max(keepStage, i);
  }
  const filtered: Record<string, any> = {};
  for (let i = 0; i <= keepStage; i++) {
    for (const k of keysForStage(list[i])) {
      if (outputs[k] != null && filtered[k] == null) filtered[k] = outputs[k];
    }
  }
  for (const k of ['test_report', 'testReport', ...forceKeys]) {
    if (k && outputs[k] != null && filtered[k] == null) filtered[k] = outputs[k];
  }
  return filtered;
}

/** HITL 焦点下标：优先产物键 / stage id，禁止误用「下一阶段」的 _current_stage_idx。 */
function resolveHitlFocusIdx(
  stages: StageLite[],
  opts: {
    hitlOutputArtifact?: string | null;
    hitlStageId?: string | null;
    currentStageIdx?: number;
  },
): number {
  const art = String(opts.hitlOutputArtifact || '').trim();
  if (art) {
    const i = stages.findIndex((s) => s.output_artifact === art);
    if (i >= 0) return i;
  }
  const sid = String(opts.hitlStageId || '').trim();
  if (sid) {
    const i = stages.findIndex(
      (s) => s.id === sid || s.agent_id === sid || s.output_artifact === sid,
    );
    if (i >= 0) return i;
  }
  const idx = opts.currentStageIdx;
  if (typeof idx === 'number' && idx >= 0 && idx < stages.length) return idx;
  return -1;
}

/** 装配产物键：团队 stage 的 output_artifact + HITL 键（防 team_stages 缺字段丢产物）。 */
function stageOutputKeys(
  stages: Array<{
    output_artifact?: string;
    skill_name?: string;
    id?: string;
    agent_id?: string;
  }>,
  hitlArtifact?: string | null,
): string[] {
  const keys: string[] = [];
  const push = (k: string) => {
    const t = String(k || '').trim();
    if (t && !keys.includes(t)) keys.push(t);
  };
  for (const s of stages || []) {
    // 缺 output_artifact 时引擎会落到 skill_name — 两边都要扫，否则 HITL 看不到测试经理产出
    push(String(s.output_artifact || ''));
    push(String(s.skill_name || ''));
    push(String(s.id || ''));
    push(String(s.agent_id || ''));
  }
  push(String(hitlArtifact || ''));
  // qa_agent 历史缺省键
  if ((stages || []).some((s) => String(s.agent_id || '') === 'qa_agent')) {
    push('test_cases');
    push('test_case_generation');
  }
  return keys.length > 0 ? keys : ['architecture', 'code', 'test_report', 'test_cases'];
}

/** rebuild 删文件后，后端偶发把绝对路径串当 raw_output（如 58 字 architecture.json 路径）。 */
function isStaleArtifactPathRaw(raw: unknown): boolean {
  if (typeof raw !== 'string') return false;
  const t = raw.trim();
  if (t.length > 512 || t.length < 8) return false;
  if (t.startsWith('{') || t.startsWith('[')) return false;
  const norm = t.replace(/\\/g, '/');
  return (
    (norm.startsWith('/') || /^[A-Za-z]:\//.test(norm))
    && (/\.(json|md)$/i.test(norm) || norm.includes('/output/'))
  );
}

function collectStageOutputs(s: Record<string, any>, keys: string[]): Record<string, any> {
  const outputs: Record<string, any> = {};
  for (const k of keys) {
    const v = s[k];
    if (!v || typeof v !== 'object') continue;
    if (isStaleArtifactPathRaw(v.raw_output)) continue;
    if (v.raw_output || v.test_results || v.bug_summary || v.header || Object.keys(v).length > 0) {
      outputs[k] = v;
    }
  }
  for (const k of ['test_report', 'testReport']) {
    if (!outputs[k] && s[k] && typeof s[k] === 'object') {
      if (!isStaleArtifactPathRaw((s[k] as any).raw_output)) outputs[k] = s[k];
    }
  }
  return outputs;
}

/** 从 state 汇总各产物预审：优先 `_hitl_prereviews`，否则读 artifact.prereview */
function collectArtifactPrereviews(
  s: Record<string, any>,
  outputs: Record<string, any>,
): Record<string, any> {
  const bucket =
    s._hitl_prereviews && typeof s._hitl_prereviews === 'object'
      ? { ...(s._hitl_prereviews as Record<string, any>) }
      : {};
  for (const [k, v] of Object.entries(outputs || {})) {
    if (bucket[k]) continue;
    const pv = (v as any)?.prereview;
    if (pv && typeof pv === 'object') bucket[k] = pv;
  }
  return bucket;
}

type ArtifactPrereviewLite = {
  severity?: string;
  recommendation?: string;
  findings?: Array<{ code?: string; severity?: string; message?: string }>;
  feedback_blob?: string;
  /** 与生成侧同一套上游产物键（L1 证据 SSOT） */
  input_artifacts?: string[];
  level1?: {
    status?: string;
    choice?: string;
    note?: string;
    reason?: string;
    /** Ollaya choice 把握 0–1（分布尖锐度，≠ 选项概率） */
    confidence?: number | string;
    /** approve/revise/reject 概率 */
    probs?: Record<string, number>;
    /** 可过关 noul 0–1（另一道题） */
    passable_noul?: number | string;
    /** 风险分（越高越危险） */
    risk_score?: number | string;
    risk_legend?: Record<string, string>;
    /** typed 主因码 */
    primary_concern?: string;
    concern_label?: string;
    /** revise/reject 却未给出主因时的降级标记 */
    concern_fallback?: boolean;
    /** 相对上游的可核对缺口要点（确定性对照 id/标题） */
    gap_points?: string[];
    /** 后端：低把握且无硬缺口 → 勿当硬拦 */
    soft_advisory?: boolean;
  };
  adopt_mode?: string;
  artifact_key?: string;
};

function fmtPct(v: unknown): string {
  const n = typeof v === 'number' ? v : Number(v);
  if (!Number.isFinite(n)) return '';
  return `${Math.round(Math.max(0, Math.min(1, n)) * 100)}%`;
}

function prereviewRecLabel(rec?: string): string {
  const r = String(rec || '').trim().toLowerCase();
  if (r === 'approve') return '通过';
  if (r === 'revise') return '建议修订';
  if (r === 'reject') return '建议驳回';
  return rec || '';
}

function concernLabelZh(code?: string, fallback?: string): string {
  if (fallback) return fallback;
  const m: Record<string, string> = {
    none: '无明显问题',
    upstream_gap: '相对上游漏覆盖/未兑现',
    upstream_gap_baseline: '相对确认基线漏覆盖/未兑现',
    upstream_mismatch: '与上游不一致/漂移',
    upstream_mismatch_baseline: '与确认基线口径冲突',
    thin_spec: '规格过薄/像壳子',
    weak_ac: '验收标准弱或不可测',
    scope_unclear: '范围/边界不清',
    incoherent: '内部不一致',
    downstream_risk: '结构尚可但下游风险高',
    other: '其他质量问题',
  };
  const c = String(code || '').trim();
  return m[c] || c;
}

function riskBandZh(score: unknown, legend?: Record<string, string>): string {
  const rs = typeof score === 'number' ? score : Number(score);
  if (!Number.isFinite(rs)) return '';
  const idx = Math.max(0, Math.min(3, Math.round(rs)));
  const fromLeg = legend?.[String(idx)] || legend?.[idx as unknown as string];
  if (fromLeg) return String(fromLeg);
  const bands = ['低风险·可过', '轻度问题·宜修订', '实质缺陷·宜驳回', '严重阻断·必须驳回'];
  return bands[idx] || '';
}

function prereviewSeverityClass(sev?: string): string {
  const s = String(sev || '').trim().toLowerCase();
  if (s === 'block') return 'border-red-500/40 bg-red-500/5 text-red-200';
  if (s === 'warn') return 'border-amber-500/40 bg-amber-500/5 text-amber-100';
  return 'border-violet-500/30 bg-violet-500/5 text-gray-300';
}

/** 可核对缺口是否含具体 id/标题（非定性兜底 / 非 state 缺失诊断）。 */
function hasConcreteGapPoints(gaps?: string[]): boolean {
  if (!Array.isArray(gaps) || gaps.length === 0) return false;
  return gaps.some((g) => {
    const s = String(g || '');
    if (!s.trim()) return false;
    if (s.includes('structured check found no')) return false;
    if (s.includes('missing or empty in state')) return false;
    return true;
  });
}

/**
 * L1 建议驳回/修订但把握低、且无具体缺口：不当硬缺陷。
 * 此时不应再推「同意预审并驳回」，避免与「审批通过」对打。
 */
function isWeakL1Advisory(pv: ArtifactPrereviewLite): boolean {
  if (pv.level1?.status !== 'ok') return false;
  if (pv.level1?.soft_advisory) return true;
  const choice = String(pv.level1?.choice || '').trim().toLowerCase();
  if (choice !== 'reject' && choice !== 'revise') return false;
  const conf = typeof pv.level1?.confidence === 'number'
    ? pv.level1.confidence
    : Number(pv.level1?.confidence);
  if (!Number.isFinite(conf) || conf >= 0.4) return false;
  return !hasConcreteGapPoints(pv.level1?.gap_points);
}

/** 阶段产出卡上的自动预审（L0 + 可选 Ollaya L1）；折叠卡外也常显 */
function ArtifactPrereviewPanel(props: {
  prereview: ArtifactPrereviewLite;
  /** HITL 当前卡：可一键采纳驳回反馈 */
  hitlActions?: boolean;
  onAdoptReject?: () => void;
  /** 非待审卡时：当前真正待审的产物说明（避免空喊「去待审卡」） */
  pendingHitlHint?: string;
  /** 当前是否处于人审暂停相 */
  hitlWaitPhase?: boolean;
}) {
  const { prereview: pv, hitlActions, onAdoptReject, pendingHitlHint, hitlWaitPhase } = props;
  const findings = pv.findings || [];
  const recZh = prereviewRecLabel(pv.recommendation);
  const l1Choice = String(pv.level1?.choice || '').trim().toLowerCase();
  const l0Rec = String(pv.recommendation || '').trim().toLowerCase();
  const dissent =
    pv.level1?.status === 'ok'
    && l0Rec === 'approve'
    && (l1Choice === 'revise' || l1Choice === 'reject');
  const weakL1 = isWeakL1Advisory(pv);
  // 为什么：L0 通过 + L1 skipped 时不得露「同意预审并驳回」（截图回归）
  const showAdoptReject = Boolean(
    onAdoptReject
      && shouldShowAdoptReject({
        hitlActions,
        feedbackBlob: pv.feedback_blob,
        weakL1,
        l1Status: pv.level1?.status,
        l1Choice: pv.level1?.choice,
        recommendation: pv.recommendation,
      }),
  );
  const riskZh = riskBandZh(pv.level1?.risk_score, pv.level1?.risk_legend);
  const concernZh = concernLabelZh(pv.level1?.primary_concern, pv.level1?.concern_label);

  const evidenceUpstream = (
    Array.isArray(pv.input_artifacts) && pv.input_artifacts.length > 0 ? (
      <div
        className="text-gray-500"
        title="与生成同一套 input_artifacts（可多键：阶段产物 + 如 prd_data 确认基线）"
      >
        证据上游（同生成）：
        {pv.input_artifacts
          .map((k) => {
            const key = String(k || '').trim();
            if (!key) return '';
            if (key === 'prd_data') return 'prd_data（确认需求基线）';
            return key;
          })
          .filter(Boolean)
          .join(' · ')}
      </div>
    ) : (
      <div
        className="text-gray-500"
        title="团队未配置 input_artifacts 时 L1 只审产物自洽"
      >
        证据上游：无（未配置 input_artifacts）
      </div>
    )
  );

  const l0Block = findings.length === 0 ? (
    <div className="text-gray-400">L0 未发现问题 · 建议通过</div>
  ) : (
    findings.slice(0, 8).map((f, i) => (
      <div key={`${f.code || 'f'}-${i}`}>
        [{f.severity || 'info'}] {f.code}: {f.message}
      </div>
    ))
  );

  const l1DetailBlock = pv.level1?.status === 'ok' ? (
    <div className="text-violet-300/90 space-y-0.5">
      <div>
        L1 Ollaya：{prereviewRecLabel(pv.level1.choice) || pv.level1.choice}
        {weakL1
          ? ' · 已降级为参考（无硬缺口）'
          : concernZh
            ? ` · 主因 ${concernZh}${pv.level1.concern_fallback ? '（模型未给主因，已降级）' : ''}`
            : ''}
        {fmtPct(pv.level1.confidence) ? (
          <span title="把握=分布尖锐度，不是「该选项的概率」">
            {` · 把握 ${fmtPct(pv.level1.confidence)}`}
          </span>
        ) : ''}
        {fmtPct(pv.level1.passable_noul) ? (
          <span title="可过关是另一道题（noul），可与行动建议不一致">
            {` · 可过关 ${fmtPct(pv.level1.passable_noul)}`}
          </span>
        ) : ''}
        {(() => {
          const rs = typeof pv.level1.risk_score === 'number'
            ? pv.level1.risk_score
            : Number(pv.level1.risk_score);
          if (!Number.isFinite(rs)) return '';
          return ` · 风险 ${rs.toFixed(2)}${riskZh ? `（${riskZh}）` : ''}`;
        })()}
      </div>
      {pv.level1.probs && Object.keys(pv.level1.probs).length > 0 ? (
        <div className="text-violet-300/70">
          行动概率{' '}
          {(['approve', 'revise', 'reject'] as const)
            .filter((k) => pv.level1?.probs?.[k] != null)
            .map((k) => `${prereviewRecLabel(k)} ${fmtPct(pv.level1?.probs?.[k])}`)
            .join(' · ')}
        </div>
      ) : null}
      {(() => {
        const concreteGaps = filterConcreteGapPoints(pv.level1.gap_points);
        if (concreteGaps.length === 0) return null;
        return (
          <div className="text-amber-100/95 bg-amber-500/10 rounded px-1.5 py-1 space-y-0.5">
            <div className="font-medium text-amber-200/90">可核对缺口</div>
            {concreteGaps.slice(0, 8).map((g, i) => (
              <div key={`gap-${i}`}>· {g}</div>
            ))}
          </div>
        );
      })()}
      {pv.level1.note ? <div className="text-gray-400">{pv.level1.note}</div> : null}
    </div>
  ) : pv.level1?.status === 'skipped' ? (
    <div className="text-gray-500">
      {formatL1SkippedMessage(pv.level1?.reason, pv.level1?.note)}
    </div>
  ) : (
    <div className="text-gray-500">L1 Ollaya：尚未生成（刷新或等阶段落盘后补齐）</div>
  );

  // 弱 L1：只给一句「该怎么做」，机器明细默认折叠，避免 L0 过 / L1 驳 对打
  if (weakL1) {
    return (
      <div className={`mx-0 mt-0 rounded-b border-t px-2 py-1.5 text-[10px] space-y-1 ${prereviewSeverityClass('info')}`}>
        <div className="font-medium text-emerald-200/95">
          自动预审 · 建议通过
          <span className="text-gray-500 font-normal">（机器二审无硬证据，已忽略其驳回）</span>
        </div>
        <div className="text-emerald-100/95 bg-emerald-500/10 rounded px-1.5 py-1">
          {hitlActions
            ? '请点本卡「✅ 审批通过」。只有你自己看出实质问题，再用「❌ 驳回重做」。'
            : '结构检查已过、机器二审无硬缺口。请到「⏳ 待审」卡点审批通过。'}
        </div>
        <details className="text-gray-500">
          <summary className="cursor-pointer select-none hover:text-gray-300">
            展开机器明细（可选）
          </summary>
          <div className="mt-1 space-y-1 pl-0.5">
            {l0Block}
            {evidenceUpstream}
            {l1DetailBlock}
          </div>
        </details>
      </div>
    );
  }

  return (
    <div className={`mx-0 mt-0 rounded-b border-t px-2 py-1.5 text-[10px] space-y-1 ${prereviewSeverityClass(pv.severity)}`}>
      <div className="font-medium flex items-center justify-between gap-2">
        <span>
          自动预审
          {pv.severity ? ` · ${pv.severity}` : ''}
          {recZh ? ` · ${recZh}` : ''}
          <span className="text-gray-500 font-normal">（仅参考，不自动通过/驳回）</span>
        </span>
        {showAdoptReject ? (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              onAdoptReject?.();
            }}
            className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-200 hover:bg-amber-500/30 transition-colors shrink-0"
            title="立即按预审意见驳回并重生成；不会就地改当前产物"
          >
            同意预审建议并驳回
          </button>
        ) : null}
      </div>
      {dissent ? (
        <div className="text-amber-200/90 bg-amber-500/10 rounded px-1.5 py-1">
          L0/L1 意见不一致：结构门通过，但独立裁决
          {prereviewRecLabel(l1Choice) ? `「${prereviewRecLabel(l1Choice)}」` : ''}
          {concernZh ? ` · 主因：${concernZh}` : ''}
          {fmtPct(pv.level1?.confidence) ? ` · 把握仅 ${fmtPct(pv.level1?.confidence)}（宜人审打开全文）` : ''}
          {showAdoptReject
            ? '。点「同意预审建议并驳回」= 立即带意见驳回并重生成（不会自动改稿）。'
            : hitlActions
              ? '。请用本卡「✅ 审批通过」或「❌ 驳回重做」。'
              : hitlWaitPhase
                ? `。本卡不是待审卡，不会有审批钮。请找到带「⏳ 待审」的那张${pendingHitlHint ? `（${pendingHitlHint}）` : ''}。`
                : '。当前未处于人审暂停，本卡无审批钮；预审仅供回看。'}
        </div>
      ) : null}
      {l0Block}
      {evidenceUpstream}
      {l1DetailBlock}
    </div>
  );
}

/** 当前产物卡是否为 HITL 待审卡（键 / 阶段 id / 焦点阶段 任一命中）。 */
function isHitlPendingArtifactCard(
  key: string,
  opts: {
    phase?: string | null;
    hitlOutputArtifact?: string | null;
    hitlStageId?: string | null;
    stages?: StageLite[];
    currentStageIdx?: number;
  },
): boolean {
  if (!isHitlWaitPhase(opts.phase)) return false;
  const art = String(opts.hitlOutputArtifact || '').trim();
  if (art && art === key) return true;
  const stages = opts.stages || [];
  const sid = String(opts.hitlStageId || '').trim();
  if (sid) {
    const st = stages.find(
      (s) => s.id === sid || s.agent_id === sid || s.output_artifact === sid,
    );
    if (st && String(st.output_artifact || '').trim() === key) return true;
  }
  const focus = resolveHitlFocusIdx(stages, {
    hitlOutputArtifact: opts.hitlOutputArtifact,
    hitlStageId: opts.hitlStageId,
    currentStageIdx: opts.currentStageIdx,
  });
  if (focus >= 0) {
    const fo = String(stages[focus]?.output_artifact || '').trim();
    if (fo && fo === key) return true;
  }
  return false;
}

/** 阶段进度表：executing / HITL / 跑完后共用，保留每步 token·模型。 */
function TeamStageProgressList(props: {
  stages: StageLite[];
  stageOutputs: Record<string, any> | null;
  runTokens: RunTokenObs | null;
  /** 按产物键的自动预审（卡住/正常完成都可回看） */
  prereviews?: Record<string, ArtifactPrereviewLite | undefined>;
  /** 当前执行/人审阶段下标；HITL 时即暂停阶段；≥ stages.length 表示整管已跑完 */
  focusIdx: number;
  /** HITL 暂停：当前阶段显示「待审批」而非旋转中 */
  hitlMode?: boolean;
  /**
   * 归档态：冻结进度（不转圈），不等于整管已完成。
   * 真正跑完用 focusIdx >= stages.length；熔断/失败时 focusIdx 指卡住阶段。
   */
  archiveMode?: boolean;
  /**
   * focus 阶段右侧文案。失败勿写「已暂停」（与红条「构建失败」打架）。
   * 未传时：hitl→待审批 / archive→已暂停 / 否则→进行中。
   */
  focusStatus?: string;
}) {
  const { stages, stageOutputs, runTokens, prereviews, focusIdx, hitlMode, archiveMode, focusStatus } = props;
  if (!stages.length) return null;
  const runningIdx = focusIdx;
  // 为什么：archiveMode 曾被当成 allDone，熔断时测试经理/执行器也会绿勾 —— 仅 focus 越界才算整管完成
  const allDone = runningIdx >= stages.length;
  const cumDone = allDone
    ? stages.length
    : runningIdx >= 0
      ? runningIdx
      : (stageOutputs ? Object.keys(stageOutputs).length : 0);
  const progressPct = Math.round(
    (Math.min(
      cumDone + (allDone ? 0 : runningIdx >= 0 ? (hitlMode || archiveMode ? 0.5 : 0.35) : 0),
      stages.length,
    ) / stages.length) * 100,
  );
  return (
    <div className="space-y-1.5">
      {stages.map((s, i) => {
        const key = s.output_artifact || '';
        const isFocus = !allDone && runningIdx >= 0 ? i === runningIdx : false;
        const hasOutput = key && stageOutputs ? stageOutputs[key] != null : false;
        const isDone =
          allDone
            ? (hasOutput || i < stages.length)
            : ((hasOutput || (runningIdx >= 0 && i < runningIdx)) && !isFocus);
        const name = s.agent_name || s.agent_id || s.id || `Stage ${i + 1}`;
        const tokHint = formatStageTokenHint(
          lookupStageTokens(s, runTokens?.byStage || {}),
        );
        const statusLabel = isFocus
          ? (focusStatus
            || (hitlMode ? '待审批' : archiveMode ? '已暂停' : '进行中'))
          : null;
        return (
          <div key={i} className="flex items-center gap-2 text-xs">
            {isDone ? (
              <CheckCircle className="w-3.5 h-3.5 text-green-400 flex-shrink-0" />
            ) : isFocus && (hitlMode || archiveMode) ? (
              <Clock className="w-3.5 h-3.5 text-amber-400 flex-shrink-0" />
            ) : isFocus ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-400 flex-shrink-0" />
            ) : (
              <Clock className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" />
            )}
            <span
              className={
                isDone
                  ? 'text-green-300'
                  : isFocus && (hitlMode || archiveMode)
                    ? 'text-amber-300 font-medium'
                    : isFocus
                      ? 'text-blue-300 font-medium'
                      : 'text-gray-500'
              }
            >
              {name}
            </span>
            <span className="ml-auto text-[10px] text-gray-500 flex items-center gap-2">
              {(() => {
                const pv = key && prereviews ? prereviews[key] : undefined;
                if (!pv || typeof pv !== 'object') return null;
                const n = (pv.findings || []).length;
                const weak = isWeakL1Advisory(pv);
                const sev = weak ? 'info' : String(pv.severity || 'info');
                // 弱 L1：徽标只写「建议通过」，勿暴露互相打架的 L1 驳回
                const rec = weak ? '建议通过' : prereviewRecLabel(pv.recommendation);
                const color =
                  sev === 'block'
                    ? 'text-red-300'
                    : sev === 'warn'
                      ? 'text-amber-300'
                      : weak
                        ? 'text-emerald-300'
                        : 'text-violet-300';
                return (
                  <span
                    className={color}
                    title={
                      weak
                        ? '结构检查通过；机器二审无硬证据，已按建议通过展示'
                        : (pv.findings || []).map((f) => f.message || f.code).filter(Boolean).join('；') || '自动预审'
                    }
                  >
                    预审·{sev}{rec ? `·${rec}` : ''}{!weak && n ? `·${n}` : ''}
                  </span>
                );
              })()}
              {tokHint ? (
                <span className="font-mono text-gray-400">{tokHint}</span>
              ) : isFocus && hitlMode ? (
                <span className="font-mono text-gray-600" title="用量可能仍在落库">
                  计量待同步
                </span>
              ) : null}
              {statusLabel ? (
                <span
                  className={
                    (hitlMode || archiveMode) && isFocus ? 'text-amber-400' : 'text-blue-400'
                  }
                >
                  {statusLabel}
                </span>
              ) : null}
            </span>
          </div>
        );
      })}
      <div className="mt-2 h-1.5 bg-gray-700 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${hitlMode ? 'bg-amber-500' : 'bg-blue-500'}`}
          style={{ width: `${progressPct}%` }}
        />
      </div>
      <div className="text-[10px] text-gray-400 pt-0.5">
        {formatRunTokenLine(runTokens, stages)}
      </div>
    </div>
  );
}

function parseTestReportBlob(val: any): any | null {
  if (!val || typeof val !== 'object') return null;
  if (val.test_results || val.bug_summary || val.header) return val;
  const rw = String(val.raw_output || '');
  if (!rw) return null;
  if (!(rw.includes('"test_results"') || rw.includes('"bug_summary"'))) return null;
  try { return JSON.parse(rw); } catch { /* fallthrough */ }
  const jStart = rw.indexOf('{');
  const jEnd = rw.lastIndexOf('}');
  if (jStart >= 0 && jEnd > jStart) {
    try { return JSON.parse(rw.slice(jStart, jEnd + 1)); } catch { /* ignore */ }
  }
  return null;
}

// ── Project detail panel ──
const ProjectPanel: React.FC<{
  project: ProjectItem;
  onClose: () => void;
  onRefresh: () => void;
  /** 把详情轮询到的 phase 回写列表卡，避免重建后人审仍显示上一轮「已完成」 */
  onPhaseSync?: (projectId: string, phase: string) => void;
}> = ({ project, onClose, onRefresh, onPhaseSync }) => {
  const [phase, setPhase] = useState(
    ((project as any).confirmed_prd || (project.runs?.length > 0)) ? 'team_ready' : 'dialogue');
  const [prdReady, setPrdReady] = useState(
    !!(project as any).confirmed_prd || (project as any).runs?.length > 0);
  const [starting, setStarting] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [rejectFeedback, setRejectFeedback] = useState('');
  const [recommending, setRecommending] = useState(false);
  const [teamStages, setTeamStages] = useState<Array<{ agent_name?: string; agent_id?: string; phase?: string; id?: string; output_artifact?: string; skill_name?: string }>>(project.team_stages || []);
  const [recommendedMode, setRecommendedMode] = useState<string>('');
  const [recommendedReason, setRecommendedReason] = useState<string>('');
  const [runHistory, setRunHistory] = useState<ProjectRun[]>(project.runs || []);
  const [deployUrl, setDeployUrl] = useState('');
  const [deploying, setDeploying] = useState(false);
  const [deployChecked, setDeployChecked] = useState(false);
  const [fixingBugs, setFixingBugs] = useState(false);
  /** 测真契约归因预览（dry_run）；一键修复前展示 / 分阶段重跑 */
  const [fixBlame, setFixBlame] = useState<{
    recommended_from?: string;
    recommended_label?: string;
    confidence?: string;
    ambiguous?: boolean;
    ollaya_note?: string;
    mode?: string;
    stage_counts?: Record<string, number>;
    blame_by_bug?: Array<{
      bug_id?: string;
      test_id?: string;
      owner_agent_id?: string;
      owner_label?: string;
      reason?: string;
      fail_class?: string;
      source?: string;
    }>;
    fix_plan?: string[];
    total_bugs?: number;
    remaps?: Record<string, string>;
    fixable_count?: number;
    fixable_bug_ids?: string[];
    other_bug_count?: number;
  } | null>(null);
  const [blameLoading, setBlameLoading] = useState(false);
  const [blameRegenAgent, setBlameRegenAgent] = useState<string | null>(null);
  const [assetInv, setAssetInv] = useState<{
    app_name?: string;
    app_root?: string;
    counts?: Record<string, number>;
    items?: Array<{
      kind: string;
      name: string;
      path?: string;
      source?: string;
      bind_or_create?: string;
      /** 一眼状态：新建·已落盘|新建·未落盘|复用|仅落盘 */
      status?: string;
      label?: string;
    }>;
    disk_only?: Array<{ kind: string; name: string; path?: string }>;
    disk_only_count?: number;
    asset_ssot_mode?: string;
    deploy_blocked?: boolean;
    error?: string;
  } | null>(null);
  const [assetInvLoading, setAssetInvLoading] = useState(false);
  const [backfillBomLoading, setBackfillBomLoading] = useState(false);
  const [showAssetInv, setShowAssetInv] = useState(true);
  /** HITL 当前预审指针（仅暂停阶段）；只供参考，不自动驳回 */
  const [hitlPrereview, setHitlPrereview] = useState<{
    severity?: string;
    recommendation?: string;
    findings?: Array<{ code?: string; severity?: string; message?: string }>;
    feedback_blob?: string;
    level1?: { status?: string; choice?: string; note?: string; reason?: string };
    adopt_mode?: string;
    artifact_key?: string;
  } | null>(null);
  /** 按产物键归档的预审（L0+Ollaya L1），阶段产出卡回看用 */
  const [hitlPrereviews, setHitlPrereviews] = useState<
    Record<
      string,
      {
        severity?: string;
        recommendation?: string;
        findings?: Array<{ code?: string; severity?: string; message?: string }>;
        feedback_blob?: string;
        level1?: { status?: string; choice?: string; note?: string; reason?: string };
        adopt_mode?: string;
        artifact_key?: string;
      }
    >
  >({});
  useEffect(() => {
    if (!project.project_id || !onPhaseSync) return;
    onPhaseSync(project.project_id, phase);
  }, [phase, project.project_id, onPhaseSync]);

  useEffect(() => {
    let cancelled = false;
    const pid = project.project_id;
    if (!pid) return;
    setAssetInvLoading(true);
    projectApi.assetInventory(pid).then((res) => {
      if (cancelled) return;
      setAssetInv(res || null);
    }).catch(() => {
      if (!cancelled) setAssetInv(null);
    }).finally(() => {
      if (!cancelled) setAssetInvLoading(false);
    });
    return () => { cancelled = true; };
  }, [project.project_id, phase, project.app_name]);

  const [hitlStageId, setHitlStageId] = useState<string | null>(null);
  const [hitlOutputArtifact, setHitlOutputArtifact] = useState<string | null>(null);
  const [runObs, setRunObs] = useState<RunObsSnapshot | null>(null);
  const [runTokens, setRunTokens] = useState<RunTokenObs | null>(null);
  const [runObsLoading, setRunObsLoading] = useState(false);
  /** 跑到哪面板：续跑 / 重建分轨 loading，避免一点击两按钮同转圈 */
  const [stageObsAction, setStageObsAction] = useState<'resume' | 'regenerate' | null>(null);
  const lastPipelineStateRef = useRef<Record<string, unknown> | null>(null);
  /** 强制重建 / 阶段续跑后短窗口：忽略旧 run 的 cancelled/failed/incomplete，避免 UI 被陈旧 NO_MODEL 黄条打回 */
  const rebuildAtRef = useRef(0);
  /** 审批/驳回飞行中：轮询仍可能读到旧 paused，禁止把乐观 executing 打回 */
  const hitlActionInFlightRef = useRef(false);
  const [healthReport, setHealthReport] = useState<Record<string, any> | null>(null);
  const [structureDiagram, setStructureDiagram] = useState<{
    mermaid?: string;
    source_type?: string;
    confidence?: number | string;
    hint?: string;
  } | null>(null);
  const [showStructureDiagram, setShowStructureDiagram] = useState(false);
  const [evidencePage, setEvidencePage] = useState<{
    html?: string;
    source_type?: string;
    confidence?: number | string;
    expires_at?: string;
    expired?: boolean;
    hint?: string;
    template_id?: string;
  } | null>(null);
  const [showEvidencePage, setShowEvidencePage] = useState(false);
  const [evidenceMetrics, setEvidenceMetrics] = useState<Record<string, number>>({});
  const [evidenceVerified, setEvidenceVerified] = useState(false);
  const [progressState, setProgressState] = useState<Record<string, any> | null>(null);
  const [currentStageIdx, setCurrentStageIdx] = useState<number>(-1);
  const [executingSince, setExecutingSince] = useState<number | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [agentMode, setAgentMode] = useState(false);
  const [agentName, setAgentName] = useState('');
  const [loadingHealth, setLoadingHealth] = useState(false);
  const [stageOutputs, setStageOutputs] = useState<Record<string, any> | null>(null);
  const [confirmedPrd, setConfirmedPrd] = useState<Record<string, unknown> | null>(
    (project as any).confirmed_prd || null);
  const [showPrdDetail, setShowPrdDetail] = useState(false);
  const [prdEditText, setPrdEditText] = useState('');
  const [savingPrd, setSavingPrd] = useState(false);
  const [fullscreenTitle, setFullscreenTitle] = useState('');
  const [fullscreenContent, setFullscreenContent] = useState('');
  const [editingStage, setEditingStage] = useState<string | null>(null);
  const [editContent, setEditContent] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  // ── L2: import existing code (plan-app-factory-l2) ──
  const [showImportPanel, setShowImportPanel] = useState(false);
  const [showManualModal, setShowManualModal] = useState(false);
  const [manualAgreed, setManualAgreed] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importZip, setImportZip] = useState<File | null>(null);
  const [importPath, setImportPath] = useState('');
  const [importedFiles, setImportedFiles] = useState<Array<{ path: string; size: number; lang: string }>>([]);
  const [importMeta, setImportMeta] = useState<{ has_tests: boolean; missing_deps: string[] } | null>(null);
  const [selectedIntents, setSelectedIntents] = useState<Record<string, string>>({});
  const [skipGate, setSkipGate] = useState(false);
  const [savingModify, setSavingModify] = useState(false);
  const [l2Stats, setL2Stats] = useState<any>(null);
  const [regeneratedWarnings, setRegeneratedWarnings] = useState<string[]>([]);

  // ── L3: incremental merge (plan-app-factory-l3) ──
  const [mergeStrategy, setMergeStrategy] = useState<'full_rewrite' | 'incremental_merge'>('full_rewrite');
  const [mergePreviews, setMergePreviews] = useState<any[]>([]);
  const [mergeImpact, setMergeImpact] = useState<any>(null);
  const [mergeDecisions, setMergeDecisions] = useState<Record<string, string>>({});
  const [showMergeReview, setShowMergeReview] = useState(false);
  const [buildingPreview, setBuildingPreview] = useState(false);
  const [applyingMerge, setApplyingMerge] = useState(false);
  // P1-04/05: formatting-fold + impact-analysis confirmation
  const [showFormatting, setShowFormatting] = useState(false);
  const [impactAnalysis, setImpactAnalysis] = useState<{
    auto_added: string[]; analysis: Record<string, string[]>;
  } | null>(null);

  // ── L4: multi-module (plan-app-factory-l4) ──
  const [modules, setModules] = useState<Array<{ module_id: string; description: string; root: string; imported: boolean; file_count: number }>>([]);
  const [selectedModule, setSelectedModule] = useState('default');
  const [showModulePanel, setShowModulePanel] = useState(false);
  const [moduleNamesInput, setModuleNamesInput] = useState('');
  const [creatingModules, setCreatingModules] = useState(false);
  const [moduleImporting, setModuleImporting] = useState(false);
  const [moduleFile, setModuleFile] = useState<File | null>(null);
  const [moduleImpact, setModuleImpact] = useState<any>(null);
  const [orchestrateResult, setOrchestrateResult] = useState<any>(null);
  const [orchestrating, setOrchestrating] = useState(false);
  // L4 v1.5: cross-module contract status on merge preview
  const [mergeCrossContracts, setMergeCrossContracts] = useState<any>(null);
  // ── L4.5: DB migration ──
  const [migrationPreview, setMigrationPreview] = useState<any>(null);
  const [migrationHistory, setMigrationHistory] = useState<any>({ migrations: [], pending: [] });
  const [generatingMigration, setGeneratingMigration] = useState(false);
  const [applyingMigration, setApplyingMigration] = useState(false);
  const [confirmDestructive, setConfirmDestructive] = useState(false);
  // ── L5: release ──
  const [releases, setReleases] = useState<any>({ releases: [], current: '' });
  const [creatingRelease, setCreatingRelease] = useState(false);
  const [transitioningRelease, setTransitioningRelease] = useState('');

  // Check for PRD on mount (may have been generated in a previous session)
  useEffect(() => {
    const raw = project as any;
    if (raw.confirmed_prd) setConfirmedPrd(raw.confirmed_prd);
    if (raw.confirmed_prd && (raw.runs?.length > 0)) setPrdReady(true);
  }, [project]);

  // Load full project data (list endpoint omits confirmed_prd)
  useEffect(() => {
    if (!project?.project_id) return;
    (async () => {
      try {
        const full = await projectApi.get(project.project_id) as any;
        if (full?.confirmed_prd) {
          setConfirmedPrd(full.confirmed_prd);
          setPrdReady(true);
        }
      } catch { /* ignore */ }
    })();
  }, [project.project_id]);

  // ── Check deploy status on mount ──
  useEffect(() => {
    if (!project?.project_id) return;
    (async () => {
      try {
        const data = await appApi.list();
        const apps: any[] = data?.apps || [];
        const deployed = apps.find((a: any) =>
          (a.id || a.app_id || '').replace('factory_', '') === project.project_id
        );
        if (deployed) {
          // Extract app_url from description or build it
          const desc = deployed.description || '';
          const urlMatch = desc.match(/https?:\/\/[^\s]+/);
          setDeployUrl(urlMatch ? urlMatch[0] : `/app/sessions/${project.project_id}`);
        }
      } catch { /* ignore */ }
      setDeployChecked(true);
    })();
  }, [project.project_id]);

  // ── L2: surface regenerated warnings (Build-Log style, §3.9 条件 2) ──
  useEffect(() => {
    const runs = runHistory as any[];
    if (!runs?.length) return;
    const latest = runs[runs.length - 1];
    if (Array.isArray(latest?.regenerated_warnings) && latest.regenerated_warnings.length) {
      setRegeneratedWarnings(latest.regenerated_warnings);
    }
  }, [runHistory]);

  // ── L3-P1-05: impact analysis while selecting files (auto-added with reasons) ──
  useEffect(() => {
    if (!project?.project_id || !importedFiles.length) return;
    const checked = importedFiles
      .filter(f => (selectedIntents[f.path] || '').trim())
      .map(f => ({ path: f.path, intent: (selectedIntents[f.path] || '').trim() }));
    if (!checked.length) { setImpactAnalysis(null); return; }
    const t = setTimeout(async () => {
      try {
        const r = await projectApi.analyzeImpact(project.project_id, checked) as any;
        setImpactAnalysis(r?.impact || null);
      } catch { /* ignore */ }
    }, 300);
    return () => clearTimeout(t);
  }, [selectedIntents, importedFiles, project.project_id]);

  // ── Poll pipeline state during execution ──
  useEffect(() => {
    if (phase !== 'executing' && !isHitlWaitPhase(phase)) {
      return;
    }
    if (!project.project_id) return;
    const id = setInterval(async () => {
      try {
        const st = await projectApi.getState(project.project_id);
        const s = (st as any)?.state || {};
        const rawP = s.phase as string || phase;
        const p = normalizeFactoryListPhase(rawP, s);
        // 为什么：cancel/resume→新 run 空窗里 get_state 仍可能是旧 cancelled/failed/incomplete；
        // grace 从「重建/续跑点击」重计，避免被陈旧 Model-error 黄条打回、进度表消失。
        if (
          Date.now() - rebuildAtRef.current < 45000
          && (p === 'cancelled' || p === 'failed' || p === 'idle' || p === 'incomplete')
        ) {
          return;
        }
        lastPipelineStateRef.current = s;
        if (hitlActionInFlightRef.current && isHitlWaitPhase(p)) {
          // 为什么：approve 已发出但 Core 尚未切相；沿用乐观 executing，避免「点了没反应」
          return;
        }
        setPhase(p);
        setProgressState(s._progress || null);
        setRunTokens(extractRunTokenObs(s));
        {
          const idxRaw = s._current_stage_idx;
          setCurrentStageIdx(
            typeof idxRaw === 'number' && idxRaw >= 0 ? idxRaw : -1,
          );
        }
        const diagram =
          (st as any)?.structure_diagram ||
          s._structure_diagram ||
          null;
        if (diagram?.mermaid) setStructureDiagram(diagram);
        const evPage =
          (st as any)?.evidence_page ||
          s._evidence_page ||
          null;
        if (evPage?.html) setEvidencePage(evPage);
        const evMetrics =
          (st as any)?.evidence_metrics ||
          s._evidence_metrics ||
          null;
        if (evMetrics && typeof evMetrics === 'object') {
          const counts = (evMetrics as any).counts;
          if (counts && typeof counts === 'object') {
            setEvidenceMetrics(counts as Record<string, number>);
          }
          if ((evMetrics as any).verified === true) setEvidenceVerified(true);
        }
        // v3.1: Track HITL stage from Core's _hitl_stage_id and _hitl_output_artifact
        if (isHitlWaitPhase(p)) {
          // 为什么：cost_fuse 超预算也是 paused，但无 _hitl_*；禁止回退成「当前阶段待审」
          if (isBudgetFusePause(s as Record<string, unknown>)) {
            setHitlStageId(null);
            setHitlOutputArtifact(null);
            setHitlPrereview(null);
          } else {
            const hitlId = s._hitl_stage_id as string;
            const hitlArtifact = s._hitl_output_artifact as string;
            if (hitlId) setHitlStageId(hitlId);
            if (hitlArtifact) setHitlOutputArtifact(hitlArtifact);
            const prevw = (s as any)._hitl_prereview;
            setHitlPrereview(prevw && typeof prevw === 'object' ? prevw : null);
            const prevBucket = (s as any)._hitl_prereviews;
            if (prevBucket && typeof prevBucket === 'object') {
              setHitlPrereviews(prevBucket as Record<string, any>);
            }
            if (!hitlId && !hitlArtifact && s._current_stage_idx != null) {
              // Fallback: Core hasn't written HITL fields yet — 用当前 idx，禁止用团队末阶段冒充
              const idx = s._current_stage_idx as number;
              const stage = teamStages[idx];
              // 仅当该阶段配置了 hitl，才允许回退推断
              if (stage && (stage as any).hitl) {
                setHitlStageId((stage as any).id || (stage as any).agent_id || '');
                setHitlOutputArtifact((stage as any).output_artifact || null);
              } else {
                setHitlStageId(null);
                setHitlOutputArtifact(null);
                setHitlPrereview(null);
              }
            }
          }
        } else if (p !== 'executing') {
          setHitlStageId(null);
          setHitlOutputArtifact(null);
          setHitlPrereview(null);
          // 归档预审不随 HITL 指针清空：跑完/失败仍可在产物卡回看
          const prevBucket = (s as any)._hitl_prereviews;
          if (prevBucket && typeof prevBucket === 'object') {
            setHitlPrereviews(prevBucket as Record<string, any>);
          }
        } else {
          const prevBucket = (s as any)._hitl_prereviews;
          if (prevBucket && typeof prevBucket === 'object') {
            setHitlPrereviews(prevBucket as Record<string, any>);
          }
        }
        // Detect Agent mode: generated agent is deployed
        if (s._generated_agent && !agentMode) {
          setAgentName(s._generated_agent as string);
          setAgentMode(true);
        }
        const runs = (st as any)?.runs || [];
        if (runs.length > 0) setRunHistory(runs);
        // teamStages already set from project.team_stages (line 298);
        // don't overwrite with stripped _plan_stage_ids which lack output_artifact
        // Load outputs in team stage order (dynamic, not hardcoded)
        const _hitlArtifact = String(s._hitl_output_artifact || '').trim();
        const keys = stageOutputKeys(teamStages, _hitlArtifact);
        const outputs = collectStageOutputs(s, keys);
        {
          const previewBucket = collectArtifactPrereviews(s, outputs);
          if (Object.keys(previewBucket).length > 0) setHitlPrereviews(previewBucket);
        }
        if (Object.keys(outputs).length > 0) {
          if (p === 'done' || p === 'failed') {
            // Full reveal on terminal phase (no progressive hide)
            setStageOutputs(prev => ({ ...prev, ...outputs }));
          } else if (isHitlWaitPhase(p) || p === 'executing') {
            // Race guard: when paused, ensure the HITL artifact is available before replacing.
            // Backend may write phase='paused' before persisting the artifact.
            const forceKeys = _hitlArtifact ? [_hitlArtifact] : [];
            if (isHitlWaitPhase(p) && _hitlArtifact && !outputs[_hitlArtifact] && outputs[Object.keys(outputs)[0]]) {
              // State incomplete — retry after brief delay to let backend finish persisting
              setTimeout(async () => {
                try {
                  const st2 = await projectApi.getState(project.project_id);
                  const s2 = (st2 as any)?.state || {};
                  const o2 = collectStageOutputs(s2, keys);
                  if (o2[_hitlArtifact]) {
                    const filtered = applyProgressiveOutputs(
                      o2, s2._current_stage_idx || 0, teamStages, forceKeys,
                    );
                    if (Object.keys(filtered).length > 0) setStageOutputs(filtered);
                  }
                } catch { /* retry failed — next poll will fix */ }
              }, 400);
            } else {
              const filtered = applyProgressiveOutputs(
                outputs, s._current_stage_idx || 0, teamStages, forceKeys,
              );
              if (Object.keys(filtered).length > 0) setStageOutputs(filtered);
            }
          } else if (isStoppedPhase(p)) {
            // 为什么：cancelled 空窗若 merge 会把旧 run 的路径串产物粘住（架构师「58 字符」）
            setStageOutputs(outputs);
          } else {
            setStageOutputs(prev => ({ ...prev, ...outputs }));
          }
        } else if (p === 'executing' || isStoppedPhase(p)) {
          // 为什么：新 run 尚无产物 / 空窗 cancelled 必须清掉旧 stageOutputs
          setStageOutputs({});
        }
        if (p === 'done' || p === 'failed') {
          // Late-arriving test_report race: one more fetch after poll stops
          setTimeout(async () => {
            try {
              const st2 = await projectApi.getState(project.project_id);
              const s2 = (st2 as any)?.state || {};
              const o2 = collectStageOutputs(s2, keys);
              if (Object.keys(o2).length > 0) setStageOutputs(prev => ({ ...prev, ...o2 }));
            } catch { /* ignore */ }
          }, 800);
          if (phase !== 'done' && phase !== 'failed') onRefresh();
        } else if (isHitlWaitPhase(p) && !isHitlWaitPhase(phase)) {
          onRefresh();
        }
      } catch { /* ignore */ }
    }, 3000);
    return () => { clearInterval(id); };
  }, [phase, project.project_id]);

  // ── Independent execution timer — keeps ticking even when state endpoint times out ──
  useEffect(() => {
    if (phase === 'executing' && executingSince === null) {
      setExecutingSince(Date.now());
    } else if (phase !== 'executing') {
      setExecutingSince(null);
    }
  }, [phase, executingSince]);

  useEffect(() => {
    if (executingSince == null) return;
    const id = setInterval(() => {
      setElapsed(Math.floor((Date.now() - executingSince) / 1000));
    }, 1000);
    return () => clearInterval(id);
  }, [executingSince]);

  // Load stage outputs whenever project opens (reads _final_state.json via API)
  useEffect(() => {
    if (!project.project_id) return;
    (async () => {
      try {
        const st = await projectApi.getState(project.project_id);
        const state = (st as any)?.state || {};
        lastPipelineStateRef.current = state;
        const realPhase = normalizeFactoryListPhase(state.phase as string, state);
        // Show all states immediately — no longer skip executing
        if (realPhase && realPhase !== 'idle' && realPhase !== 'pending') {
          setPhase(realPhase);
        }
        // Also load HITL fields on initial open (so button appears immediately)
        if (state._hitl_stage_id) setHitlStageId(state._hitl_stage_id as string);
        if (state._hitl_output_artifact) setHitlOutputArtifact(state._hitl_output_artifact as string);
        else if (isHitlWaitPhase(realPhase)) {
          const lastArt = [...(project.team_stages || [])].reverse().find((ts: any) => ts.output_artifact)?.output_artifact;
          if (lastArt) setHitlOutputArtifact(String(lastArt));
        }
        {
          const prevw = state._hitl_prereview;
          setHitlPrereview(prevw && typeof prevw === 'object' ? prevw : null);
        }
        setProgressState(state._progress || null);
        setRunTokens(extractRunTokenObs(state));
        {
          const idxRaw = state._current_stage_idx;
          setCurrentStageIdx(
            typeof idxRaw === 'number' && idxRaw >= 0 ? idxRaw : -1,
          );
        }
        const diagram =
          (st as any)?.structure_diagram ||
          state._structure_diagram ||
          null;
        if (diagram?.mermaid) setStructureDiagram(diagram);
        const evPage =
          (st as any)?.evidence_page ||
          state._evidence_page ||
          null;
        if (evPage?.html) setEvidencePage(evPage);
        const evMetrics =
          (st as any)?.evidence_metrics ||
          state._evidence_metrics ||
          null;
        if (evMetrics && typeof evMetrics === 'object') {
          const counts = (evMetrics as any).counts;
          if (counts && typeof counts === 'object') {
            setEvidenceMetrics(counts as Record<string, number>);
          }
          if ((evMetrics as any).verified === true) setEvidenceVerified(true);
        }
        const mountStages = (project.team_stages || []) as StageLite[];
        const hitlArt = String(state._hitl_output_artifact || '').trim();
        const keys = stageOutputKeys(mountStages, hitlArt);
        const outputs = collectStageOutputs(state, keys);
        const previewBucket = collectArtifactPrereviews(state, outputs);
        if (Object.keys(previewBucket).length > 0) setHitlPrereviews(previewBucket);
        if (Object.keys(outputs).length > 0) {
          if (realPhase === 'executing' || isHitlWaitPhase(realPhase)) {
            const forceKeys = hitlArt ? [hitlArt] : [];
            setStageOutputs(
              applyProgressiveOutputs(
                outputs, state._current_stage_idx || 0, mountStages, forceKeys,
              ),
            );
          } else {
            setStageOutputs(prev => ({ ...prev, ...outputs }));
          }
        }
      } catch { /* ignore */ }
    })();
  }, [project.project_id]);

  useEffect(() => {
    setTeamStages(project.team_stages || []);
    setRunHistory(project.runs || []);
  }, [project]);

  // Oversight P1: receive verification metrics from sandboxed evidence iframe
  useEffect(() => {
    let flushTimer: ReturnType<typeof setTimeout> | null = null;
    const pending: string[] = [];
    const flush = () => {
      flushTimer = null;
      if (!project.project_id || pending.length === 0) return;
      const batch = pending.splice(0, pending.length);
      void projectApi
        .recordEvidenceMetrics(project.project_id, batch)
        .then(r => {
          if ((r as any)?.verified === true) setEvidenceVerified(true);
          const m = (r as any)?.evidence_metrics;
          if (m?.verified === true) setEvidenceVerified(true);
          if (m?.counts && typeof m.counts === 'object') {
            setEvidenceMetrics(m.counts as Record<string, number>);
          }
        })
        .catch(() => {
          /* best-effort; local counts already shown */
        });
    };
    const onMsg = (ev: MessageEvent) => {
      const d = ev.data;
      if (!d || typeof d !== 'object') return;
      if (d.type === 'aiplat_evidence_metric' && typeof d.event === 'string') {
        setEvidenceMetrics(prev => {
          const next = { ...prev, [d.event]: (prev[d.event] || 0) + 1 };
          if (Object.values(next).some(n => (n || 0) > 0)) setEvidenceVerified(true);
          return next;
        });
        pending.push(d.event);
        if (flushTimer) clearTimeout(flushTimer);
        flushTimer = setTimeout(flush, 400);
      }
      if (d.type === 'aiplat_evidence_nav' && typeof d.href === 'string' && d.href.startsWith('#artifact:')) {
        const key = d.href.slice('#artifact:'.length);
        if (key && stageOutputs?.[key]) {
          setFullscreenTitle(`Artifact: ${key}`);
          const raw = stageOutputs[key]?.raw_output;
          setFullscreenContent(
            typeof raw === 'string' ? raw : JSON.stringify(stageOutputs[key] || {}, null, 2),
          );
        }
      }
    };
    window.addEventListener('message', onMsg);
    return () => {
      window.removeEventListener('message', onMsg);
      if (flushTimer) clearTimeout(flushTimer);
    };
  }, [stageOutputs, project.project_id]);

  const handleConfirm = async () => {
    if (!project.project_id) return;
    setStarting(true);
    try {
      await projectApi.confirm(project.project_id);
      const teamResult = await projectApi.recommendTeam(project.project_id);
      const stages = (teamResult as any)?.plan_stages || [];
      const rec = (teamResult as any)?.recommendation || {};
      setTeamStages(stages);
      setRecommendedMode((rec.mode as string) || '');
      setRecommendedReason((rec.reasoning as string) || '');
      setPhase('team_ready');
      toast.success('PRD 已确认，团队已推荐');
    } catch (e: any) { toastGateError(e, '确认失败'); }
    finally { setStarting(false); }
  };

  /** Confirm → recommend → start in one shot (Agent delivery path). */
  const handleConfirmAndBuild = async () => {
    if (!project.project_id) return;
    setStarting(true);
    try {
      const result = await projectApi.confirmAndBuild(project.project_id) as any;
      const stages = result?.team?.plan_stages || result?.team?.recommendation?.stages || [];
      if (Array.isArray(stages) && stages.length) setTeamStages(stages);
      const rec = result?.team?.recommendation || {};
      setRecommendedMode((rec.mode as string) || '');
      setRecommendedReason((rec.reasoning as string) || '');
      setPhase(result?.phase || result?.start?.phase || 'executing');
      toast.success('已确认并启动构建');
      onRefresh();
    } catch (e: any) { toastGateError(e, '确认并构建失败'); }
    finally { setStarting(false); }
  };

  const handleRunReport = async () => {
    if (!project.project_id) return;
    setStarting(true);
    try {
      let testReport = '';
      if (stageOutputs) {
        for (const k of ['test_report', 'testReport', ...Object.keys(stageOutputs)]) {
          const tr = parseTestReportBlob(stageOutputs[k]);
          if (tr) {
            testReport = typeof stageOutputs[k] === 'string'
              ? String(stageOutputs[k])
              : JSON.stringify(tr);
            break;
          }
        }
      }
      const report = await projectApi.runReport(project.project_id, {
        test_report: testReport,
        failed_stage_ids: phase === 'failed' ? ['pipeline'] : [],
      }) as any;
      if (report?.status === 'error') {
        toast.error(report.detail || '签收报告失败');
      } else {
        toast.success('签收报告已生成（治理可追溯）');
        try {
          sessionStorage.setItem(
            `factory_run_report_${project.project_id}`,
            JSON.stringify(report),
          );
        } catch { /* ignore quota */ }
      }
    } catch (e: any) { toastGateError(e, '签收报告失败'); }
    finally { setStarting(false); }
  };

  const handleStart = async () => {
    if (!project.project_id) return;
    setStarting(true);
    try {
      if (runHistory.length > 0 || (project as any).confirmed_prd) {
        // Rebuild: background thread, returns immediately, polling shows progress
        // 为什么：清掉上一轮产物/HITL，避免第一次重建 UI 仍显示旧阶段像「续跑」
        rebuildAtRef.current = Date.now();
        setStageOutputs({});
        setHitlStageId(null);
        setHitlOutputArtifact(null);
        setProgressState(null);
        setRunTokens(null);
        setCurrentStageIdx(-1);
        setRunObs(null);
        lastPipelineStateRef.current = null;
        // 乐观 executing，保证 await 期间轮询已挂上（否则只在 incomplete 空等）
        setPhase('executing');
        // 默认不带 force：绿锁项目返回 locked；执行中「强制重建」或用户确认后再清锁
        let forceRegen = phase === 'executing';
        let rebuildRes = await projectApi.rebuild(project.project_id, {
          forceRegenerate: forceRegen,
        });
        if ((rebuildRes as any)?.status === 'locked') {
          const go = confirm(
            `${(rebuildRes as any)?.detail || '测真已加绿锁，默认不会覆盖产物。'}\n\n确定强制全量重生成？`,
          );
          if (!go) {
            setPhase('done');
            onRefresh();
            return;
          }
          forceRegen = true;
          rebuildRes = await projectApi.rebuild(project.project_id, {
            forceRegenerate: true,
          });
        }
        // 为什么：rebuild API 常 >12s；若 grace 从点击起算会过期，空窗 cancelled 被写成终态并停轮询
        rebuildAtRef.current = Date.now();
        setPhase('executing');
        toast.success(forceRegen ? `${FORCE_REBUILD_FROM_START_LABEL}已触发` : `${REBUILD_FROM_START_LABEL}已触发`);
      } else {
        const result = await projectApi.start(project.project_id);
        setPhase(result.phase || 'executing');
        toast.success('Pipeline 已启动');
      }
      onRefresh();
    } catch (e: any) { toastGateError(e, '启动失败'); }
    finally { setStarting(false); }
  };

  const loadFixBlamePreview = async () => {
    if (!project.project_id) return;
    setBlameLoading(true);
    try {
      const st = await projectApi.getState(project.project_id);
      const testReportRaw = (st as any)?.state?.test_report?.raw_output || '';
      const result = await projectApi.fixFromReport(project.project_id, testReportRaw, {
        dryRun: true,
      });
      const status = String((result as any)?.status || '');
      if (status === 'no_bugs' || status === 'no_test_report') {
        setFixBlame(null);
        return;
      }
      setFixBlame({
        recommended_from: (result as any)?.recommended_from,
        recommended_label: (result as any)?.recommended_label,
        confidence: (result as any)?.confidence,
        ambiguous: Boolean((result as any)?.ambiguous),
        ollaya_note: (result as any)?.ollaya_note,
        mode: String((result as any)?.mode || ''),
        stage_counts: (result as any)?.stage_counts || {},
        blame_by_bug: (result as any)?.blame_by_bug || [],
        fix_plan: (result as any)?.fix_plan || [],
        total_bugs: Number((result as any)?.total_bugs || 0),
        remaps: (result as any)?.remaps || {},
        fixable_count: Number((result as any)?.fixable_count || 0),
        fixable_bug_ids: (result as any)?.fixable_bug_ids || [],
        other_bug_count: Number((result as any)?.other_bug_count || 0),
      });
    } catch {
      // 预览失败不挡一键修复；保持静默
      setFixBlame(null);
    } finally {
      setBlameLoading(false);
    }
  };

  // 测真报告有 Bug 时拉归因预览（契约为主；多责任时后端可走 Ollaya）
  useEffect(() => {
    if (!project.project_id || !stageOutputs) return;
    let hasBugs = false;
    for (const k of ['test_report', 'testReport', ...Object.keys(stageOutputs)]) {
      const tr = parseTestReportBlob(stageOutputs[k]);
      const n = tr?.bug_summary?.total_bugs ?? tr?.bug_summary?.bugs?.length ?? 0;
      if (Number(n) > 0) {
        hasBugs = true;
        break;
      }
    }
    if (!hasBugs) {
      setFixBlame(null);
      return;
    }
    void loadFixBlamePreview();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 仅随报告产物变化刷新
  }, [project.project_id, stageOutputs]);

  const handleBlameRegenStage = async (agentId: string, label?: string) => {
    if (!project.project_id || !agentId || blameRegenAgent) return;
    setBlameRegenAgent(agentId);
    try {
      const related = (fixBlame?.blame_by_bug || [])
        .filter((b) => b.owner_agent_id === agentId)
        .slice(0, 8)
        .map((b) => `${b.bug_id || '?'}:${b.reason || ''}`)
        .join('; ');
      const feedback = related
        ? `测真归因重跑（${label || agentId}）：${related}`
        : `测真归因：从 ${label || agentId} 重跑`;
      await projectApi.regenerateStage(project.project_id, agentId, feedback);
      toast.success(`已从「${label || agentId}」重跑`);
      setPhase('executing');
      onRefresh();
    } catch (e: any) {
      toastGateError(e, '分阶段重跑失败');
    } finally {
      setBlameRegenAgent(null);
    }
  };

  const handleFixBugs = async () => {
    if (!project.project_id) return;
    setFixingBugs(true);
    try {
      // Pre-fetch test_report — deterministic path (no ReAct orchestrator; that path is slow/flaky)
      const st = await projectApi.getState(project.project_id);
      const testReportRaw = (st as any)?.state?.test_report?.raw_output || '';
      // 先预览归因；多责任/低置信不盲跑
      const preview = await projectApi.fixFromReport(project.project_id, testReportRaw, {
        dryRun: true,
      });
      const pStatus = String((preview as any)?.status || '');
      if (pStatus === 'no_bugs' || pStatus === 'no_test_report') {
        toast.info(pStatus === 'no_test_report' ? '未找到测试报告' : '当前无 Bug 需要修复');
        setFixBlame(null);
        return;
      }
      const conf = String((preview as any)?.confidence || 'low');
      const rec = String((preview as any)?.recommended_from || '');
      const planIds = ((preview as any)?.fix_plan || []) as string[];
      const mode = String((preview as any)?.mode || '');
      setFixBlame({
        recommended_from: rec,
        recommended_label: (preview as any)?.recommended_label,
        confidence: conf,
        ambiguous: Boolean((preview as any)?.ambiguous),
        ollaya_note: (preview as any)?.ollaya_note,
        mode,
        stage_counts: (preview as any)?.stage_counts || {},
        blame_by_bug: (preview as any)?.blame_by_bug || [],
        fix_plan: planIds,
        total_bugs: Number((preview as any)?.total_bugs || 0),
        remaps: (preview as any)?.remaps || {},
        fixable_count: Number((preview as any)?.fixable_count || 0),
        fixable_bug_ids: (preview as any)?.fixable_bug_ids || [],
        other_bug_count: Number((preview as any)?.other_bug_count || 0),
      });
      const autoOk =
        mode === 'deterministic_assert_align'
        || mode === 'deterministic_media_remap'
        || mode === 'deterministic_agent_as_skill_remap'
        || mode === 'deterministic_invoke_skill_realign'
        || (conf === 'high' && planIds.length === 1)
        || (conf === 'high' && !!rec && planIds.length === 1 && planIds[0] === rec);
      if (!autoOk) {
        const label = (preview as any)?.recommended_label || rec || '相关阶段';
        toast.info(
          `多责任或低置信（建议「${label}」）。请点报告卡主按钮「按归因修复」，勿盲点一键修复。`,
        );
        return;
      }
      const result = await projectApi.fixFromReport(project.project_id, testReportRaw);
      const status = (result as any)?.status || '';
      if (status === 'needs_stage_choice') {
        setFixBlame({
          recommended_from: (result as any)?.recommended_from,
          recommended_label: (result as any)?.recommended_label,
          confidence: (result as any)?.confidence,
          ambiguous: Boolean((result as any)?.ambiguous),
          ollaya_note: (result as any)?.ollaya_note,
          mode: String((result as any)?.mode || mode),
          stage_counts: (result as any)?.stage_counts || {},
          blame_by_bug: (result as any)?.blame_by_bug || [],
          fix_plan: (result as any)?.fix_plan || [],
          total_bugs: Number((result as any)?.total_bugs || 0),
          remaps: (result as any)?.remaps || {},
          fixable_count: Number((result as any)?.fixable_count || 0),
          fixable_bug_ids: (result as any)?.fixable_bug_ids || [],
          other_bug_count: Number((result as any)?.other_bug_count || 0),
        });
        toast.info((result as any)?.detail || '请指定从哪一阶段重跑');
      } else if (status === 'regenerating') {
        const fixed = (result as any)?.fixed_stages ?? 0;
        const total = (result as any)?.total_bugs ?? 0;
        const plan = ((result as any)?.fix_plan || []).join(', ') || '?';
        const remaps = (result as any)?.remaps || {};
        const remapN = Object.keys(remaps).length;
        toast.success(
          mode === 'deterministic_assert_align'
            ? `已对齐断言字段并重跑 ${plan}（不改 Agent，覆盖 ${total} 个 Bug）`
            : mode === 'deterministic_agent_as_skill_remap'
            ? `已把 Agent 名改写成 Skill（${remapN}）并重测 ${plan}（覆盖 ${total} 个 Bug）`
            : mode === 'deterministic_invoke_skill_realign'
            ? `已改写测试用例技能绑定（${Number((result as any)?.realigned_invokes ?? remapN) || remapN}）并仅重测 ${plan}（问题在测试经理用例，未重建该阶段；覆盖 ${total} 个 Bug）`
            : mode === 'deterministic_media_remap'
            ? (remapN > 0
              ? `已确定性映射 ${remapN} 个 Skill 名并重跑 ${plan}（覆盖 ${total} 个 Bug）`
              : `已按题意改写技能绑定并重测 ${plan}（覆盖 ${total} 个 Bug）`)
            : `修复已触发: 重跑 ${plan}（覆盖 ${total} 个 Bug，${fixed} 个阶段）`
        );
        setPhase('executing');
        onRefresh();
      } else if (status === 'error') {
        toast.error(`修复失败: ${((result as any)?.errors || []).join('; ') || 'unknown'}`);
      } else {
        toast.warning(`修复返回: ${status || 'unknown'}`);
      }
    } catch (e: any) { toastGateError(e, '修复失败'); }
    finally { setFixingBugs(false); }
  };

  const handleRecommend = async () => {
    if (!project.project_id) return;
    setRecommending(true);
    try {
      const result = await projectApi.recommendTeam(project.project_id);
      const stages = (result as any)?.plan_stages || [];
      if (stages.length > 0) {
        setTeamStages(stages);
        toast.success(`AI 已推荐 ${stages.length} 个阶段`);
      } else {
        toast.warning('AI 推荐失败，请确保 PRD 已完成');
      }
    } catch (e: any) { toastGateError(e, '推荐失败'); }
    finally { setRecommending(false); }
  };

  const handleDeploy = async () => {
    if (!project.project_id) return;
    setDeploying(true);
    try {
      const result = await projectApi.deployToApp(project.project_id);
      setDeployUrl((result as any)?.app_url || '');
      const pb = (result as any)?.pi_bundle;
      if (pb?.ok && pb?.hint) {
        toast.success(`部署成功 · Pi 包已导出（${pb.hint}）`);
      } else if (pb?.skipped) {
        toast.success('部署成功（无 Agent manifest，已跳过 Pi 导出）');
      } else {
        toast.success('部署成功');
      }
    } catch (e: any) { toastGateError(e, '部署失败'); }
    finally { setDeploying(false); }
  };

  const handleRollbackPrd = async () => {
    if (!project.project_id) return;
    if (!confirm('将回到需求编辑模式，当前 PRD 仍保留。确定？')) return;
    try {
      await projectApi.rollbackPrd(project.project_id);
      setPrdReady(false);
      setPhase('dialogue');
      setStageOutputs(null);
      toast.success('已进入需求编辑模式，可在下方对话中修改需求');
    } catch (e: any) { toastGateError(e, '操作失败'); }
  };

  // ── L2: import existing code handlers ──
  const loadImportStats = async () => {
    try {
      const r = await projectApi.getImportStats() as any;
      setL2Stats(r);
    } catch { /* ignore */ }
  };

  const handleOpenImport = async () => {
    if (!project.project_id) return;
    setShowManualModal(true);          // 《预期管理手册》弹窗 — 首次必读
    setShowImportPanel(true);
    loadImportStats();
    try {
      const r = await projectApi.listImportedFiles(project.project_id) as any;
      if (r?.files?.length) {
        setImportedFiles(r.files);
        setImportMeta({ has_tests: !!r.has_tests, missing_deps: r.missing_deps || [] });
      }
    } catch { /* no import yet */ }
  };

  const handleImportSubmit = async () => {
    if (!project.project_id) return;
    if (!importZip && !importPath.trim()) { toast('请选择 zip 文件或填写路径'); return; }
    setImporting(true);
    try {
      const fd = new FormData();
      if (importZip) fd.append('file', importZip);
      if (importPath.trim()) fd.append('existing_path', importPath.trim());
      const r = await projectApi.importRepo(project.project_id, fd) as any;
      if (r?.status === 'ok') {
        toast.success(`已导入 ${r.imported_files} 个文件`);
        const list = await projectApi.listImportedFiles(project.project_id) as any;
        setImportedFiles(list?.files || []);
        setImportMeta({ has_tests: !!list?.has_tests, missing_deps: list?.missing_deps || [] });
        setImportZip(null); setImportPath('');
      } else {
        toast.error(r?.detail || '导入失败');
      }
    } catch (e: any) { toastGateError(e, '导入失败'); }
    setImporting(false);
  };

  const handleApplyModify = async () => {
    if (!project.project_id) return;
    const modifyFiles = importedFiles
      .filter(f => (selectedIntents[f.path] || '').trim())
      .map(f => ({ path: f.path, intent: (selectedIntents[f.path] || '').trim() }));
    if (!modifyFiles.length) { toast.error('请至少勾选一个文件并填写修改意图'); return; }
    // security 类变更二次确认（§3.8）
    const scopeText = modifyFiles.map(m => m.path + ' ' + m.intent).join(' ');
    if (skipGate && /login|auth|password|pay|token|session|admin|verification/i.test(scopeText)) {
      if (!confirm('⚠️ 涉及认证/支付/权限类变更，跳过测试门禁风险较高。确定继续？')) return;
    }
    setSavingModify(true);
    try {
      const prd = {
        ...(confirmedPrd || {}),
        modify_files: modifyFiles,
        skip_pytest_gate: skipGate,
        merge_strategy: mergeStrategy,
      };
      await projectApi.updatePrd(project.project_id, prd as any);
      toast.success(mergeStrategy === 'incremental_merge'
        ? '修改意图已保存，开始增量构建（完成后可生成合并预览）'
        : '修改意图已保存，开始重建（被改文件将整体重写）');
      setShowImportPanel(false);
      setShowManualModal(false);
      await projectApi.rebuild(project.project_id);
      // 刷新状态进入构建中
      try {
        const st = await projectApi.getState(project.project_id) as any;
        await _refreshFromState((st as any)?.state);
      } catch { window.location.reload(); }
    } catch (e: any) { toastGateError(e, '保存失败'); }
    setSavingModify(false);
  };

  // ── L3: merge review handlers ──
  const handleGenerateMergePreview = async () => {
    if (!project.project_id) return;
    setBuildingPreview(true);
    try {
      const r = await projectApi.mergePreview(project.project_id, selectedModule) as any;
      if (r?.status === 'ok') {
        setMergePreviews(r.previews || []);
        setMergeImpact(r.impact || null);
        setMergeCrossContracts(r.cross_contracts || null);
        setMergeDecisions({});
        setShowMergeReview(true);
        if (r.cross_contracts?.broken?.length) {
          toast.error(`⚠️ 跨模块契约断裂 ${r.cross_contracts.broken.length} 处，合并将被阻断`);
        } else {
          toast.success(`已生成 ${r.previews?.length || 0} 个文件的合并预览`);
        }
      } else {
        toast.error(r?.detail || '生成合并预览失败');
      }
    } catch (e: any) { toastGateError(e, '生成合并预览失败'); }
    setBuildingPreview(false);
  };

  const handleToggleMergeDecision = (path: string, verdict: string) => {
    setMergeDecisions(prev => {
      const next = { ...prev };
      if (verdict === 'approved') next[path] = 'approved';
      else if (verdict === 'rejected') next[path] = 'rejected';
      else delete next[path];
      return next;
    });
  };

  const handleApplyMerge = async () => {
    if (!project.project_id) return;
    const allApproved = mergePreviews.length > 0 &&
      mergePreviews.every(p => mergeDecisions[p.path] === 'approved');
    if (!allApproved) {
      // P0-01: atomic approval — rejected → regenerate, never partial apply
      toast.error('必须审批全部文件（原子化）。请驳回并重新生成，或修改为通过后再应用。');
      return;
    }
    setApplyingMerge(true);
    try {
      const r = await projectApi.mergeApply(project.project_id, mergeDecisions) as any;
      if (r?.status === 'ok') {
        toast.success(`已应用 ${r.applied?.length || 0} 个文件`);
        if (r.warnings?.length) setRegeneratedWarnings(r.warnings);
        setShowMergeReview(false);
        setMergePreviews([]);
      } else {
        toast.error(r?.detail || '应用合并失败');
      }
    } catch (e: any) { toastGateError(e, '应用合并失败'); }
    setApplyingMerge(false);
  };

  // P0-01: rejected → regenerate whole affected set (rule is explicit in UI)
  const handleRegenerateAfterReject = async () => {
    if (!project.project_id) return;
    if (!confirm('将基于全部受影响文件重新生成（被驳回的文件不会再应用）。确定？')) return;
    try {
      setShowMergeReview(false);
      await projectApi.rebuild(project.project_id);
      try {
        const st = await projectApi.getState(project.project_id) as any;
        await _refreshFromState((st as any)?.state);
      } catch { window.location.reload(); }
    } catch (e: any) { toastGateError(e, '重新生成失败'); }
  };

  /** 跑到哪 / 为何卡：复用 getState + getPromotion，无新后端。 */
  const refreshRunObs = useCallback(async () => {
    if (!project.project_id) return;
    setRunObsLoading(true);
    try {
      let state = lastPipelineStateRef.current;
      if (!state || !Object.keys(state).length) {
        const st = await projectApi.getState(project.project_id);
        state = ((st as any)?.state || {}) as Record<string, unknown>;
        lastPipelineStateRef.current = state;
      }
      let promotion: Awaited<ReturnType<typeof projectApi.getPromotion>> | null = null;
      try {
        promotion = await projectApi.getPromotion(project.project_id);
      } catch {
        /* soft-fail：仍展示 stage/handoff */
      }
      setRunObs(buildRunObsSnapshot(state, teamStages, promotion));
    } catch {
      setRunObs(null);
    } finally {
      setRunObsLoading(false);
    }
  }, [project.project_id, teamStages]);

  useEffect(() => {
    if (!project.project_id) return;
    if (isStoppedPhase(phase) || isHitlWaitPhase(phase) || phase === 'done' || phase === 'incomplete') {
      void refreshRunObs();
    }
  }, [phase, project.project_id, refreshRunObs]);

  const toastBudgetRaise = (res: {
    budget_auto_raised?: boolean;
    tokens_budget?: number;
    tokens_used?: number;
    tokens_budget_before?: number;
  }, actionLabel: string) => {
    if (res?.budget_auto_raised && Number(res.tokens_budget || 0) > 0) {
      const used = Number(res.tokens_used || 0);
      const before = Number(res.tokens_budget_before || 0);
      const after = Number(res.tokens_budget || 0);
      toast.success(
        `${actionLabel}：已自动把 Token 预算从 ${before || '—'} 提到 ${after}`
        + (used > 0 ? `（本 run 已用 ${used}）` : ''),
      );
      return;
    }
    toast.success(actionLabel);
  };

  const budgetFusedNow = Boolean(
    isBudgetFusePause(lastPipelineStateRef.current as Record<string, unknown>)
    || (runTokens && runTokens.budget > 0 && runTokens.used >= runTokens.budget)
    || /Token 预算|提预算|提高预算|用完了/.test(String(runObs?.whyStuck || '')),
  );

  // 同一时刻只亮一个主修复入口：卡在测真前 → 跑到哪；测真已结论 → 报告卡
  const hasTestReportBugs = useMemo(() => {
    if (!stageOutputs) return false;
    for (const k of ['test_report', 'testReport', ...Object.keys(stageOutputs)]) {
      const tr = parseTestReportBlob(stageOutputs[k]);
      const n = tr?.bug_summary?.total_bugs ?? tr?.bug_summary?.bugs?.length ?? 0;
      if (Number(n) > 0) return true;
    }
    return false;
  }, [stageOutputs]);
  const primaryOwner = useMemo(
    () => factoryPrimaryOwner({
      phase,
      runObs,
      stages: teamStages as StageLite[],
      hasTestReportBugs,
    }),
    [phase, runObs, teamStages, hasTestReportBugs],
  );

  const handleResumeObs = async () => {
    if (!project.project_id || !runObs?.stageId || stageObsAction) return;
    const resumeStageId = runObs.stageId;
    const resumeLabel = runObs.stageLabel;
    const wasBudgetFuse = budgetFusedNow;
    setStageObsAction('resume');
    // 为什么：必须重计 rebuildAtRef。否则 poll 在空窗读到旧 incomplete+Model-error，
    // 黄条打回、进度表消失，看起来像「一直转圈后又是同样 NO_MODEL」。
    rebuildAtRef.current = Date.now();
    setHitlStageId(null);
    setHitlOutputArtifact(null);
    setRunObs(null);
    {
      const stages = teamStages as StageLite[];
      const idx = stages.findIndex(
        (s) =>
          s.id === resumeStageId
          || s.agent_id === resumeStageId
          || s.output_artifact === resumeStageId,
      );
      if (idx >= 0) {
        const s = stages[idx];
        setCurrentStageIdx(idx);
        setProgressState({
          stage: String(s.output_artifact || s.skill_name || s.id || resumeStageId),
          status: 'running',
          current_step: 0,
        });
      }
    }
    setPhase('executing');
    try {
      const res = await projectApi.resumeFromStage(project.project_id, resumeStageId) as {
        status?: string; detail?: string; phase?: string;
        budget_auto_raised?: boolean; tokens_budget?: number;
        tokens_used?: number; tokens_budget_before?: number;
      };
      rebuildAtRef.current = Date.now();
      if (res?.status === 'error') {
        toastGateError({ message: res.detail || '继续失败' }, '继续失败');
        return;
      }
      setPhase(res?.phase || 'executing');
      toastBudgetRaise(
        res,
        wasBudgetFuse
          ? `已提高预算并从「${resumeLabel}」继续`
          : `已从「${resumeLabel}」继续（保留已有产物）`,
      );
      onRefresh();
    } catch (e: any) {
      toastGateError(e, '继续失败');
    } finally {
      setStageObsAction(null);
    }
  };

  const handleRegenerateObs = async () => {
    if (!project.project_id || !runObs?.stageId || stageObsAction) return;
    const regenStageId = runObs.stageId;
    const regenLabel = runObs.stageLabel;
    const feedback = (runObs.whyStuck || '从运行可观测面板重做').slice(0, 200);
    setStageObsAction('regenerate');
    rebuildAtRef.current = Date.now();
    setHitlStageId(null);
    setHitlOutputArtifact(null);
    setRunObs(null);
    {
      const stages = teamStages as StageLite[];
      const idx = stages.findIndex(
        (s) =>
          s.id === regenStageId
          || s.agent_id === regenStageId
          || s.output_artifact === regenStageId,
      );
      if (idx >= 0) {
        const s = stages[idx];
        setCurrentStageIdx(idx);
        setProgressState({
          stage: String(s.output_artifact || s.skill_name || s.id || regenStageId),
          status: 'running',
          current_step: 0,
        });
      }
    }
    setPhase('executing');
    const wasBudgetFuse = budgetFusedNow;
    try {
      const res = await projectApi.regenerateStage(project.project_id, regenStageId, feedback) as {
        status?: string; detail?: string; phase?: string;
        budget_auto_raised?: boolean; tokens_budget?: number;
        tokens_used?: number; tokens_budget_before?: number;
      };
      rebuildAtRef.current = Date.now();
      if ((res as { status?: string })?.status === 'error') {
        toastGateError({ message: (res as { detail?: string }).detail || '重做失败' }, '重做失败');
        return;
      }
      setPhase(res?.phase || 'executing');
      toastBudgetRaise(
        res,
        wasBudgetFuse
          ? `已提高预算并从「${regenLabel}」重做`
          : `已从「${regenLabel}」重做（下游将重跑）`,
      );
      onRefresh();
    } catch (e: any) {
      toastGateError(e, '重做失败');
    } finally {
      setStageObsAction(null);
    }
  };

  // ── L4: multi-module handlers ──
  const loadModules = async () => {
    if (!project?.project_id) return;
    try {
      const r = await projectApi.listModules(project.project_id) as any;
      setModules(r?.modules || []);
    } catch { /* ignore */ }
  };

  const handleCreateModules = async () => {
    if (!project?.project_id) return;
    const names = moduleNamesInput.split(/[,，\s]+/).map(s => s.trim()).filter(Boolean);
    if (!names.length) { toast.error('请输入模块名（逗号分隔）'); return; }
    setCreatingModules(true);
    try {
      const r = await projectApi.createModules(project.project_id,
        names.map(n => ({ module_id: n, description: n }))) as any;
      if (r?.status === 'ok') {
        toast.success(`已声明 ${r.total} 个模块`);
        setModuleNamesInput('');
        await loadModules();
      } else { toast.error(r?.detail || '声明模块失败'); }
    } catch (e: any) { toastGateError(e, '声明模块失败'); }
    setCreatingModules(false);
  };

  const handleModuleImport = async () => {
    if (!project?.project_id || !moduleFile) return;
    setModuleImporting(true);
    try {
      const fd = new FormData();
      fd.append('file', moduleFile);
      const r = await projectApi.importModuleRepo(project.project_id, selectedModule, fd) as any;
      if (r?.status === 'ok') {
        toast.success(`模块 ${r.module_id} 已导入 ${r.imported_files} 个文件`);
        setModuleFile(null);
        await loadModules();
      } else { toast.error(r?.detail || '导入失败'); }
    } catch (e: any) { toastGateError(e, '导入失败'); }
    setModuleImporting(false);
  };

  const handleCrossModuleImpact = async (moduleId: string) => {
    if (!project?.project_id) return;
    try {
      const r = await projectApi.crossModuleImpact(project.project_id, moduleId) as any;
      if (r?.status === 'ok') {
        setModuleImpact({ ...r, for_module: moduleId });
        toast.success(`影响闭包：${r.closure?.join(' → ') || moduleId}`);
      } else { toast.error(r?.detail || '影响分析失败'); }
    } catch (e: any) { toastGateError(e, '影响分析失败'); }
  };

  const handleOrchestrate = async (moduleId: string) => {
    if (!project?.project_id) return;
    if (!confirm(`按依赖顺序编排受影响模块（变更 ${moduleId} 的影响闭包）？`)) return;
    setOrchestrating(true);
    try {
      const r = await projectApi.moduleOrchestrate(project.project_id, [moduleId]) as any;
      if (r?.status === 'ok') {
        setOrchestrateResult(r);
        toast.success(`编排完成：${r.order?.join(' → ') || ''}`);
      } else { toast.error(r?.detail || '编排失败'); }
    } catch (e: any) { toastGateError(e, '编排失败'); }
    setOrchestrating(false);
  };

  // ── L4.5: migration handlers ──
  const loadMigrationHistory = async () => {
    if (!project?.project_id) return;
    try {
      const r = await projectApi.listMigrations(project.project_id) as any;
      setMigrationHistory(r || { migrations: [], pending: [] });
    } catch { /* ignore */ }
  };

  const handleMigrationPreview = async () => {
    if (!project?.project_id) return;
    setGeneratingMigration(true);
    try {
      const r = await projectApi.migrationPreview(project.project_id, selectedModule) as any;
      if (r?.status === 'ok') {
        setMigrationPreview(r);
        if (!r.has_changes) toast.success('无模型变更，不需要迁移');
        else if (r.destructive) toast.warning('⚠️ 存在破坏性变更，需显式确认');
        else toast.success('迁移预览已生成');
        await loadMigrationHistory();
      } else { toast.error(r?.detail || '生成迁移预览失败'); }
    } catch (e: any) { toastGateError(e, '生成迁移预览失败'); }
    setGeneratingMigration(false);
  };

  const handleApplyMigration = async () => {
    if (!project?.project_id || !migrationPreview?.migration) return;
    const mig = migrationPreview.migration;
    if (mig.destructive && !confirmDestructive) {
      toast.error('破坏性迁移需勾选"我了解数据影响"后确认应用');
      return;
    }
    setApplyingMigration(true);
    try {
      const r = await projectApi.applyMigrations(project.project_id, [mig.id], confirmDestructive) as any;
      if (r?.status === 'ok') {
        toast.success(`迁移已应用：${r.applied?.join(', ') || ''}`);
        setMigrationPreview(null);
        setConfirmDestructive(false);
        await loadMigrationHistory();
      } else { toast.error(r?.detail || '应用迁移失败'); }
    } catch (e: any) { toastGateError(e, '应用迁移失败'); }
    setApplyingMigration(false);
  };

  const handleRollbackMigration = async (id: string) => {
    if (!project?.project_id) return;
    if (!confirm(`应用 down 脚本回滚迁移 ${id}？`)) return;
    try {
      const r = await projectApi.rollbackMigration(project.project_id, id) as any;
      if (r?.status === 'ok') toast.success(`已回滚：${id}`);
      else toast.error(r?.detail || '回滚失败');
      await loadMigrationHistory();
    } catch (e: any) { toastGateError(e, '回滚失败'); }
  };

  // ── L5: release handlers ──
  const loadReleases = async () => {
    if (!project?.project_id) return;
    try {
      const r = await projectApi.listReleases(project.project_id) as any;
      setReleases(r || { releases: [], current: '' });
    } catch { /* ignore */ }
  };

  const handleCreateRelease = async () => {
    if (!project?.project_id) return;
    setCreatingRelease(true);
    try {
      const r = await projectApi.createRelease(project.project_id, selectedModule) as any;
      if (r?.status === 'ok') {
        toast.success(`发布 ${r.release?.version} 已创建（${r.release?.status}）`);
        if (r.estimated_hint) toast.warning('⚠️ 通过率为估算值，建议先跑真实测试再全量');
        await loadReleases();
      } else { toast.error(r?.detail || '创建发布失败'); }
    } catch (e: any) { toastGateError(e, '创建发布失败'); }
    setCreatingRelease(false);
  };

  const handleReleaseTransition = async (version: string, action: 'canary' | 'full' | 'rollback', canaryWeight?: number) => {
    if (!project?.project_id) return;
    if (action === 'rollback' && !confirm(`回滚发布 ${version}（切换 current 到历史版本）？`)) return;
    setTransitioningRelease(version);
    try {
      const r = await projectApi.releaseTransition(project.project_id, version, action, '', canaryWeight) as any;
      if (r?.status === 'ok') {
        toast.success(`发布 ${version} → ${action}`);
        await loadReleases();
      } else { toast.error(r?.detail || '状态切换失败'); }
    } catch (e: any) { toastGateError(e, '状态切换失败'); }
    setTransitioningRelease('');
  };

  const handleEditStage = (stageKey: string, currentRaw: any) => {
    const content = typeof currentRaw === 'string' ? currentRaw : JSON.stringify(currentRaw, null, 2);
    setEditingStage(stageKey);
    setEditContent(content);
  };

  const handleSaveStageEdit = async () => {
    if (!editingStage || !project.project_id) return;
    setSavingEdit(true);
    try {
      await projectApi.updateStageArtifact(project.project_id, editingStage, editContent);
      toast.success('已保存，可点击「从这里重做」');
      setEditingStage(null);
    } catch (e: any) { toastGateError(e, '保存失败'); }
    finally { setSavingEdit(false); }
  };

  const handleEditPrd = () => {
    setPrdEditText(JSON.stringify(confirmedPrd, null, 2));
    setShowPrdDetail(true);
  };

  const handleSavePrd = async () => {
    if (!project.project_id) return;
    try {
      const parsed = JSON.parse(prdEditText);
      setSavingPrd(true);
      await projectApi.updatePrd(project.project_id, parsed);
      setConfirmedPrd(parsed);
      setShowPrdDetail(false);
      toast.success('PRD 已保存，可点"重建"重新生成代码');
    } catch { toast('JSON 格式错误，请检查'); }
    finally { setSavingPrd(false); }
  };

  // ── Shared: refresh UI from a pipeline state snapshot (used by poll, approve, reject) ──
  const _refreshFromState = async (stateObj: any) => {
    const s = stateObj || {};
    const rawPhase = s.phase as string || 'executing';
    const p = normalizeFactoryListPhase(rawPhase, s);
    if (
      Date.now() - rebuildAtRef.current < 20000
      && (p === 'cancelled' || p === 'failed' || p === 'idle')
    ) {
      return;
    }
    setPhase(p);
    setProgressState(s._progress || null);
    setRunTokens(extractRunTokenObs(s));
    {
      const idxRaw = s._current_stage_idx;
      setCurrentStageIdx(
        typeof idxRaw === 'number' && idxRaw >= 0 ? idxRaw : -1,
      );
    }

    if (isHitlWaitPhase(p)) {
      if (isBudgetFusePause(s as Record<string, unknown>)) {
        setHitlStageId(null);
        setHitlOutputArtifact(null);
      } else {
        const hitlId = s._hitl_stage_id as string;
        const hitlArtifact = s._hitl_output_artifact as string;
        if (hitlId) setHitlStageId(hitlId);
        if (hitlArtifact) setHitlOutputArtifact(hitlArtifact);
        if (!hitlArtifact) {
          // 禁止取团队「最后一阶段」产物（常是 test_report）——应对准 HITL 阶段自身
          const byId = teamStages.find(
            (ts: any) =>
              ts.id === hitlId
              || ts.agent_id === hitlId
              || ts.skill_name === hitlId
              || ts.output_artifact === hitlId,
          ) as any;
          const art = byId?.output_artifact || byId?.skill_name;
          if (art && (byId as any)?.hitl) setHitlOutputArtifact(String(art));
        }
      }
    }
    // Don't clear HITL during executing — let it naturally transition via poll

    const _hitlArtifact = String(s._hitl_output_artifact || '').trim();
    const keys = stageOutputKeys(teamStages as StageLite[], _hitlArtifact);
    const outputs = collectStageOutputs(s, keys);
    {
      const prevw = (s as any)._hitl_prereview;
      if (isHitlWaitPhase(p) && prevw && typeof prevw === 'object') {
        setHitlPrereview(prevw);
      }
      const previewBucket = collectArtifactPrereviews(s, outputs);
      if (Object.keys(previewBucket).length > 0) setHitlPrereviews(previewBucket);
    }
    if (Object.keys(outputs).length > 0) {
      if (p === 'done' || p === 'failed') {
        setStageOutputs(prev => ({ ...prev, ...outputs }));
      } else if (isHitlWaitPhase(p) || p === 'executing') {
        const forceKeys = _hitlArtifact ? [_hitlArtifact] : [];
        if (isHitlWaitPhase(p) && _hitlArtifact && !outputs[_hitlArtifact] && outputs[Object.keys(outputs)[0]]) {
          setTimeout(async () => {
            try {
              const st2 = await projectApi.getState(project.project_id);
              const s2 = (st2 as any)?.state || {};
              const o2 = collectStageOutputs(s2, keys);
              if (o2[_hitlArtifact]) {
                const filtered = applyProgressiveOutputs(
                  o2, s2._current_stage_idx || 0, teamStages, forceKeys,
                );
                if (Object.keys(filtered).length > 0) setStageOutputs(filtered);
                const b2 = collectArtifactPrereviews(s2, o2);
                if (Object.keys(b2).length > 0) setHitlPrereviews(b2);
              }
            } catch {}
          }, 400);
        } else {
          const filtered = applyProgressiveOutputs(
            outputs, s._current_stage_idx || 0, teamStages, forceKeys,
          );
          if (Object.keys(filtered).length > 0) setStageOutputs(filtered);
        }
      } else {
        setStageOutputs(prev => ({ ...prev, ...outputs }));
      }
    } else if (p === 'executing') {
      // 为什么：新 run 尚无产物时必须清掉旧 stageOutputs，否则进度表仍显示上一轮已完成
      setStageOutputs({});
    }
  };

  // ── Transition to executing mode — optimistic, then correct via real state ──
  const _enterExecutingMode = async () => {
    setPhase('executing');
    setHitlStageId(null);
    setHitlOutputArtifact(null);

    try {
      const st = await projectApi.getState(project.project_id);
      const s = (st as any)?.state || {};
      setProgressState(s._progress || null);
      setRunTokens(extractRunTokenObs(s));
      {
        const idxRaw = s._current_stage_idx;
        setCurrentStageIdx(
          typeof idxRaw === 'number' && idxRaw >= 0 ? idxRaw : -1,
        );
      }

      const orderedKeys = teamStages.map((ts: any) => ts.output_artifact).filter(Boolean);
      const keys = orderedKeys.length > 0 ? orderedKeys : ['architecture', 'code', 'test_report'];
      const outputs = collectStageOutputs(s, keys);
      if (Object.keys(outputs).length > 0) {
        const filtered = applyProgressiveOutputs(outputs, s._current_stage_idx || 0, keys);
        if (Object.keys(filtered).length > 0) setStageOutputs(filtered);
      }

      const backendPhase = normalizeFactoryListPhase(s.phase as string, s);
      if (isHitlWaitPhase(backendPhase)) {
        setPhase(backendPhase);
        if (s._hitl_stage_id) setHitlStageId(s._hitl_stage_id as string);
        if (s._hitl_output_artifact) setHitlOutputArtifact(s._hitl_output_artifact as string);
      } else if (backendPhase === 'done' || backendPhase === 'failed' || backendPhase === 'incomplete') {
        setPhase(backendPhase);
        onRefresh();
      }
    } catch { /* keep 'executing' — poll will fix */ }
  };

  const handleApprove = async () => {
    if (!project.project_id || starting || hitlActionInFlightRef.current) return;
    hitlActionInFlightRef.current = true;
    rebuildAtRef.current = Date.now();
    // Optimistic: progress bar appears immediately
    setPhase('executing');
    setHitlStageId(null);
    setHitlOutputArtifact(null);
    setStarting(true);
    let keepHitlGuard = false;
    try {
      const resp = await projectApi.approve(project.project_id) as any;
      if (resp && resp.status === 'error') {
        toast.error(String(resp.detail || '审批失败'));
        const st = await projectApi.getState(project.project_id);
        await _refreshFromState((st as any)?.state);
        return;
      }
      keepHitlGuard = true;
      const st = await projectApi.getState(project.project_id);
      const s = (st as any)?.state || {};
      const stillHitl = isHitlWaitPhase(normalizeFactoryListPhase(s.phase as string, s));
      if (stillHitl) {
        // 为什么：引擎唤醒有延迟；保持 executing，交给 poll，勿立刻打回待审卡
        toast.success('已审批，正在继续执行');
        return;
      }
      const normDone = normalizeFactoryListPhase(s.phase as string, s) === 'done'
        || normalizeFactoryListPhase(resp?.phase, s) === 'done';
      if (normDone) {
        toast.success('已审批完成，可以部署');
        await _refreshFromState(s);
        onRefresh();
      } else {
        toast.success('已审批，正在继续执行');
        await _refreshFromState(s);
      }
    } catch (e: any) {
      toastGateError(e, '审批失败');
      const st = await projectApi.getState(project.project_id);
      await _refreshFromState((st as any)?.state);
    }
    finally {
      setStarting(false);
      if (keepHitlGuard) {
        window.setTimeout(() => { hitlActionInFlightRef.current = false; }, 10000);
      } else {
        hitlActionInFlightRef.current = false;
      }
    }
  };

  const handleReject = async () => {
    // Non-blocking: open custom modal instead of window.prompt (which freezes the
    // UI and inflates the click-handler duration reported by DevTools).
    if (!project.project_id) return;
    setRejectFeedback('');
    setShowRejectModal(true);
  };

  const doReject = async (feedbackOverride?: string) => {
    if (!project.project_id || rejecting) return;
    const feedback = (feedbackOverride ?? rejectFeedback).trim();
    setShowRejectModal(false);
    hitlActionInFlightRef.current = true;
    rebuildAtRef.current = Date.now();
    // Clear only rejected stage + downstream
    const _rejectedArtifact = hitlOutputArtifact;
    const _keys = teamStages.map((ts: any) => ts.output_artifact).filter(Boolean);
    const _rejIdx = _rejectedArtifact ? _keys.indexOf(_rejectedArtifact) : -1;
    if (_rejIdx >= 0) {
      setStageOutputs(prev => {
        if (!prev) return null;
        const next: Record<string, any> = {};
        for (const k of _keys.slice(0, _rejIdx)) {
          if (prev[k]) next[k] = prev[k];
        }
        return next;
      });
    } else {
      setStageOutputs(null);
    }
    // Optimistic: progress bar appears immediately
    setPhase('executing');
    setHitlStageId(null);
    setHitlOutputArtifact(null);
    setHitlPrereview(null);
    setRejecting(true);
    let keepHitlGuard = false;
    try {
      await projectApi.reject(project.project_id, feedback);
      keepHitlGuard = true;
      toast.success('已驳回，将重新生成');
      const st = await projectApi.getState(project.project_id);
      const s = (st as any)?.state || {};
      if (!isHitlWaitPhase(normalizeFactoryListPhase(s.phase as string, s))) {
        await _refreshFromState(s);
      }
    } catch (e: any) {
      toastGateError(e, '驳回失败');
      const st = await projectApi.getState(project.project_id);
      await _refreshFromState((st as any)?.state);
    }
    finally {
      setRejecting(false);
      if (keepHitlGuard) {
        window.setTimeout(() => { hitlActionInFlightRef.current = false; }, 10000);
      } else {
        hitlActionInFlightRef.current = false;
      }
    }
  };

  return (
    <motion.div initial={{ opacity: 0, x: 50 }} animate={{ opacity: 1, x: 0 }} className="fixed inset-y-0 right-0 w-full max-w-2xl bg-dark-card border-l border-dark-border shadow-2xl z-50 flex flex-col overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-dark-border">
        <div>
          <h2 className="text-lg font-bold text-gray-100">{project.name}</h2>
          <p className="text-xs text-gray-500">{project.description}</p>
        </div>
        <Button variant="ghost" onClick={onClose}>✕</Button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Progress */}
        {phase === 'incomplete' ? (
          <div className="p-3 rounded bg-amber-500/10 border border-amber-500/30 text-sm text-amber-200 space-y-2">
            <div className="font-medium text-amber-300">流水线未跑完（非失败）— 仅有部分阶段产物</div>
            {/* 操作钮只放「跑到哪 / 为何卡」，避免顶部/底部重复 */}
            {String((lastPipelineStateRef.current as any)?.error || runObs?.whyStuck || '').trim() ? (
              <div className="text-xs text-amber-100/90 leading-relaxed break-words">
                <span className="text-amber-400/80">原因：</span>
                {String((lastPipelineStateRef.current as any)?.error || runObs?.whyStuck || '').trim()}
              </div>
            ) : null}
            <div className="text-[10px] text-amber-400/70">接下来怎么做 → 下方「跑到哪 / 为何卡」</div>
            {teamStages.length > 0 ? (
              <TeamStageProgressList
                stages={teamStages as StageLite[]}
                stageOutputs={stageOutputs}
                runTokens={runTokens}
                focusIdx={
                  currentStageIdx >= 0 ? currentStageIdx : Math.max(0, teamStages.length - 1)
                }
                archiveMode
              />
            ) : null}
          </div>
        ) : phase === 'done' ? (
          <div className="space-y-2">
            {/* L2: regenerated warnings — no diff view in L2, must surface for manual review (§3.9) */}
            {regeneratedWarnings.length > 0 && (
              <div className="p-3 rounded bg-amber-500/10 border border-amber-500/40 text-xs space-y-1">
                <div className="text-amber-300 font-semibold">⚠️ 以下文件已被整体重写（非合并）— 请人工 Review Diff</div>
                {regeneratedWarnings.map((w, i) => (
                  <div key={i} className="text-amber-200/90 font-mono text-[10px]">{w}</div>
                ))}
              </div>
            )}
            <div className="p-3 rounded bg-green-500/10 border border-green-500/30 text-sm text-green-300 space-y-3">
              <div>
                ✅ 构建完成
                {mergeStrategy === 'incremental_merge' && (
                  <Button variant="secondary" size="sm" className="ml-3"
                    onClick={handleGenerateMergePreview} loading={buildingPreview}>
                    🔀 生成合并预览（L3 增量审批）
                  </Button>
                )}
                {agentMode && (
                  <a href={`/app/apps/${project.project_id}`} target="_blank" rel="noreferrer" className="ml-3 text-primary underline text-xs flex items-center gap-1 inline-flex">
                    <ExternalLink className="w-3 h-3" /> 使用应用
                  </a>
                )}
                {!agentMode && !deployUrl && (
                  <Button variant="primary" size="sm" className="ml-3" onClick={handleDeploy} loading={deploying}>部署到 App</Button>
                )}
                {deployUrl && (
                  <a href={deployUrl} target="_blank" rel="noreferrer" className="ml-3 text-primary underline text-xs flex items-center gap-1 inline-flex">
                    <ExternalLink className="w-3 h-3" /> 打开应用
                  </a>
                )}
                {!agentMode && (
                  <Button variant="ghost" size="sm" className="ml-2" onClick={handleRollbackPrd}>
                    重新编辑需求
                  </Button>
                )}
                <p className="mt-2 text-[10px] text-gray-500">
                  部署=业务壳；厂外 Agent 请进项目详情导出 Pi（默认 Pi-only，企业开混合回连）。
                </p>
              </div>
              {/* 为什么：跑完后原先只留可观测摘要，阶段进度表（含 token/模型）会消失 */}
              {teamStages.length > 0 ? (
                <TeamStageProgressList
                  stages={teamStages as StageLite[]}
                  stageOutputs={stageOutputs}
                  runTokens={runTokens}
                  focusIdx={teamStages.length}
                  archiveMode
                />
              ) : null}
            </div>
            {/* Health Report Card — auto-loads when pipeline done */}
            {healthReport ? (
              <div className="p-3 rounded bg-blue-500/5 border border-blue-500/30 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-blue-300 font-medium">Pipeline 健康报告</span>
                  <span className="text-lg font-bold text-blue-200">{healthReport.overall_score || '?'}/100</span>
                </div>
                {healthReport.dimensions?.map((d: any) => (
                  <div key={d.name} className="flex items-center gap-2">
                    <span className="w-24 text-gray-400 truncate">{d.display_name || d.name}</span>
                    <div className="flex-1 h-1.5 bg-gray-700 rounded-full overflow-hidden">
                      <div className="h-full bg-blue-500 rounded-full" style={{ width: `${Math.min(100, d.score / d.max_score * 100)}%` }} />
                    </div>
                    <span className="w-8 text-right text-gray-300">{d.score}</span>
                  </div>
                ))}
              </div>
            ) : (
              <button
                className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1"
                onClick={async () => {
                  setLoadingHealth(true);
                  try {
                    const r = await projectApi.getHealthReport(project.project_id);
                    setHealthReport(r as any);
                  } catch (e) {
                    toastGateError(e, '健康报告加载失败');
                  }
                  setLoadingHealth(false);
                }}
              >
                {loadingHealth ? <Loader2 className="w-3 h-3 animate-spin" /> : <BarChart3 className="w-3 h-3" />}
                查看健康报告
              </button>
            )}
          </div>
        ) : phase === 'executing' ? (
          <div className="p-3 rounded bg-blue-500/10 border border-blue-500/30 text-sm space-y-3">
            {(() => {
              const exec = resolveExecutingStage(
                teamStages as StageLite[],
                progressState,
                currentStageIdx,
              );
              const headline = formatExecutingHeadline(
                teamStages as StageLite[],
                progressState,
                currentStageIdx,
                elapsed,
              );
              // Strip trailing "... Ns" from headline for the title row (elapsed shown below)
              const titleText = exec.label
                ? `${exec.label} 执行中...`
                : 'Pipeline 执行中...';
              return (
            <>
            <div className="flex items-center gap-2 text-blue-300 flex-wrap">
              <Loader2 className="w-4 h-4 animate-spin" /> {titleText}
              {/* 为什么：挂死在 executing 时原先无重建入口（仅 paused/failed 才有），用户只能干等 */}
              <Button
                variant="secondary"
                size="sm"
                className="ml-auto"
                loading={starting}
                onClick={async () => {
                  if (
                    !confirm(
                      elapsed >= 600
                        ? `已运行约 ${Math.round(elapsed / 60)} 分钟仍未结束。${FORCE_REBUILD_FROM_START_LABEL}会打断当前进度并重开流水线，确定？`
                        : `当前仍在执行中。${FORCE_REBUILD_FROM_START_LABEL}会打断当前进度并重开流水线，确定？`,
                    )
                  ) {
                    return;
                  }
                  await handleStart();
                }}
                title={`执行卡住时${FORCE_REBUILD_FROM_START_LABEL}（本页无单独「终止」钮）`}
              >
                <RefreshCw className="w-3 h-3 mr-1" />
                {elapsed >= 600 ? `卡住了？${FORCE_REBUILD_FROM_START_LABEL}` : FORCE_REBUILD_FROM_START_LABEL}
              </Button>
            </div>
            {/* Pipeline progress with stages */}
            {teamStages.length > 0 ? (
              <TeamStageProgressList
                stages={teamStages as StageLite[]}
                stageOutputs={stageOutputs}
                runTokens={runTokens}
                focusIdx={exec.index >= 0 ? exec.index : currentStageIdx}
              />
            ) : (
              <div className="h-1.5 bg-gray-700 rounded-full overflow-hidden">
                <div className="h-full bg-blue-500 rounded-full animate-pulse" style={{ width: '60%' }} />
              </div>
            )}
            {/* Sub-step progress indicator — always show stage label while executing */}
            <div className="text-[10px] text-blue-400 mt-1 flex items-center gap-1">
              <Loader2 className="w-3 h-3 animate-spin" />
              {headline}
            </div>
            </>
              );
            })()}
            {progressState?.status === 'timeout' && (
              <div className="text-[10px] text-amber-400 mt-1 flex items-center gap-1">
                ⚠️ 测试执行超时（{progressState.elapsed_sec}s）— 流水线将继续
              </div>
            )}
            {progressState?.status === 'error' && (
              <div className="text-[10px] text-red-400 mt-1 flex items-center gap-1">
                ❌ 执行失败: {(progressState.error || '').slice(0, 60)}
              </div>
            )}
            {progressState?.status === 'completed' && (
              <div className="text-[10px] text-green-400 mt-1 flex items-center gap-1">
                ✅ 完成 ({progressState.elapsed_sec}s)
              </div>
            )}
          </div>
        ) : isHitlWaitPhase(phase) && (
          isBudgetFusePause(lastPipelineStateRef.current as Record<string, unknown>)
          || (
            !hitlOutputArtifact
            && !hitlStageId
            && !!runTokens
            && runTokens.budget > 0
            && runTokens.used >= runTokens.budget
          )
        ) ? (
          <div className="p-3 rounded bg-amber-500/10 border border-amber-500/30 text-sm text-amber-200 space-y-2">
            <div className="font-medium text-amber-300 flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5" />
              Token 预算熔断（不是人审）
            </div>
            <div className="text-xs text-amber-100/90 leading-relaxed">
              本 run 已用 {formatRunTokenLine(runTokens, teamStages as StageLite[])}。已超过预算上限，流水线在「
              {(teamStages[currentStageIdx] as any)?.agent_name
                || (teamStages[currentStageIdx] as any)?.skill_name
                || '当前阶段'}
              」暂停。点「审批通过」无效。请到下方「跑到哪」点「提高预算并继续」（会自动抬高上限再接着跑）。
            </div>
            {teamStages.length > 0 ? (
              <TeamStageProgressList
                stages={teamStages as StageLite[]}
                stageOutputs={stageOutputs}
                runTokens={runTokens}
                focusIdx={currentStageIdx >= 0 ? currentStageIdx : 0}
                archiveMode
              />
            ) : null}
          </div>
        ) : isHitlWaitPhase(phase) ? (
          (() => {
            const hitlFocus = resolveHitlFocusIdx(teamStages as StageLite[], {
              hitlOutputArtifact,
              hitlStageId,
              currentStageIdx,
            });
            const hitlStage = hitlFocus >= 0 ? teamStages[hitlFocus] : null;
            const hitlLabel =
              hitlStage?.agent_name
              || hitlStage?.agent_id
              || runObs?.stageLabel
              || '当前阶段';
            // 为什么：正文与审批只留「阶段产出」，上方仅提示+进度，避免两套待审面
            return (
          <div className="space-y-2 p-3 rounded bg-amber-500/5 border border-amber-500/20">
            <div className="text-[11px] text-amber-400 flex items-center gap-1.5 flex-wrap">
              <Clock className="w-3 h-3" /> {formatHitlBannerHint(hitlLabel)}
              <span className="text-gray-500">· 正文与审批在下方「阶段产出」</span>
            </div>
            {teamStages.length > 0 ? (
              <TeamStageProgressList
                stages={teamStages as StageLite[]}
                stageOutputs={stageOutputs}
                runTokens={runTokens}
                focusIdx={hitlFocus}
                hitlMode
              />
            ) : null}
          </div>
            );
          })()
        ) : isStoppedPhase(phase) ? (
          <div className="p-3 rounded bg-red-500/10 border border-red-500/30 text-sm text-red-300 space-y-3">
            <div className="flex items-center gap-2">
              <XCircle className="w-4 h-4 flex-shrink-0" />
              {phase === 'cancelled'
                ? `已取消 — 可到下方「跑到哪」${REBUILD_FROM_START_LABEL}`
                : '构建失败 — 见下方「跑到哪 / 为何卡」'}
            </div>
            {teamStages.length > 0 ? (
              <TeamStageProgressList
                stages={teamStages as StageLite[]}
                stageOutputs={stageOutputs}
                runTokens={runTokens}
                focusIdx={
                  currentStageIdx >= 0 ? currentStageIdx : Math.max(0, teamStages.length - 1)
                }
                archiveMode
                focusStatus={phase === 'cancelled' ? '已取消' : '失败'}
              />
            ) : null}
          </div>
        ) : null}

        {/* Run observability: 跑到哪 / 为何卡（handoff.next + promotion how_to_fix） */}
        {(isStoppedPhase(phase) || isHitlWaitPhase(phase) || phase === 'incomplete' || (phase === 'done' && runObs)) && (
          <div className="p-3 rounded border border-violet-500/30 bg-violet-500/5 text-xs space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-violet-200 font-medium flex items-center gap-1.5">
                <BarChart3 className="w-3.5 h-3.5" /> 跑到哪 / 为何卡
              </span>
              <button
                type="button"
                className="text-violet-400 hover:text-violet-200 flex items-center gap-1"
                onClick={() => void refreshRunObs()}
                disabled={runObsLoading}
              >
                {runObsLoading ? <Loader2 className="w-3 h-3 animate-spin" /> : <RefreshCw className="w-3 h-3" />}
                刷新
              </button>
            </div>
            {runObsLoading && !runObs ? (
              <div className="text-violet-400/80 flex items-center gap-1">
                <Loader2 className="w-3 h-3 animate-spin" /> 加载晋升门与交接…
              </div>
            ) : runObs ? (
              <>
                <div className="text-gray-200">
                  <span className="text-gray-500">当前阶段：</span>
                  {runObs.stageLabel}
                  {runObs.stageId ? (
                    <span className="text-gray-600 font-mono ml-1">({runObs.stageId})</span>
                  ) : null}
                </div>
                <div className="text-amber-200/90 leading-relaxed">
                  <span className="text-gray-500">为何卡 / 下一步：</span>
                  {runObs.whyStuck}
                </div>
                <div className="text-gray-400">{runObs.hopLine}</div>
                {/* 进度表已在上方展示 token；此处不再复述本 run / 分阶段用量 */}
                {/* CTA 唯一决策：resolveRunObsActions — 主钮一个，对立/重建进「其他」 */}
                <div className="space-y-2 pt-1">
                  {(() => {
                    const plan = resolveRunObsActions({
                      phase,
                      runObs,
                      primaryOwner,
                      budgetFused: budgetFusedNow,
                    });
                    const rebuildBtn = (opts: { primary: boolean; ghost?: boolean }) => (
                      <Button
                        variant={opts.ghost ? 'ghost' : (opts.primary ? 'primary' : 'secondary')}
                        size="sm"
                        loading={starting}
                        onClick={() => {
                          if (!confirm('将从第一步重新构建（含产品经理），已有阶段产物可能被覆盖。确定？')) return;
                          void handleStart();
                        }}
                        title="从第一步重新跑完整条流水线"
                      >
                        <RefreshCw className="w-3 h-3 mr-1" /> {REBUILD_FROM_START_LABEL}
                      </Button>
                    );
                    if (plan.mode === 'hitl') {
                      return (
                        <>
                          <div className="text-[11px] text-amber-100/95 leading-relaxed rounded border border-amber-500/30 bg-amber-500/10 px-2 py-1.5">
                            请只在下方「⏳ 待审」卡点
                            <span className="text-green-300 font-medium"> ✅ 审批通过 </span>
                            放行（或确有问题时
                            <span className="text-red-300 font-medium"> ❌ 驳回重做 </span>
                            ）。不要点「从这里继续」——会再次停在同一阶段。
                          </div>
                          {plan.rebuildInOther ? (
                            <details className="text-[10px] text-gray-500">
                              <summary className="cursor-pointer hover:text-gray-300 select-none">
                                其他选项（一般不用）
                              </summary>
                              <div className="flex flex-wrap gap-2 pt-2">
                                {rebuildBtn({ primary: false, ghost: true })}
                              </div>
                            </details>
                          ) : null}
                        </>
                      );
                    }
                    if (plan.mode === 'report_redirect') {
                      return (
                        <div className="flex flex-wrap gap-2 items-center">
                          <span className="text-[10px] text-violet-300/80">
                            测真已出结论：请用下方「测试报告」主按钮；此处可从头重建。
                          </span>
                          {rebuildBtn({ primary: false })}
                        </div>
                      );
                    }
                    return (
                      <>
                        {runObs.contractDefect ? (
                          <div className="text-[11px] text-amber-100/95 leading-relaxed rounded border border-amber-500/30 bg-amber-500/10 px-2 py-1.5 mb-2">
                            生成契约未过（BOM↔产物不一致等）。这是该阶段 Agent 交付缺陷，不是 L0/L1 预审意见；
                            正常路径应在生成时一次交对齐。请查看下方卡住原因；需要整条重跑时用「{REBUILD_FROM_START_LABEL}」。
                            人审通过后的「同意预审并驳回」才是按 L0/L1 重做。
                          </div>
                        ) : null}
                        <div className="flex flex-wrap gap-2">
                          {plan.primary === 'resume' ? (
                            <Button
                              variant="primary"
                              size="sm"
                              loading={stageObsAction === 'resume'}
                              disabled={stageObsAction === 'regenerate'}
                              onClick={handleResumeObs}
                              title={
                                budgetFusedNow
                                  ? '会先自动抬高 Token 上限，再从卡住处接着跑'
                                  : '保留已有产物，从卡住处接着跑'
                              }
                            >
                              <Play className="w-3 h-3 mr-1" />
                              {budgetFusedNow
                                ? '提高预算并继续'
                                : `从「${runObs.stageLabel}」继续`}
                            </Button>
                          ) : null}
                          {plan.primary === 'regenerate' ? (
                            <Button
                              variant="primary"
                              size="sm"
                              loading={stageObsAction === 'regenerate'}
                              disabled={stageObsAction === 'resume'}
                              onClick={handleRegenerateObs}
                              title={
                                budgetFusedNow
                                  ? '也会先抬预算，再清本阶段产物重跑下游'
                                  : '清掉本阶段产物并重跑本阶段及下游'
                              }
                            >
                              <RefreshCw className="w-3 h-3 mr-1" />
                              {budgetFusedNow
                                ? `提高预算并从「${runObs.stageLabel}」重做`
                                : `从「${runObs.stageLabel}」重做`}
                            </Button>
                          ) : null}
                          {plan.primary === 'rebuild' ? rebuildBtn({ primary: true }) : null}
                        </div>
                        {(plan.altResume || plan.altRegenerate || plan.rebuildInOther) ? (
                          <details className="text-[10px] text-gray-500">
                            <summary className="cursor-pointer hover:text-gray-300 select-none">
                              其他选项（一般不用）
                            </summary>
                            <div className="flex flex-wrap gap-2 pt-2">
                              {plan.altRegenerate && runObs.stageId ? (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  loading={stageObsAction === 'regenerate'}
                                  disabled={stageObsAction === 'resume'}
                                  onClick={handleRegenerateObs}
                                  title="清掉本阶段产物并重跑本阶段及下游"
                                >
                                  <RefreshCw className="w-3 h-3 mr-1" />
                                  清产物并从「{runObs.stageLabel}」重做
                                </Button>
                              ) : null}
                              {plan.altResume && runObs.stageId ? (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  loading={stageObsAction === 'resume'}
                                  disabled={stageObsAction === 'regenerate'}
                                  onClick={handleResumeObs}
                                  title="保留已有产物，从卡住处接着跑"
                                >
                                  <Play className="w-3 h-3 mr-1" />
                                  改为继续（保留产物）
                                </Button>
                              ) : null}
                              {plan.rebuildInOther ? rebuildBtn({ primary: false, ghost: true }) : null}
                            </div>
                          </details>
                        ) : null}
                      </>
                    );
                  })()}
                </div>
              </>
            ) : (
              <div className="space-y-2">
                <div className="text-gray-500">暂无快照（点刷新重试）</div>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={starting}
                  onClick={() => {
                    if (!confirm('将从第一步重新构建，已有阶段产物可能被覆盖。确定？')) return;
                    void handleStart();
                  }}
                >
                  <RefreshCw className="w-3 h-3 mr-1" /> {REBUILD_FROM_START_LABEL}
                </Button>
              </div>
            )}
          </div>
        )}

        {/* Oversight: deterministic stage Mermaid (tool_result; copyable source) */}
        {(phase === 'done' || isStoppedPhase(phase)) && (
          <div className="p-3 rounded bg-slate-500/5 border border-slate-500/30 text-xs space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-300 font-medium">运行结构图（确定性）</span>
              <button
                type="button"
                className="text-slate-400 hover:text-slate-200"
                onClick={async () => {
                  if (!structureDiagram?.mermaid) {
                    try {
                      const r = await projectApi.getStructureDiagram(project.project_id);
                      const d = (r as any)?.structure_diagram || r;
                      if (d?.mermaid) setStructureDiagram(d);
                    } catch (e) {
                      toastGateError(e, '结构图加载失败');
                      return;
                    }
                  }
                  setShowStructureDiagram(v => !v);
                }}
              >
                {showStructureDiagram ? '收起' : '查看 Mermaid'}
              </button>
            </div>
            {structureDiagram?.source_type && (
              <div className="text-[10px] text-slate-500">
                source_type={structureDiagram.source_type}
                {structureDiagram.confidence != null ? ` · confidence=${structureDiagram.confidence}` : ''}
              </div>
            )}
            {showStructureDiagram && structureDiagram?.mermaid && (
              <pre className="text-[10px] text-slate-200 font-mono whitespace-pre-wrap break-all max-h-64 overflow-y-auto bg-black/30 p-2 rounded">
                {structureDiagram.mermaid}
              </pre>
            )}
          </div>
        )}

        {/* Oversight P1: discardable evidence page (sandbox iframe; TTL; no coding/deploy) */}
        {(phase === 'done' || isStoppedPhase(phase)) && (
          <div className="p-3 rounded bg-slate-500/5 border border-slate-500/30 text-xs space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-300 font-medium flex items-center gap-2">
                交互证据页（可丢弃）
                {evidenceVerified ? (
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                    verified
                  </span>
                ) : (
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-500/20 text-slate-400 border border-slate-500/40">
                    unverified
                  </span>
                )}
              </span>
              <button
                type="button"
                className="text-slate-400 hover:text-slate-200"
                onClick={async () => {
                  if (!evidencePage?.html) {
                    try {
                      const r = await projectApi.getEvidencePage(project.project_id);
                      const d = (r as any)?.evidence_page || r;
                      if (d?.html) setEvidencePage(d);
                      const m = (r as any)?.evidence_metrics;
                      if (m?.counts && typeof m.counts === 'object') {
                        setEvidenceMetrics(m.counts as Record<string, number>);
                      }
                      if (m?.verified === true) setEvidenceVerified(true);
                    } catch (e) {
                      toastGateError(e, '证据页加载失败');
                      return;
                    }
                  }
                  setShowEvidencePage(v => !v);
                }}
              >
                {showEvidencePage ? '收起' : '打开沙箱预览'}
              </button>
            </div>
            <div className="text-[10px] text-slate-500">
              template+JSON · iframe sandbox · TTL
              {evidencePage?.expires_at ? ` · expires ${evidencePage.expires_at}` : ''}
              {evidencePage?.expired ? ' · EXPIRED' : ''}
              {evidencePage?.source_type ? ` · source_type=${evidencePage.source_type}` : ''}
            </div>
            {Object.keys(evidenceMetrics).length > 0 && (
              <div className="text-[10px] text-slate-400">
                metrics:{' '}
                {Object.entries(evidenceMetrics)
                  .map(([k, v]) => `${k}=${v}`)
                  .join(' · ')}
              </div>
            )}
            {showEvidencePage && evidencePage?.html && (
              <iframe
                title="oversight-evidence-sandbox"
                srcDoc={evidencePage.html}
                sandbox="allow-scripts"
                referrerPolicy="no-referrer"
                className="w-full h-80 rounded border border-slate-600/50 bg-slate-950"
              />
            )}
          </div>
        )}

        {/* PRD summary — 与阶段产出一致：默认只留摘要行；白话看全屏，改内容再进编辑 */}
        {confirmedPrd && (
          <div className="p-3 rounded border border-green-500/30 bg-green-500/5 text-xs space-y-2">
            <div className="flex items-center gap-2">
              <CheckCircle className="w-3.5 h-3.5 text-green-400" />
              <span className="text-green-300 font-semibold">PRD 已确认</span>
              <span className="ml-auto text-gray-500 text-[10px]">{new Date().toLocaleDateString()}</span>
            </div>
            <p className="text-gray-200 font-medium">{confirmedPrd.title as string || 'Untitled'}</p>
            <p className="text-gray-400">
              {((confirmedPrd.functional_requirements as any[])?.length || 0)} FR
              {' · '}
              {((confirmedPrd.user_stories as any[])?.length || 0)} US
            </p>
            <div className="flex gap-1.5 flex-wrap">
              <button
                type="button"
                onClick={() => {
                  // 为什么：全屏必须用 confirmedPrd 结构化对象，走 DataDocument 白话；勿优先丢 raw JSON 串
                  setFullscreenTitle('PRD: ' + (confirmedPrd?.title as string || ''));
                  setFullscreenContent(JSON.stringify(confirmedPrd || {}, null, 2));
                }}
                className="text-[10px] px-2 py-1 rounded bg-dark-hover text-gray-300 hover:text-white transition-colors"
              >
                🔍 全屏
              </button>
              {!showPrdDetail ? (
                <button
                  type="button"
                  onClick={handleEditPrd}
                  className="text-[10px] px-2 py-1 rounded bg-dark-hover text-gray-300 hover:text-white transition-colors"
                >
                  ✏️ 编辑
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowPrdDetail(false)}
                  className="text-[10px] px-2 py-1 rounded bg-dark-hover text-gray-400 hover:text-gray-300 transition-colors"
                >
                  收起
                </button>
              )}
            </div>
            {showPrdDetail && (
              <div className="space-y-2 pt-2 border-t border-dark-border">
                <div className="text-[10px] text-gray-500">
                  编辑为 JSON（保存后生效）；日常阅读请用「🔍 全屏」白话视图
                </div>
                <textarea
                  value={prdEditText}
                  onChange={e => setPrdEditText(e.target.value)}
                  className="w-full min-h-[300px] bg-dark-hover border border-dark-border rounded p-2 text-xs text-gray-200 font-mono resize-y focus:outline-none focus:border-primary"
                />
                <div className="flex gap-2">
                  <Button variant="primary" size="sm" onClick={handleSavePrd} loading={savingPrd}>保存 PRD</Button>
                  <Button variant="ghost" size="sm" onClick={() => setShowPrdDetail(false)}>取消</Button>
                  <span className="ml-auto text-[10px] text-gray-500">保存后点「重建」重新生成代码</span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Team stages */}
        {teamStages.length > 0 && (
          <div className="space-y-1">
            <div className="flex items-baseline gap-2 flex-wrap">
              <h3 className="text-xs font-semibold text-gray-400 uppercase">团队配置</h3>
              {(project.team_name || '').trim() ? (
                <span className="text-sm font-medium text-gray-200" title={project.team_id || undefined}>
                  {(project.team_name || '').trim()}
                </span>
              ) : (
                <span className="text-[10px] text-gray-500">未命名团队</span>
              )}
            </div>
            {recommendedMode && (
              <div className="space-y-0.5">
                <div className="flex items-center gap-1.5 text-[10px]">
                  <span className={`px-1.5 py-0.5 rounded ${recommendedMode === 'agent' ? 'bg-purple-500/20 text-purple-300' : 'bg-blue-500/20 text-blue-300'}`}>
                    {recommendedMode === 'agent' ? '🤖 Agent 应用模式' : '💻 代码应用模式'}
                  </span>
                  {recommendedReason && <span className="text-gray-500 truncate max-w-[300px]">{recommendedReason.slice(0, 80)}</span>}
                </div>
                {recommendedMode !== 'agent' && (
                  <p className="text-[10px] text-gray-500">
                    无循环/分支时优先代码路径，勿为「像 Agent」硬堆编排；Agent 模式亦只选画像，装配走 OS Envelope
                  </p>
                )}
                {recommendedMode === 'agent' && (
                  <p className="text-[10px] text-gray-500">
                    生成物跑 ReActLoop → OS Envelope；禁自拼 Memory/Assembler，对话向传 session_id
                  </p>
                )}
              </div>
            )}
            <div className="flex items-center gap-1 text-xs">
              {teamStages.map((s, i) => (
                <React.Fragment key={s.id || i}>
                  <span className="px-2 py-1 rounded bg-dark-hover text-gray-300">{s.agent_name || s.agent_id}</span>
                  {i < teamStages.length - 1 && <span className="text-gray-600">→</span>}
                </React.Fragment>
              ))}
            </div>
          </div>
        )}

        {/* 本应用资产：BOM ∪ 落盘（Agent/Skill/Tool/MCP/Team=Workflow） */}
        <div className="p-3 rounded border border-dark-border bg-dark-card/40 text-xs space-y-2">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-gray-300 font-semibold">应用资产</span>
            {assetInv?.app_name ? (
              <span className="text-[10px] text-gray-500">{assetInv.app_name}</span>
            ) : null}
            {assetInv?.counts ? (
              <span className="text-[10px] text-gray-500">
                {[
                  assetInv.counts.agent ? `Agent ${assetInv.counts.agent}` : '',
                  assetInv.counts.skill ? `Skill ${assetInv.counts.skill}` : '',
                  assetInv.counts.tool ? `Tool ${assetInv.counts.tool}` : '',
                  assetInv.counts.mcp ? `MCP ${assetInv.counts.mcp}` : '',
                  assetInv.counts.team ? `Workflow ${assetInv.counts.team}` : '',
                ].filter(Boolean).join(' · ') || '暂无'}
              </span>
            ) : null}
            <Button variant="ghost" size="sm" className="ml-auto"
              onClick={() => setShowAssetInv((v) => !v)}>
              {showAssetInv ? '收起' : '展开'}
            </Button>
            <Button variant="ghost" size="sm" loading={assetInvLoading}
              onClick={() => {
                if (!project.project_id) return;
                setAssetInvLoading(true);
                projectApi.assetInventory(project.project_id).then((res) => setAssetInv(res || null))
                  .catch(() => setAssetInv(null))
                  .finally(() => setAssetInvLoading(false));
              }}>
              刷新
            </Button>
          </div>
          {showAssetInv && (
            <div className="space-y-2 pt-1 border-t border-dark-border">
              <p className="text-[10px] text-gray-500">
                状态一眼读：新建·已落盘 / 新建·未落盘 / 复用 / 仅落盘（目录有、BOM 未开单）。Team=Workflow。
              </p>
              {(assetInv?.disk_only_count || 0) > 0 && (
                <div className={`rounded border px-2 py-1.5 text-[11px] space-y-1 ${
                  assetInv?.deploy_blocked
                    ? 'border-red-500/40 bg-red-500/10 text-red-200'
                    : 'border-amber-500/40 bg-amber-500/10 text-amber-200'
                }`}>
                  <div>
                    {assetInv?.deploy_blocked ? '交付阻断：' : '告警：'}
                    有 {assetInv?.disk_only_count} 项「仅落盘」（BOM 未开单）
                    {assetInv?.asset_ssot_mode ? ` · SSOT=${assetInv.asset_ssot_mode}` : ''}
                  </div>
                  <div className="text-[10px] opacity-80 truncate">
                    {(assetInv?.disk_only || []).slice(0, 8).map((x) => `${x.kind}:${x.name}`).join(' · ')}
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    loading={backfillBomLoading}
                    onClick={async () => {
                      if (!project.project_id) return;
                      setBackfillBomLoading(true);
                      try {
                        const res = await projectApi.backfillBom(project.project_id);
                        if (res?.ok) {
                          toast.success(`已补开 BOM ${res.added?.length || 0} 项`);
                          setAssetInv((res.inventory as typeof assetInv) || null);
                          if (!res.inventory) {
                            const inv = await projectApi.assetInventory(project.project_id);
                            setAssetInv(inv || null);
                          }
                        } else {
                          toast.error(res?.error || res?.message || '补开 BOM 失败');
                        }
                      } catch (e: any) {
                        toastGateError(e, '补开 BOM 失败');
                      } finally {
                        setBackfillBomLoading(false);
                      }
                    }}
                  >
                    一键补开 BOM
                  </Button>
                </div>
              )}
              {assetInvLoading && !assetInv ? (
                <div className="text-[10px] text-gray-500">加载中…</div>
              ) : !(assetInv?.items?.length) ? (
                <div className="text-[10px] text-gray-500">
                  {assetInv?.error || '尚无架构 BOM / 应用落盘资产（跑过 Agent 工程师后会出现）'}
                </div>
              ) : (
                (['agent', 'skill', 'tool', 'mcp', 'team'] as const).map((kind) => {
                  const rows = (assetInv.items || []).filter((it) => it.kind === kind);
                  if (!rows.length) return null;
                  const title = kind === 'team' ? 'Workflow (Team)' : kind.charAt(0).toUpperCase() + kind.slice(1);
                  return (
                    <div key={kind} className="space-y-1">
                      <div className="text-[10px] font-medium text-gray-400 uppercase">{title}</div>
                      <div className="flex flex-wrap gap-1">
                        {rows.map((it) => {
                          const status = String(
                            it.status
                            || (it.label === '复用'
                              ? '复用'
                              : it.label === '新建'
                                ? (it.source === 'bom' && !it.path ? '新建·未落盘' : '新建·已落盘')
                                : '仅落盘'),
                          );
                          const tone =
                            status === '复用'
                              ? 'bg-emerald-500/20 text-emerald-300'
                              : status.startsWith('新建·未')
                                ? 'bg-amber-500/20 text-amber-300'
                                : status.startsWith('新建')
                                  ? 'bg-sky-500/20 text-sky-300'
                                  : 'bg-gray-600/40 text-gray-400';
                          return (
                            <span
                              key={`${it.kind}:${it.name}`}
                              className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-dark-hover text-gray-200"
                              title={[it.path, it.source, it.bind_or_create, status].filter(Boolean).join(' · ')}
                            >
                              <span>{it.name}</span>
                              <span className={`text-[9px] px-1 rounded ${tone}`}>{status}</span>
                            </span>
                          );
                        })}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          )}
        </div>

        {/* L4: 多模块编排（plan-app-factory-l4 §4） */}
        <div className="p-3 rounded border border-teal-500/30 bg-teal-500/5 text-xs space-y-2">
          <div className="flex items-center gap-2">
            <span className="text-teal-300 font-semibold">🧩 多模块编排（L4）</span>
            <Button variant="ghost" size="sm" className="ml-auto"
              onClick={() => { setShowModulePanel(v => !v); if (!showModulePanel) loadModules(); }}>
              {showModulePanel ? '收起' : '模块管理'}
            </Button>
          </div>
          {showModulePanel && (
            <div className="space-y-2 pt-2 border-t border-dark-border">
              {/* 声明模块 */}
              <div className="flex gap-1.5">
                <input value={moduleNamesInput} onChange={e => setModuleNamesInput(e.target.value)}
                  placeholder="声明模块（逗号分隔，如 auth,billing,order）"
                  className="flex-1 bg-dark-hover border border-dark-border rounded px-2 py-1 text-[10px] text-gray-200" />
                <Button variant="secondary" size="sm" onClick={handleCreateModules} loading={creatingModules}>声明</Button>
              </div>
              {/* 模块列表 */}
              {modules.length === 0 && (
                <div className="text-[10px] text-gray-500">未声明模块（默认单模块模式，L2/L3 不受影响）</div>
              )}
              <div className="space-y-1.5">
                {modules.map(m => {
                  const active = selectedModule === m.module_id;
                  return (
                    <div key={m.module_id} className={`rounded border p-1.5 flex items-center gap-2 flex-wrap ${active ? 'border-teal-500/50 bg-teal-500/10' : 'border-dark-border'}`}>
                      <label className="flex items-center gap-1.5 text-[11px] cursor-pointer">
                        <input type="radio" name="module" checked={active}
                          onChange={() => setSelectedModule(m.module_id)} />
                        <span className="font-mono text-teal-200">{m.module_id}</span>
                        <span className="text-gray-500">({m.file_count} 文件{m.imported ? ' ✓已导入' : ''})</span>
                      </label>
                      <div className="ml-auto flex gap-1">
                        <Button variant="ghost" size="sm" onClick={() => handleCrossModuleImpact(m.module_id)}>影响分析</Button>
                        <Button variant="secondary" size="sm" onClick={() => handleOrchestrate(m.module_id)} loading={orchestrating}>编排</Button>
                      </div>
                    </div>
                  );
                })}
              </div>
              {/* 选中模块导入 */}
              {modules.length > 0 && (
                <div className="flex gap-1.5 items-center">
                  <label className="text-[10px] text-gray-400">导入到 [{selectedModule}]：</label>
                  <input type="file" accept=".zip" onChange={e => setModuleFile(e.target.files?.[0] || null)}
                    className="text-[10px] text-gray-300 flex-1" />
                  <Button variant="secondary" size="sm" onClick={handleModuleImport} loading={moduleImporting}
                    disabled={!moduleFile}>导入</Button>
                </div>
              )}
              {/* 跨模块影响展示 */}
              {moduleImpact && (
                <div className="p-2 rounded bg-teal-500/10 border border-teal-500/30 text-[10px] space-y-1">
                  <div className="text-teal-200 font-medium">影响分析 [{moduleImpact.for_module}]</div>
                  <div className="text-gray-300">影响闭包：{moduleImpact.closure?.join(' → ') || moduleImpact.for_module}</div>
                  {Object.entries(moduleImpact.graph || {}).map(([mid, g]: [string, any]) => (
                    <div key={mid} className="text-gray-400">
                      <span className="font-mono text-teal-300/90">{mid}</span>
                      {g.depends_on?.length > 0 && <span> → 依赖 {g.depends_on.join(', ')}</span>}
                      {g.depended_by?.length > 0 && <span> ← 被 {g.depended_by.join(', ')} 依赖</span>}
                      {g.evidence && Object.keys(g.evidence).length > 0 && (
                        <div className="pl-3 text-gray-500">
                          {Object.entries(g.evidence).map(([t, ev]: [string, any]) => (
                            <div key={t}>· {t}: {(ev as any[]).map((e: any) => e.line_file || e.route || e.topic || '').filter(Boolean).join(', ')}</div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
              {/* 编排结果 */}
              {orchestrateResult && (
                <div className="p-2 rounded bg-blue-500/10 border border-blue-500/30 text-[10px] space-y-0.5">
                  <div className="text-blue-200 font-medium">编排结果</div>
                  <div className="text-gray-300">顺序：{orchestrateResult.order?.join(' → ')}</div>
                  {(orchestrateResult.results || []).map((r: any, i: number) => (
                    <div key={i} className="text-gray-400">
                      {r.module_id}: {r.triggered ? '✓ 已触发' : r.skipped ? `跳过（${r.reason}）` : `✗ ${r.error || ''}`}
                    </div>
                  ))}
                </div>
              )}
              {/* L4.5: 数据库迁移 */}
              <div className="pt-1 border-t border-dark-border space-y-1.5">
                <div className="flex items-center gap-2">
                  <span className="text-[10px] text-teal-300 font-medium">🗄️ 数据库迁移（L4.5）— 模型变更自动生成 up/down DDL</span>
                  <Button variant="ghost" size="sm" className="ml-auto" onClick={loadMigrationHistory}>历史</Button>
                  <Button variant="secondary" size="sm" onClick={handleMigrationPreview} loading={generatingMigration}>
                    生成迁移预览
                  </Button>
                </div>
                {/* 迁移预览 */}
                {migrationPreview?.has_changes && migrationPreview.migration && (
                  <div className="p-2 rounded bg-amber-500/10 border border-amber-500/40 space-y-1">
                    <div className="text-[10px] text-amber-200 font-medium">
                      迁移 {migrationPreview.migration.id}
                      {migrationPreview.destructive && <span className="text-red-300 ml-2">⛔ 破坏性变更</span>}
                    </div>
                    {/* destructive 红横幅 + 确认勾选 */}
                    {migrationPreview.destructive && (
                      <div className="p-1.5 rounded bg-red-500/10 border border-red-500/40 text-[10px] text-red-300">
                        破坏性变更（{[
                          ...Object.keys(migrationPreview.migration.summary?.removed_columns || {}).map(t =>
                            `删列 ${t}.${migrationPreview.migration.summary.removed_columns[t].join(',')}`),
                          ...Object.keys(migrationPreview.migration.summary?.type_changed || {}).map(t =>
                            `类型变更 ${t}.${Object.keys(migrationPreview.migration.summary.type_changed[t]).join(',')}`),
                          ...(migrationPreview.migration.summary?.removed_tables || []).map(t => `删表 ${t}`),
                        ].join('；')}）
                        <label className="flex items-center gap-1 mt-1 cursor-pointer">
                          <input type="checkbox" checked={confirmDestructive} onChange={e => setConfirmDestructive(e.target.checked)} />
                          我了解数据影响，确认应用
                        </label>
                      </div>
                    )}
                    {/* 跨模块字段引用 */}
                    {migrationPreview.cross_refs?.length > 0 && (
                      <div className="text-[10px] text-red-300/90">
                        ⚠️ 跨模块字段引用：{migrationPreview.cross_refs.map((c: any) => `${c.module}(${c.file} 引用 ${c.field})`).join('、')}
                      </div>
                    )}
                    <div className="grid grid-cols-2 gap-1.5">
                      <div>
                        <div className="text-[10px] text-gray-400">UP</div>
                        <pre className="bg-black/40 rounded p-1.5 text-[9px] font-mono text-green-300 whitespace-pre-wrap max-h-24 overflow-auto">{migrationPreview.migration.up_sql}</pre>
                      </div>
                      <div>
                        <div className="text-[10px] text-gray-400">DOWN</div>
                        <pre className="bg-black/40 rounded p-1.5 text-[9px] font-mono text-amber-300 whitespace-pre-wrap max-h-24 overflow-auto">{migrationPreview.migration.down_sql}</pre>
                      </div>
                    </div>
                    <div className="flex gap-1.5">
                      <Button variant="primary" size="sm" onClick={handleApplyMigration} loading={applyingMigration}>应用迁移</Button>
                      <Button variant="ghost" size="sm" onClick={() => setMigrationPreview(null)}>收起</Button>
                      <span className="ml-auto text-[10px] text-gray-500">默认仅记录状态；AIPLAT_DB_EXECUTE=true 才执行真实 SQL</span>
                    </div>
                  </div>
                )}
                {/* 迁移历史 */}
                {(migrationHistory.migrations?.length > 0 || migrationHistory.pending?.length > 0) && (
                  <div className="text-[10px] text-gray-400 space-y-0.5">
                    {migrationHistory.pending?.map((m: any) => (
                      <div key={m.id} className="text-amber-300">⏳ {m.id}（待应用{m.destructive ? '·破坏性' : ''}）[{m.module_id}]</div>
                    ))}
                    {migrationHistory.migrations?.map((m: any) => (
                      <div key={m.id} className="flex items-center gap-2">
                        <span className={m.status === 'rolled_back' ? 'text-gray-500' : 'text-green-300'}>
                          {m.status === 'applied' ? '✅' : '↩️'} {m.id}（{m.status}）[{m.module_id}]
                        </span>
                        {m.status === 'applied' && (
                          <button className="text-red-300 underline" onClick={() => handleRollbackMigration(m.id)}>回滚</button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
                {/* L5: 发布流水线 */}
                <div className="pt-1 border-t border-dark-border space-y-1.5">
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] text-blue-300 font-medium">🚀 发布流水线（L5）— 版本化 + 金丝雀灰度</span>
                    <Button variant="ghost" size="sm" className="ml-auto" onClick={loadReleases}>版本</Button>
                    <Button variant="secondary" size="sm" onClick={handleCreateRelease} loading={creatingRelease}>
                      创建发布
                    </Button>
                  </div>
                  {releases.releases?.length > 0 && (
                    <div className="text-[10px] space-y-0.5">
                      <div className="text-gray-500">当前指针：{releases.current?.includes('releases') ? releases.current.split('releases/')[1]?.split('/')[0] : '（未设置）'}</div>
                      {releases.releases.map((r: any) => {
                        const st = r.status;
                        const color = st === 'full' ? 'text-green-300' : st === 'canary' ? 'text-amber-300' : st === 'rolled_back' ? 'text-gray-500' : st === 'ready' ? 'text-blue-300' : 'text-gray-400';
                        return (
                          <div key={r.version} className="flex items-center gap-2 flex-wrap">
                            <span className={`font-mono ${color}`}>[{st}] {r.version}</span>
                            <span className="text-gray-600">[{r.module_id}] pass_rate={r.pass_rate_source}</span>
                            <span className="ml-auto flex gap-1">
                              {st === 'ready' && (
                                <button className="text-blue-300 underline" onClick={() => handleReleaseTransition(r.version, 'canary', 10)}>开始金丝雀</button>
                              )}
                              {st === 'canary' && (
                                <>
                                  <span className="text-gray-500">权重 {r.canary_weight || 10}%</span>
                                  {[10, 50, 100].map(w => (
                                    <button key={w} className="text-gray-400 underline"
                                      onClick={() => handleReleaseTransition(r.version, 'canary', w)}>{w}%</button>
                                  ))}
                                  <button className="text-green-300 underline" onClick={() => handleReleaseTransition(r.version, 'full')}>提升全量</button>
                                  <button className="text-red-300 underline" onClick={() => handleReleaseTransition(r.version, 'rollback')}>回滚</button>
                                </>
                              )}
                              {st === 'full' && (
                                <button className="text-red-300 underline" onClick={() => handleReleaseTransition(r.version, 'rollback')}>回滚</button>
                              )}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                  <div className="text-[10px] text-gray-500">
                    状态机：ready → canary（金丝雀验证）→ full（全量）→ rolled_back（回滚）；版本历史 append-only，可回退任意版本
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* L2: 导入既有代码（plan-app-factory-l2-import-repo.md §3.4/§3.8/§3.9） */}
        <div className="p-3 rounded border border-purple-500/30 bg-purple-500/5 text-xs space-y-2">
          <div className="flex items-center gap-2">
            <span className="text-purple-300 font-semibold">📥 导入既有代码（L2）</span>
            <Button variant="ghost" size="sm" className="ml-auto" onClick={handleOpenImport}>导入 / 管理</Button>
          </div>
          {l2Stats?.l3_priority_alert && (
            <div className="text-amber-300 text-[10px]">
              📊 全系统跳过测试门禁率 {Math.round((l2Stats.skip_ratio || 0) * 100)}% &gt; 40% — 逃生舱被当常规路径，建议优先规划 L3 增量合并引擎
            </div>
          )}
          {showImportPanel && (
            <div className="space-y-2 pt-2 border-t border-dark-border">
              {/* 红字重写警告（§3.4 三层强制之一） */}
              <div className="p-2 rounded bg-red-500/10 border border-red-500/40 text-red-300 text-[10px] leading-relaxed">
                ⚠️ 当前版本将根据旧代码<strong>【重写】</strong>勾选的文件，而非合并改动。
                请确认已备份，且你接受"该文件整体重生成"的结果。
              </div>
              {/* L3: 修改模式（plan-app-factory-l3 §3.2/§4） */}
              <div className="flex flex-col gap-1">
                <label className="text-[10px] text-gray-400">修改模式：</label>
                <div className="flex gap-2 text-[10px]">
                  <label className={`flex-1 p-1.5 rounded border cursor-pointer ${mergeStrategy === 'full_rewrite' ? 'border-blue-500/60 bg-blue-500/10 text-blue-200' : 'border-dark-border bg-dark-hover text-gray-300'}`}>
                    <input type="radio" name="merge_strategy" className="mr-1"
                      checked={mergeStrategy === 'full_rewrite'}
                      onChange={() => setMergeStrategy('full_rewrite')} />
                    整文件重写（L2，默认）
                  </label>
                  <label className={`flex-1 p-1.5 rounded border cursor-pointer ${mergeStrategy === 'incremental_merge' ? 'border-green-500/60 bg-green-500/10 text-green-200' : 'border-dark-border bg-dark-hover text-gray-300'}`}>
                    <input type="radio" name="merge_strategy" className="mr-1"
                      checked={mergeStrategy === 'incremental_merge'}
                      onChange={() => setMergeStrategy('incremental_merge')} />
                    增量合并（L3）— 改动逐文件审批
                  </label>
                </div>
                {mergeStrategy === 'incremental_merge' && (
                  <div className="text-[10px] text-green-300/80">
                    L3 只重生成受影响文件；构建完成后将生成 diff 预览，需逐文件审批后才应用。
                  </div>
                )}
              </div>
              {/* 上传 zip / 路径 */}
              <div className="flex flex-col gap-1.5">
                <label className="text-[10px] text-gray-400">上传 zip：</label>
                <input type="file" accept=".zip" onChange={e => setImportZip(e.target.files?.[0] || null)}
                  className="text-[10px] text-gray-300" />
                <label className="text-[10px] text-gray-400">或 AIPLAT_HOME 内路径：</label>
                <input value={importPath} onChange={e => setImportPath(e.target.value)}
                  placeholder="如 ~/.aiplat/legacy_app（仅限 AIPLAT_HOME 内目录）"
                  className="w-full bg-dark-hover border border-dark-border rounded px-2 py-1 text-[10px] font-mono text-gray-200" />
                <Button variant="secondary" size="sm" onClick={handleImportSubmit} loading={importing}>导入</Button>
              </div>
              {/* 文件列表：勾选 + 意图绑定（§3.2/§4） */}
              {importedFiles.length > 0 && (
                <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                  <div className="text-[10px] text-gray-400">
                    共 {importedFiles.length} 个文件 — 勾选并填写"修改意图"（改这个文件干什么），空意图不能提交
                  </div>
                  {!importMeta?.has_tests && (
                    <div className="text-[10px] text-amber-300">⚠️ 未检测到 tests/ 目录，pytest 门禁无法运行。</div>
                  )}
                  {importMeta?.missing_deps?.length ? (
                    <div className="text-[10px] text-amber-300/90">
                      依赖预检：{importMeta.missing_deps.slice(0, 5).join('、')}
                      {importMeta.missing_deps.length > 5 ? ' …' : ''}
                    </div>
                  ) : null}
                  {importedFiles.map(f => (
                    <div key={f.path} className="flex items-start gap-2">
                      <input type="checkbox"
                        checked={!!(selectedIntents[f.path] || '').trim()}
                        onChange={e => setSelectedIntents(prev => ({
                          ...prev, [f.path]: e.target.checked ? (prev[f.path] || '') : '' }))}
                        className="mt-1" />
                      <div className="flex-1 space-y-0.5">
                        <div className="text-[10px] font-mono text-gray-300">
                          {f.path} <span className="text-gray-600">({f.size}B)</span>
                        </div>
                        <input value={selectedIntents[f.path] || ''}
                          onChange={e => setSelectedIntents(prev => ({ ...prev, [f.path]: e.target.value }))}
                          placeholder="修改意图，如：登录增加验证码校验"
                          className="w-full bg-dark-hover border border-dark-border rounded px-2 py-0.5 text-[10px] text-gray-200" />
                      </div>
                    </div>
                  ))}
                </div>
              )}
              {/* L3-P1-05: 影响面分析（自动加入文件 + 原因 + 取消二次确认） */}
              {impactAnalysis?.auto_added?.length > 0 && (
                <div className="p-2 rounded bg-purple-500/10 border border-purple-500/30 space-y-1">
                  <div className="text-[10px] text-purple-200">
                    影响面分析：{impactAnalysis.auto_added.length} 个文件被自动加入
                  </div>
                  {impactAnalysis.auto_added.map(f => {
                    const reason = (() => {
                      for (const [main, rels] of Object.entries(impactAnalysis.analysis || {})) {
                        if ((rels as string[]).includes(f)) return `被 ${main} 引用`;
                      }
                      return 'import 关联';
                    })();
                    return (
                      <div key={f} className="flex items-center gap-1.5 text-[10px]">
                        <span className="font-mono text-purple-200/90">{f}</span>
                        <span className="text-gray-500">（{reason}）</span>
                        {!selectedIntents[f]?.trim() && (
                          <button
                            className="ml-auto text-red-300 hover:text-red-200 underline"
                            onClick={() => {
                              if (window.confirm(`取消修改 ${f} 可能导致新代码调用失败（${reason}）。确认取消？`)) {
                                setSelectedIntents(prev => ({ ...prev, [f]: '' }));
                              }
                            }}>
                            取消加入
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
              {/* 测试门禁逃生（§3.8）：无 tests/ 时才展示 */}
              {importMeta && !importMeta.has_tests && importedFiles.length > 0 && (
                <label className="flex items-center gap-1.5 text-[10px] text-gray-300 cursor-pointer">
                  <input type="checkbox" checked={skipGate} onChange={e => setSkipGate(e.target.checked)} />
                  跳过测试门禁（代码即使跑不通测试也能部署，通过率为估算值）
                </label>
              )}
              {importedFiles.length > 0 && (
                <Button variant="primary" size="sm" onClick={handleApplyModify} loading={savingModify}>
                  保存修改意图并重新构建
                </Button>
              )}
            </div>
          )}
        </div>

        {/* Actions — confirm → build → report (Agent delivery loop, not chat) */}
        <div className="flex flex-wrap gap-2">
          {!prdReady && phase === 'dialogue' && teamStages.length === 0 && (
            <Button variant="secondary" size="sm" onClick={handleRecommend} loading={recommending}>AI 推荐团队</Button>
          )}
          {prdReady && phase === 'dialogue' && (
            <>
              <Button variant="secondary" size="sm" onClick={handleConfirm} loading={starting}>确认需求</Button>
              <Button variant="primary" size="sm" onClick={handleConfirmAndBuild} loading={starting}>确认并构建</Button>
            </>
          )}
          {/* incomplete/失败/人审/执行中的继续·重做·强制重建 → 只在「跑到哪」或进度条，避免底部重复 */}
          {(phase === 'team_ready' || phase === 'done') && (
            <Button
              variant="primary"
              size="sm"
              onClick={() => void handleStart()}
              loading={starting}
            >
              {phase === 'done' || runHistory.length > 0 ? REBUILD_FROM_START_LABEL : '启动构建'}
            </Button>
          )}
          {/* 签收=治理归档；失败中途勿与「跑到哪」重做抢注意力，仅 done/cancelled */}
          {(phase === 'done' || phase === 'cancelled') && (
            <Button variant="secondary" size="sm" onClick={handleRunReport} loading={starting}>签收报告</Button>
          )}
        </div>

        {/* ── Test report summary + 一键修复 (always visible when available) ── */}
        {(() => {
          if (!stageOutputs) return null;
          let tr: any = null;
          for (const k of ['test_report', 'testReport', ...Object.keys(stageOutputs)]) {
            tr = parseTestReportBlob(stageOutputs[k]);
            if (tr) break;
          }
          if (!tr) return null;
          const passed = tr.meta?.passed ?? 0;
          const failed = tr.meta?.failed ?? 0;
          const warnings = tr.meta?.warnings ?? 0;
          const bugs = tr.bug_summary?.total_bugs ?? tr.bug_summary?.bugs?.length ?? 0;
          const rate = tr.meta?.pass_rate ?? 0;
          const rec = String(tr.recommendation || '');
          const recLabel: Record<string, string> = {
            CONDITIONAL_APPROVAL: '有条件通过',
            APPROVED: '已通过',
            REJECTED: '已拒绝',
            NEEDS_FIX: '需要修复',
          };
          const tone =
            rec === 'APPROVED' || rate >= 80
              ? 'border-green-500/30 bg-green-500/10 text-green-300'
              : bugs > 0 || failed > 0
                ? 'border-amber-500/30 bg-amber-500/10 text-amber-200'
                : 'border-blue-500/30 bg-blue-500/10 text-blue-200';
          return (
            <div className={`rounded border p-3 text-xs space-y-2 ${tone}`}>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-semibold text-sm">🧪 测试报告</span>
                <span className="text-green-400">✅ {passed}</span>
                {failed > 0 && <span className="text-red-400">❌ {failed}</span>}
                {warnings > 0 && <span className="text-gray-400">⚠ {warnings}</span>}
                {bugs > 0 && <span className="text-amber-400">🐛 {bugs} Bug</span>}
                <span className="text-blue-300">通过率 {rate}%</span>
                <span className="text-gray-400">| {recLabel[rec] || rec || '—'}</span>
                <div className="ml-auto flex items-center gap-1">
                  {/* 流水线卡点优先时报告只读；否则归因未就绪时兜底一键修复 */}
                  {bugs > 0 && primaryOwner === 'report' && !fixBlame?.recommended_from && !blameLoading && (
                    <button
                      onClick={() => handleFixBugs()}
                      disabled={fixingBugs}
                      className="text-[11px] px-2 py-1 rounded bg-blue-500/25 text-blue-200 hover:bg-blue-500/40 transition-colors disabled:opacity-50"
                    >
                      {fixingBugs ? <Loader2 className="w-3 h-3 animate-spin inline mr-1" /> : <Wrench className="w-3 h-3 inline mr-1" />}
                      一键修复 ({bugs})
                    </button>
                  )}
                </div>
              </div>
              {bugs > 0 && Array.isArray(tr.bug_summary?.bugs) && (
                <div className="text-[10px] text-gray-300 space-y-0.5 max-h-24 overflow-y-auto">
                  {(tr.bug_summary.bugs as any[]).slice(0, 5).map((b: any, i: number) => (
                    <div key={b.id || i} className="truncate" title={humanizeTrueTestFix(b.suggested_fix || b.title || '')}>
                      <span className="text-amber-400">{b.id || `BUG-${i + 1}`}</span>
                      {' '}{humanizeTrueTestBugTitle(b.title) || humanizeTrueTestFix(b.suggested_fix || '')}
                    </div>
                  ))}
                  {tr.bug_summary.bugs.length > 5 && (
                    <div className="text-gray-500">…共 {tr.bug_summary.bugs.length} 条，展开下方「测试报告」查看详情</div>
                  )}
                </div>
              )}
              {bugs > 0 && primaryOwner === 'pipeline' ? (
                <div className="text-[10px] text-amber-200/70 border-t border-white/5 pt-2">
                  当前流水线未跑完，请先处理上方「跑到哪」。本报告暂不操作（可能是上一轮残留）。
                </div>
              ) : null}
              {bugs > 0 && primaryOwner === 'report' && (
                <div className="space-y-1.5 border-t border-white/5 pt-2">
                  {blameLoading && !fixBlame ? (
                    <div className="text-[10px] text-gray-400 flex items-center gap-1">
                      <Loader2 className="w-3 h-3 animate-spin" /> 分析责任阶段…
                    </div>
                  ) : null}
                  {fixBlame ? (
                    (() => {
                      const recAid = String(fixBlame.recommended_from || '').trim();
                      const recLabel = fixBlame.recommended_label
                        || (teamStages.find((s) => (s as any).agent_id === recAid) as any)?.agent_name
                        || recAid;
                      const fixableCnt = Number(
                        fixBlame.fixable_count
                        || Object.keys(fixBlame.remaps || {}).length
                        || 0,
                      );
                      const recCnt = fixableCnt > 0
                        ? fixableCnt
                        : (recAid ? Number(fixBlame.stage_counts?.[recAid] || 0) : 0);
                      const otherBugCnt = Number(fixBlame.other_bug_count || 0);
                      const recWhy = recAid
                        ? summarizeBlameReasonsForAgent(fixBlame.blame_by_bug, recAid)
                        : '';
                      const blameMode = String(fixBlame.mode || '');
                      // 为什么：确定性模式必须走 fixFromReport（改写用例再重测），
                      // 勿 regenerateStage——重跑 Agent 工程师改不了已冻结的 test_cases。
                      const isDeterministicFix =
                        blameMode === 'deterministic_agent_as_skill_remap'
                        || blameMode === 'deterministic_media_remap'
                        || blameMode === 'deterministic_assert_align'
                        || blameMode === 'deterministic_invoke_skill_realign'
                        || (fixBlame.blame_by_bug || []).some((b) =>
                          b.reason === 'agent_as_skill'
                          || b.reason === 'deterministic_media_remap'
                          || b.reason === 'deterministic_assert_align'
                          || b.reason === 'wrong_invoke_skill'
                        );
                      const fixPlanIds = (fixBlame.fix_plan || [])
                        .map((x) => String(x || '').trim())
                        .filter(Boolean);
                      const rerunLabel = fixPlanIds
                        .map((aid) => (
                          (teamStages.find((s) => (s as any).agent_id === aid) as any)?.agent_name
                          || (aid === 'test_executor' ? '测试执行器' : aid)
                        ))
                        .join('、') || '测试执行器';
                      const blameOwnerLabel = recLabel || '测试经理';
                      const deterministicCta =
                        blameMode === 'deterministic_assert_align'
                          ? `对齐断言 · 仅重测「${rerunLabel}」`
                          : blameMode === 'deterministic_agent_as_skill_remap'
                            ? `改写用例 · 仅重测「${rerunLabel}」`
                            : blameMode === 'deterministic_invoke_skill_realign'
                              ? `改写用例技能绑定 · 仅重测「${rerunLabel}」`
                              : `改写技能绑定 · 仅重测「${rerunLabel}」`;
                      const deterministicHint =
                        `问题阶段：${blameOwnerLabel}（用例写错）。`
                        + `不会从该阶段重建；只改写测试用例后重跑「${rerunLabel}」。`
                        + `不重跑 Agent 工程师。`;
                      const otherEntries = Object.entries(fixBlame.stage_counts || {})
                        .filter(([aid]) => aid !== recAid);
                      const fallbackPlan = (!recAid && (fixBlame.fix_plan || []).length)
                        ? (fixBlame.fix_plan || [])
                        : [];
                      return (
                        <>
                          {isDeterministicFix ? (
                            <button
                              type="button"
                              disabled={fixingBugs || !!blameRegenAgent}
                              onClick={() => void handleFixBugs()}
                              className="inline-flex items-center gap-1.5 text-[12px] px-3 py-1.5 rounded bg-amber-500/25 text-amber-50 hover:bg-amber-500/40 border border-amber-400/40 disabled:opacity-50 font-medium"
                              title={deterministicHint}
                            >
                              {fixingBugs
                                ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                : <Wrench className="w-3.5 h-3.5" />}
                              {deterministicCta}
                              {recCnt > 0 ? ` · ${recCnt}` : ''}
                            </button>
                          ) : recAid ? (
                            <button
                              type="button"
                              disabled={!!blameRegenAgent || fixingBugs}
                              onClick={() => void handleBlameRegenStage(recAid, recLabel)}
                              className="inline-flex items-center gap-1.5 text-[12px] px-3 py-1.5 rounded bg-amber-500/25 text-amber-50 hover:bg-amber-500/40 border border-amber-400/40 disabled:opacity-50 font-medium"
                              title={recWhy
                                ? `原因：${recWhy}`
                                : `从「${recLabel}」重跑本阶段及下游（测真归因推荐）`}
                            >
                              {blameRegenAgent === recAid
                                ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                : <RefreshCw className="w-3.5 h-3.5" />}
                              按归因修复：从「{recLabel}」重跑
                              {recCnt > 0 ? ` · ${recCnt}` : ''}
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={() => void handleFixBugs()}
                              disabled={fixingBugs}
                              className="inline-flex items-center gap-1.5 text-[12px] px-3 py-1.5 rounded bg-blue-500/25 text-blue-100 hover:bg-blue-500/40 disabled:opacity-50 font-medium"
                            >
                              {fixingBugs
                                ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                : <Wrench className="w-3.5 h-3.5" />}
                              一键修复 ({bugs})
                            </button>
                          )}
                          {recWhy || isDeterministicFix ? (
                            <div className="text-[11px] text-amber-100/80 leading-relaxed" title={recWhy || humanizeBlameReason(blameMode || 'agent_as_skill')}>
                              <span className="text-gray-500">问题阶段：</span>
                              {isDeterministicFix
                                ? `${blameOwnerLabel} — ${recWhy || humanizeBlameReason(blameMode || 'agent_as_skill')}`
                                : (recWhy || humanizeBlameReason(blameMode || 'agent_as_skill'))}
                            </div>
                          ) : null}
                          <div className="text-[10px] text-gray-500">
                            {isDeterministicFix
                              ? `${deterministicHint} 置信 ${fixBlame.confidence || 'high'}${
                                  blameMode === 'deterministic_invoke_skill_realign' && otherBugCnt > 0
                                    ? ` · 本按钮仅覆盖可改绑 ${recCnt} 条，另有 ${otherBugCnt} 条非角色错绑`
                                    : ''
                                }`
                              : recAid
                              ? `只需点上方按钮（从「${recLabel}」重跑本阶段及下游）。置信 ${fixBlame.confidence || 'low'}${fixBlame.ambiguous ? ' · 另有次要责任已收折' : ''}`
                              : '未能锁定唯一阶段，可试一键修复或展开其他选项'}
                            {fixBlame.ollaya_note ? ` · Ollaya：${fixBlame.ollaya_note}` : ''}
                          </div>
                          {(otherEntries.length > 0 || fallbackPlan.length > 1) ? (
                            <details className="text-[10px] text-gray-500">
                              <summary className="cursor-pointer hover:text-gray-300 select-none">
                                其他责任阶段（一般不用）
                              </summary>
                              <div className="flex flex-col gap-1.5 pt-1.5">
                                {otherEntries.map(([aid, cnt]) => {
                                  const row = (fixBlame.blame_by_bug || []).find((b) => b.owner_agent_id === aid);
                                  const label = row?.owner_label
                                    || (teamStages.find((s) => (s as any).agent_id === aid) as any)?.agent_name
                                    || aid;
                                  const why = summarizeBlameReasonsForAgent(fixBlame.blame_by_bug, aid);
                                  return (
                                    <div key={aid} className="space-y-0.5">
                                      <button
                                        type="button"
                                        disabled={!!blameRegenAgent}
                                        onClick={() => void handleBlameRegenStage(aid, label)}
                                        className="text-[10px] px-2 py-1 rounded border border-white/10 text-gray-400 hover:text-gray-200 hover:border-white/20 disabled:opacity-50"
                                        title={why || humanizeBlameReason(row?.reason)}
                                      >
                                        从「{label}」重跑 · {cnt}
                                      </button>
                                      {why ? (
                                        <div className="text-[10px] text-gray-600 pl-1 truncate" title={why}>
                                          原因：{why}
                                        </div>
                                      ) : null}
                                    </div>
                                  );
                                })}
                                {fallbackPlan.filter((aid) => aid !== recAid).map((aid) => {
                                  const label = (teamStages.find((s) => (s as any).agent_id === aid) as any)?.agent_name || aid;
                                  const why = summarizeBlameReasonsForAgent(fixBlame.blame_by_bug, aid);
                                  return (
                                    <div key={aid} className="space-y-0.5">
                                      <button
                                        type="button"
                                        disabled={!!blameRegenAgent}
                                        onClick={() => void handleBlameRegenStage(aid, label)}
                                        className="text-[10px] px-2 py-1 rounded border border-white/10 text-gray-400 hover:text-gray-200 disabled:opacity-50"
                                        title={why}
                                      >
                                        从「{label}」重跑
                                      </button>
                                      {why ? (
                                        <div className="text-[10px] text-gray-600 pl-1 truncate" title={why}>
                                          原因：{why}
                                        </div>
                                      ) : null}
                                    </div>
                                  );
                                })}
                              </div>
                            </details>
                          ) : null}
                        </>
                      );
                    })()
                  ) : null}
                </div>
              )}
            </div>
          );
        })()}

        {/* Stage Outputs — show architecture/code/test_report when available */}
        {stageOutputs && Object.keys(stageOutputs).length > 0 && (
          <div className="space-y-2">
            {/* ── Stage Artifact Editor ── */}
            {editingStage && (
              <div className="p-3 rounded border border-amber-500/30 bg-amber-500/5 space-y-2">
                <div className="text-xs text-amber-300 flex items-center gap-2">
                  ✏️ 编辑中：{editingStage}
                </div>
                <textarea value={editContent} onChange={e => setEditContent(e.target.value)}
                  className="w-full h-40 text-xs bg-dark-bg border border-dark-border rounded p-2 text-gray-200 font-mono" />
                <div className="flex gap-2">
                  <Button size="sm" onClick={handleSaveStageEdit} loading={savingEdit}>保存</Button>
                  <Button size="sm" variant="ghost" onClick={() => setEditingStage(null)}>取消</Button>
                  {phase !== 'paused' && (
                    <Button size="sm" variant="secondary" onClick={async () => {
                      await handleSaveStageEdit();
                      if (!project.project_id) return;
                      try {
                        await projectApi.regenerateStage(project.project_id, editingStage, '用户手动编辑后重做');
                        toast.success('已从该阶段重做，下游将自动重跑');
                        setPhase('executing');
                        onRefresh();
                      } catch (e: any) { toastGateError(e, '重做失败'); }
                    }}>保存并从这里重做</Button>
                  )}
                </div>
              </div>
            )}
            <h3 className="text-xs font-semibold text-gray-400 uppercase">阶段产出</h3>
            {isHitlWaitPhase(phase) && hitlOutputArtifact && !(stageOutputs as any)?.[hitlOutputArtifact] && (
              <div className="text-xs rounded border border-amber-500/40 bg-amber-500/5 p-2 text-amber-200/90">
                ⏳ 待审阶段「{hitlStageId || hitlOutputArtifact}」产物键{' '}
                <span className="font-mono text-amber-300">{hitlOutputArtifact}</span>
                {' '}尚未出现在本轮 state（常见原因：团队缺 output_artifact，引擎落到 skill 名；或轮询早于落库）。
                可下拉刷新；新项目请确认测试经理阶段配置了 <span className="font-mono">output_artifact: test_cases</span>。
              </div>
            )}
            {Object.entries(stageOutputs)
              // 为什么：按团队阶段顺序排（PM→架构→…），待审只靠高亮标记，禁止置顶打乱流水线观感
              .sort(([a], [b]) => {
                const ia = teamStages.findIndex((s) => (s as any).output_artifact === a);
                const ib = teamStages.findIndex((s) => (s as any).output_artifact === b);
                const sa = ia >= 0 ? ia : 999;
                const sb = ib >= 0 ? ib : 999;
                return sa - sb;
              })
              .map(([key, val]) => {
              const rw = (val as any)?.raw_output || '';
              const elapsed = (val as any)?.elapsed_sec != null ? ((val as any).elapsed_sec as number).toFixed(1) : '';
              // Dynamic label: match output_artifact to team stage's agent_name
              const matchedStage = teamStages.find(s => (s as any).output_artifact === key);
              const agentLabel = (matchedStage as any)?.agent_name || (matchedStage as any)?.display_name || '';
              // Fallback to key-based label if teamStages not available
              const label = agentLabel || {
                architecture: '🏗️ 架构设计', code: '💻 代码生成', test_report: '🧪 测试报告',
                testReport: '🧪 测试报告', prd: '📋 PRD',
              }[key] || key.replace(/[_-]/g, ' ');
              const isHITL = isHitlPendingArtifactCard(key, {
                phase,
                hitlOutputArtifact,
                hitlStageId,
                stages: teamStages as StageLite[],
                currentStageIdx,
              });
              const isMissingFile = String((val as any)?.status || '') === 'missing_file'
                || (typeof rw === 'string' && rw.startsWith('[missing artifact file:'));
              // 每个产物回看预审：归档表 → 产物.prereview → HITL 当前指针
              const cardPrereview: ArtifactPrereviewLite | null =
                (hitlPrereviews[key] as ArtifactPrereviewLite | undefined)
                || ((val as any)?.prereview && typeof (val as any).prereview === 'object'
                  ? ((val as any).prereview as ArtifactPrereviewLite)
                  : null)
                || (isHITL && hitlPrereview ? hitlPrereview : null);
              const pendingHitlHint = (() => {
                if (!isHitlWaitPhase(phase)) return '';
                const art = String(hitlOutputArtifact || '').trim();
                if (art) {
                  const st = teamStages.find((s) => (s as any).output_artifact === art);
                  const name = (st as any)?.agent_name || (st as any)?.display_name || art;
                  return `当前待审：${name} · 键 ${art}`;
                }
                const focus = resolveHitlFocusIdx(teamStages as StageLite[], {
                  hitlOutputArtifact,
                  hitlStageId,
                  currentStageIdx,
                });
                if (focus >= 0) {
                  const st = teamStages[focus] as any;
                  const k = String(st?.output_artifact || '').trim();
                  const name = st?.agent_name || st?.display_name || hitlStageId || k;
                  return k ? `当前待审：${name} · 键 ${k}` : `当前待审：${name}`;
                }
                return hitlStageId ? `当前待审阶段：${hitlStageId}` : '';
              })();
              let summary = '';

              // ── Structural detection (not key-name matching) ──
              // Helper: extract JSON from mixed text (Markdown + JSON)
              const tryParseJSON = (text: string, marker: string) => {
                const idx = text.indexOf(marker);
                if (idx < 0) return null;
                const jsonStart = Math.max(0, text.lastIndexOf('{', idx) - 500, text.indexOf('{'));
                if (jsonStart < 0) return null;
                const jsonEnd = text.lastIndexOf('}');
                if (jsonEnd <= jsonStart) return null;
                try { return JSON.parse(text.slice(jsonStart, jsonEnd + 1)); }
                catch { return null; }
              };
              // Test report: has pass_rate or test_cases
              if (rw && (val as any).pass_rate != null || /test_cases|test_suites/.test(rw.slice(0, 200))) {
                try {
                  const j = JSON.parse(rw);
                  const cases = j.test_cases || [];
                  if (cases.length > 0) summary = `${cases.length} 个测试用例`;
                } catch { /* raw text, skip */ }
              }
              // Architecture: agent-mode (agents) or code-mode (components + api)
              if (rw && (rw.includes('"agents"') || rw.includes('"architecture_mode": "agent"'))) {
                const j = tryParseJSON(rw, '"agents"') || tryParseJSON(rw, '"architecture_mode"');
                if (j?.agents || j?.architecture_mode === 'agent') {
                  const n = j.agents?.length || 0;
                  const decisions = j.design_decisions?.length || 0;
                  summary = `Agent 架构书 · ${n} Agent` + (decisions ? ` · ${decisions} 决策` : '');
                }
              }
              if (!summary && rw && rw.includes('"components"') && (rw.includes('"api_contracts"') || rw.includes('"api_design"'))) {
                const j = tryParseJSON(rw, '"components"');
                if (j) {
                  const comps = j.components?.length || 0;
                  const apis = j.api_contracts?.length || j.api_design?.length || 0;
                  const db = j.database_schema ? 1 : 0;
                  const hasSec = j.security ? '🔒' : ''; const hasPerf = j.performance ? '⚡' : ''; const hasDeploy = j.deployment ? '🚀' : '';
                  summary = `${comps} 组件 · ${apis} API · DB ${db} ${hasSec}${hasPerf}${hasDeploy}`;
                }
              }
              // PRD: structured JSON with functional_requirements
              if (rw && rw.includes('"functional_requirements"')) {
                const j = tryParseJSON(rw, '"functional_requirements"');
                if (j) {
                  const frs = j.functional_requirements || [];
                  const acs = frs.reduce((sum: number, fr: any) => sum + (fr.acceptance_criteria?.length || 0), 0);
                  const title = (j.title || '').slice(0, 30);
                  const uss = j.user_stories?.length || 0;
                  if (frs.length > 0) summary = `${title} · ${frs.length} FR · ${acs} 验收标准 · ${uss} US`;
                }
              }
              // QA Agent mode: has test_questions (with or without agent_conversation)
              if (rw && rw.includes('"test_questions"')) {
                const j = tryParseJSON(rw, '"test_questions"');
                if (j) {
                  const qs = j.test_questions || [];
                  if (qs.length > 0) {
                    // Only count FRs when test_questions are objects with ac_ref
                    if (typeof qs[0] === 'object') {
                      const coveredFRs = new Set(qs.map((q: any) => {
                        const parts = (q.ac_ref || '').split('-');
                        return parts.length >= 2 ? parts.slice(0, 2).join('-') : q.ac_ref || '';
                      })).size;
                      summary = `${qs.length} 条对话测试 · 覆盖 ${coveredFRs} 个FR`;
                    } else {
                      summary = `${qs.length} 条对话测试`;
                    }
                  }
                }
              }
              // Code: count ## FILE: blocks
              if (rw && rw.includes('## FILE:')) {
                const files = (rw.match(/## FILE:/g) || []).length;
                if (files > 0) summary = `${files} 个代码文件`;
              }

              const preview = rw ? (typeof rw === 'string' ? rw.slice(0, 2000) : JSON.stringify(rw).slice(0, 2000)) : '';
              const qaParsed = (rw && rw.includes('"test_questions"')) ? tryParseJSON(rw, '"test_questions"') : null;
              const testReportParsed = (() => {
                if (!rw || !(rw.includes('"test_results"') || rw.includes('"bug_summary"'))) return null;
                try { return JSON.parse(rw); } catch {}
                // Fallback: extract JSON from markdown-wrapped text
                const jStart = rw.indexOf('{');
                const jEnd = rw.lastIndexOf('}');
                if (jStart >= 0 && jEnd > jStart) {
                  try { return JSON.parse(rw.slice(jStart, jEnd + 1)); } catch {}
                }
                return null;
              })();
              const stageAgentId = String((matchedStage as any)?.agent_id || '').trim();
              // 只标记推荐阶段；操作统一走上方报告卡主按钮，避免多入口
              const isBlameRecommended = Boolean(
                stageAgentId && fixBlame?.recommended_from === stageAgentId,
              );

              return (
                <React.Fragment key={key}>
                  {/* 为什么：预审常显在 details 外，折叠正文时仍能看见 L0 findings */}
                  <div
                    className={`text-xs rounded border bg-dark-hover/30 ${
                      isHITL
                        ? 'border-amber-500/50 ring-1 ring-amber-500/20'
                        : isMissingFile
                          ? 'border-orange-500/40'
                          : isBlameRecommended
                            ? 'border-amber-500/40'
                            : 'border-dark-border'
                    }`}
                  >
                  <details>
                  <summary className="p-2 cursor-pointer text-gray-300 font-medium flex items-center justify-between">
                    <span>
                      {isHITL ? <span className="text-amber-300 mr-1">⏳ 待审</span> : null}
                      {isMissingFile ? <span className="text-orange-300 mr-1">⚠ 文件缺失</span> : null}
                      {isBlameRecommended ? <span className="text-amber-300 mr-1">建议修复点</span> : null}
                      {cardPrereview ? (
                        <span
                          className="text-violet-300 mr-1"
                          title={(cardPrereview.findings || []).map((f) => f.message || f.code).filter(Boolean).join('；') || '已有自动预审'}
                        >
                          预审{cardPrereview.severity ? `·${cardPrereview.severity}` : ''}
                          {cardPrereview.level1?.status === 'ok' ? '·L1' : ''}
                          {(cardPrereview.findings || []).length
                            ? ` ·${(cardPrereview.findings || []).length}条`
                            : ''}
                        </span>
                      ) : null}
                      {' '}
                      {label} ({typeof rw === 'string' ? rw.length : 0} 字符{elapsed ? ` · ⏱ ${elapsed}s` : ''}{summary ? ' · ' + summary : ''})
                    </span>
                    <div
                      className="flex items-center gap-1 flex-shrink-0 ml-2"
                      onClick={e => e.stopPropagation()}
                      onMouseDown={e => e.stopPropagation()}
                    >
                      {rw && (
                        <button
                          type="button"
                          onClick={e => { e.preventDefault(); e.stopPropagation(); setFullscreenTitle(label); setFullscreenContent(typeof rw === 'string' ? rw : JSON.stringify(rw, null, 2)); }}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-dark-hover text-gray-500 hover:text-gray-300 hover:bg-primary/20 transition-colors">
                          🔍 全屏
                        </button>
                      )}
                      {(phase === 'done' || isHitlWaitPhase(phase)) && rw && (
                        <button
                          type="button"
                          onClick={e => { e.preventDefault(); e.stopPropagation(); handleEditStage(key, rw); }}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-dark-hover text-gray-500 hover:text-yellow-400 transition-colors">
                          ✏️ 编辑
                        </button>
                      )}
                    </div>
                  </summary>
                  <div className="p-2 max-h-72 overflow-y-auto border-t border-dark-border text-gray-300 text-xs max-w-none">
                    {qaParsed ? (
                      <table className="w-full text-[10px] border-collapse">
                        <thead><tr className="text-gray-400 text-left"><th className="p-1">ID</th><th className="p-1 w-[52px]">分类</th><th className="p-1">问题</th><th className="p-1 hidden sm:table-cell">期望</th></tr></thead>
                        <tbody>
                          {(qaParsed.test_questions || []).slice(0, 10).map((q: any) => (
                            <tr key={q.id} className="border-t border-gray-700/50 hover:bg-gray-800/30">
                              <td className="p-1 text-gray-500">{q.id}</td>
                              <td className="p-1"><span className={`px-1 rounded text-[9px] ${q.category==='happy_path'?'bg-green-900/50 text-green-400':q.category==='exception'?'bg-red-900/50 text-red-400':'bg-amber-900/50 text-amber-400'}`}>{q.category==='happy_path'?'正常':q.category==='exception'?'异常':'边界'}</span></td>
                              <td className="p-1 max-w-[200px] truncate">{q.question}</td>
                              <td className="p-1 max-w-[180px] truncate text-gray-500 hidden sm:table-cell">{q.min_expectation}</td>
                            </tr>
                          ))}
                        </tbody>
                        {qaParsed.test_questions?.length > 10 && <tfoot><tr><td colSpan={4} className="p-1 text-[10px] text-gray-500 text-center">... 共 {qaParsed.test_questions.length} 条 · 点 🔍 全屏 查看完整表格</td></tr></tfoot>}
                      </table>
                    ) : preview ? (
                      rw.includes('## FILE:') ? (
                        <div className="border border-gray-700 rounded overflow-hidden">
                          <div className="flex items-center gap-1.5 px-2 py-1 bg-gray-800 text-[10px] text-gray-300">
                            <FileText className="w-3 h-3" /> {(rw.match(/## FILE:/g) || []).length} 个文件
                          </div>
                          <pre className="p-2 text-xs text-gray-100 bg-gray-900 font-mono whitespace-pre-wrap break-all max-h-72 overflow-y-auto">{preview}</pre>
                        </div>
                      ) : rw.trimStart().startsWith('{') ? (
                        (() => {
                          let parsedInline: any = parseFactoryJsonLoose(rw)
                            || tryParseJSON(rw, '"components"')
                            || tryParseJSON(rw, '"agents"')
                            || tryParseJSON(rw, '"architecture_mode"');
                          // test_report: structured JSON with test_results and bug_summary
                          if (parsedInline?.test_results && parsedInline?.header) {
                            const tr = parsedInline;
                            const passed = tr.meta?.passed || 0;
                            const failed = tr.meta?.failed || 0;
                            const bugs = tr.bug_summary?.total_bugs ?? tr.bug_summary?.bugs?.length ?? 0;
                            const rate = tr.meta?.pass_rate ?? 0;
                            const rec = tr.recommendation || '';
                            const recLabel: Record<string,string> = { CONDITIONAL_APPROVAL: '有条件通过', APPROVED: '已通过', REJECTED: '已拒绝' };
                            return (
                              <div className="space-y-2">
                                <div className="flex items-center gap-3 text-[10px]">
                                  <span className="text-green-400">✅ {passed} 通过</span>
                                  {failed > 0 && <span className="text-red-400">❌ {failed} 失败</span>}
                                  {bugs > 0 && <span className="text-amber-400">🐛 {bugs} 个 Bug</span>}
                                  <span className="text-blue-400">通过率 {rate}%</span>
                                  <span className="text-gray-500">|</span>
                                  <span className="text-gray-400">{recLabel[rec] || rec}</span>
                                </div>
                                {Array.isArray(tr.test_results) && tr.test_results.find((r: any) => r.is_bug) && (
                                  <div className="text-[10px] text-red-400">
                                    发现 Bug: {tr.test_results.filter((r: any) => r.is_bug).map((r: any, i: number) => (
                                      <span key={i} className="inline-block mr-1.5">{r.id}: {r.reason?.slice(0, 50)}</span>
                                    ))?.slice?.(0, 3)}
                                  </div>
                                )}
                              </div>
                            );
                          }
                          if (parsedInline?.components) {
                            return (
                            <table className="w-full text-[10px] border-collapse">
                              <thead><tr className="text-gray-400 text-left">
                                <th className="p-1">组件</th><th className="p-1 w-[50px]">层级</th><th className="p-1 w-[70px]">技术栈</th>
                              </tr></thead>
                              <tbody>
                                {(parsedInline.components || []).slice(0, 5).map((c: any, i: number) => (
                                  <tr key={i} className="border-t border-gray-700/50">
                                    <td className="p-1 font-medium">{c.name}</td>
                                    <td className="p-1"><span className="px-1 rounded text-[9px] bg-gray-700 text-gray-300">{c.layer}</span></td>
                                    <td className="p-1 text-gray-500 max-w-[100px] truncate">{c.tech}</td>
                                  </tr>
                                ))}
                              </tbody>
                              {parsedInline.components.length > 5 && (
                                <tfoot><tr><td colSpan={3} className="p-1 text-[10px] text-gray-500 text-center">
                                  共 {parsedInline.components.length} 个组件 · {parsedInline.api_design?.length || 0} 个 API · 点 🔍 全屏查看完整设计
                                </td></tr></tfoot>
                              )}
                            </table>
                            );
                          }
                          // PRD：标题行已有 FR 摘要，正文列 FR 名，避免再重复同一行 summary
                          if (Array.isArray(parsedInline?.functional_requirements)) {
                            const frs = parsedInline.functional_requirements as any[];
                            return (
                              <table className="w-full text-[10px] border-collapse">
                                <thead>
                                  <tr className="text-gray-400 text-left">
                                    <th className="p-1 w-[72px]">ID</th>
                                    <th className="p-1">需求</th>
                                    <th className="p-1 w-[48px]">优先级</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {frs.slice(0, 8).map((fr: any, i: number) => (
                                    <tr key={fr.id || i} className="border-t border-gray-700/50">
                                      <td className="p-1 text-gray-500 font-mono">{fr.id || `FR-${i + 1}`}</td>
                                      <td className="p-1 max-w-[280px] truncate">{fr.name || fr.title || ''}</td>
                                      <td className="p-1 text-gray-500">{fr.priority || ''}</td>
                                    </tr>
                                  ))}
                                </tbody>
                                {frs.length > 8 && (
                                  <tfoot>
                                    <tr>
                                      <td colSpan={3} className="p-1 text-[10px] text-gray-500 text-center">
                                        共 {frs.length} 条 FR · 点 🔍 全屏查看完整 PRD
                                      </td>
                                    </tr>
                                  </tfoot>
                                )}
                              </table>
                            );
                          }
                          // Agent 模式架构书：勿裸甩 JSON
                          if (
                            Array.isArray(parsedInline?.agents)
                            || parsedInline?.architecture_mode === 'agent'
                            || parsedInline?.document_type === 'architecture_design'
                          ) {
                            const agents = (parsedInline.agents || []) as any[];
                            const decisions = (parsedInline.design_decisions || []) as any[];
                            return (
                              <div className="space-y-2">
                                <div className="text-[10px] text-gray-400">
                                  {(parsedInline.title || 'Agent 架构').toString().slice(0, 48)}
                                  {` · ${agents.length} Agent · ${decisions.length} 决策`}
                                </div>
                                <table className="w-full text-[10px] border-collapse">
                                  <thead>
                                    <tr className="text-gray-400 text-left">
                                      <th className="p-1">Agent</th>
                                      <th className="p-1 w-[72px]">角色</th>
                                      <th className="p-1">Skills</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {agents.slice(0, 5).map((a: any, i: number) => (
                                      <tr key={a.name || i} className="border-t border-gray-700/50">
                                        <td className="p-1 font-medium max-w-[120px] truncate">
                                          {a.display_name || a.name}
                                        </td>
                                        <td className="p-1">
                                          <span className="px-1 rounded text-[9px] bg-gray-700 text-gray-300">
                                            {a.role || '—'}
                                          </span>
                                        </td>
                                        <td className="p-1 text-gray-500 max-w-[200px] truncate">
                                          {(a.skills || []).join(', ')}
                                        </td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                                <div className="text-[10px] text-gray-500 text-center">
                                  点 🔍 全屏查看完整架构书
                                </div>
                              </div>
                            );
                          }
                          return (
                            <pre className="text-[10px] text-gray-300 font-mono whitespace-pre-wrap break-words max-h-48 overflow-y-auto">
                              {preview}
                              {typeof rw === 'string' && rw.length > preview.length ? '\n…' : ''}
                            </pre>
                          );
                        })()
                      ) : (
                        <ReactMarkdown remarkPlugins={[remarkGfm]} className="prose prose-invert prose-xs max-w-none">{preview}</ReactMarkdown>
                      )
                    ) : '(空)'}
                  </div>
                </details>
                  {isHITL && isHitlWaitPhase(phase) ? (
                    <div className="flex items-center justify-end gap-1 px-2 py-1.5 border-t border-amber-500/30 bg-amber-500/5">
                      <button
                        type="button"
                        disabled={starting}
                        onClick={() => { void handleApprove(); }}
                        className="text-[10px] px-2 py-1 rounded bg-green-500/20 text-green-300 hover:bg-green-500/30 hover:text-green-200 transition-colors disabled:opacity-50"
                      >
                        {starting ? '正在放行…' : '✅ 审批通过'}
                      </button>
                      <button
                        type="button"
                        disabled={starting || rejecting}
                        onClick={() => { handleReject(); }}
                        className="text-[10px] px-2 py-1 rounded bg-red-500/20 text-red-300 hover:bg-red-500/30 hover:text-red-200 transition-colors disabled:opacity-50"
                      >
                        ❌ 驳回重做
                      </button>
                    </div>
                  ) : null}
                  {cardPrereview ? (
                    <ArtifactPrereviewPanel
                      prereview={cardPrereview}
                      hitlActions={Boolean(isHITL && isHitlWaitPhase(phase))}
                      hitlWaitPhase={isHitlWaitPhase(phase)}
                      pendingHitlHint={pendingHitlHint}
                      onAdoptReject={() => {
                        // §10.4：同意预审=立即驳回并附反馈，不自动改产物（不再只开弹窗）
                        void doReject(String(cardPrereview.feedback_blob || ''));
                      }}
                    />
                  ) : null}
                  {/* 人审通过/驳回在 summary 外（Chrome 点 summary 内按钮常被当成折叠）；预审区可另有「同意预审并驳回」 */}
                  </div>
                </React.Fragment>
              );
            })}
            {/* Aggregate test results — shown at end, not inline per-stage */}
            {(() => {
              for (const [key, val] of Object.entries(stageOutputs)) {
                const tr = (val as any)?.test_results;
                if (tr && (tr.passed != null || tr.failed != null || tr.errors != null)) {
                  const p = tr.passed || 0; const f = tr.failed || 0; const e = tr.errors || 0;
                  const total = p + f + e; const rate = total > 0 ? p / total : 0;
                  const testColor = rate >= 0.8 ? 'text-green-400 bg-green-500/10 border-green-500/30' : rate > 0 ? 'text-amber-400 bg-amber-500/10 border-amber-500/30' : 'text-red-400 bg-red-500/10 border-red-500/30';
                  return (
                    <div key="test-results" className={`rounded border p-2 text-xs ${testColor}`}>
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-semibold">🧪 测试结果</span>
                        <span className="ml-auto font-bold">{(rate * 100).toFixed(0)}%</span>
                      </div>
                      <div className="flex gap-3">
                        <span>✅ {p} 通过</span>
                        <span>❌ {f} 失败</span>
                        <span>⚠️ {e} 错误</span>
                      </div>
                    </div>
                  );
                }
              }
              return null;
            })()}
          </div>
        )}

        {/* PM 需求对话：澄清/改需求用；正式 PRD 看上方「PRD 已确认」 */}
        <Card>
          <CardContent className="p-0">
            <InlineChat
              projectId={project.project_id}
              initialMessage={!prdReady ? project.description : undefined}
              onPhaseChange={(p) => { if (p === 'prd_ready') setPrdReady(true); }}
              agentMode={agentMode}
              agentName={agentName}
              defaultCollapsed={prdReady}
            />
          </CardContent>
        </Card>

        {/* Run history */}
        {runHistory.length > 0 && (
          <details className="text-xs">
            <summary className="text-gray-500 cursor-pointer">运行历史 ({runHistory.length})</summary>
            <div className="mt-2 space-y-1 max-h-40 overflow-y-auto">
              {runHistory.slice(-5).reverse().map((r, i) => (
                <div key={i} className="flex justify-between p-1.5 rounded bg-dark-hover/30">
                  <span className="text-gray-400">{r.started_at?.slice(0, 16)}</span>
                  <span className={r.pass_rate >= 0.8 ? 'text-green-400' : 'text-yellow-400'}>通过率 {(r.pass_rate * 100).toFixed(0)}%</span>
                </div>
              ))}
            </div>
          </details>
        )}
      </div>
      <FullscreenView
        open={!!fullscreenContent}
        title={fullscreenTitle}
        content={fullscreenContent}
        onClose={() => { setFullscreenContent(''); setFullscreenTitle(''); }}
      />

      {/* L2: 《预期管理手册》弹窗（§3.9 条件 1 — 首次导入必读，同意才能继续） */}
      {showManualModal && (
        <div className="fixed inset-0 bg-black/70 z-[60] flex items-center justify-center p-4"
          onClick={() => { setManualAgreed(false); setShowManualModal(false); setShowImportPanel(false); }}>
          <div className="bg-dark-card border border-dark-border rounded-lg max-w-2xl max-h-[80vh] overflow-y-auto p-5 text-xs space-y-3"
            onClick={e => e.stopPropagation()}>
            <h3 className="text-sm font-bold text-gray-100">📘 应用工厂 L2 代码导入模式 — 用户预期管理手册（必读）</h3>
            <div className="text-gray-300 space-y-2 text-[11px] leading-relaxed">
              <p><b className="text-red-300">一句话核心认知：</b>L2 不是"找茬修改器"，而是"整体重铸机"。
                你的旧代码是<b>原料</b>不是<b>地基</b>——AI 会把整块铁熔了按新需求重铸一把新剑，而不是在旧剑上焊个新把手。</p>
              <p>⚠️ <b>重写 ≠ 合并</b>：勾选的文件会被<b>整体重写</b>（不是"在第 100 行插 5 行"）。
                对外接口（函数名/类名/API 路由路径）会被强制保留，但内部特殊边界处理、性能 Hack、隐式全局变量可能被标准写法替换。</p>
              <p>⚠️ <b>"保持风格"是玄学</b>：最终代码看起来会像"AI 写的，但套了你原来的函数名"。生僻写法（元类/装饰器嵌套/猴子补丁）大概率被重写。</p>
              <p>⚠️ <b>无测试门禁可能失效</b>：老项目无 tests/ 时可跳过测试门禁——代码即使跑不通测试也能部署（通过率为估算值，非实测）。
                <b className="text-amber-300">登录/支付/权限类变更强烈建议不要跳过，自行手动测一遍。</b></p>
              <p>✅ <b>后悔药只有一颗</b>：不满意 → 「回滚 PRD」→ 从 imported/ 备份目录找回原件 → 重新勾选重写。
                试错成本 = 一次生成的时间，不要在生成结果上打补丁。</p>
            </div>
            <div className="flex gap-2 pt-2">
              <Button variant="primary" size="sm" onClick={() => { setManualAgreed(true); setShowManualModal(false); }}>
                同意以上规则，点击继续
              </Button>
              <Button variant="ghost" size="sm" onClick={() => { setManualAgreed(false); setShowManualModal(false); setShowImportPanel(false); }}>
                退出此功能
              </Button>
            </div>
          </div>
        </div>
      )}
      {/* L3: 合并审批界面（plan-app-factory-l3 §3.5/§4） */}
      {showRejectModal && (
        <div className="fixed inset-0 bg-black/70 z-[60] flex items-center justify-center p-4"
          onClick={() => setShowRejectModal(false)}>
          <div className="bg-dark-card border border-dark-border rounded-lg max-w-lg w-full p-5 text-xs space-y-3"
            onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-red-300">❌ 驳回重做</h3>
              <button onClick={() => setShowRejectModal(false)}
                className="p-1 rounded hover:bg-dark-hover text-gray-400 hover:text-gray-200 text-lg">✕</button>
            </div>
            <p className="text-gray-400">将清除当前阶段及其下游产物并重新生成。可填写改进要求（会作为反馈注入重新生成指令）：</p>
            <textarea
              value={rejectFeedback}
              onChange={e => setRejectFeedback(e.target.value)}
              placeholder="例如：请补充完整的验收标准；每个功能点需包含具体描述..."
              rows={4}
              className="w-full bg-dark-bg border border-dark-border rounded p-2 text-gray-200 text-xs resize-y focus:outline-none focus:border-primary/50"
            />
            <div className="flex justify-end gap-2 pt-1">
              <Button variant="ghost" size="sm" onClick={() => setShowRejectModal(false)}>取消</Button>
              <Button variant="primary" size="sm" onClick={() => { void doReject(); }} loading={rejecting}>确认驳回并重新生成</Button>
            </div>
          </div>
        </div>
      )}
      {showMergeReview && (
        <div className="fixed inset-0 bg-black/70 z-[60] flex items-center justify-center p-4"
          onClick={() => setShowMergeReview(false)}>
          <div className="bg-dark-card border border-dark-border rounded-lg max-w-3xl max-h-[85vh] overflow-y-auto p-5 text-xs space-y-3 w-full"
            onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-gray-100">🔀 合并审批（L3 增量模式）</h3>
              <Button variant="ghost" size="sm" onClick={() => setShowMergeReview(false)}>✕</Button>
            </div>
            {/* 影响面分析（§3.3） */}
            {mergeImpact?.auto_added?.length > 0 && (
              <div className="p-2 rounded bg-purple-500/10 border border-purple-500/30 text-[10px] text-purple-200">
                影响面分析：自动加入 {mergeImpact.auto_added.length} 个文件
                （{mergeImpact.auto_added.join('、')}）— 仅供参考，可在下方逐文件驳回
              </div>
            )}
            {/* L4 v1.5: 跨模块契约状态 */}
            {mergeCrossContracts && (
              mergeCrossContracts.broken?.length > 0 ? (
                <div className="p-2 rounded bg-red-500/10 border border-red-500/50 text-[10px] text-red-300 space-y-0.5">
                  <div className="font-semibold">⛔ 跨模块契约断裂 — 合并将被阻断（L4 v1.5 门禁）</div>
                  {mergeCrossContracts.broken.map((b: any, i: number) => (
                    <div key={i}>· {b.detail}</div>
                  ))}
                  <div className="text-red-300/70">请修复变更模块的对外接口后重新生成。</div>
                </div>
              ) : (
                <div className="p-2 rounded bg-green-500/10 border border-green-500/30 text-[10px] text-green-300">
                  ✓ 跨模块契约通过（依赖方引用的 {mergeCrossContracts.checked?.length || 0} 处端点/实体在新版本中存活）
                </div>
              )
            )}
            {/* 逐文件 diff 审批 */}
            {mergePreviews.length === 0 && (
              <div className="text-gray-400 text-[11px] py-4 text-center">无合并预览（流水线未产出新版本）</div>
            )}
            <div className="space-y-3">
              {mergePreviews.map(pv => {
                const approved = mergeDecisions[pv.path] === 'approved';
                const rejected = mergeDecisions[pv.path] === 'rejected';
                const syntaxOk = pv.syntax?.ok !== false;
                const interfaceOk = pv.interface?.ok !== false;
                const blocked = !syntaxOk || !interfaceOk;
                return (
                  <div key={pv.path} className={`rounded border p-2 ${blocked ? 'border-red-500/50 bg-red-500/5' : approved ? 'border-green-500/40 bg-green-500/5' : rejected ? 'border-gray-600 bg-dark-hover' : 'border-dark-border'}`}>
                    {/* P0-03: 确定性门禁阻断横幅 */}
                    {blocked && (
                      <div className="mb-1.5 p-1.5 rounded bg-red-500/15 border border-red-500/50 text-[10px] text-red-300">
                        ⛔ 确定性门禁阻断：{!syntaxOk ? `语法错误（${pv.syntax?.error}）` : ''}
                        {!interfaceOk ? `对外接口缺失（${(pv.interface?.missing || []).join(', ')}）` : ''}
                        — 该文件禁止通过，只能驳回
                      </div>
                    )}
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-[11px] text-gray-200">{pv.path}</span>
                      <span className="text-[10px] text-gray-500">
                        +{pv.changed_lines}/-{pv.unchanged_lines} 行
                      </span>
                      {!syntaxOk && <span className="text-[10px] text-red-400">❌ 语法: {pv.syntax?.error}</span>}
                      {!interfaceOk && (
                        <span className="text-[10px] text-red-400">
                          ❌ 接口缺失: {(pv.interface?.missing || []).join(', ')}
                        </span>
                      )}
                      <div className="ml-auto flex gap-1">
                        <Button variant="ghost" size="sm"
                          className={rejected ? '!bg-gray-600/40' : ''}
                          onClick={() => handleToggleMergeDecision(pv.path, 'rejected')}>驳回</Button>
                        <Button variant="primary" size="sm"
                          disabled={blocked}
                          className={approved ? '!bg-green-600/50' : ''}
                          onClick={() => handleToggleMergeDecision(pv.path, 'approved')}>
                          {approved ? '已通过 ✓' : '通过'}
                        </Button>
                      </div>
                    </div>
                    {/* diff 内容 — P1-04: formatting hunks folded by default */}
                    <pre className="mt-1.5 max-h-44 overflow-auto bg-black/40 rounded p-2 text-[10px] font-mono leading-tight">
                      {(pv.hunks || []).filter((h: any) => showFormatting || h.category !== 'formatting').map((h: any, i: number) => (
                        <div key={i}>
                          <div className={`${h.category === 'formatting' ? 'text-gray-500 italic' : 'text-blue-400'}`}>
                            {h.header}{h.category === 'formatting' ? '（格式噪音）' : ''}
                          </div>
                          {h.lines.map((l: string, j: number) => (
                            <div key={j} className={l.startsWith('+') ? 'text-green-400' : l.startsWith('-') ? 'text-red-400' : 'text-gray-500'}>{l}</div>
                          ))}
                        </div>
                      ))}
                      {!pv.hunks?.length && <div className="text-gray-600">（无 diff 内容）</div>}
                      {pv.logic_changes === 0 && pv.changed_lines > 0 && (
                        <div className="text-gray-600 mt-1">仅格式变动（空格/缩进/空行）</div>
                      )}
                    </pre>
                  </div>
                );
              })}
            </div>
            {mergePreviews.length > 0 && (
              <div className="flex gap-2 pt-2 border-t border-dark-border items-center">
                <label className="flex items-center gap-1 text-[10px] text-gray-400 cursor-pointer">
                  <input type="checkbox" checked={showFormatting} onChange={e => setShowFormatting(e.target.checked)} />
                  显示格式噪音
                </label>
                {mergePreviews.some(p => mergeDecisions[p.path] === 'rejected') ? (
                  <Button variant="secondary" size="sm" onClick={handleRegenerateAfterReject}>
                    ♻️ 驳回文件需重新生成（全部文件）
                  </Button>
                ) : (
                  <Button variant="primary" size="sm" onClick={handleApplyMerge} loading={applyingMerge}
                    disabled={!mergePreviews.every(p => mergeDecisions[p.path] === 'approved')}>
                    应用合并（{mergePreviews.filter(p => mergeDecisions[p.path] === 'approved').length}/{mergePreviews.length} 已通过）
                  </Button>
                )}
                <Button variant="ghost" size="sm" onClick={() => { setMergeDecisions({}); setShowMergeReview(false); }}>取消</Button>
                <span className="ml-auto text-[10px] text-gray-500">原子化：全部通过才应用；驳回 → 重新生成</span>
              </div>
            )}
          </div>
        </div>
      )}
    </motion.div>
  );
};

// ── Main Factory Page ──
const FactoryPage: React.FC = () => {
  const nav = useNavigate();
  const [searchParams] = useSearchParams();
  // FDE 旁路：同页打开工厂时带 returnTo=fde，避免第二套驾驶舱无返回口
  const fdeReturnHref = useMemo(() => {
    const ret = (searchParams.get('returnTo') || '').trim().toLowerCase();
    if (ret !== 'fde') return '';
    const step = (searchParams.get('step') || '').trim();
    return `/diagnostics/fde${step ? `?step=${encodeURIComponent(step)}` : ''}`;
  }, [searchParams]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [deployedApps, setDeployedApps] = useState<any[]>([]);
	const [loadingApps, setLoadingApps] = useState(true);
	const [projectStates, setProjectStates] = useState<Record<string, string>>({});
	const [projectPassRates, setProjectPassRates] = useState<Record<string, number>>({});
  const [projectStuckHints, setProjectStuckHints] = useState<Record<string, string>>({});
  /** 顾问用：阶段名｜hopLine｜whyStuck（短），避免只塞 56 字卡片 hint */
  const [projectObsBrief, setProjectObsBrief] = useState<Record<string, {
    stageLabel: string;
    stageId: string;
    hopLine: string;
    whyStuck: string;
  }>>({});
	const [desc, setDesc] = useState('');
	const [appName, setAppName] = useState('');
  const [creating, setCreating] = useState(false);
  const [selectedProject, setSelectedProject] = useState<ProjectItem | null>(null);
  const [selectedApp, setSelectedApp] = useState<string>('');

  const loadAll = useCallback(async () => {
    setLoadingApps(true);
    try {
      const p = await projectApi.list();
	      if (p?.projects) {
	        setProjects(p.projects);
	        // ── v3.1: fetch real-time pipeline phase from Core ──
	        const states: Record<string, string> = {};
	        const rates: Record<string, number> = {};
          const stuck: Record<string, string> = {};
          const obsBrief: Record<string, { stageLabel: string; hopLine: string; whyStuck: string }> = {};
	        await Promise.all(p.projects.map(async (prj: ProjectItem) => {
	          try {
	            const st = await projectApi.getState(prj.project_id);
            const state = ((st as any)?.state || {}) as Record<string, unknown>;
            // 为什么：假 done 归一成 paused/incomplete；禁止映射 failed（否则角标/底栏互相打架）
            const phase = normalizeFactoryListPhase(
              String(state.phase || (st as any)?.phase || ''),
              state,
            );
            states[prj.project_id] = phase; // always set, even if empty (frontend handles 'loading')
	            const tr = state.test_report as { raw_output?: string } | undefined;
              // 为什么：仅真 done 才挂通过率；旧 lastTestReport 不能把 incomplete 抬成「已完成」
              if (phase === 'done' && tr?.raw_output) {
	              try {
	                const trj = JSON.parse(tr.raw_output);
	                if (trj.meta?.pass_rate != null) rates[prj.project_id] = trj.meta.pass_rate;
	              } catch {}
	            }
              if (phase === 'done' && rates[prj.project_id] == null) {
                try {
                  const last = await projectApi.getLastTestReport(prj.project_id);
                  const meta = (last as any)?.meta || (last as any)?.report?.meta;
                  if (meta?.pass_rate != null) rates[prj.project_id] = meta.pass_rate;
                } catch { /* no report yet */ }
              }
              // List-card stuck hint for failed / HITL / incomplete (reuse runObsSnapshot; soft-fail)
              if (isStoppedPhase(phase) || isHitlWaitPhase(phase) || phase === 'incomplete') {
                try {
                  let promotion = null;
                  try {
                    promotion = await projectApi.getPromotion(prj.project_id);
                  } catch { /* soft */ }
                  const stages = (prj.team_stages || []) as StageLite[];
                  const snap = buildRunObsSnapshot(state, stages, promotion);
                  const hint = formatCardStuckHint(snap);
                  if (hint) stuck[prj.project_id] = hint;
                  obsBrief[prj.project_id] = {
                    stageLabel: String(snap.stageLabel || '').slice(0, 40),
                    stageId: String(snap.stageId || '').slice(0, 64),
                    hopLine: String(snap.hopLine || '').slice(0, 80),
                    whyStuck: String(snap.whyStuck || '').slice(0, 120),
                  };
                } catch { /* skip hint */ }
              }
	          } catch { /* skip */ }
	        }));
	        setProjectStates(states);
          setProjectStuckHints(stuck);
          setProjectObsBrief(obsBrief);
          // 为什么：假 done 归一后必须清掉旧 pass_rate，否则角标/底栏仍像「已结束（未测真）」
          setProjectPassRates(rates);
	      }
    } catch { /* keep existing state, retry on next loadAll */ }
    try {
      const d = await appApi.list();
      if (d?.apps) setDeployedApps(d.apps);
    } catch { /* keep existing state */ }
    setLoadingApps(false);
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  // P2-4: 向数字人上报应用工厂实时状态（项目数/阶段/通过率/卡顿提示）
  useEffect(() => {
    const stageCount: Record<string, number> = {};
    Object.values(projectStates).forEach((ph: string) => {
      const key = ph || 'unknown';
      stageCount[key] = (stageCount[key] || 0) + 1;
    });
    const runningCount = Object.values(projectStates).filter(ph => ['executing', 'running', 'pending'].includes(ph)).length;
    const doneCount = Object.values(projectStates).filter(ph => ['done', 'completed'].includes(ph)).length;
    const failedCount = Object.values(projectStates).filter(ph => ph === 'failed').length;
    const hitlCount = Object.values(projectStates).filter(ph => isHitlWaitPhase(ph)).length;
    const stuckSamples = Object.entries(projectStuckHints)
      .slice(0, 3)
      .map(([id, hint]) => {
        const name = projects.find((p) => p.project_id === id)?.name || id.slice(0, 8);
        return `${name}: ${hint}`;
      });
    const avgPassRate = Object.values(projectPassRates).length
      ? Math.round(Object.values(projectPassRates).reduce((a, b) => a + (b || 0), 0) / Object.values(projectPassRates).length * 100) / 100
      : undefined;
    // 短实况供顾问答「做到哪/下一步」；禁止塞 howto 说明书（pageData 边界）
    const projectsBrief = projects.slice(0, 5).map((p) => {
      const phase = projectStates[p.project_id] || 'unknown';
      const rate = projectPassRates[p.project_id];
      const rateBit = rate != null ? `|通过率${Math.round(rate * 100)}%` : '';
      return `${(p.name || p.project_id).slice(0, 40)}|${phase}${rateBit}`;
    });
    const draftDesc = desc.trim().slice(0, 80) || undefined;
    const selId = selectedProject?.project_id;
    const selObs = selId ? projectObsBrief[selId] : undefined;
    let factoryNext = '先填写需求描述，再点「开始构建」';
    if (selectedProject) {
      const ph = projectStates[selectedProject.project_id] || 'unknown';
      const stuck = projectStuckHints[selectedProject.project_id];
      const stageBit = selObs?.stageLabel ? `·${selObs.stageLabel}` : '';
      if (isHitlWaitPhase(ph)) {
        // 为什么：暂停态正确动作是审批通过，不是背 N≥20；续跑常再次停在同一阶段；阶段名用 runObs，禁写死测试经理
        const stageName = selObs?.stageLabel || '当前阶段';
        factoryNext = (
          `当前「${selectedProject.name}」·${stageName}人审暂停：先「✅ 审批通过」放行该阶段产出，或「驳回重做」`
        ).slice(0, 120);
      } else {
        factoryNext = stuck
          ? `当前「${selectedProject.name}」${stuck}`.slice(0, 120)
          : `当前「${selectedProject.name}」阶段=${ph}${stageBit}`.slice(0, 120);
      }
    } else if (draftDesc) {
      factoryNext = '草稿未入流水线；填完后点「开始构建」';
    } else if (projects.length > 0) {
      factoryNext = '可点「我的应用」卡片看阶段，或新建后再点「开始构建」';
    }
    // 为什么：短一行钉死全厂计数，审计 400 字摘也能保住；hop 只报实测 hopLine，禁止背 N≥20 门阈值
    const factoryStatusLine =
      `项目${projects.length}|跑中${runningCount}|完成${doneCount}|暂停${hitlCount}|失败${failedCount}|部署${deployedApps.length}`;
    reportPageData('/app/factory', {
      screen: fdeReturnHref
        ? '应用工厂（FDE 旁路任务）：做完请返回 FDE 工作台；勿在此当第二套 FDE 驾驶舱'
        : '应用工厂：交付流水线，不是工作区 Agent 页；阶段名以本页当前项目阶段实况为准，无固定诊断/试点链',
      fromFdeReturn: Boolean(fdeReturnHref) || undefined,
      factoryStatusLine,
      projectCount: projects.length,
      deployedAppCount: deployedApps.length,
      stageCount,
      running: runningCount,
      done: doneCount,
      failed: failedCount,
      paused: hitlCount,
      awaitingApproval: hitlCount,
      stuckHintCount: Object.keys(projectStuckHints).length,
      stuckHints: stuckSamples.length ? stuckSamples : undefined,
      avgPassRate,
      selectedProject: selectedProject?.name || undefined,
      selectedProjectPhase: selectedProject ? (projectStates[selectedProject.project_id] || undefined) : undefined,
      selectedStageLabel: selObs?.stageLabel || undefined,
      selectedHopLine: selObs?.hopLine || undefined,
      selectedWhyStuck: selObs?.whyStuck || undefined,
      projectsBrief: projectsBrief.length ? projectsBrief : undefined,
      draftDesc,
      应用工厂下一步: factoryNext,
      ...(() => {
        const ph = selectedProject
          ? (projectStates[selectedProject.project_id] || '')
          : '';
        const place = describeRebuildActionPlacement({
          phase: ph || undefined,
          selected: Boolean(selectedProject),
        });
        return {
          rebuildActionLabel: place.label,
          rebuildActionWhere: place.where,
          rebuildActionVisible: place.visible,
          // 顾问禁近义：全厂唯一文案；位置见 rebuildActionWhere
          factoryStopHint: (
            `本页无「终止/取消」专用钮；执行中卡住可点「${FORCE_REBUILD_FROM_START_LABEL}」；`
            + `卡住/人审后「${REBUILD_FROM_START_LABEL}」位置：${place.where}；`
            + `「全部清空」会删项目，不是温和停止`
          ),
        };
      })(),
    });
    return () => clearPageData('/app/factory');
  }, [projects, deployedApps, projectStates, projectPassRates, projectStuckHints, projectObsBrief, selectedProject, fdeReturnHref, desc]);

  const create = async () => {
    if (!desc.trim()) { toast.warning('请输入应用描述'); return; }
    setCreating(true);
    try {
      const project = await projectApi.create({ name: desc.trim().slice(0, 30) || '新项目', description: desc.trim(), app_name: appName.trim() || undefined });
      setDesc('');
      setAppName('');
      toast.success('项目已创建');
      setSelectedProject(project);
      loadAll();
    } catch (e) { toastGateError(e, '创建失败'); }
    finally { setCreating(false); }
  };

  const handleDelete = async (e: React.MouseEvent, project: ProjectItem) => {
    e.stopPropagation();
    if (!confirm(`确定要删除「${project.name}」吗？此操作不可撤销。`)) return;
    try {
      await projectApi.delete(project.project_id);
      toast.success('项目已删除');
      if (selectedProject?.project_id === project.project_id) setSelectedProject(null);
      loadAll();
    } catch (err) { toastGateError(err, '删除失败'); }
  };

  const getStatus = (p: ProjectItem) => {
    const phase = projectStates[p.project_id]; // No fallback to old runs[].phase — state endpoint is authoritative
    if (!phase) return { label: '获取中...', color: 'text-gray-500', bg: 'bg-gray-500/10', phase: 'loading' };
    // 为什么：角标 label 与底栏 phase 必须同族；禁止「已结束…」配 phase=failed →「执行失败」
    if (phase === 'incomplete') {
      return { label: '未完成', color: 'text-amber-400', bg: 'bg-amber-500/10', phase: 'incomplete' };
    }
    if (phase === 'done') {
      return { label: '已完成', color: 'text-green-400', bg: 'bg-green-500/10', phase: 'done' };
    }
    if (phase === 'expired') return { label: '已过期', color: 'text-gray-400', bg: 'bg-gray-500/10', phase: 'expired' };
    if (phase === 'failed') return { label: '失败', color: 'text-red-400', bg: 'bg-red-500/10', phase: 'failed' };
    if (phase === 'cancelled') return { label: '已取消', color: 'text-amber-400', bg: 'bg-amber-500/10', phase: 'cancelled' };
    if (isHitlWaitPhase(phase)) return { label: '等待审批', color: 'text-amber-400', bg: 'bg-amber-500/10', phase: 'paused' };
    if (phase === 'pending') return { label: '已中断', color: 'text-amber-400', bg: 'bg-amber-500/10', phase: 'pending' };
    if (phase === 'team_ready' || phase === 'dialogue' || phase === 'idle') {
      return { label: phase === 'dialogue' ? '需求对话' : '待构建', color: 'text-gray-400', bg: 'bg-gray-500/10', phase: 'dialogue' };
    }
    return { label: '构建中', color: 'text-blue-400', bg: 'bg-blue-500/10', phase: 'executing' };
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      {fdeReturnHref ? (
        <div className="sticky top-0 z-30 -mx-6 -mt-6 px-4 py-2.5 border-b border-amber-800/50 bg-amber-950/95 backdrop-blur-sm text-amber-50 text-xs flex flex-wrap items-center gap-x-3 gap-y-1 shadow-sm">
          <span className="font-medium text-amber-100">FDE 旁路任务 · 应用工厂</span>
          <span className="text-amber-100/80">
            主线仍在 FDE 工作台。这里只推进应用流水线；做完请返回，不要在侧栏再开一套 FDE。
          </span>
          <Link
            to={fdeReturnHref}
            className="ml-auto inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-sky-600 hover:bg-sky-500 text-white text-[11px] font-semibold"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            返回 FDE 工作台
          </Link>
        </div>
      ) : null}
      {/* ── Create Section ── */}
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="bg-dark-card border border-dark-border rounded-xl p-5">
        <h2 className="text-lg font-bold text-gray-100 mb-3">新建应用
          <a href="/docs?path=design/ai-app-factory.md" target="_blank" className="ml-2 text-xs text-gray-500 hover:text-primary font-normal underline underline-offset-2">
            📖 设计文档
          </a>
        </h2>
        <p className="text-sm text-gray-400 mb-3">用自然语言描述你想要构建的应用，AI 将自动完成需求分析、架构设计和代码生成</p>
        <DeliveryTiersHint variant="factory" className="mb-3" />
        <Textarea
          value={desc}
          onChange={e => setDesc(e.target.value)}
          placeholder="例如：构建一个视频解析平台，支持上传、转码、AI 摘要生成..."
          rows={3}
          className="mb-3"
        />
        <input
          value={appName}
          onChange={e => setAppName(e.target.value)}
          placeholder="应用英文名（可选，如 video_parser）"
          className="mb-3 w-full bg-dark-bg border border-dark-border rounded-lg px-3 py-2 text-sm text-gray-200 outline-none focus:border-blue-500/50"
        />
        <Button variant="primary" onClick={create} loading={creating} icon={<Plus className="w-4 h-4" />}>
          开始构建
        </Button>
      </motion.div>

      {/* ── Projects + Apps Grid ── */}
      <div>
        <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wide mb-3">
          我的应用 ({projects.length + deployedApps.length})
          {projects.length > 0 && (
            <button
              onClick={async (e) => {
                e.stopPropagation();
                if (!confirm(`确定要删除全部 ${projects.length} 个项目吗？此操作不可撤销。`)) return;
                try {
                  await projectApi.batchDelete({ project_ids: projects.map(p => p.project_id) });
                  toast.success(`已删除 ${projects.length} 个项目`);
                  setSelectedProject(null);
                  loadAll();
                } catch (err) { toastGateError(err, '批量删除失败'); }
              }}
              className="ml-2 text-[10px] text-red-400 hover:text-red-300 hover:underline transition-colors"
            >
              全部清空
            </button>
          )}
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {/* Projects */}
          {projects.map(p => {
            const status = getStatus(p);
            const lastRun = p.runs?.[p.runs.length - 1];
            const hasLiveRate = projectPassRates[p.project_id] != null;
            // 为什么：假 done 的 runs[].pass_rate=0 不得冒充测真；仅真 done 才回退 lastRun
            const passRate = status.phase === 'done'
              ? (projectPassRates[p.project_id] ?? lastRun?.pass_rate ?? null)
              : (projectPassRates[p.project_id] ?? null);
            const hasPrd = !!(p as any).confirmed_prd;
            return (
              <motion.div
                key={p.project_id} layout
                whileHover={{ y: -1 }}
                className="rounded-lg border border-dark-border bg-dark-card p-4 cursor-pointer hover:border-primary/40 transition-colors"
                onClick={() => setSelectedProject(p)}
              >
                <div className="flex items-start justify-between mb-2">
                  <div className="min-w-0 max-w-[200px]">
                    <h4 className="text-sm font-medium text-gray-100 truncate">{p.name}</h4>
                    {p.app_name ? (
                      <div className="text-[10px] text-gray-500 font-mono truncate mt-0.5" title="应用英文名">
                        {p.app_name}
                      </div>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-1 flex-shrink-0">
                    <button
                      onClick={e => handleDelete(e, p)}
                      className="p-1 rounded hover:bg-red-500/20 text-gray-600 hover:text-red-400 transition-colors"
                      title="删除项目"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                    <span className={`text-[10px] px-1.5 py-0.5 rounded ${status.bg} ${status.color}`}>{status.label}</span>
                  </div>
                </div>
                <p className="text-xs text-gray-500 line-clamp-2 mb-2">{p.description}</p>
                <div className="flex items-center gap-2 text-[10px] text-gray-600 mb-2">
                  <Clock className="w-3 h-3" />
                  <span>{p.created_at?.slice(0, 10)}</span>
                  {p.runs?.length ? <span>· {p.runs.length} 次运行</span> : null}
                </div>

                {/* ── Phase-dependent footer ── */}
                {status.phase === 'dialogue' && (
                  <div className="flex items-center gap-2 pt-2 border-t border-dark-border">
                    {hasPrd ? (
                      <>
                        <span className="text-[10px] text-green-400 flex items-center gap-1"><CheckCircle className="w-3 h-3" />PRD 就绪</span>
                        <button onClick={async (e) => { e.stopPropagation(); setSelectedProject(p); }} className="ml-auto text-[10px] px-2 py-1 rounded bg-primary/20 text-primary hover:bg-primary/30 transition-colors">查看详情</button>
                      </>
                    ) : (
                      <span className="text-[10px] text-gray-500 flex items-center gap-1"><Clock className="w-3 h-3" />需要完成PM对话</span>
                    )}
                  </div>
                )}
                {status.phase === 'executing' && (
                  <div className="pt-2 border-t border-dark-border space-y-1">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 h-1 bg-gray-700 rounded-full overflow-hidden">
                        <div className="h-full bg-blue-500 rounded-full animate-pulse" style={{ width: '45%' }} />
                      </div>
                      <button
                        type="button"
                        onClick={async (e) => {
                          e.stopPropagation();
                          if (!confirm(`当前仍在执行中。${FORCE_REBUILD_FROM_START_LABEL}会打断当前进度，确定？`)) return;
                          try {
                            await projectApi.rebuild(p.project_id);
                            toast.success(`${FORCE_REBUILD_FROM_START_LABEL}已触发`);
                            loadAll();
                          } catch (err) {
                            toastGateError(err, `${REBUILD_FROM_START_LABEL}失败`);
                          }
                        }}
                        className="flex-shrink-0 text-[10px] px-2 py-1 rounded bg-primary/20 text-primary hover:bg-primary/30 transition-colors"
                        title={`执行卡住时${FORCE_REBUILD_FROM_START_LABEL}`}
                      >
                        🔄 {FORCE_REBUILD_FROM_START_LABEL}
                      </button>
                    </div>
                    <span className="text-[10px] text-blue-400">
                      {projectStuckHints[p.project_id] || `构建中…（久未结束可点${FORCE_REBUILD_FROM_START_LABEL}）`}
                    </span>
                  </div>
                )}
                {status.phase === 'done' && (
                  <div className="flex items-center gap-2 pt-2 border-t border-dark-border">
                    <span className="text-[10px] text-green-400 flex items-center gap-1">
                       <CheckCircle className="w-3 h-3" />
                       {passRate != null && (hasLiveRate || passRate > 0)
                         ? `通过率 ${Number(passRate).toFixed(0)}%`
                         : '暂无测真通过率'}
                    </span>
                    <button onClick={async (e) => {
                      e.stopPropagation();
                      try {
                        const r = await projectApi.deployToApp(p.project_id);
                        const preview =
                          (r as any)?.preview_url ||
                          `/app/apps/${p.project_id}?embed=1`;
                        setSelectedApp(
                          typeof preview === 'string' && preview.includes('/app/sessions/')
                            ? `/app/apps/${p.project_id}?embed=1`
                            : preview
                        );
                        toast.success('部署成功，已打开预览');
                      } catch (err) {
                        toastGateError(err, '预览失败');
                      }
                    }}
                      className="ml-auto text-[10px] px-2 py-1 rounded bg-green-500/20 text-green-400 hover:bg-green-500/30 transition-colors flex items-center gap-1">
                      <ExternalLink className="w-3 h-3" />预览
                    </button>
                  </div>
                )}
                {status.phase === 'incomplete' && (
                  <div className="pt-2 border-t border-dark-border space-y-1">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="text-[10px] text-amber-400 flex items-center gap-1 min-w-0">
                        <Clock className="w-3 h-3 flex-shrink-0" />
                        <span className="truncate" title={projectStuckHints[p.project_id] || projectObsBrief[p.project_id]?.whyStuck || ''}>
                          {projectStuckHints[p.project_id]
                            || projectObsBrief[p.project_id]?.whyStuck
                            || '流水线未跑完（非失败）'}
                        </span>
                      </span>
                      <div className="ml-auto flex-shrink-0 flex items-center gap-1">
                        {projectObsBrief[p.project_id]?.stageId ? (
                          <button
                            type="button"
                            onClick={async (e) => {
                              e.stopPropagation();
                              const brief = projectObsBrief[p.project_id];
                              if (!brief?.stageId) return;
                              try {
                                await projectApi.resumeFromStage(p.project_id, brief.stageId);
                                toast.success(`已从「${brief.stageLabel || brief.stageId}」继续`);
                                loadAll();
                              } catch (err) { toastGateError(err, '继续失败'); }
                            }}
                            className="text-[10px] px-2 py-1 rounded bg-primary/20 text-primary hover:bg-primary/30 transition-colors"
                            title="保留已有产物，从卡住处接着跑"
                          >
                            ▶ 继续
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={async (e) => {
                            e.stopPropagation();
                            if (!confirm(`将从第一步${REBUILD_FROM_START_LABEL}，已有产物可能被覆盖。确定？`)) return;
                            try {
                              await projectApi.rebuild(p.project_id);
                              toast.success(`${REBUILD_FROM_START_LABEL}已触发`);
                              loadAll();
                            } catch (err) { toastGateError(err, `${REBUILD_FROM_START_LABEL}失败`); }
                          }}
                          className="text-[10px] px-2 py-1 rounded bg-dark-border/60 text-gray-300 hover:bg-dark-border transition-colors"
                          title="从第一步重新跑完整条流水线"
                        >
                          🔄 {REBUILD_FROM_START_LABEL}
                        </button>
                      </div>
                    </div>
                  </div>
                )}
                {(status.phase === 'failed' || status.phase === 'cancelled' || status.phase === 'pending') && (
                  <div className="pt-2 border-t border-dark-border space-y-1">
                    <div className="flex items-center gap-2">
                      <span className={`text-[10px] flex items-center gap-1 ${status.phase === 'failed' ? 'text-red-400' : 'text-amber-400'}`}>
                        {status.phase === 'failed' ? <XCircle className="w-3 h-3" /> : <Clock className="w-3 h-3" />}
                        {status.phase === 'cancelled'
                          ? '已取消'
                          : status.phase === 'pending'
                            ? '已中断'
                            : (projectStuckHints[p.project_id] || lastRun?.error?.slice(0, 30) || '执行失败')}
                      </span>
                      <button
                        type="button"
                        onClick={async (e) => {
                          e.stopPropagation();
                          try {
                            await projectApi.rebuild(p.project_id);
                            toast.success(`${REBUILD_FROM_START_LABEL}已触发`);
                            loadAll();
                          } catch (err) { toastGateError(err, `${REBUILD_FROM_START_LABEL}失败`); }
                        }}
                        className="ml-auto flex-shrink-0 text-[10px] px-2 py-1 rounded bg-primary/20 text-primary hover:bg-primary/30 transition-colors"
                        title="从第一步重新跑完整条流水线"
                      >
                          🔄 {REBUILD_FROM_START_LABEL}
                      </button>
                    </div>
                    {status.phase === 'failed' && projectStuckHints[p.project_id] ? (
                      <div className="text-[10px] text-gray-500">打开详情见「跑到哪 / 为何卡」</div>
                    ) : null}
                  </div>
                )}
                {status.phase === 'paused' && (
                  <div className="pt-2 border-t border-dark-border space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] text-amber-400 flex items-center gap-1 min-w-0">
                        <Clock className="w-3 h-3 flex-shrink-0" />
                        <span className="truncate">
                          {projectStuckHints[p.project_id] || '等待审批'}
                        </span>
                      </span>
                      <button
                        onClick={async (e) => {
                          e.stopPropagation();
                          try {
                            await projectApi.rebuild(p.project_id);
                            toast.success(`${REBUILD_FROM_START_LABEL}已触发`);
                            loadAll();
                          } catch (err) { toastGateError(err, `${REBUILD_FROM_START_LABEL}失败`); }
                        }}
                        className="ml-auto flex-shrink-0 text-[10px] px-2 py-1 rounded bg-primary/20 text-primary hover:bg-primary/30 transition-colors"
                        title="从第一步重新跑完整条流水线"
                      >
                        🔄 {REBUILD_FROM_START_LABEL}
                      </button>
                    </div>
                  </div>
                )}
              </motion.div>
            );
          })}

          {/* Deployed Apps */}
          {deployedApps.map((a: any) => (
            <motion.div
              key={a.id || a.app_id}
              layout
              whileHover={{ y: -1 }}
              className="rounded-lg border border-green-500/30 bg-green-500/5 p-4 cursor-pointer hover:border-green-400/50 transition-colors"
              onClick={() => {
                const pid = (a.id || a.app_id || '').replace('factory_', '');
                const raw = a.app_url || `/app/apps/${pid}`;
                const base =
                  typeof raw === 'string' && raw.includes('/app/sessions/')
                    ? `/app/apps/${pid}`
                    : raw;
                setSelectedApp(
                  base.includes('embed=')
                    ? base
                    : `${base}${base.includes('?') ? '&' : '?'}embed=1`
                );
              }}
            >
              <div className="flex items-start justify-between mb-2">
                <h4 className="text-sm font-medium text-gray-100 truncate">{a.name || a.app_id}</h4>
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-green-500/10 text-green-400">✅ 已部署</span>
              </div>
              <p className="text-xs text-gray-500 line-clamp-2 mb-2">{a.description || a.mode || '已部署应用'}</p>
              <div className="flex items-center gap-1 text-[10px] text-green-400">
                <ExternalLink className="w-3 h-3" /> 打开预览
              </div>
            </motion.div>
          ))}
        </div>

        {projects.length === 0 && deployedApps.length === 0 && !loadingApps && (
          <div className="text-center py-12 text-gray-500">
            <p className="text-lg mb-2">还没有应用</p>
            <p className="text-sm">在上方输入需求描述，开始构建你的第一个应用</p>
          </div>
        )}
        {loadingApps && projects.length === 0 && deployedApps.length === 0 && (
          <div className="text-center py-12 text-gray-500">
            <Loader2 className="w-6 h-6 animate-spin mx-auto mb-3" />
            <p className="text-sm">加载中...</p>
          </div>
        )}
        </div>

      {/* ── Project Detail Panel ── */}
      {selectedProject && (
        <ProjectPanel
          project={selectedProject}
          onClose={() => setSelectedProject(null)}
          onRefresh={loadAll}
          onPhaseSync={(pid, ph) => {
            // 为什么：详情轮询到 paused 时列表卡仍可能停在旧 done，必须回写
            setProjectStates((prev) => (prev[pid] === ph ? prev : { ...prev, [pid]: ph }));
          }}
        />
      )}

      {/* ── Deployed App Preview ── */}
      {selectedApp && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4" onClick={() => setSelectedApp('')}>
          <div className="bg-dark-card border border-dark-border rounded-xl w-full max-w-5xl h-[85vh] flex flex-col overflow-hidden" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between p-3 border-b border-dark-border">
              <span className="text-sm text-gray-300">应用预览</span>
              <div className="flex gap-2">
                <a
                  href={selectedApp.replace(/([?&])embed=1(&)?/, '$1').replace(/[?&]$/, '') || selectedApp}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-primary flex items-center gap-1"
                >
                  <ExternalLink className="w-3 h-3" />新窗口打开
                </a>
                <Button variant="ghost" size="sm" onClick={() => setSelectedApp('')}>✕</Button>
              </div>
            </div>
            <iframe src={selectedApp} className="flex-1 border-0" title="应用预览" />
          </div>
        </motion.div>
      )}
    </div>
  );
};

export default FactoryPage;
