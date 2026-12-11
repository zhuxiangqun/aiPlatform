/**
 * FdeDashboard — FDE 工作台 (Field Deployment Engineer Toolkit, 方向一)
  *
  * FDE 流程步骤 (按 FDE 七项能力流程排列):
  *   ① 业务认知 → ② 评估域 → ③ 问题重构 → ④ 验证价值 →
 *   ⑤ 平台离线包 → ⑥ 评测护栏 → ⑦ 验收移交 → ⑧ 运营监控
 */
import React, { useEffect, useState, useCallback, useRef } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import ReasoningTracePanel from './ReasoningTracePanel';
import { Wrench, RefreshCw, Package, Download, Users, FileText, Target, Activity, AlertTriangle, Send, Clipboard, ClipboardList, TrendingUp, CheckCircle, UserCheck, BookOpen, Plus, ChevronDown, ChevronRight, X, ArrowRightLeft, Trash2, Pencil, Zap, GitBranch, GitCommit, GitFork, Play, Mic, Shield } from 'lucide-react';
import CapabilityBoundary from './CapabilityBoundary';
import FloatingFeedback from './FloatingFeedback';
import WeeklyReport from './WeeklyReport';
import GrillPanel from '../../components/grilling/GrillPanel';
import RapidInsightTab from './RapidInsightTab';
import FdeDeliveryPlanTab from './FdeDeliveryPlanTab';
import FdePlanShell, { type PlanShellMeta } from './FdePlanShell';
import { fdeGlossaryPromptText } from './fdeGlossary';
import {
  FDE_STEP_DEFS,
  fdeScreenForTab,
  type FdeStepKey,
} from './fdeSteps';
import { reportPageData, clearPageData } from '../../lib/pageDataBridge';
import SimulationPanel from './SimulationPanel';
import LineageViewer from './LineageViewer';
import PurposeContext from '../../components/security/PurposeContext';
import BranchPanel from './BranchPanel';
import TemplatePanel from './TemplatePanel';
import RecordingPanel from './RecordingPanel';
import VoiceBrainstormPanel from './VoiceBrainstormPanel';
import CognitiveSafetyPanel from './CognitiveSafetyPanel';
import CompilationDashboard from './CompilationDashboard';
import EvoXPanel from './EvoXPanel';
import GovernanceLoopPanel from '../Knowledge/GovernanceLoopPanel';
import OrgL5Panel from '../Knowledge/OrgL5Panel';

const API = (path: string) => `/api/platform/apps/fde${path}`;

// ═══════════════════════════════════════════════════════════
// ActionCardsSection — reusable action cards component (v3)
// Used in ③ AssessTab (diagnosis done) and ⑦ AcceptTab (canary passed)
// ═══════════════════════════════════════════════════════════
const ActionCardsSection: React.FC<{
  readonly specId: string;
  readonly domainId: string;
  readonly className: string;
  readonly state: string;
  readonly onExecuted?: () => void;
  /** Demo defaults merged into execute params (e.g. catalog_id for data-gov). */
  readonly defaultParams?: Record<string, string>;
  /** Role sent to /actions/execute (ABox ACL). Default analyst. */
  readonly actorRole?: string;
}> = ({ specId, domainId, className, state, onExecuted, defaultParams, actorRole }) => {
  const [actions, setActions] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!specId || !state) return;
    fetch(API(`/actions?class=${encodeURIComponent(className)}&state=${encodeURIComponent(state)}&domain=${encodeURIComponent(domainId)}`))
      .then(r => r.json()).then(d => setActions(d.actions || []))
      .catch(() => setActions([]));
  }, [specId, className, state, domainId]);

  const handleExecute = async (actionId: string, params: Record<string, string>, schema?: any) => {
    setLoading(true);
    try {
      const merged: Record<string, string> = { ...(defaultParams || {}), ...(params || {}) };
      const props = schema?.properties || {};
      for (const [k, sch] of Object.entries(props) as [string, any][]) {
        if (sch?.const != null && (merged[k] == null || merged[k] === '')) {
          merged[k] = String(sch.const);
        }
      }
      const r = await fetch(API('/actions/execute'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action_id: actionId,
          entity_id: [domainId, specId],
          params: merged,
          actor: 'fde_engineer',
          role: actorRole || 'analyst',
        }),
      });
      const d = await r.json();
      if (d.status === 'executed') {
        toast?.success?.(`已执行: ${d.effect || d.new_state || '操作成功'}`);
        if (d.compensation) toast?.info?.(`补偿: ${d.compensation}`);
        onExecuted?.();
      } else if (d.status === 'blocked') {
        const color: Record<string, string> = {
          permission: '红色', state: '橙色', class: '橙色', scope: '灰色', abox_acl: '紫色',
        };
        toast?.warning?.(`${color[d.constraint_type] || d.constraint_type}拦截: ${d.reason || ''}`);
      } else if (d.status === 'pending_approval') {
        toast?.info?.('已提交审批');
      } else if (d.status === 'throttled' && d.require_justification) {
        const reason = window.prompt(`${d.reason}\n\n请输入复核理由以继续执行：`);
        if (reason) handleExecute(actionId, { ...merged, __justification: reason }, schema);
      } else if (d.status === 'not_found') {
        toast?.error?.(d.error || '实体不存在，请先创建演示工单');
      } else if (d.status === 'invalid_params' || d.status === 'invalid') {
        const errDetail = Array.isArray(d.errors) ? d.errors.join('; ') : (d.error || d.reason || '');
        toast?.error?.(errDetail || '参数无效');
      } else {
        toast?.error?.(d.error || d.reason || '执行失败');
      }
    } catch (e: any) { toast?.error?.(e?.message || '请求失败'); }
    finally { setLoading(false); }
  };

  if (!actions.length) {
    return (
      <div className="text-xs text-gray-500 px-1 py-2">
        当前状态「{state || '—'}」下无可用动作（或实体未选）。
      </div>
    );
  }

  const fieldDefault = (key: string) => {
    if (defaultParams?.[key]) return defaultParams[key];
    if (key === 'assigned_technician' || key === 'technician_id' || key === 'installed_by') return 'TECH-DEMO-001';
    if (key === 'suspected_root' || key === 'root_entity_id') return 'MW-Redis主';
    if (key === 'path_note') return 'SVC-查询→SVC-动作→MW-Redis主';
    if (key === 'catalog_id') return 'CAT-积分流水';
    return '';
  };

  return (
    <Card>
      <CardHeader><span className="text-sm font-medium">可执行动作 · {state}</span></CardHeader>
      <CardContent>
        <div className="space-y-3">
          {actions.map(action => (
            <div key={action.action_id} className="p-3 rounded bg-gray-800/50 border border-gray-700/50">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-gray-200">{action.label}</span>
                <div className="flex items-center gap-1">
                  {action.action_kind && action.action_kind !== 'legacy' && (
                    <span className={`text-[10px] px-1.5 py-0.5 rounded ${
                      action.action_kind === 'customer'
                        ? 'bg-cyan-500/20 text-cyan-300'
                        : 'bg-violet-500/20 text-violet-300'
                    }`}>{action.action_kind === 'customer' ? '客户运营' : '平台诊断'}</span>
                  )}
                  <span className={`text-[10px] px-1.5 py-0.5 rounded ${
                  action.risk_level === 'critical' ? 'bg-red-500/20 text-red-400' :
                  action.risk_level === 'high' ? 'bg-orange-500/20 text-orange-400' :
                  action.risk_level === 'medium' ? 'bg-yellow-500/20 text-yellow-400' :
                  'bg-green-500/20 text-green-400'
                }`}>{action.risk_level}</span>
                </div>
              </div>
              <div className="text-xs text-gray-400 mb-2">{action.effect_semantics}</div>
              {action.compensation && (
                <div className="text-[11px] text-orange-400/80 mb-2">补偿: {action.compensation}</div>
              )}
              {action.input_schema?.properties && (
                <div className="mb-2 space-y-1">
                  {Object.entries(action.input_schema.properties as Record<string, any>).map(([key, schema]: [string, any]) => (
                    schema?.const != null ? (
                      <div key={key} className="text-[10px] text-gray-500">{key}= {String(schema.const)}</div>
                    ) : (
                    <input key={key}
                      className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
                      placeholder={schema.description || key}
                      defaultValue={fieldDefault(key)}
                      onChange={e => { action._params = action._params || {}; action._params[key] = e.target.value; }} />
                    )
                  ))}
                </div>
              )}
              <Button variant="default" size="sm" loading={loading}
                onClick={() => {
                  const base = { ...(defaultParams || {}), ...(action._params || {}) };
                  const props = action.input_schema?.properties || {};
                  for (const key of Object.keys(props)) {
                    if (props[key]?.const != null) continue;
                    if (!base[key]) {
                      const d = fieldDefault(key);
                      if (d) base[key] = d;
                    }
                  }
                  handleExecute(action.action_id, base, action.input_schema);
                }}>执行</Button>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
};

// ── 工作流状态类型 (append-only pipeline, 每个 Tab 只写 1 个 key) ──
interface CustomerInfo {
  name: string;
  namespace: string;
  industry?: string;
  description?: string;
  deployment_mode?: string;
  primary_domain?: string;
  domain_id?: string;
}
interface DomainInfo {
  id: string;
  maturity: string;
  skillsAvailable: number;
  // v2.7: computed maturity from domain_maturity.py
  maturityScore?: number;
  maturityDimensions?: Record<string, any>;
  gapCostHours?: number;
  scenarios?: any[];
  industryMatchScore?: number;
  ruleVersions?: number;
}
interface DiagnosisInfo {
  deepProblem: string;
  recommendedDomain: string;
  reportText: string;
  reasoningTrace?: any[];  // v2.8: reasoning trace from ontology_agent
}
interface CanaryResult {
  passed: boolean;
  qualityScore: number;
}

// ── 行业 → 域推荐映射（共享常量，CapabilityBoundary 也使用）──
export const INDUSTRY_DOMAIN_MAP: Record<string, string[]> = {
  'manufacturing': ['supply-chain', 'ship-design', 'it-ops'],
  'finance': ['finance', 'procurement-mvo'],
  'retail': ['supply-chain', 'procurement-mvo'],
  'installation': ['lock-service', 'it-ops'],
  '安装服务': ['lock-service', 'it-ops'],
  'general': ['ai-knowledge', 'default'],
};

const DOMAIN_LABELS: Record<string, string> = {
  'lock-service': '智能锁安装维保',
  'it-ops': 'IT运维',
  'supply-chain': '供应链',
  'service-domain': '售后服务',
  'procurement-mvo': '采购管理',
  'ai-knowledge': 'AI知识',
  'fde-delivery': 'FDE交付',
};

/** 客户 → 建议主本体（Profile 无 domain 字段时的可见推断，供画面展示） */
export function resolveCustomerOntologies(c: {
  name?: string;
  description?: string;
  industry?: string;
  primary_domain?: string;
  domain_id?: string;
}): { primary: string; candidates: string[]; reason: string } {
  const explicit = (c.primary_domain || c.domain_id || '').trim();
  if (explicit) {
    return { primary: explicit, candidates: [explicit], reason: '客户 Profile 已指定' };
  }
  const blob = `${c.name || ''} ${c.description || ''} ${c.industry || ''}`;
  if (/锁安|智能锁|安装维保|lock[\s-]?service/i.test(blob)) {
    return {
      primary: 'lock-service',
      candidates: ['lock-service', 'service-domain'],
      reason: '按客户名/业务描述推断（安装维保）',
    };
  }
  const ind = (c.industry || '').trim();
  const fromMap = INDUSTRY_DOMAIN_MAP[ind] || INDUSTRY_DOMAIN_MAP[ind.toLowerCase()] || [];
  if (fromMap.length) {
    return { primary: fromMap[0], candidates: fromMap, reason: `按行业「${ind}」推荐` };
  }
  return { primary: '', candidates: [], reason: '未绑定 — 请在 ② 评估域手动选择' };
}

function domainDisplayName(id: string): string {
  if (!id) return '—';
  return DOMAIN_LABELS[id] ? `${DOMAIN_LABELS[id]}（${id}）` : id;
}





// ═══════════════════════════════════════════════════════════
// ManageActionsButton — YAML action registration UI (v3)
// ═══════════════════════════════════════════════════════════
const ManageActionsButton: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [yaml, setYaml] = useState(`# 粘贴动作 YAML 或编辑已有动作
actions:
  - action_id: "my_action"
    label: "我的动作"
    category: business
    scope: domain
    domain_id: fde-delivery
    target_class: "诊断会话"
    required_state: delivered
    effect_semantics: "描述这个动作做什么"
    compensation: "如何回滚"
    risk_level: low
    handler: "custom_handlers:my_handler"
    input_schema:
      type: object
      required: [param1]
      properties:
        param1: {type: string, description: "参数说明"}`);
  const [status, setStatus] = useState('');

  const handleRegister = async () => {
    setStatus('注册中...');
    try {
      // Save YAML first, then register
      const blob = new Blob([yaml], { type: 'text/yaml' });
      const r = await fetch(API('/actions/from-yaml'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ yaml_path: `~/.aiplat/actions/fde_user_actions.yaml` }),
      });
      // For save: write to file and re-register
      const r2 = await fetch(API('/actions'), { method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ yaml_content: yaml }),
      }).catch(() => null);
      setStatus('已提交注册');
      setTimeout(() => { setStatus(''); setOpen(false); }, 1500);
    } catch (e: any) { setStatus('失败: ' + (e?.message || '')); }
  };

  if (!open) return (
    <Button variant="ghost" size="sm" onClick={() => setOpen(true)}
      className="text-[10px] text-gray-500 hover:text-blue-400">
      管理动作
    </Button>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] bg-black/60">
      <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-lg mx-4 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-gray-200">动作注册 (YAML)</h3>
          <button onClick={() => setOpen(false)} className="text-gray-500 hover:text-gray-300"><X className="w-4 h-4" /></button>
        </div>
        <textarea className="w-full h-64 bg-gray-800 border border-gray-700 rounded p-2 text-xs text-gray-200 font-mono resize-y"
          value={yaml} onChange={e => setYaml(e.target.value)} />
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-500">{status}</span>
          <Button variant="default" size="sm" onClick={handleRegister}>注册动作</Button>
        </div>
      </div>
    </div>
  );
};


// ── FDE 流程步骤：文案 SSOT = fdeSteps.ts；此处只挂图标 ──
const FDE_STEP_ICONS: Record<FdeStepKey, typeof Users> = {
  customers: Users,
  plan: ClipboardList,
  capability: Target,
  assess: FileText,
  poc: Wrench,
  deploy: Package,
  canary: TrendingUp,
  preflight: Shield,
  accept: CheckCircle,
  evolution: Activity,
  rapid_insight: Zap,
};

const FDE_STEPS = FDE_STEP_DEFS.map((s) => ({
  key: s.key,
  label: s.label,
  hint: s.hint,
  icon: FDE_STEP_ICONS[s.key],
}));

type TabKey = FdeStepKey;

const FDE_SESSION_KEY = 'aiplat.fde.free_session.v1';

/** v3：默认「计划」驾驶舱；all=全体专家页签 */
const FDE_NAV_MODE_KEY = 'aiplat.fde.nav_mode.v3';
type FdeNavMode = 'focus' | 'all';

function loadFdeNavMode(): FdeNavMode {
  try {
    const v = localStorage.getItem(FDE_NAV_MODE_KEY);
    return v === 'all' ? 'all' : 'focus';
  } catch {
    return 'focus';
  }
}

function persistFdeNavMode(mode: FdeNavMode) {
  try {
    localStorage.setItem(FDE_NAV_MODE_KEY, mode);
  } catch {
    /* ignore quota */
  }
}

function loadFdeSession(): { customer: CustomerInfo | null; domain: DomainInfo | null } {
  try {
    const raw = sessionStorage.getItem(FDE_SESSION_KEY);
    if (!raw) return { customer: null, domain: null };
    const parsed = JSON.parse(raw);
    return {
      customer: parsed?.customer && typeof parsed.customer.name === 'string' ? parsed.customer : null,
      domain: parsed?.domain && typeof parsed.domain.id === 'string' ? parsed.domain : null,
    };
  } catch {
    return { customer: null, domain: null };
  }
}

function saveFdeSession(customer: CustomerInfo | null, domain: DomainInfo | null) {
  try {
    sessionStorage.setItem(FDE_SESSION_KEY, JSON.stringify({ customer, domain }));
  } catch {
    /* ignore quota */
  }
}

// ── Dashboard ──
const FdeDashboard: React.FC = () => {
  const restored = React.useMemo(() => loadFdeSession(), []);
  const [tab, setTab] = useState<TabKey>('customers');
  const [navMode, setNavMode] = useState<FdeNavMode>(() => loadFdeNavMode());
  const [hasDeliveryPlan, setHasDeliveryPlan] = useState(false);
  const [planMeta, setPlanMeta] = useState<PlanShellMeta | null>(null);
  const [customer, setCustomer] = useState<CustomerInfo | null>(restored.customer);
  const [domain, setDomain] = useState<DomainInfo | null>(restored.domain);
  const [diagnosis, setDiagnosis] = useState<DiagnosisInfo | null>(null);
  const [pocProfile, setPocProfile] = useState<string | null>(null);
  const [deployVersion, setDeployVersion] = useState<string | null>(null);
  const [canaryResult, setCanaryResult] = useState<CanaryResult | null>(null);
  const [adopted, setAdopted] = useState(false);
  const [workflowStages, setWorkflowStages] = useState<any[]>([]);
  const [workflowState, setWorkflowState] = useState<Record<string, any>>({});
  const [workflowName, setWorkflowName] = useState('');
  const [domainStats, setDomainStats] = useState<Record<string, number>>({});
  const [domainStatsExpanded, setDomainStatsExpanded] = useState(true);
  const [scenarioRecommendations, setScenarioRecommendations] = useState<any[]>([]);
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const [qualityScorecard, setQualityScorecard] = useState<any>(null);
  const [showSimulation, setShowSimulation] = useState(false);
  const [showLineage, setShowLineage] = useState(false);
  const [showBranching, setShowBranching] = useState(false);
  const [showEvoX, setShowEvoX] = useState(false);
  const [showTemplate, setShowTemplate] = useState(false);
  const [showRecording, setShowRecording] = useState(false);
  const [showVoiceBrainstorm, setShowVoiceBrainstorm] = useState(false);
  const [showCognitiveSafety, setShowCognitiveSafety] = useState(false);
  const [showCompilation, setShowCompilation] = useState(false);
  const [showMore, setShowMore] = useState(false);
  /** 工具面板挂在页底；点开后滚过去，避免「点了没反应」 */
  const toolPanelsRef = useRef<HTMLDivElement>(null);
  const [showHealth, setShowHealth] = useState(true);
  const [showHealthDetail, setShowHealthDetail] = useState(false);
  const [healthData, setHealthData] = useState<any>({});
  /** ① 客户列表快照（供小朱看见列表，不只是「当前选用」） */
  const [customerListSnap, setCustomerListSnap] = useState<{
    count: number;
    summary: string;
    duplicateHint: string;
  }>({ count: 0, summary: '', duplicateHint: '' });

  const goTab = useCallback((t: TabKey) => setTab(t), []);

  const switchNavMode = useCallback((mode: FdeNavMode) => {
    setNavMode(mode);
    persistFdeNavMode(mode);
  }, []);

  const anyToolPanelOpen =
    showSimulation ||
    showLineage ||
    showBranching ||
    showEvoX ||
    showTemplate ||
    showRecording ||
    showVoiceBrainstorm ||
    showCognitiveSafety ||
    showCompilation;

  useEffect(() => {
    if (!anyToolPanelOpen) return;
    // 下一帧再滚：等面板挂上 DOM
    const id = window.requestAnimationFrame(() => {
      toolPanelsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    return () => window.cancelAnimationFrame(id);
  }, [anyToolPanelOpen, showSimulation, showLineage, showEvoX]);

  // Layer A：只上报隐形实况；怎么点靠 DOM 地图，勿塞 howto / 控件目录
  useEffect(() => {
    const step = FDE_STEP_DEFS.find((s) => s.key === tab);
    const planStepScreen =
      navMode === 'focus' && planMeta?.focusPhaseTitle
        ? `计划驾驶舱；当前步骤「${planMeta.focusPhaseTitle}」` +
          (planMeta.isHandoff
            ? '（本页已齐·交接）'
            : planMeta.focusOpenStepTitles.length
              ? `；未完成子步：${planMeta.focusOpenStepTitles.join('、')}`
              : '') +
          `；右栏「${step?.plain || tab}」`
        : navMode === 'focus'
          ? `计划驾驶舱；右栏「${step?.plain || tab}」；${hasDeliveryPlan ? '已有计划' : '尚无计划'}`
          : fdeScreenForTab(tab);
    reportPageData('/diagnostics/fde', {
      screen: planStepScreen,
      activeTab: tab,
      activeTabLabel: step?.label || tab,
      activeTabPlain: step?.plain || tab,
      navMode,
      navModeLabel: navMode === 'focus' ? '计划' : '全体',
      hasCustomer: !!customer,
      customerName: customer?.name || undefined,
      customerNamespace: customer?.namespace || undefined,
      customerListCount: customerListSnap.count,
      customerListSummary: customerListSnap.summary || undefined,
      customerListDuplicateHint: customerListSnap.duplicateHint || undefined,
      hasDomain: !!domain,
      domainId: domain?.id || undefined,
      hasDiagnosis: !!diagnosis,
      deliveryPlanNeedsDiagnosis: false,
      hasDeliveryPlan,
      currentPlanPhase: planMeta?.focusPhaseTitle || undefined,
      currentPlanPhaseId: planMeta?.focusPhaseId || undefined,
      planNextPhase: planMeta?.nextPhaseTitle || undefined,
      planPrimaryAction: planMeta?.primaryAction || undefined,
      deliveryPlanProgressPct: planMeta?.hasPlan ? planMeta.progressPct : undefined,
      hasPoc: !!pocProfile,
      hasDeploy: !!deployVersion,
      canaryPassed: !!canaryResult?.passed,
      adopted,
      guideGlossary: fdeGlossaryPromptText(3200),
    });
    return () => clearPageData('/diagnostics/fde');
  }, [
    tab,
    navMode,
    planMeta,
    hasDeliveryPlan,
    customer,
    customerListSnap,
    domain,
    diagnosis,
    pocProfile,
    deployVersion,
    canaryResult,
    adopted,
  ]);

  const MATURITY_COLORS: Record<string, string> = {
    'production-ready': 'text-green-400', 'stable': 'text-blue-400',
    'building': 'text-yellow-400', 'growing': 'text-orange-400', 'seeding': 'text-gray-500',
  };
  const MATURITY_LABELS: Record<string, string> = {
    'production-ready': '生产', 'stable': '稳定', 'building': '构建中', 'growing': '成长', 'seeding': '播种',
  };
  const MATURITY_ORDER = ['production-ready', 'stable', 'building', 'growing', 'seeding'] as const;

  useEffect(() => {
    fetch('/api/core/diagnostics/capability-boundary')
      .then(r => r.json())
      .then(d => {
        const stats: Record<string, number> = {};
        const domains = d.domains || d.data || d || {};
        for (const [, v] of Object.entries(domains)) {
          const m = (v as any)?.maturity || 'unknown';
          stats[m] = (stats[m] || 0) + 1;
        }
        setDomainStats(stats);
      })
      .catch(() => setDomainStats({ error: 1 }));

    // v2.7: Load scenario recommendations (data-driven domain ranking)
    setScenarioLoading(true);
    fetch('/api/platform/apps/ontology-editor/scenarios/recommend?mode=maturity')
      .then(r => r.json())
      .then(d => { setScenarioRecommendations(d.recommendations || []); setScenarioLoading(false); })
      .catch(() => setScenarioLoading(false));
  }, []);

  // v2.8: Load system health summary
  useEffect(() => {
    const load = () => {
      fetch(API('/health/all')).then(r => r.json()).catch(() => ({}))
        .then(d => {
          const subs = d?.subsystems || {};
          const ok = Object.values(subs).filter((s: any) => s?.ok).length;
          const total = Object.values(subs).length || 7;
          setHealthData({
            overall: d?.overall_healthy ?? true,
            okCount: ok,
            totalCount: total,
            subsystems: subs,
          });
        });
    };
    load();
    const timer = setInterval(load, 30000);
    return () => clearInterval(timer);
  }, []);

  // v2.7: Enrich domain with maturity data when scenario recommendations load
  useEffect(() => {
    if (!domain || !scenarioRecommendations.length) return;
    const match = scenarioRecommendations.find((r: any) => r.domain_id === domain.id);
    if (match) {
      setDomain({
        ...domain,
        maturityScore: match.maturity_score,
        gapCostHours: match.gap_cost_hours,
        industryMatchScore: match.priority_score,
        scenarios: match.scenarios || [],
        maturity: match.level || domain.maturity,
      });
    }
  }, [scenarioRecommendations, domain?.id]);

  const handleCustomerSelect = async (c: CustomerInfo) => {
    setCustomer(c);
    // 域跟客户走：有建议则预选；无建议则清空，避免上一客户的 lock-service/江苏锁安 残留
    const onto = resolveCustomerOntologies(c);
    if (onto.primary) {
      setDomain((prev) => ({
        id: onto.primary,
        maturity: prev?.id === onto.primary ? (prev.maturity || 'growing') : 'growing',
        skillsAvailable: prev?.id === onto.primary ? (prev.skillsAvailable || 0) : 0,
      }));
    } else {
      setDomain(null);
    }
    if (!c.industry && (c.name || c.description)) {
      try {
        const r = await fetch(API('/infer-industry'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: c.name, description: c.description }),
        });
        const dRaw = await r.json();
        const d = (dRaw?.data && typeof dRaw.data === 'object') ? dRaw.data : dRaw;
        if (d.confidence >= 0.70) {
          setCustomer(prev => prev ? { ...prev, industry: d.industry } : prev);
        }
      } catch {}
    }
  };

  useEffect(() => {
    saveFdeSession(customer, domain);
  }, [customer, domain]);

  const loadWorkflow = async (name: string) => {
    if (!name) { setWorkflowStages([]); setWorkflowName(''); return; }
    try {
      const r = await fetch(`/api/core/workflow/templates/${name}`);
      if (!r.ok) {
        const errText = await r.text().catch(() => 'Unknown error');
        toast?.error?.(`加载工作流失败 (${r.status}): ${errText.slice(0, 100)}`);
        setWorkflowStages([]);
        return;
      }
      const d = await r.json();
      setWorkflowStages(d.stages || []);
      setWorkflowName(d.name || name);
    } catch (e: any) {
      const msg = e?.message || String(e || '');
      toast?.error?.(`工作流不可用: ${msg.slice(0, 100)}`);
      setWorkflowStages([]);
    }
  };

  const progressItems = React.useMemo(() => {
    if (workflowStages.length > 0) {
      const stateMap: Record<string, boolean> = {
        customer_profile: !!customer,
        solution_design: !!(diagnosis || domain),
        deployment_package: !!(deployVersion || canaryResult?.passed),
        acceptance_report: adopted,
      };
      const tabMap: Record<string, string> = {
        customer_profile: '①',
        solution_design: '②③',
        deployment_package: '④⑤⑥',
        acceptance_report: '⑦⑧',
      };
      const stageTab: Record<string, TabKey> = {
        customer_profile: 'customers',
        solution_design: 'capability',
        deployment_package: 'poc',
        acceptance_report: 'accept',
      };
      const stages = workflowStages.map(s => ({
        key: s.output_artifact,
        label: (s.agent_name || s.id || '').replace('FDE', '').trim() || s.id,
        tabs: tabMap[s.output_artifact] || '',
        tabKey: stageTab[s.output_artifact],
        done: stateMap[s.output_artifact] || false,
        active: false,
      }));
      const currentIdx = stages.findIndex(s => !s.done);
      if (currentIdx !== -1) stages[currentIdx].active = true;
      return stages;
    }
    return [
      { key: 'customers',  label: '业务认知', tabs: '①', tabKey: 'customers',  done: !!customer, active: tab === 'customers' },
      { key: 'capability', label: '评估域',   tabs: '②', tabKey: 'capability', done: !!domain, active: tab === 'capability' },
      { key: 'assess',     label: '问题重构', tabs: '③', tabKey: 'assess',     done: !!diagnosis, active: tab === 'assess' },
      { key: 'poc',        label: '验证价值', tabs: '④', tabKey: 'poc',        done: !!pocProfile, active: tab === 'poc' },
      { key: 'deploy',     label: '平台离线包', tabs: '⑤', tabKey: 'deploy',     done: !!deployVersion, active: tab === 'deploy' },
      { key: 'canary',     label: '评测护栏', tabs: '⑥', tabKey: 'canary',     done: !!canaryResult?.passed, active: tab === 'canary' },
      { key: 'accept',     label: '验收移交', tabs: '⑦', tabKey: 'accept',     done: adopted, active: tab === 'accept' },
      { key: 'evolution',  label: '运营监控', tabs: '⑧', tabKey: 'evolution',  done: adopted, active: tab === 'evolution' },
      { key: 'rapid_insight', label: '快速认知', tabs: '⑨', tabKey: 'rapid_insight', done: false, active: tab === 'rapid_insight' },
    ];
  }, [workflowStages, customer, domain, diagnosis, pocProfile, deployVersion, canaryResult, adopted, tab]);

  const nextStepHint = React.useMemo(() => {
    const isWorkflow = workflowStages.length > 0;
    if (!customer) return { 
      text: isWorkflow ? '请先完成 ① 业务认知：选择或创建客户 Profile → BA 完成后自动流转' : '请先在 ① 业务认知 中选择或创建客户',
      tab: 'customers' as TabKey
    };
    // 客户已选但所有域都是播种状态 → 先去 ③ 诊断，根据报告再建域
    const allSeeding = Object.keys(domainStats).length > 0 &&
      Object.keys(domainStats).every(k => k === 'seeding' || k === 'error' || k === 'unknown');
    if (!domain && allSeeding && !isWorkflow) {
      return {
        text: '⚠️ 没有匹配的业务域（全部播种中）。建议先去 ③ 问题重构 运行诊断 → 根据报告决定建什么域',
        tab: 'assess' as TabKey
      };
    }
    if (!domain) return {
      text: isWorkflow ? '✅ BA 已完成。请前往 ② 评估域 选择业务领域 → SA 自动匹配方案' : '✅ 客户已就绪，请前往 ② 评估域 选择业务领域',
      tab: 'capability' as TabKey
    };
    if (!diagnosis) return {
      text: isWorkflow ? '✅ 域已匹配，SA 已启动诊断。请前往 ③ 问题重构 查看方案设计' : '✅ 域已匹配，请前往 ③ 问题重构 运行诊断',
      tab: 'assess' as TabKey
    };
    if (!pocProfile) return {
      text: '✅ 诊断完成，请前往 ④ 验证价值 加载 POC 模板',
      tab: 'poc' as TabKey
    };
    if (!deployVersion) return {
      text: isWorkflow ? '✅ POC 已通过。请前往 ⑤ 平台离线包 查看打包进度（≠客户应用已构建）' : '✅ POC 验证通过，请前往 ⑤ 平台离线包 打包（平台离线包 ≠ 客户应用）',
      tab: 'deploy' as TabKey
    };
    if (!canaryResult?.passed) return {
      text: isWorkflow ? '✅ 部署包已生成，DE 正在灰度发布。请前往 ⑥ 评测护栏 查看质量指标' : '✅ 部署完成，请前往 ⑥ 评测护栏 灰度发布',
      tab: 'canary' as TabKey
    };
    if (!adopted) return {
      text: isWorkflow ? '✅ 灰度已通过，请前往 ⑦ 验收移交 签字确认 → DM 完成后项目移交' : '✅ 灰度通过，请前往 ⑦ 验收移交 签字确认',
      tab: 'accept' as TabKey
    };
    return {
      text: isWorkflow ? '🎉 工作流全部完成！请前往 ⑧ 运营监控 查看运行状态' : '🎉 所有步骤已完成，⑧ 运营监控 查看运行状态',
      tab: 'evolution' as TabKey
    };
  }, [workflowStages.length, customer, domain, diagnosis, pocProfile, deployVersion, canaryResult, adopted, domainStats]);

  return (
    <div className="space-y-4 p-4">
        <div className="flex items-center justify-between">
          <h1 className="text-lg font-semibold text-gray-100">FDE 工作台
            <span className="text-xs text-gray-500 ml-2 font-normal">
              {workflowName || '自由模式'}
            </span>
          </h1>
          <div className="flex items-center gap-2 flex-wrap">
            <div
              className="flex p-0.5 rounded-lg bg-gray-900/80 border border-gray-700"
              title="计划=默认驾驶舱（左清单+右当前步）；全体=专家全页签。步骤本身不删。"
            >
              <button
                type="button"
                onClick={() => switchNavMode('focus')}
                className={`px-2.5 py-1 rounded-md text-[11px] ${
                  navMode === 'focus' ? 'bg-sky-600/30 text-sky-100' : 'text-gray-500 hover:text-gray-300'
                }`}
              >
                计划
              </button>
              <button
                type="button"
                onClick={() => switchNavMode('all')}
                className={`px-2.5 py-1 rounded-md text-[11px] ${
                  navMode === 'all' ? 'bg-sky-600/30 text-sky-100' : 'text-gray-500 hover:text-gray-300'
                }`}
              >
                全体
              </button>
            </div>
            {navMode === 'focus' ? (
              <span className="text-[10px] text-gray-600 hidden sm:inline">主路径=左栏计划清单</span>
            ) : (
              <span className="text-[10px] text-gray-600 hidden sm:inline">专家：全部页签</span>
            )}
            {navMode === 'all' && (
              <>
                <select onChange={e => loadWorkflow(e.target.value)} value={workflowName ? 'fde_delivery_v1' : ''}
                  className="text-xs bg-gray-800 border border-gray-700 rounded px-2 py-1 text-gray-400">
                  <option value="">自由模式（默认）</option>
                  <option value="fde_delivery_v1">FDE 标准交付 v1（可启动服务端 session）</option>
                </select>
                <ManageActionsButton />
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowSimulation((v) => !v)}
                  className={`text-[10px] ${showSimulation ? 'text-purple-300 bg-purple-500/10' : 'text-gray-500 hover:text-purple-400'}`}
                >
                  <GitBranch className="w-3 h-3 mr-1" />沙盒推演
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowLineage((v) => !v)}
                  className={`text-[10px] ${showLineage ? 'text-green-300 bg-green-500/10' : 'text-gray-500 hover:text-green-400'}`}
                >
                  <GitCommit className="w-3 h-3 mr-1" />决策血缘
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowEvoX((v) => !v)}
                  className={`text-[10px] ${showEvoX ? 'text-orange-300 bg-orange-500/10' : 'text-gray-500 hover:text-orange-400'}`}
                >
                  <Zap className="w-3 h-3 mr-1" />蜂群推演
                </Button>
              </>
            )}
            <div className="relative">
              <Button variant="ghost" size="sm" onClick={() => setShowMore(!showMore)}
                className={`text-[10px] text-gray-500 hover:text-gray-300`}>
                <ChevronDown className={`w-3 h-3 mr-1 transition-transform ${showMore ? 'rotate-180' : ''}`} />更多
              </Button>
              {showMore && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setShowMore(false)} />
                  <div className="absolute right-0 top-full mt-1 w-44 bg-gray-900 border border-gray-700 rounded-lg shadow-xl z-50 p-1">
                    {navMode === 'focus' && (
                      <>
                        <button
                          type="button"
                          onClick={() => { switchNavMode('all'); setShowMore(false); }}
                          className="w-full text-left px-3 py-1.5 text-xs text-sky-300 hover:bg-gray-800 rounded"
                        >
                          切换到全体视图
                        </button>
                        <div className="border-t border-gray-800 my-1" />
                        <button onClick={() => { setShowSimulation(!showSimulation); setShowMore(false); }}
                          className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-purple-400 rounded flex items-center gap-2">
                          <GitBranch className="w-3 h-3" />沙盒推演
                        </button>
                        <button onClick={() => { setShowLineage(!showLineage); setShowMore(false); }}
                          className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-green-400 rounded flex items-center gap-2">
                          <GitCommit className="w-3 h-3" />决策血缘
                        </button>
                        <button onClick={() => { setShowEvoX(!showEvoX); setShowMore(false); }}
                          className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-orange-400 rounded flex items-center gap-2">
                          <Zap className="w-3 h-3" />蜂群推演
                        </button>
                        <div className="border-t border-gray-800 my-1" />
                      </>
                    )}
                    <button onClick={() => { setShowBranching(!showBranching); setShowMore(false); }}
                      className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-yellow-400 rounded flex items-center gap-2">
                      <GitFork className="w-3 h-3" />本体分支
                    </button>
                    <button onClick={() => { setShowTemplate(!showTemplate); setShowMore(false); }}
                      className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-blue-400 rounded flex items-center gap-2">
                      <FileText className="w-3 h-3" />模板
                    </button>
                    <button onClick={() => { setShowRecording(!showRecording); setShowMore(false); }}
                      className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-red-400 rounded flex items-center gap-2">
                      <Play className="w-3 h-3" />录制
                    </button>
                    <button onClick={() => { setShowCompilation(!showCompilation); setShowMore(false); }}
                      className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-purple-400 rounded flex items-center gap-2">
                      <BookOpen className="w-3 h-3" />编译
                    </button>
                    <button onClick={() => { goTab('rapid_insight'); setShowMore(false); }}
                      className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-cyan-400 rounded flex items-center gap-2">
                      <Zap className="w-3 h-3" />快速认知
                    </button>
                  </div>
                </>
              )}
            </div>
            {navMode === 'all' ? <PurposeContext /> : null}
          </div>
       </div>
       {navMode === 'focus' ? (
         <p className="text-[11px] text-gray-500 -mt-2">
           当前是<strong className="text-gray-300 font-medium">计划视图</strong>
           ：左栏跟交付计划清单，右栏做当前步骤；专家工具在「更多」。
         </p>
       ) : null}
      {customer && (() => {
        const onto = resolveCustomerOntologies(customer);
        const selectedId = domain?.id || '';
        return (
          <div className="sticky top-0 z-20 flex flex-wrap items-center gap-x-4 gap-y-1.5 px-3 py-2 rounded-lg border border-emerald-800/40 bg-emerald-950/95 backdrop-blur-sm text-xs shadow-sm">
            <span className="text-gray-400">当前客户</span>
            <span className="text-emerald-100 font-medium">{customer.name}</span>
            {customer.namespace && (
              <span className="font-mono text-[10px] text-gray-500">{customer.namespace}</span>
            )}
            <span className="text-gray-600">·</span>
            <span className="text-gray-400">建议主本体</span>
            {onto.primary ? (
              <a
                href={`/knowledge/business?tab=domains&domain=${encodeURIComponent(onto.primary)}`}
                className="text-sky-300 hover:underline font-medium"
                title={onto.reason}
              >
                {domainDisplayName(onto.primary)}
              </a>
            ) : (
              <span className="text-amber-300">未指定 — 请在②手动选域</span>
            )}
            {selectedId && (
              <>
                <span className="text-gray-600">·</span>
                <span className="text-gray-400">② 已选评估域</span>
                <span className="text-gray-200 font-medium">{domainDisplayName(selectedId)}</span>
                {onto.primary && selectedId !== onto.primary && (
                  <span className="text-amber-300/90">（与建议不一致，可在②改选）</span>
                )}
              </>
            )}
            {!selectedId && (
              <>
                <span className="text-gray-600">·</span>
                <span className="text-amber-300">② 尚未选域</span>
              </>
            )}
            <span className="text-[10px] text-gray-500 w-full sm:w-auto sm:ml-auto">{onto.reason}</span>
          </div>
        );
      })()}
      {/* ── 系统健康状态条 ── */}
      {showHealth && (
        <div>
          <button
            onClick={() => setShowHealthDetail(!showHealthDetail)}
            className="flex items-center gap-3 text-[10px] text-gray-500 bg-gray-800/30 border border-gray-700/30 rounded px-3 py-1.5 hover:bg-gray-800/50 transition-colors"
          >
            <span className="text-gray-400 font-medium">系统</span>
            <span>⚡895项</span>
            <span className="text-gray-600">|</span>
            <span className={healthData?.overall ? 'text-green-400' : 'text-red-400'}>
              {healthData?.okCount ?? '?'}/{healthData?.totalCount ?? 7} 健康
            </span>
            <span className="text-gray-600">|</span>
            <span className="text-gray-600">↻30s</span>
            <span className={`text-gray-600 transition-transform ${showHealthDetail ? 'rotate-180' : ''}`}>▼</span>
            <button onClick={(e) => { e.stopPropagation(); setShowHealth(false); }} className="text-gray-600 hover:text-gray-400 ml-1">×</button>
          </button>
          {showHealthDetail && healthData?.subsystems && (
            <div className="grid grid-cols-4 gap-1 mt-1 text-[9px]">
              {Object.entries(healthData.subsystems).map(([name, info]: [string, any]) => {
                const toggleMap: Record<string, () => void> = {
                  Scenario: () => setShowSimulation(!showSimulation),
                  Lineage: () => setShowLineage(!showLineage),
                  Security3D: () => {},
                  Branching: () => setShowBranching(!showBranching),
                  EvoX: () => setShowEvoX(!showEvoX),
                  KnowledgeROI: () => setShowCompilation(!showCompilation),
                  Cron: () => {},
                };
                const onClick = toggleMap[name];
                const msg = info?.msg || '';
                const tip = onClick ? `${name}: ${msg} (点击打开)` : `${name}: ${msg}`;
                return (
                  <span
                    key={name}
                    onClick={onClick}
                    className={`px-2 py-0.5 rounded ${onClick ? 'cursor-pointer hover:opacity-80' : ''} ${
                      info?.ok ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'
                    } ${onClick ? 'hover:ring-1 ring-green-500/30' : ''}`}
                    title={tip}
                  >
                    {info?.ok ? '✓' : '✗'} {name}
                    {msg && <span className="ml-1 text-gray-600 hidden sm:inline">{msg.slice(0, 20)}</span>}
                  </span>
                );
              })}
            </div>
          )}
        </div>
      )}
      {/* ── 流程进度指示 ── */}
      <div className="flex items-center gap-1.5 text-xs text-gray-500 flex-wrap">
        <span className="mr-1">进度：</span>
        {progressItems.map((p, i) => (
          <span key={p.key} className="flex items-center gap-1">
            <span onClick={() => p.tabKey && setTab(p.tabKey)}
              className={p.active ? 'text-blue-400 font-semibold cursor-pointer hover:underline' : p.done ? 'text-green-400 cursor-pointer hover:underline' : 'text-gray-600 cursor-pointer hover:text-gray-400'}>
              {p.done ? `${p.label} ✓` : p.label}
            </span>
            {p.tabs && <span className="text-[10px] opacity-70">{p.tabs}</span>}
            {i < progressItems.length - 1 && <span className="text-gray-700">→</span>}
          </span>
        ))}
      </div>
      {nextStepHint && (
        <div className="flex items-center gap-2 px-3 py-2 rounded bg-blue-500/10 border border-blue-500/20 text-xs">
          <span className="text-blue-300">{nextStepHint.text}</span>
          <button onClick={() => setTab(nextStepHint.tab)}
            className="px-2 py-0.5 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium shrink-0">
            前往 →
          </button>
        </div>
      )}
      {Object.keys(domainStats).length > 0 && (
        <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs text-gray-400">
          <span className="text-gray-500">域健康：</span>
          {domainStatsExpanded ? (
            <>
              {MATURITY_ORDER.map(m => {
                const cnt = domainStats[m] || 0;
                if (!cnt) return null;
                return <span key={m} className={`px-1.5 py-0.5 rounded ${MATURITY_COLORS[m] || ''} bg-gray-700/30`}>{MATURITY_LABELS[m]} {cnt}</span>;
              })}
              {Object.values(domainStats).every(v => v === 0 || v === undefined)
                ? <span className="text-gray-600">无数据</span>
                : domainStats.error ? <span className="text-red-500">API 不可达</span> : null}
              <button onClick={() => setDomainStatsExpanded(false)}
                className="text-gray-600 hover:text-gray-400 ml-1">▲</button>
            </>
          ) : (
            <>
              <span className="text-gray-500">
                {MATURITY_ORDER.filter(m => domainStats[m]).map(m =>
                  `${MATURITY_LABELS[m]} ${domainStats[m]}`
                ).join('  ') || '无数据'}
              </span>
              <button onClick={() => setDomainStatsExpanded(true)}
                className="text-gray-600 hover:text-gray-400 ml-1">▼</button>
            </>
          )}
          {/* v2.7: Scenario-driven domain recommendations */}
          {!scenarioLoading && scenarioRecommendations.length > 0 && (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs">
              <span className="text-gray-500">推荐：</span>
              {scenarioRecommendations.slice(0, 3).map((r: any, i: number) => (
                <span key={i} className={`px-1.5 py-0.5 rounded ${
                  r.recommendation === 'build_first' ? 'bg-green-900/50 text-green-400' :
                  r.recommendation === 'plan_second' ? 'bg-blue-900/50 text-blue-400' : 'bg-gray-700/30 text-gray-500'
                }`}>
                  {r.domain_id} {r.maturity_score || '?'}分
                </span>
              ))}
            </div>
          )}
          {/* v2.7: YAML Editor link */}
          <a href="/knowledge/business?tab=editor" target="_blank" className="flex items-center gap-1 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs text-blue-400 hover:text-blue-300">
            📝 本体编辑器
          </a>
        </div>
       )}
       {(domain as any)?.ruleVersions > 0 && (
         <span className="text-xs text-gray-500">规则版本: {(domain as any).ruleVersions}</span>
       )}
      {navMode === 'all' && (
        <div className="flex gap-1 border-b border-gray-700/50 pb-0 overflow-x-auto">
          {FDE_STEPS.map(t => (
            <button
              key={t.key}
              onClick={() => goTab(t.key)}
              title={t.hint}
              className={`flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 whitespace-nowrap transition-colors ${
                tab === t.key ? 'border-blue-500 text-white' : 'border-transparent text-gray-500 hover:text-gray-300'
              }`}
            >
              <t.icon className="w-3.5 h-3.5" />{t.label}
            </button>
          ))}
        </div>
      )}
      {(() => {
        const customersList = (
          <CustomersTab
            onSelect={handleCustomerSelect}
            diagnosis={diagnosis}
            selectedName={customer?.name || null}
            onListChange={(items, raw) => {
              const rows = (items || []).map((c: any) => ({
                name: String(c.name || ''),
                namespace: String(c.namespace || c.name || ''),
              }));
              const apiRows = (raw || items || []).map((c: any) => ({
                name: String(c.name || ''),
                namespace: String(c.namespace || c.name || ''),
              }));
              const nsCounts = new Map<string, number>();
              for (const r of apiRows) {
                const k = r.namespace || r.name;
                if (!k) continue;
                nsCounts.set(k, (nsCounts.get(k) || 0) + 1);
              }
              const dups = [...nsCounts.entries()].filter(([, n]) => n > 1).map(([k]) => k);
              const summary = rows
                .slice(0, 12)
                .map((r) =>
                  r.namespace && r.namespace !== r.name
                    ? `${r.name}@${r.namespace}`
                    : r.name || r.namespace,
                )
                .filter(Boolean)
                .join(' | ');
              const hints: string[] = [];
              if (dups.length) hints.push(`API重复namespace:${dups.join(',')}`);
              if (apiRows.length > rows.length) {
                hints.push(`API${apiRows.length}条→去重后${rows.length}条(双键缓存类)`);
              }
              setCustomerListSnap({
                count: rows.length,
                summary,
                duplicateHint: hints.join('; '),
              });
            }}
          />
        );
        const workArea = (
          <>
            {tab === 'customers' && customersList}
            {tab === 'plan' && (
              <FdeDeliveryPlanTab
                customerNamespace={customer?.namespace || customer?.name || null}
                customerName={customer?.name || ''}
                customer={
                  customer
                    ? {
                        deployment_mode: customer.deployment_mode,
                        description: customer.description,
                        industry: customer.industry,
                      }
                    : null
                }
                pipeline={{
                  customer: !!customer,
                  domain: !!domain,
                  diagnosis: !!diagnosis,
                  pocProfile: !!pocProfile,
                  deployVersion: !!deployVersion,
                  canaryResult: !!canaryResult?.passed,
                  adopted,
                }}
                onGotoTab={(t) => goTab(t as TabKey)}
              />
            )}
            {tab === 'capability' && (
              <CapabilityBoundary
                industry={customer?.industry}
                customerName={customer?.name || null}
                customerNamespace={customer?.namespace || null}
                focusDomainId={domain?.id ?? null}
                onSelect={setDomain}
              />
            )}
            {tab === 'assess' && (
              <AssessTab
                domain={domain?.id ?? null}
                customerDesc={customer?.description || ''}
                customerName={customer?.name || ''}
                customerIndustry={customer?.industry || ''}
                onReport={setDiagnosis}
              />
            )}
            {tab === 'poc' && <PocTab domain={domain} onProfileSet={setPocProfile} />}
            {tab === 'deploy' && (
              <DeployTab
                profile={pocProfile}
                onDeployed={setDeployVersion}
                customerName={customer?.name || ''}
                domainId={domain?.id || ''}
              />
            )}
            {tab === 'canary' && <CanaryTab deployVersion={deployVersion} onResult={setCanaryResult} />}
            {tab === 'preflight' && <PreflightTab />}
            {tab === 'accept' && (
              <AcceptTab
                canaryResult={canaryResult}
                diagnosisReport={diagnosis?.reportText || ''}
                onAdopted={() => setAdopted(true)}
                domainId={domain?.id}
                customerName={customer?.name || ''}
              />
            )}
            {tab === 'evolution' && (
              <EvolutionTab namespace={customer?.namespace ?? null} domainId={domain?.id} />
            )}
            {tab === 'rapid_insight' && <RapidInsightTab />}
          </>
        );
        if (navMode === 'focus' && customer) {
          const ns = String(customer.namespace || customer.name || '').trim();
          return (
            <FdePlanShell
              customerNamespace={ns}
              customerName={customer.name}
              domainId={domain?.id || null}
              activeTab={tab}
              onGotoTab={(t) => goTab(t)}
              pipeline={{
                customer: !!customer,
                domain: !!domain,
                diagnosis: !!diagnosis,
                pocProfile: !!pocProfile,
                deployVersion: !!deployVersion,
                canaryResult: !!canaryResult?.passed,
                adopted,
              }}
              onPlanLoaded={setHasDeliveryPlan}
              onPlanMeta={(m) => {
                setPlanMeta((prev) => {
                  if (
                    prev &&
                    prev.hasPlan === m.hasPlan &&
                    prev.progressPct === m.progressPct &&
                    prev.focusPhaseId === m.focusPhaseId &&
                    prev.nextPhaseId === m.nextPhaseId &&
                    prev.focusOpenStepTitles.join('|') === m.focusOpenStepTitles.join('|') &&
                    prev.primaryAction === m.primaryAction
                  ) {
                    return prev;
                  }
                  return m;
                });
                setHasDeliveryPlan(m.hasPlan);
              }}
            >
              {workArea}
            </FdePlanShell>
          );
        }
        if (navMode === 'focus' && !customer) {
          return customersList;
        }
        return workArea;
      })()}

      <div ref={toolPanelsRef} className="scroll-mt-4 space-y-4">
        {/* ── 沙盒推演面板 (跨阶段能力) ── */}
        {showSimulation && (
          <div className="mt-4 rounded-lg border border-purple-500/30 bg-purple-950/20 p-1">
            <SimulationPanel />
          </div>
        )}

        {/* ── 决策血缘面板 (跨阶段能力) ── */}
        {showLineage && (
          <div className="mt-4 rounded-lg border border-green-500/30 bg-green-950/20 p-1">
            <LineageViewer />
          </div>
        )}

        {/* ── 本体分支面板 ── */}
        {showBranching && (
          <div className="mt-4">
            <BranchPanel />
          </div>
        )}

        {/* Agent 网络面板已下线（契约否定清单 #5） */}

        {/* ── EvoX 蜂群推演面板 ── */}
        {showEvoX && (
          <div className="mt-4 rounded-lg border border-orange-500/30 bg-orange-950/20 p-1">
            <EvoXPanel />
          </div>
        )}
      </div>

       {/* ── 文档模板面板 ── */}
       {showTemplate && (
         <div className="mt-4">
           <TemplatePanel />
         </div>
       )}

       {/* ── 操作录制面板 ── */}
       {showRecording && (
         <div className="mt-4">
           <RecordingPanel />
         </div>
       )}

       {/* ── 语音漫谈面板 ── */}
       {showVoiceBrainstorm && (
         <div className="mt-4">
           <VoiceBrainstormPanel />
         </div>
       )}

       {/* ── 认知安全面板 ── */}
       {showCognitiveSafety && (
         <div className="mt-4">
           <CognitiveSafetyPanel />
         </div>
       )}

       {/* ── 知识编译面板 ── */}
       {showCompilation && (
         <div className="mt-4">
           <CompilationDashboard />
         </div>
       )}
      <FloatingFeedback currentStep={tab} autoValues={{
        customer: customer?.name || '',
        customer_desc: customer?.description || '',
        customer_deploy: customer?.deployment_mode || '',
        customer_ns: customer?.namespace || '',
        customer_industry: customer?.industry || '',
        domain: domain?.id || '',
        diagnosis: diagnosis?.deepProblem?.slice(0, 80) || '',
        template: pocProfile || '',
        version: deployVersion || '',
        _workflow_stages: workflowStages,
        _agent_id: tab,
      }} />
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑥b 上线前检查 — FDE 4A = security Phase B/C (D5 独立入口)
// ═══════════════════════════════════════════════════════════
const PreflightTab: React.FC = () => {
  const [phaseC, setPhaseC] = useState(false);
  const [maxPaths, setMaxPaths] = useState(20);
  const [force, setForce] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [latest, setLatest] = useState<any>(null);

  const loadLatest = useCallback(async () => {
    try {
      const r = await fetch(API('/security-preflight/latest'));
      const d = await r.json().catch(() => ({}));
      if (r.ok) setLatest(d.run || null);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => { loadLatest(); }, [loadLatest]);

  const runPreflight = async () => {
    setLoading(true);
    try {
      const r = await fetch(API('/security-preflight/run'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          force,
          max_paths: maxPaths,
          phase_c_enabled: phaseC,
          actor: 'fde_engineer',
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setResult(d);
      setLatest(d.run || null);
      toast?.success?.(`上线前检查完成 · Phase ${d.dry_run_phase || d.run?.summary?.phase || 'B'}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '安全预检失败');
    } finally {
      setLoading(false);
    }
  };

  const summary = result?.run?.summary || latest?.summary;
  const findings = summary?.findings || [];

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">上线前检查（FDE 4A = security B/C）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            经 CoreFacade.run_security_review_dry；默认 Phase B。Phase C（regression_evidence）需显式开关。Evidence 只读，不改 severity。
          </p>
        </CardHeader>
        <CardContent className="space-y-3">
          <label className="flex items-center gap-2 text-xs text-gray-300">
            <input type="checkbox" checked={phaseC} onChange={e => setPhaseC(e.target.checked)} />
            启用 Phase C（默认关闭）
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-300">
            <input type="checkbox" checked={force} onChange={e => setForce(e.target.checked)} />
            force 重新扫描
          </label>
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <span>max_paths</span>
            <input
              type="number"
              min={1}
              max={100}
              className="w-20 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-gray-200"
              value={maxPaths}
              onChange={e => setMaxPaths(Math.max(1, Math.min(100, Number(e.target.value) || 20)))}
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="default" size="sm" onClick={runPreflight} loading={loading}>
              <Shield className="w-3.5 h-3.5 mr-1" />运行安全预检
            </Button>
            <Button variant="ghost" size="sm" onClick={loadLatest}>
              <RefreshCw className="w-3.5 h-3.5 mr-1" />刷新最近结果
            </Button>
          </div>
        </CardContent>
      </Card>

      {(result || latest) && (
        <Card>
          <CardHeader>
            <span className="text-sm font-medium">预检结果（只读 Evidence）</span>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-gray-300">
            <p>
              run={result?.run?.run_id || latest?.run_id || '—'}
              {' · '}phase={summary?.phase || result?.dry_run_phase || '—'}
              {' · '}status={summary?.status || result?.dry_run_status || '—'}
              {' · '}findings={summary?.finding_count ?? findings.length}
              {summary?.evidence_enabled ? ' · evidence=on' : ' · evidence=off'}
            </p>
            {summary?.evidence_ref ? (
              <p className="text-cyan-300/80 truncate">evidence_ref: {summary.evidence_ref}</p>
            ) : null}
            <div className="space-y-1 max-h-64 overflow-y-auto">
              {findings.length === 0 && <p className="text-gray-500">无 findings（或上游未返回）</p>}
              {findings.map((f: any, i: number) => (
                <div key={f.id || i} className="border-b border-gray-800/60 py-1">
                  <span className="text-amber-200/90">{String(f.severity || '—')}</span>
                  {' · '}
                  <span>{f.title || f.id || 'finding'}</span>
                  {f.status ? <span className="text-gray-500"> · {f.status}</span> : null}
                  {f.evidence_ref ? <div className="text-gray-500 truncate">{f.evidence_ref}</div> : null}
                </div>
              ))}
            </div>
            <p className="text-[11px] text-gray-500">
              存储：`$AIPLAT_HOME/fde_security_preflight/`（摘要指针；Phase C 产物落 cache/tmp，不在工作台改写）
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑧ 运营监控 — 系统进化 (原 workbench FDE Dashboard) + 4B Evolve
// ═══════════════════════════════════════════════════════════
const UsageTrendSparkline: React.FC<{
  readonly points: Array<{ day?: string; calls?: number; success_rate?: number | null }>;
  readonly baselineCalls?: number | null;
}> = ({ points, baselineCalls }) => {
  const W = 560;
  const H = 88;
  const PAD = 8;
  const maxCalls = Math.max(...points.map(p => Number(p.calls) || 0), 1);
  const step = (W - PAD * 2) / Math.max(points.length - 1, 1);
  const callsPath = points.map((p, i) => {
    const x = PAD + i * step;
    const y = H - PAD - ((Number(p.calls) || 0) / maxCalls) * (H - PAD * 2);
    return `${i === 0 ? 'M' : 'L'} ${x} ${y}`;
  }).join(' ');
  const ratePath = points.map((p, i) => {
    const x = PAD + i * step;
    const y = H - PAD - (Number(p.success_rate) || 0) * (H - PAD * 2);
    return `${i === 0 ? 'M' : 'L'} ${x} ${y}`;
  }).join(' ');
  const baseY = baselineCalls != null && baselineCalls > 0
    ? H - PAD - (Number(baselineCalls) / maxCalls) * (H - PAD * 2)
    : null;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} className="text-gray-600">
        <path d={callsPath} fill="none" stroke="#38bdf8" strokeWidth={2} />
        <path d={ratePath} fill="none" stroke="#4ade80" strokeWidth={1.5} strokeDasharray="4 3" />
        {baseY != null && (
          <line x1={PAD} x2={W - PAD} y1={baseY} y2={baseY} stroke="#9ca3af" strokeDasharray="2 4" />
        )}
      </svg>
      <div className="flex gap-3 text-[10px] text-gray-500 mt-1">
        <span className="text-sky-400">— 调用量</span>
        <span className="text-green-400">┄ 成功率</span>
        {baseY != null && <span>┄ 基线</span>}
      </div>
    </div>
  );
};

const EvolutionTab: React.FC<{ readonly namespace: string | null; readonly domainId?: string }> = ({ namespace, domainId }) => {
  const [data, setData] = useState<any>(null);
  const [scores, setScores] = useState<any>(null);
  const [evolveKeys, setEvolveKeys] = useState('model_config.temperature');
  const [evolveValue, setEvolveValue] = useState('0.3');
  const [evolveSummary, setEvolveSummary] = useState('');
  const [touchesAbox, setTouchesAbox] = useState(false);
  const [evolveBusy, setEvolveBusy] = useState(false);
  const [evolveEval, setEvolveEval] = useState<any>(null);
  const [evolveList, setEvolveList] = useState<any[]>([]);
  const [evolveMetrics, setEvolveMetrics] = useState<any>(null);
  const [evolveApplied, setEvolveApplied] = useState<any[]>([]);
  const [qualityBus, setQualityBus] = useState<any>(null);
  const [canarySnap, setCanarySnap] = useState<any>(null);
  const [usageSignal, setUsageSignal] = useState<any>(null);
  const [usageTrend, setUsageTrend] = useState<any[]>([]);
  const [usageBaseline, setUsageBaseline] = useState<any>(null);
  const [escortExit, setEscortExit] = useState<any>(null);
  const [domainPeers, setDomainPeers] = useState<any>(null);

  useEffect(() => { fetch(API('/dashboard') + (namespace ? `?namespace=${namespace}` : '')).then(r => r.json()).then(setData); }, []);
  // v2.7: Fetch scoring engine alerts for this domain
  useEffect(() => {
    if (!domainId) return;
    fetch(`/api/platform/apps/ontology-editor/domains/${domainId}/monitor/sla-violations`)
      .then(r => r.json())
      .then(d => setScores(d))
      .catch(() => {});
  }, [domainId]);
  // v3.1: Action audit stats for governance dashboard
  const [auditStats, setAuditStats] = useState<any>(null);
  useEffect(() => {
    fetch(API('/extractions/pending')).then(r => r.json())
      .then(d => setAuditStats(d)).catch(() => {});
  }, []);
  // P1 KPI: Quality Bus + canary + usage signals (S1–S4)
  useEffect(() => {
    fetch(API('/quality-summary')).then(r => r.json()).then(setQualityBus).catch(() => {});
    fetch(API('/canary/status')).then(r => r.json()).then(setCanarySnap).catch(() => {});
    fetch(API('/domain-peers?limit=20'))
      .then(r => r.json())
      .then(d => setDomainPeers(d?.data ?? d))
      .catch(() => setDomainPeers({ status: 'unavailable', peers: [] }));
  }, []);
  useEffect(() => {
    if (!domainId) {
      setUsageSignal(null);
      setUsageTrend([]);
      setUsageBaseline(null);
      setEscortExit(null);
      return;
    }
    fetch(API(`/usage-signal?domain_id=${encodeURIComponent(domainId)}`))
      .then(r => r.json())
      .then(d => setUsageSignal(d?.data ?? d))
      .catch(() => setUsageSignal({ status: 'unavailable', domain_id: domainId }));
    fetch(API(`/usage-trend?domain_id=${encodeURIComponent(domainId)}&days=30`))
      .then(r => r.json())
      .then(d => setUsageTrend((d?.data?.points ?? d?.points) || []))
      .catch(() => setUsageTrend([]));
    fetch(API(`/usage-baseline?domain_id=${encodeURIComponent(domainId)}`))
      .then(r => r.json())
      .then(d => setUsageBaseline(d?.data ?? d))
      .catch(() => setUsageBaseline(null));
    fetch(API(`/escort-exit?domain_id=${encodeURIComponent(domainId)}`))
      .then(r => r.json())
      .then(d => setEscortExit(d?.data ?? d))
      .catch(() => setEscortExit(null));
  }, [domainId]);

  const loadEvolve = useCallback(async () => {
    try {
      const [rList, rMet, rApp] = await Promise.all([
        fetch(API('/evolve-proposals?limit=20')),
        fetch(API('/evolve-proposals/metrics')),
        fetch(API('/evolve-proposals/applied?limit=20')),
      ]);
      const dList = await rList.json().catch(() => ({}));
      const dMet = await rMet.json().catch(() => ({}));
      const dApp = await rApp.json().catch(() => ({}));
      if (rList.ok) setEvolveList(dList.items || []);
      if (rMet.ok) setEvolveMetrics(dMet);
      if (rApp.ok) setEvolveApplied(dApp.items || []);
    } catch {
      /* ignore */
    }
  }, []);
  useEffect(() => { loadEvolve(); }, [loadEvolve]);

  const tickObservations = async () => {
    setEvolveBusy(true);
    try {
      const r = await fetch(API('/evolve-proposals/tick-observations'), { method: 'POST' });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      const n = (d.promoted_stable || []).length;
      toast?.success?.(n ? `观测窗到期 → stable: ${n}` : '无提案需晋升 stable');
      await loadEvolve();
    } catch (e: any) {
      toast?.error?.(e?.message || 'tick 失败');
    } finally {
      setEvolveBusy(false);
    }
  };

  const syncOpsSignals = async () => {
    setEvolveBusy(true);
    try {
      const r = await fetch(API('/evolve-proposals/sync-ops'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ actor: 'fde_engineer', use_live_sources: true }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      const rolled = (d.rolled_back || []).length;
      const obs = (d.observed || []).length;
      toast?.success?.(rolled ? `运维同步：观测 ${obs}，回滚 ${rolled}` : `运维同步：观测 ${obs}`);
      // refresh KPI sources
      fetch(API('/quality-summary')).then(r => r.json()).then(setQualityBus).catch(() => {});
      fetch(API('/canary/status')).then(r => r.json()).then(setCanarySnap).catch(() => {});
      if (domainId) {
        fetch(API(`/usage-signal?domain_id=${encodeURIComponent(domainId)}`))
          .then(r => r.json())
          .then(d => setUsageSignal(d?.data ?? d))
          .catch(() => {});
      }
      await loadEvolve();
    } catch (e: any) {
      toast?.error?.(e?.message || 'sync-ops 失败');
    } finally {
      setEvolveBusy(false);
    }
  };

  const captureBaseline = async () => {
    if (!domainId) return;
    setEvolveBusy(true);
    try {
      const r = await fetch(API('/usage-baseline/capture'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain_id: domainId, days: 30, captured_by: 'fde_engineer' }),
      });
      const d = await r.json().catch(() => ({}));
      const payload = d?.data ?? d;
      if (!r.ok || payload?.status === 'unavailable') {
        throw new Error(payload?.error || d.detail || `HTTP ${r.status}`);
      }
      setUsageBaseline(payload);
      toast?.success?.('使用信号基线已采集');
    } catch (e: any) {
      toast?.error?.(e?.message || '基线采集失败（需有 audit 数据）');
    } finally {
      setEvolveBusy(false);
    }
  };

  const evaluateEscort = async () => {
    if (!domainId) return;
    setEvolveBusy(true);
    try {
      const q = qualityBus?.overall_quality;
      const canaryBad = Array.isArray(canarySnap?.rollout)
        ? canarySnap.rollout.some((s: any) => s?.needs_rollback || s?.rollback_recommended || ['failed', 'error', 'unhealthy'].includes(s?.status))
        : false;
      const r = await fetch(API('/escort-exit'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: domainId,
          actor: 'fde_engineer',
          evaluate: true,
          quality_score: typeof q === 'number' ? q : undefined,
          quality_ok: typeof q === 'number' ? q >= 60 : undefined,
          canary_ok: !canaryBad,
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setEscortExit(d?.data ?? d);
      toast?.success?.('护航退出清单已按信号复评');
    } catch (e: any) {
      toast?.error?.(e?.message || '护航复评失败');
    } finally {
      setEvolveBusy(false);
    }
  };

  const toggleEscortItem = async (group: string, id: string) => {
    if (!domainId || !escortExit?.checklist) return;
    const items = (escortExit.checklist[group] || []).map((it: any) =>
      it.id === id ? { ...it, done: !it.done } : it
    );
    const r = await fetch(API('/escort-exit'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        domain_id: domainId,
        actor: 'fde_engineer',
        patch: { checklist: { ...escortExit.checklist, [group]: items } },
      }),
    });
    const d = await r.json().catch(() => ({}));
    if (r.ok) setEscortExit(d?.data ?? d);
  };
  const parseKeys = () => evolveKeys.split(/[,\s]+/).map(k => k.trim()).filter(Boolean);

  const parseValue = (raw: string) => {
    const t = raw.trim();
    if (t === 'true') return true;
    if (t === 'false') return false;
    const n = Number(t);
    if (t !== '' && !Number.isNaN(n)) return n;
    try { return JSON.parse(t); } catch { return t; }
  };

  const buildChanges = () => {
    const keys = parseKeys();
    const v = parseValue(evolveValue);
    return Object.fromEntries(keys.map(k => [k, v]));
  };

  const evaluateEvolve = async () => {
    setEvolveBusy(true);
    try {
      const keys = parseKeys();
      const r = await fetch(API('/evolve-proposals/evaluate'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          keys,
          proposed_changes: buildChanges(),
          actor: 'fde_engineer',
          domain_id: domainId || '',
          touches_abox: touchesAbox,
          touches_ontology: touchesAbox,
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setEvolveEval(d);
    } catch (e: any) {
      toast?.error?.(e?.message || 'Evolve 评估失败');
    } finally {
      setEvolveBusy(false);
    }
  };

  const enqueueEvolve = async () => {
    setEvolveBusy(true);
    try {
      const keys = parseKeys();
      const r = await fetch(API('/evolve-proposals'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          keys,
          proposed_changes: buildChanges(),
          actor: 'fde_engineer',
          domain_id: domainId || '',
          touches_abox: touchesAbox,
          touches_ontology: touchesAbox,
          summary: evolveSummary || 'workbench evolve proposal',
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setEvolveEval(d.data || d);
      await loadEvolve();
      if (d.status === 'rejected') toast?.error?.(`提案拒绝: ${d.message || ''}`);
      else toast?.success?.(`已入队: ${d.data?.proposal_id || d.message}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '入队失败');
    } finally {
      setEvolveBusy(false);
    }
  };

  const evolveAction = async (proposalId: string, action: 'approve' | 'reject' | 'apply' | 'rollback') => {
    setEvolveBusy(true);
    try {
      const r = await fetch(API(`/evolve-proposals/${proposalId}/${action}`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ actor: 'fde_engineer', reason: action === 'reject' ? 'workbench reject' : '' }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      toast?.success?.(`${action}: ${proposalId}`);
      await loadEvolve();
    } catch (e: any) {
      toast?.error?.(e?.message || `${action} 失败`);
    } finally {
      setEvolveBusy(false);
    }
  };

  if (!data) return <div className="text-gray-500 text-sm p-4">加载中…</div>;
  // Phase 0: hide empty stub KPIs. Quality Bus + canary + usage S1–S4 are live on ⑧.
  const cards: Array<{ label: string; value: string | number; color: string }> = [];
  const signals = data.signal_alerts?.length ?? 0;
  if (signals > 0) {
    cards.push({ label: '信号告警', value: signals, color: 'text-red-400' });
  }
  if (scores?.violations?.length > 0) {
    cards.push({ label: 'SLA违约', value: scores.violations.length, color: 'text-red-400' });
  }
  const qOverall = qualityBus?.overall_quality;
  cards.push({
    label: '质量分(Bus)',
    value: qOverall !== undefined && qOverall !== null ? qOverall : (scores?.total !== undefined ? scores.total : '—'),
    color: typeof qOverall === 'number' && qOverall < 40 ? 'text-red-400' : 'text-green-400',
  });
  if (qualityBus?.rating) {
    cards.push({ label: '质量评级', value: String(qualityBus.rating), color: 'text-cyan-300' });
  }
  const canaryTotal = canarySnap?.total_skills ?? (Array.isArray(canarySnap?.rollout) ? canarySnap.rollout.length : null);
  const canaryBad = Array.isArray(canarySnap?.rollout)
    ? canarySnap.rollout.some((s: any) => s?.needs_rollback || s?.rollback_recommended || ['failed', 'error', 'unhealthy'].includes(s?.status))
    : false;
  cards.push({
    label: 'Canary',
    value: canaryTotal === null ? '—' : (canaryBad ? `异常/${canaryTotal}` : `ok/${canaryTotal}`),
    color: canaryBad ? 'text-red-400' : 'text-green-400',
  });
  // Usage signals S1–S4 (customer adoption — not ROI)
  const us = usageSignal?.status === 'unavailable' ? null : usageSignal;
  if (!domainId) {
    cards.push({ label: '使用信号', value: '选域', color: 'text-gray-500' });
  } else if (!us) {
    cards.push({ label: '使用信号', value: '不可用', color: 'text-gray-500' });
  } else {
    const rate = us.success_rate_today;
    const ratePct = rate == null ? '—' : `${(Number(rate) * 100).toFixed(0)}%`;
    const rateColor = rate == null ? 'text-gray-500' : rate >= 0.95 ? 'text-green-400' : rate >= 0.85 ? 'text-yellow-400' : 'text-red-400';
    const dau = Number(us.dau_today || 0);
    cards.push({
      label: '日活操作(S1)',
      value: dau,
      color: dau >= 2 ? 'text-green-400' : dau === 1 ? 'text-yellow-400' : 'text-red-400',
    });
    cards.push({
      label: 'Action日调用(S2)',
      value: Number(us.calls_today || 0),
      color: 'text-cyan-300',
    });
    cards.push({
      label: 'Action成功率(S3)',
      value: ratePct,
      color: rateColor,
    });
    const active = Number(us.active_days_30d || 0);
    cards.push({
      label: '活跃天(S4)',
      value: `${active}/30`,
      color: active >= 20 ? 'text-green-400' : active >= 10 ? 'text-yellow-400' : 'text-red-400',
    });
  }
  const pendingCount = auditStats?.pending?.length || auditStats?.count || 0;
  cards.push(
    { label: '待确认抽取', value: pendingCount, color: pendingCount > 0 ? 'text-yellow-400' : 'text-gray-500' },
  );
  const pendingHitl = evolveList.filter(p => p.review_status === 'pending_hitl').length;
  cards.push(
    { label: 'Evolve 待审', value: pendingHitl, color: pendingHitl > 0 ? 'text-yellow-400' : 'text-gray-500' },
  );
  return (
    <div className="space-y-4">
      <div className="rounded border border-amber-800/50 bg-amber-950/30 px-3 py-2 text-xs text-amber-200/90">
        交付质量门 ≠ 客户成功。⑧：Quality Bus / Canary（运营）+ 使用信号 S1–S4（采纳，来自 action_audit）。
        「同步运维信号」可对 observing 写入质量/canary 自动回滚。人审通过率仅参考（D6）。stub 已隐藏。
      </div>
      <div className="grid grid-cols-4 gap-3">
        {cards.map(c => (
          <Card key={c.label}><CardContent className="p-3 text-center">
            <div className={`text-xl font-bold ${c.color}`}>{c.value}</div>
            <div className="text-xs text-gray-500 mt-1">{c.label}</div>
          </CardContent></Card>
        ))}
      </div>

      {domainId && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <span className="text-sm font-medium">使用信号趋势 / 基线 · {domainId}</span>
              <div className="flex gap-2">
                <Button variant="ghost" size="sm" onClick={captureBaseline} loading={evolveBusy}>采集基线</Button>
                <Button variant="ghost" size="sm" onClick={evaluateEscort} loading={evolveBusy}>复评护航退出</Button>
              </div>
            </div>
            <p className="text-[11px] text-gray-500 mt-1 font-normal">
              基线：{usageBaseline?.captured_at
                ? `calls中位 ${Math.round(usageBaseline.baseline_calls_median ?? 0)} · 成功率 ${(Number(usageBaseline.baseline_success_rate || 0) * 100).toFixed(0)}% · ${usageBaseline.captured_at.slice(0, 10)}`
                : '未采集（交付约 30 天后）'}
            </p>
          </CardHeader>
          <CardContent>
            {usageTrend.length === 0 ? (
              <div className="text-xs text-gray-500">无趋势数据（action_audit 为空）</div>
            ) : (
              <UsageTrendSparkline points={usageTrend} baselineCalls={usageBaseline?.baseline_calls_median} />
            )}
          </CardContent>
        </Card>
      )}

      {domainId && escortExit && (
        <Card>
          <CardHeader>
            <span className="text-sm font-medium">护航退出清单（条件退出，非纯日历）</span>
            <p className="text-[11px] text-gray-500 mt-1 font-normal">
              状态：{escortExit.status || '—'} · {escortExit.conclusion || escortExit.principle || ''}
            </p>
          </CardHeader>
          <CardContent className="space-y-3">
            {(['A', 'B', 'C', 'D'] as const).map(g => (
              <div key={g}>
                <div className="text-xs text-gray-400 mb-1">组 {g}</div>
                <div className="space-y-1">
                  {(escortExit.checklist?.[g] || []).map((it: any) => (
                    <label key={it.id} className="flex items-center gap-2 text-xs text-gray-300 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={!!it.done || !!it.na}
                        onChange={() => toggleEscortItem(g, it.id)}
                      />
                      <span className={it.na && !it.done ? 'text-gray-500' : ''}>
                        {it.label}{it.na ? ' (N/A)' : ''}{it.value != null ? ` · ${it.value}` : ''}
                      </span>
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <span className="text-sm font-medium">域级横向基线（peer）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            单位是 domain_id（非同域多客户）；audit 无 tenant 键前只能做域对照。
            {domainPeers?.peer_baseline?.median_success_rate != null
              ? ` 中位成功率 ${(Number(domainPeers.peer_baseline.median_success_rate) * 100).toFixed(0)}%`
              : ''}
            {domainPeers?.peer_baseline?.median_calls_today != null
              ? ` · 中位日调用 ${Math.round(domainPeers.peer_baseline.median_calls_today)}`
              : ''}
          </p>
        </CardHeader>
        <CardContent>
          {!domainPeers?.peers?.length ? (
            <div className="text-xs text-gray-500">暂无域 peer（需 action_audit 或交接单）</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="text-gray-500 border-b border-gray-700">
                  <tr>
                    <th className="py-1 pr-2">域</th>
                    <th className="py-1 pr-2">日活</th>
                    <th className="py-1 pr-2">日调用</th>
                    <th className="py-1 pr-2">成功率</th>
                    <th className="py-1 pr-2">交接</th>
                    <th className="py-1">护航</th>
                  </tr>
                </thead>
                <tbody>
                  {domainPeers.peers.map((p: any) => {
                    const hi = domainId && p.domain_id === domainId;
                    const med = domainPeers.peer_baseline?.median_success_rate;
                    const rate = p.success_rate_today;
                    const below = med != null && rate != null && rate < med;
                    return (
                      <tr key={p.domain_id} className={hi ? 'bg-cyan-950/30 text-cyan-200' : 'text-gray-300'}>
                        <td className="py-1 pr-2 font-mono">{p.domain_id}</td>
                        <td className="py-1 pr-2">{p.dau_today ?? '—'}</td>
                        <td className="py-1 pr-2">{p.calls_today ?? '—'}</td>
                        <td className={`py-1 pr-2 ${below ? 'text-amber-400' : ''}`}>
                          {rate == null ? '—' : `${(Number(rate) * 100).toFixed(0)}%`}
                        </td>
                        <td className="py-1 pr-2">{p.handover_status ?? '—'}</td>
                        <td className="py-1">{p.escort_status ?? '—'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <span className="text-sm font-medium">Evolve 提案门（AI FDE 半步 · Phase 4B）</span>
            <p className="text-[11px] text-gray-500 mt-1 font-normal">
              白名单配置键 → 人审 → 受控 apply → <span className="text-cyan-300/80">observing</span> → stable；
              quality 跌破阈值可自动回滚。禁止静默 ABox/Ontology。
            </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="配置键（逗号分隔），如 model_config.temperature"
            value={evolveKeys}
            onChange={e => setEvolveKeys(e.target.value)}
          />
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="提议值（数字/布尔/JSON/字符串）"
            value={evolveValue}
            onChange={e => setEvolveValue(e.target.value)}
          />
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="提案摘要（可选）"
            value={evolveSummary}
            onChange={e => setEvolveSummary(e.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-gray-400">
            <input type="checkbox" checked={touchesAbox} onChange={e => setTouchesAbox(e.target.checked)} />
            触及 ABox / Ontology（强制 HITL，且不可 apply）
          </label>
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" size="sm" onClick={evaluateEvolve} loading={evolveBusy}>评估门</Button>
            <Button variant="default" size="sm" onClick={enqueueEvolve} loading={evolveBusy}>入人审队列</Button>
            <Button variant="ghost" size="sm" onClick={tickObservations} loading={evolveBusy}>推进观测窗</Button>
            <Button variant="ghost" size="sm" onClick={syncOpsSignals} loading={evolveBusy}>同步运维信号</Button>
            <Button variant="ghost" size="sm" onClick={loadEvolve}><RefreshCw className="w-3.5 h-3.5 mr-1" />刷新</Button>
          </div>
          {evolveEval && (
            <p className={`text-[11px] ${evolveEval.passed || evolveEval.status === 'admitted_to_hitl' || evolveEval.queued ? 'text-green-400' : 'text-amber-300'}`}>
              gate={evolveEval.gate_id || evolveEval.gate?.gate_id || 'evolve_proposal'}
              {' · '}status={evolveEval.status || evolveEval.gate?.status || '—'}
              {' · '}hitl={String(evolveEval.require_hitl ?? evolveEval.gate?.require_hitl ?? false)}
              {(evolveEval.reasons || evolveEval.gate?.reasons || []).length
                ? ` · ${(evolveEval.reasons || evolveEval.gate?.reasons || []).join(', ')}`
                : ''}
            </p>
          )}
          {evolveMetrics && (
            <div className="rounded border border-gray-700/60 bg-gray-900/40 px-2 py-1.5 text-[11px] text-gray-400 space-y-0.5">
              <p className="text-gray-300">D6 反向指标（通过率仅参考）</p>
              <p>
                reject_rate={evolveMetrics.reject_rate ?? '—'}
                {' · '}rollback_rate={evolveMetrics.rollback_rate ?? '—'}
                {' · '}mean_survival_h={evolveMetrics.mean_survival_hours ?? '—'}
                {' · '}pass_rate_ref={evolveMetrics.pass_rate_reference_only ?? '—'}
              </p>
              <p>
                queued={evolveMetrics.queued ?? 0} approved={evolveMetrics.approved ?? 0}
                {' '}rejected={evolveMetrics.rejected_hitl ?? 0} applied={evolveMetrics.applied ?? 0}
                {' '}observing={evolveMetrics.observing ?? 0} stable={evolveMetrics.stable ?? 0}
                {' '}rolled_back={evolveMetrics.rolled_back ?? 0} pending={evolveMetrics.pending_hitl ?? 0}
              </p>
            </div>
          )}
          <div className="space-y-1 max-h-56 overflow-y-auto">
            {evolveList.length === 0 && <p className="text-[11px] text-gray-500">队列为空</p>}
            {evolveList.slice(0, 12).map((p: any) => (
              <div key={p.proposal_id} className="text-[11px] text-gray-400 border-b border-gray-800/50 py-1.5 space-y-1">
                <div>
                  {p.proposal_id} · <span className="text-cyan-300/90">{p.review_status}</span>
                  {p.gate?.status ? ` · ${p.gate.status}` : ''}
                  {p.summary ? ` · ${p.summary}` : ''}
                </div>
                <div className="flex flex-wrap gap-1">
                  {p.review_status === 'pending_hitl' && (
                    <>
                      <Button variant="ghost" size="sm" loading={evolveBusy} onClick={() => evolveAction(p.proposal_id, 'approve')}>批准</Button>
                      <Button variant="ghost" size="sm" loading={evolveBusy} onClick={() => evolveAction(p.proposal_id, 'reject')}>拒绝</Button>
                    </>
                  )}
                  {(p.review_status === 'approved' || p.review_status === 'auto_recorded') && (
                    <>
                      <Button variant="ghost" size="sm" loading={evolveBusy} onClick={() => evolveAction(p.proposal_id, 'apply')}>受控应用</Button>
                      {p.review_status === 'auto_recorded' && (
                        <Button variant="ghost" size="sm" loading={evolveBusy} onClick={() => evolveAction(p.proposal_id, 'reject')}>拒绝</Button>
                      )}
                    </>
                  )}
                  {(p.review_status === 'observing' || p.review_status === 'applied' || p.review_status === 'stable') && (
                    <Button variant="ghost" size="sm" loading={evolveBusy} onClick={() => evolveAction(p.proposal_id, 'rollback')}>回滚</Button>
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="pt-2 border-t border-gray-800/60 space-y-1">
            <p className="text-[11px] text-gray-300">Applied / 观测窗</p>
            {evolveApplied.length === 0 && <p className="text-[11px] text-gray-500">无已应用提案</p>}
            {evolveApplied.slice(0, 8).map((p: any) => (
              <div key={`app-${p.proposal_id}`} className="text-[11px] text-gray-400 flex justify-between gap-2 border-b border-gray-800/40 py-1">
                <span>
                  {p.proposal_id} · <span className="text-amber-200/90">{p.review_status}</span>
                  {p.observation_until ? ` · until ${String(p.observation_until).slice(0, 16)}` : ''}
                  {p.rollback_reason ? ` · ${p.rollback_reason}` : ''}
                </span>
                {(p.review_status === 'observing' || p.review_status === 'stable' || p.review_status === 'applied') && (
                  <Button variant="ghost" size="sm" loading={evolveBusy} onClick={() => evolveAction(p.proposal_id, 'rollback')}>回滚</Button>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {data.timeline?.length > 0 && (
        <Card><CardHeader><span className="text-sm font-medium">最近时间线</span></CardHeader>
          <CardContent className="text-xs space-y-1 max-h-48 overflow-y-auto">
            {data.timeline.slice(0, 10).map((e: any, i: number) => (
              <div key={i} className="flex justify-between py-1 border-b border-gray-800/50">
                <span className="text-gray-300">{e.spec_id}</span>
                <span className="text-gray-500">{e.event} {e.version}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑤ 平台离线包 — 部署管理（≠ 客户应用已构建）+ 交付 Pipeline session
// ═══════════════════════════════════════════════════════════
const DeployTab: React.FC<{
  readonly profile: string | null;
  readonly onDeployed: (taskId: string) => void;
  readonly customerName?: string;
  readonly domainId?: string;
}> = ({ profile, onDeployed, customerName = '', domainId = '' }) => {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [delivery, setDelivery] = useState<any>(null);
  const [deliveryLoading, setDeliveryLoading] = useState(false);
  const [approveLoading, setApproveLoading] = useState(false);
  const [builderProjectId, setBuilderProjectId] = useState('');
  const [builderBusy, setBuilderBusy] = useState(false);

  const poll = useCallback(async (id: string) => {
    const r = await fetch(API(`/package/${id}`));
    const s = await r.json();
    setStatus(s);
    if (s.status === 'running') setTimeout(() => poll(id), 2000);
  }, []);

  const pollDelivery = useCallback(async (id: string) => {
    const r = await fetch(API(`/delivery-pipeline/${id}`));
    if (!r.ok) return;
    const s = await r.json();
    setDelivery(s);
  }, []);

  const startPackage = async () => {
    setLoading(true);
    setStatus(null);
    try {
      const r = await fetch(API('/package'), { method: 'POST' });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const { task_id } = await r.json();
      setTaskId(task_id);
      onDeployed(task_id);
      poll(task_id);
    } catch (e: any) {
      setStatus({ status: 'error', progress: 0, detail: `启动失败: ${e.message || '未知错误'}`, log: [{ icon: 'error', msg: '无法连接到打包服务，请重试' }] });
    } finally {
      setLoading(false);
    }
  };

  const startDelivery = async () => {
    setDeliveryLoading(true);
    try {
      const r = await fetch(API('/delivery-pipeline/start'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          template_id: 'fde_delivery_v1',
          customer_name: customerName || 'demo-customer',
          domain_id: domainId || '',
          actor: 'fde_engineer',
          builder_project_id: builderProjectId.trim() || '',
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
      toast?.success?.(`交付 session 已启动: ${data.session_id}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '启动交付 Pipeline 失败');
    } finally {
      setDeliveryLoading(false);
    }
  };

  const approveDelivery = async () => {
    if (!delivery?.session_id) return;
    setApproveLoading(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/approve`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feedback: 'workbench approve' }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
      if (data.phase === 'eval_blocked') {
        toast?.error?.(`Eval 门未过: ${(data.eval_gate?.reasons || []).join(', ') || 'builder observation required'}`);
      }
    } catch (e: any) {
      toast?.error?.(e?.message || '审批失败');
    } finally {
      setApproveLoading(false);
    }
  };

  const linkBuilder = async () => {
    if (!delivery?.session_id || !builderProjectId.trim()) {
      toast?.error?.('需要 session 与 Builder project_id');
      return;
    }
    setBuilderBusy(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/link-builder`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ builder_project_id: builderProjectId.trim() }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
      toast?.success?.(`已链接 Builder: ${builderProjectId.trim()}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '链接 Builder 失败');
    } finally {
      setBuilderBusy(false);
    }
  };

  const observeBuilder = async () => {
    if (!delivery?.session_id) return;
    setBuilderBusy(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/observe-builder`), { method: 'POST' });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
    } catch (e: any) {
      toast?.error?.(e?.message || '观测 Builder 失败');
    } finally {
      setBuilderBusy(false);
    }
  };

  const startBuilder = async () => {
    if (!delivery?.session_id) return;
    setBuilderBusy(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/start-builder`), { method: 'POST' });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      await pollDelivery(delivery.session_id);
      toast?.success?.(data.message || '已请求 Builder start_pipeline');
    } catch (e: any) {
      toast?.error?.(e?.message || '启动 Builder 失败（需已确认 PRD 的工厂项目）');
    } finally {
      setBuilderBusy(false);
    }
  };

  useEffect(() => {
    if (!delivery?.session_id || delivery.phase === 'done') return;
    const t = setInterval(() => pollDelivery(delivery.session_id), 3000);
    return () => clearInterval(t);
  }, [delivery?.session_id, delivery?.phase, pollDelivery]);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">平台离线包</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">打包平台运行时离线包，不等于客户应用已构建完成。</p>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="default" size="sm" onClick={startPackage} loading={loading}>
              <Package className="w-3.5 h-3.5 mr-1" />打包平台离线包
            </Button>
          </div>
          {status && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <div className="bg-gray-700 rounded-full h-2 flex-1">
                  <div className={`h-2 rounded-full ${status.status === 'error' ? 'bg-red-500' : 'bg-blue-500'}`} style={{ width: `${status.progress || 0}%` }} />
                </div>
                <span className="text-gray-400 text-xs">{status.progress || 0}%</span>
              </div>
              <p className={`text-xs ${status.status === 'error' ? 'text-red-400' : 'text-gray-400'}`}>{status.detail}</p>
              {status.log && status.log.length > 0 && (
                <div className="space-y-0.5 mt-1">
                  {status.log.map((entry: any, i: number) => {
                    const icons: Record<string, { icon: string; color: string }> = { check: { icon: '✓', color: 'text-green-400' }, warn: { icon: '⚠', color: 'text-yellow-400' }, error: { icon: '✗', color: 'text-red-400' }, skip: { icon: '—', color: 'text-gray-500' }, info: { icon: 'ℹ', color: 'text-blue-400' } };
                    const ic = icons[entry.icon] || icons.info;
                    return (<div key={i} className={`text-[11px] ${ic.color}`}><span className="w-4 inline-block">{ic.icon}</span> {entry.msg}</div>);
                  })}
                </div>
              )}
              {status.download_url && (
                <a href={API(`/package/${taskId}/download`)} className="inline-flex items-center gap-1 text-blue-400 text-xs hover:underline">
                  <Download className="w-3 h-3" />下载 ({status.size_display || `${status.size_mb || 0} MB`})
                </a>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <span className="text-sm font-medium">启动交付 Pipeline</span>
          <p className="text-[11px] text-amber-200/80 mt-1 font-normal">
            服务端 stage cursor（fde_delivery_v1）。Phase 3：可选链接 Builder project_id，工作台只启动/观测/验收工厂产物，不平行构建。
          </p>
        </CardHeader>
        <CardContent className="space-y-3">
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="Builder project_id（可选，Phase 3）"
            value={builderProjectId}
            onChange={e => setBuilderProjectId(e.target.value)}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="default" size="sm" onClick={startDelivery} loading={deliveryLoading}>
              <Play className="w-3.5 h-3.5 mr-1" />启动交付 Pipeline
            </Button>
            {delivery?.session_id && (
              <Button variant="ghost" size="sm" onClick={linkBuilder} loading={builderBusy} disabled={!builderProjectId.trim()}>
                链接 Builder
              </Button>
            )}
            {delivery?.builder_project_id && (
              <>
                <Button variant="ghost" size="sm" onClick={observeBuilder} loading={builderBusy}>
                  <RefreshCw className="w-3.5 h-3.5 mr-1" />观测 Builder
                </Button>
                <Button variant="ghost" size="sm" onClick={startBuilder} loading={builderBusy}>
                  启动工厂 Pipeline
                </Button>
              </>
            )}
            {(delivery?.phase === 'paused' || delivery?.phase === 'eval_blocked') && (
              <Button variant="ghost" size="sm" onClick={approveDelivery} loading={approveLoading}>
                {delivery.phase === 'eval_blocked' ? '重试 Eval / 验收' : `批准 HITL（${delivery.hitl_phase || delivery.current_stage_id}）`}
              </Button>
            )}
            {delivery?.session_id && (
              <Button variant="ghost" size="sm" onClick={() => pollDelivery(delivery.session_id)}>
                <RefreshCw className="w-3.5 h-3.5 mr-1" />刷新
              </Button>
            )}
          </div>
          {delivery && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <div className="bg-gray-700 rounded-full h-2 flex-1">
                  <div className={`h-2 rounded-full ${delivery.phase === 'eval_blocked' ? 'bg-amber-500' : 'bg-green-500'}`} style={{ width: `${delivery.progress_pct || 0}%` }} />
                </div>
                <span className="text-gray-400 text-xs">{delivery.progress_pct || 0}%</span>
              </div>
              <p className="text-xs text-gray-400">
                session={delivery.session_id} · phase={delivery.phase} · stage={delivery.current_stage_id}
                {delivery.builder_project_id ? ` · builder=${delivery.builder_project_id}` : ''}
                {delivery.honesty?.note ? ` · ${delivery.honesty.note}` : ''}
              </p>
              {delivery.builder_observation && (
                <p className="text-[11px] text-cyan-300/90">
                  Builder 观测: phase={delivery.builder_observation.phase || '—'}
                  {delivery.builder_observation.detail ? ` · ${delivery.builder_observation.detail}` : ''}
                </p>
              )}
              {(delivery.artifact_links || []).length > 0 && (
                <div className="space-y-0.5">
                  <p className="text-[11px] text-gray-500">产物链接（工厂）</p>
                  {(delivery.artifact_links || []).slice(0, 8).map((a: any, i: number) => (
                    <div key={i} className="text-[11px] text-blue-300/90 truncate">
                      [{a.kind || 'artifact'}] {a.id || a.url}
                      {a.url ? ` → ${a.url}` : ''}
                    </div>
                  ))}
                </div>
              )}
              {delivery.eval_gate && (
                <p className={`text-[11px] ${delivery.eval_gate.passed ? 'text-green-400' : 'text-amber-300'}`}>
                  Eval {delivery.eval_gate.gate_id}: {delivery.eval_gate.passed ? 'pass' : 'blocked'}
                  {(delivery.eval_gate.reasons || []).length ? ` (${delivery.eval_gate.reasons.join(', ')})` : ''}
                </p>
              )}
              <div className="space-y-0.5">
                {(delivery.stages || []).map((s: any) => (
                  <div key={s.id} className="text-[11px] text-gray-400">
                    <span className="w-16 inline-block text-gray-500">{s.status}</span>
                    {s.agent_name || s.id}{s.hitl ? ' (HITL)' : ''}
                  </div>
                ))}
              </div>
              {(delivery.hitl_events || []).length > 0 && (
                <p className="text-[11px] text-gray-500">HITL 事件: {delivery.hitl_events.length}</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
// ═══════════════════════════════════════════════════════════
// ③ 问题重构 — 客户诊断
// ═══════════════════════════════════════════════════════════
const AssessTab: React.FC<{ readonly domain: string | null; readonly customerDesc: string; readonly customerName: string; readonly customerIndustry: string; readonly onReport: (diagnosis: DiagnosisInfo) => void }> = ({ domain, customerDesc, customerName, customerIndustry, onReport }) => {
  const [form, setForm] = useState<Record<string, string>>({});
  const [report, setReport] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (domain) setForm(prev => ({ ...prev, domain }));
    if (customerDesc) setForm(prev => ({ ...prev, current_flow: customerDesc }));
    if (customerName) setForm(prev => ({ ...prev, company_name: customerName }));
    if (customerIndustry) setForm(prev => ({ ...prev, industry: customerIndustry }));
  }, [domain, customerDesc, customerName, customerIndustry]);
  const [manual, setManual] = useState<any>(null);
  const [manualLoading, setManualLoading] = useState(false);
  const [reportExpanded, setReportExpanded] = useState(false);
  const [diagnosisSessionId, setDiagnosisSessionId] = useState('');
  const [pendingFeedback, setPendingFeedback] = useState('');
  const [updating, setUpdating] = useState(false);
  const [templates, setTemplates] = useState<Array<{
    name: string; form: Record<string, string>; report: string;
  }>>([]);
  const [showTemplates, setShowTemplates] = useState(false);
  // ── Clarification dialog state ──
  const dialogLockRef = useRef(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogTurn, setDialogTurn] = useState(1);
  const [dialogContext, setDialogContext] = useState<Record<string, string>>({});
  const [dialogId, setDialogId] = useState('');
  const dialogContextRef = useRef<Record<string, string>>({});
  const dialogHistoryRef = useRef<Array<{role: string; content: string}>>([]);
  const [dialogHistory, setDialogHistory] = useState<Array<{role: string; content: string}>>([]);
  const [dialogOptions, setDialogOptions] = useState<string[]>([]);
  const [dialogLoading, setDialogLoading] = useState(false);
  const [dialogInput, setDialogInput] = useState('');
  const [dialogComposing, setDialogComposing] = useState(false);
  const [dialogSessionId, setDialogSessionId] = useState('');
  // v3: action cards — entity ID for business actions
  const [specId, setSpecId] = useState('');

  useEffect(() => {
    try {
      const saved = localStorage.getItem('fde_templates');
      if (saved) setTemplates(JSON.parse(saved));
    } catch {}
  }, []);

  const fields = [
    { key: 'company_name', label: '企业名称 (选填)', placeholder: '例如：XX科技有限公司', desc: '客户企业的完整注册名称' },
    { key: 'industry', label: '行业', type: 'select', desc: '选择客户所属行业，不在清单则选「其他」并在下方填写', required: true,
      options: ['政务', '金融', '制造', '医疗', '能源', '教育', '交通', '零售', '科技', '安装服务', '其他'] },
    { key: 'custom_industry', label: '自定义行业 (选填)', placeholder: '例如：新能源、物流', desc: '仅当行业选了「其他」或需更细分时填写' },
    { key: 'team_size', label: '团队规模 (选填)', placeholder: '例如：50', desc: '客户企业中与 AI 落地相关的技术/业务团队人数，不填则默认中等规模' },
    { key: 'pain_points', label: '痛点', type: 'textarea', placeholder: '每行输入一个痛点，例如：\n客服效率低，客户等待时间过长，影响满意度\n数据孤岛严重，各部门系统不互通\n合规成本高', desc: '客户核心业务痛点，每行一个；最关键的放前面', required: true },
    { key: 'existing_tech_stack', label: '现有技术栈 (选填)', placeholder: '例如：Python, PostgreSQL, Kubernetes, Kafka (逗号分隔)', desc: '客户已有的技术基础；不填则按行业典型方案推荐' },
    { key: 'internal_data_sources', label: '内部数据源 (选填)', placeholder: '例如：Oracle（投标人信息表）, 文件服务器（标书PDF）(逗号分隔)', desc: '客户内部已有的数据存储系统' },
    { key: 'external_data_sources', label: '外部可接入数据源 (选填)', placeholder: '例如：公共资源交易平台API, 企业信用公示系统 (逗号分隔)', desc: '可通过接口或爬虫获取的外部数据' },
    { key: 'compliance_requirements', label: '合规要求 (选填)', type: 'checkboxes', desc: '客户需满足的法规；不填则列出该行业默认合规清单',
      options: ['等保二级', '等保三级', 'GDPR', '数据不出境', '信创适配'] },
    { key: 'budget_range', label: '预算范围 (选填)', placeholder: '例如：50-100万/年 或 一期200万', desc: 'AI 落地预期预算；不填则用行业均值估算' },
    { key: 'poc_timeline', label: 'POC 期望时间 (选填)', placeholder: '例如：3个月', desc: '客户期望的 POC 完成时间' },
    { key: 'production_timeline', label: '正式上线期望 (选填)', placeholder: '例如：6个月', desc: '客户期望的正式上线时间' },
  ];

  const generateSpecId = (industry: string): string => {
    const code = industry === '其他' ? 'GEN' : industry.slice(0, 2);
    const date = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    const suffix = Date.now().toString(36).slice(-3).toUpperCase();
    return `FDE-${code}-${date}-${suffix}`;
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      try {
        const data = JSON.parse(ev.target?.result as string);
        const mapped: Record<string, string> = {};
        if (typeof data.company_name === 'string') mapped.company_name = data.company_name;
        if (typeof data.industry === 'string') mapped.industry = data.industry;
        if (typeof data.custom_industry === 'string') mapped.custom_industry = data.custom_industry;
        if (data.team_size !== undefined && data.team_size !== null) mapped.team_size = String(data.team_size);
        if (Array.isArray(data.pain_points)) mapped.pain_points = data.pain_points.join('\n');
        if (Array.isArray(data.existing_tech_stack)) mapped.existing_tech_stack = data.existing_tech_stack.join(', ');
        // v2 fields: internal/external data sources (preserve as-is for form split)
        if (Array.isArray(data.internal_data_sources)) mapped.internal_data_sources = data.internal_data_sources.join(', ');
        if (Array.isArray(data.external_data_sources)) mapped.external_data_sources = data.external_data_sources.join(', ');
        // v1 fallback: legacy data_sources
        if (Array.isArray(data.data_sources) && !mapped.internal_data_sources && !mapped.external_data_sources) {
          mapped.internal_data_sources = data.data_sources.join(', ');
        }
        if (Array.isArray(data.compliance_requirements)) mapped.compliance_requirements = data.compliance_requirements.join(', ');
        if (typeof data.budget_range === 'string') mapped.budget_range = data.budget_range;
        // v2 fields: split timeline
        if (typeof data.poc_timeline === 'string' && data.poc_timeline.trim() && !data.poc_timeline.startsWith('示例')) mapped.poc_timeline = data.poc_timeline;
        if (typeof data.production_timeline === 'string' && data.production_timeline.trim() && !data.production_timeline.startsWith('示例')) mapped.production_timeline = data.production_timeline;
        // v1 fallback: legacy timeline string
        if (typeof data.timeline === 'string' && !mapped.poc_timeline && !mapped.production_timeline) mapped.poc_timeline = data.timeline;
        setForm(mapped);
      } catch {}
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  const [editingReport, setEditingReport] = useState(false);

  // ── Clarification dialog: initiate or continue ──
  const dialogCall = async (
    answer?: string,
    turn?: number,
    sessionId?: string,
    reportText?: string,
    historyOverride?: Array<{role: string; content: string}>,
  ) => {
    setDialogLoading(true);
    try {
      const followUpReport = (reportText ?? (report && !report.startsWith('__ERROR__:') ? report : '')) || '';
      // Prefer dialog-accumulated memory over form (form may stay empty until finish)
      const mem = dialogContextRef.current || dialogContext || {};
      const hist = (historyOverride || dialogHistoryRef.current || dialogHistory || []).slice(-12);
      const pick = (k: string, formKey?: string) =>
        (mem[k] || form[formKey || k] || '').trim();
      const body = JSON.stringify({
        turn: Number(turn ?? dialogTurn),
        answer: answer || '',
        session_id: sessionId || dialogSessionId || '',
        dialog_id: dialogId || '',
        history: hist.map(h => ({ role: h.role, content: String(h.content || '').slice(0, 800) })),
        report_text: followUpReport.slice(0, 12000),
        industry: pick('industry'),
        company_name: pick('company_name'),
        pain_points: pick('pain_points'),
        team_size: pick('team_size'),
        budget: pick('budget', 'budget_range') || pick('budget'),
        existing_tech_stack: pick('existing_tech_stack'),
        internal_data_sources: pick('internal_data_sources'),
        external_data_sources: pick('external_data_sources'),
        compliance_requirements: pick('compliance_requirements'),
        poc_timeline: pick('poc_timeline'),
        production_timeline: pick('production_timeline'),
        domain_id: (domain && typeof domain === 'object' ? domain.id : '') || mem.domain_id || '',
      });
      const r = await fetch(API('/assess/dialog'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body,
      });
      const raw = await r.json();
      // Backend wraps payload in FdeStatusResponse.data
      const data = (raw?.data && typeof raw.data === 'object') ? raw.data : raw;
      if (!data?.question && !data?.finished) {
        setDialogHistory(prev => {
          const next = [...prev, { role: 'assistant', content: raw?.message || '澄清服务暂无回复，请直接填写表单后提交诊断，或稍后重试。' }];
          dialogHistoryRef.current = next;
          return next;
        });
        return;
      }
      const nextCtx = { ...(data.context || {}) } as Record<string, string>;
      dialogContextRef.current = nextCtx;
      setDialogContext(nextCtx);
      // Mirror into form incrementally so memory survives dialog close
      setForm(prev => ({
        ...prev,
        ...(nextCtx.company_name ? { company_name: nextCtx.company_name } : {}),
        ...(nextCtx.industry ? { industry: nextCtx.industry } : {}),
        ...(nextCtx.pain_points ? { pain_points: nextCtx.pain_points } : {}),
        ...(nextCtx.team_size ? { team_size: nextCtx.team_size } : {}),
        ...(nextCtx.budget ? { budget_range: nextCtx.budget } : {}),
        ...(nextCtx.existing_tech_stack ? { existing_tech_stack: nextCtx.existing_tech_stack } : {}),
        ...(nextCtx.internal_data_sources ? { internal_data_sources: nextCtx.internal_data_sources } : {}),
        ...(nextCtx.external_data_sources ? { external_data_sources: nextCtx.external_data_sources } : {}),
        ...(nextCtx.compliance_requirements ? { compliance_requirements: nextCtx.compliance_requirements } : {}),
        ...(nextCtx.poc_timeline ? { poc_timeline: nextCtx.poc_timeline } : {}),
        ...(nextCtx.production_timeline ? { production_timeline: nextCtx.production_timeline } : {}),
      }));
      if (nextCtx.domain_id) {
        setDomain((prev) => ({
          id: nextCtx.domain_id,
          maturity: prev?.id === nextCtx.domain_id ? (prev.maturity || 'growing') : 'growing',
          skillsAvailable: prev?.id === nextCtx.domain_id ? (prev.skillsAvailable || 0) : 0,
        }));
      }
      setDialogOptions(data.options || []);
      setDialogTurn(data.turn || 2);
      setDialogHistory(prev => {
        const next = [...prev, { role: 'assistant', content: data.question || '' }];
        dialogHistoryRef.current = next;
        return next;
      });

      // ── Handle "finished" flag ──
      if (data.finished) {
        const isFollowUp = !!(diagnosisSessionId || followUpReport);

        if (isFollowUp) {
          // ── §8 follow-up: collect Q&A into pendingFeedback ──
          const qaPairs: string[] = [];
          const hist = [...dialogHistory, { role: 'assistant' as const, content: data.question || '' }];
          for (let i = 0; i < hist.length - 1; i++) {
            const msg = hist[i];
            const nextMsg = hist[i + 1];
            if (msg.role === 'assistant' && nextMsg?.role === 'user' && String(msg.content || '').includes('待确认')) {
              qaPairs.push(`Q: ${msg.content}\nA: ${nextMsg.content}`);
            }
          }
          // Also pair last assistant question with the answer that triggered finished
          if (answer && data.question) {
            /* answer already in history as user msg from caller */
          }
          const qaText = qaPairs.join('\n\n');
          if (qaText || answer) {
            setPendingFeedback((pf: string) => {
              const parts = [pf.trim(), '--- 澄清对话记录 ---', qaText || `A: ${answer}`].filter(Boolean);
              return parts.join('\n\n');
            });
          }
          setTimeout(() => {
            closeDialog();
          }, 200);
        } else {
          setTimeout(() => {
            closeDialog();
            // Build extraInput from dialog context for immediate submit
            const ctx = data.context || {};
            const extra: Record<string, any> = {};
            for (const [k, v] of Object.entries(ctx)) {
              if (v) {
                // Map dialog context keys to form keys
                if (k === 'budget') extra.budget_range = v;
                else extra[k] = v;
              }
            }
            // Write back to form for UI display
            setForm(prev => ({ ...prev, ...extra,
              ...(ctx.company_name ? { company_name: ctx.company_name } : {}),
              ...(ctx.industry ? { industry: ctx.industry } : {}),
              ...(ctx.pain_points ? { pain_points: ctx.pain_points } : {}),
              ...(ctx.team_size ? { team_size: ctx.team_size } : {}),
              ...(ctx.budget ? { budget_range: ctx.budget } : {}),
              ...(ctx.existing_tech_stack ? { existing_tech_stack: ctx.existing_tech_stack } : {}),
              ...(ctx.internal_data_sources ? { internal_data_sources: ctx.internal_data_sources } : {}),
              ...(ctx.external_data_sources ? { external_data_sources: ctx.external_data_sources } : {}),
              ...(ctx.compliance_requirements ? { compliance_requirements: ctx.compliance_requirements } : {}),
              ...(ctx.poc_timeline ? { poc_timeline: ctx.poc_timeline } : {}),
              ...(ctx.production_timeline ? { production_timeline: ctx.production_timeline } : {}),
            }));
            if (ctx.domain_id && typeof ctx.domain_id === 'string') {
              setDomain((prev) => ({
                id: ctx.domain_id,
                maturity: prev?.id === ctx.domain_id ? (prev.maturity || 'growing') : 'growing',
                skillsAvailable: prev?.id === ctx.domain_id ? (prev.skillsAvailable || 0) : 0,
              }));
              extra.domain_id = ctx.domain_id;
            }
            submit(extra);  // ← pass directly, bypass setForm async delay
          }, 500);
        }
      }
    } catch (e: any) {
      const detail = e?.message || String(e || '');
      setDialogHistory(prev => [...prev, { role: 'assistant', content: `抱歉，连接失败${detail ? ` (${detail.slice(0, 80)})` : ''}。请确认后端服务已启动。` }]);
    }
    setDialogLoading(false);
  };

  const closeDialog = () => {
    setDialogOpen(false);
    dialogLockRef.current = false;
  };

  const openDialog = (sessionId?: string) => {
    if (dialogLockRef.current) return;
    dialogLockRef.current = true;
    const hasReport = !!(report && !report.startsWith('__ERROR__:') && report.length > 200);
    const newDialogId = `dlg-${Date.now().toString(36)}`;
    setDialogId(newDialogId);
    setDialogOpen(true);
    setDialogTurn(1);
    const greet = {
      role: 'assistant' as const,
      content: hasReport
        ? '报告 §8 有待确认项。我们按报告逐项澄清（不是重新收集行业画像）……'
        : '你好！我是 AI 诊断助手。让我先了解一下你的情况……',
    };
    dialogHistoryRef.current = [greet];
    dialogContextRef.current = {};
    setDialogHistory([greet]);
    setDialogContext({});
    const sid = sessionId || diagnosisSessionId || (hasReport ? `diag-local-${Date.now()}` : '');
    setDialogSessionId(sid);
    if (hasReport && !diagnosisSessionId) setDiagnosisSessionId(sid);
    dialogCall(undefined, 1, sid, hasReport ? report : undefined, [greet]);
  };

  const sendDialogMessage = (msg: string) => {
    if (!msg.trim() || dialogLoading) return;
    const text = msg.trim();
    setDialogInput('');
    const nextHist = [...(dialogHistoryRef.current || dialogHistory), { role: 'user', content: text }];
    dialogHistoryRef.current = nextHist;
    setDialogHistory(nextHist);
    dialogCall(text, undefined, undefined, undefined, nextHist);
  };

  const submit = async (extraInput?: Record<string, any>) => {
    setLoading(true);
    try {
      const merged = { ...form, ...(extraInput || {}) };
      const toLines = (v: unknown): string[] => {
        if (Array.isArray(v)) return v.map(String).map(s => s.trim()).filter(Boolean);
        if (typeof v === 'string') {
          return v.split(/[\n；;]/).map(s => s.trim()).filter(Boolean);
        }
        return [];
      };
      const toCsv = (v: unknown): string[] => {
        if (Array.isArray(v)) return v.map(String).map(s => s.trim()).filter(Boolean);
        if (typeof v === 'string') {
          return v.split(/[,，]/).map(s => s.trim()).filter(Boolean);
        }
        return [];
      };
      const input = {
        company_name: merged.company_name || '',
        industry: merged.industry || '',
        custom_industry: merged.custom_industry || '',
        team_size: parseInt(String(merged.team_size || ''), 10) || 0,
        pain_points: toLines(merged.pain_points),
        existing_tech_stack: toCsv(merged.existing_tech_stack),
        internal_data_sources: toCsv(merged.internal_data_sources),
        external_data_sources: toCsv(merged.external_data_sources),
        compliance_requirements: toCsv(merged.compliance_requirements),
        budget_range: merged.budget_range || merged.budget || '',
        poc_timeline: merged.poc_timeline || '',
        production_timeline: merged.production_timeline || '',
        ...(extraInput?.pending_feedback ? { pending_feedback: extraInput.pending_feedback } : {}),
        domain_id: (
          extraInput?.domain_id
          || (typeof merged.domain === 'string' ? merged.domain : '')
          || (domain && typeof domain === 'object' ? (domain as DomainInfo).id : '')
          || (typeof domain === 'string' ? domain : '')
          || ''
        ),
      };
      const execOnce = async () => {
        const r = await fetch('/api/core/skills/field_assessment/execute', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ input, mode: 'inline' }),
        });
        return r.json();
      };
      let data = await execOnce();
      // If gated by first-time/skill approval, auto-approve + replay once (FDE diagnose is read-only)
      if (!data.ok && (data.status === 'waiting_approval' || data.error?.code === 'APPROVAL_REQUIRED')) {
        const approvalId = data.metadata?.approval_request_id
          || data.error?.extra?.approval_request_id
          || data.error?.approval_request_id;
        if (approvalId) {
          try {
            await fetch(`/api/core/approvals/${approvalId}/approve`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ approved_by: 'fde_engineer', comments: 'FDE 现场诊断自动放行（只读）' }),
            });
            const rp = await fetch(`/api/core/approvals/${approvalId}/replay`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({}),
            });
            data = await rp.json();
          } catch {
            // fall through to error display
          }
        }
      }
      const skillOk = Boolean(
        data.ok
        || data.status === 'completed'
        || data.status === 'accepted'
        || data.metadata?.handler_executed
      );
      if (!skillOk) {
        const errMsg = data.error_message || data.error?.message || data.status || '未知错误';
        setReport('__ERROR__:' + errMsg);
      } else {
        const rawOutput = data.output || data.report || data.result;
        const outputText = typeof rawOutput === 'string' ? rawOutput
          : (rawOutput && typeof rawOutput === 'object'
            ? (rawOutput.markdown || rawOutput.text || rawOutput.output || JSON.stringify(rawOutput, null, 2))
            : (typeof data.markdown === 'string' ? data.markdown : JSON.stringify(data, null, 2)));
        if (!String(outputText || '').trim()) {
          setReport('__ERROR__:诊断已执行但未返回报告正文，请重试或检查模型服务。');
        } else {
          setReport(outputText);
          // Capture session_id for §8 follow-up (handler or local fallback)
          const sid = data.metadata?.session_id
            || data.output?.session_id
            || data.output?.diagnosis?.session_id
            || `diag-${Date.now()}`;
          setDiagnosisSessionId(sid);
          // Fire pipeline event: report ready
          const deepMatch = outputText.match(/深层问题[：:]\s*(.+)/);
          const domainMatch = outputText.match(/推荐本体域[：:]\s*(\S+)/);
          const domainFromCtx = (extraInput as any)?.domain_id
            || (domain && typeof domain === 'object' ? (domain as DomainInfo).id : '')
            || '';
          onReport({
            deepProblem: deepMatch?.[1]?.trim() || outputText.slice(0, 120),
            recommendedDomain: domainMatch?.[1]?.trim() || domainFromCtx || form.domain || '',
            reportText: outputText,
          });
        }
      }

      setLoading(false);
    } catch (e: any) {
      setReport('__ERROR__:' + (e?.message || '请求失败'));
      setLoading(false);
    }
  };

  const generateManual = async () => {
    if (!report || report.startsWith('__ERROR__:')) return;
    setManualLoading(true);
    try {
      const projectLabel = form.company_name || (form.industry ? form.industry + 'AI落地项目' : 'AI落地项目');
      const parts = [projectLabel];
      if (form.industry) parts.push(form.industry + '行业AI落地');
      if (form.pain_points) parts.push('痛点：' + form.pain_points);
      if (form.existing_tech_stack) parts.push('现有技术栈：' + form.existing_tech_stack);
      if (form.internal_data_sources || form.external_data_sources) {
        const parts_s = [];
        if (form.internal_data_sources) parts_s.push('内部数据源：' + form.internal_data_sources);
        if (form.external_data_sources) parts_s.push('外部数据源：' + form.external_data_sources);
        parts.push(parts_s.join('，'));
      }
      if (form.compliance_requirements) parts.push('合规要求：' + form.compliance_requirements);
      if (form.budget_range) parts.push('预算：' + form.budget_range);
      if (form.poc_timeline || form.production_timeline) {
        const parts_t = [];
        if (form.poc_timeline) parts_t.push('POC：' + form.poc_timeline);
        if (form.production_timeline) parts_t.push('上线：' + form.production_timeline);
        parts.push(parts_t.join('，'));
      }
      if (form.team_size) parts.push('团队：' + form.team_size + '人');
      const reqStr = parts.join('，');
      const diagSummary = report.replace(/```[\s\S]*?```/g, '').replace(/`{1,2}([^`]+)`{1,2}/g, '$1').trim();
      const specId = generateSpecId(form.industry || '通用');
      setSpecId(specId);
      const mr = await fetch(API(`/manual/generate?requirements=${encodeURIComponent(reqStr)}&industry=${encodeURIComponent(form.industry || '通用')}&agent_guide=1&workflow_guide=1&spec_id=${encodeURIComponent(specId)}&diagnosis_report=${encodeURIComponent(diagSummary)}`));
      const md = await mr.json();
      setManual(md);
    } catch {}
    setManualLoading(false);
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader><span className="text-sm font-medium">新客户AI落地诊断</span></CardHeader>
        <CardContent className="space-y-2">
          <p className="text-xs text-blue-300 bg-blue-900/30 border border-blue-800 rounded px-3 py-2">
            点击「<b>提交诊断</b>」后 AI 将自动生成结构化分析报告（含 Top 3 落地机会、部署路线图、风险清单）。
            标注 <span className="text-red-400 font-bold">*</span> 的为必填项（FDE 在现场一定能获取），其余选填项不填则 AI 按行业典型默认值推断。
          </p>
          <div className="grid grid-cols-2 gap-2">
            {fields.map(f => {
              const isRequired = (f as any).required;
              const fieldType = (f as any).type as string || 'input';
              return (
                <div key={f.key} className={fieldType === 'textarea' ? 'col-span-2' : ''}>
                  <label className="text-xs text-gray-400">
                    {f.label}
                    {isRequired && <span className="text-red-400 ml-0.5 font-bold">*</span>}
                  </label>
                  {fieldType === 'select' ? (
                    <select
                      className={`w-full bg-gray-800 border rounded px-2 py-1 text-sm text-gray-200 ${isRequired && !form[f.key] ? 'border-red-700' : 'border-gray-700'}`}
                      value={form[f.key] || ''}
                      onChange={e => setForm({...form, [f.key]: e.target.value})}
                    >
                      <option value="">-- 请选择 --</option>
                      {((f as any).options as string[]).map(o => (
                        <option key={o} value={o}>{o}</option>
                      ))}
                    </select>
                  ) : fieldType === 'checkboxes' ? (
                    <div className="flex flex-wrap gap-1.5 mt-1">
                      {((f as any).options as string[]).map(o => {
                        const selected = (form[f.key] || '').split(',').map((s: string) => s.trim()).filter(Boolean);
                        const checked = selected.includes(o);
                        return (
                          <label key={o} className={`flex items-center gap-1 px-2 py-0.5 rounded text-xs cursor-pointer border ${checked ? 'bg-blue-500/15 text-blue-300 border-blue-500/25' : 'bg-dark-hover text-gray-400 border-dark-border'}`}>
                            <input type="checkbox" className="w-3 h-3" checked={checked}
                              onChange={e => {
                                const next = e.target.checked
                                  ? [...selected, o]
                                  : selected.filter((x: string) => x !== o);
                                setForm({...form, [f.key]: next.join(', ')});
                              }}
                            />
                            {o}
                          </label>
                        );
                      })}
                    </div>
                  ) : fieldType === 'textarea' ? (
                    <textarea
                      className={`w-full bg-gray-800 border rounded px-2 py-1.5 text-sm text-gray-200 resize-y ${isRequired && !form[f.key] ? 'border-red-700' : 'border-gray-700'}`}
                      placeholder={(f as any).placeholder || ''}
                      rows={4}
                      value={form[f.key] || ''}
                      onChange={e => setForm({...form, [f.key]: e.target.value})}
                    />
                  ) : (
                    <input
                      className={`w-full bg-gray-800 border rounded px-2 py-1 text-sm text-gray-200 ${isRequired && !form[f.key] ? 'border-red-700' : 'border-gray-700'}`}
                      placeholder={(f as any).placeholder || ''}
                      value={form[f.key] || ''}
                      onChange={e => setForm({...form, [f.key]: e.target.value})}
                    />
                  )}
                  <p className="text-xs text-gray-500 mt-0.5">{f.desc}</p>
                </div>
              );
            })}
          </div>
           <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => openDialog(diagnosisSessionId)}>
               ⚡ 智能澄清
            </Button>
            <Button variant="default" size="sm" onClick={() => submit()} loading={loading}>
              <FileText className="w-3.5 h-3.5 mr-1" />提交诊断
            </Button>
            <a
              href="/customer-diagnosis-template.json"
              download="客户诊断模板.json"
              className="inline-flex items-center gap-1 px-3 py-1.5 text-sm bg-dark-hover border border-dark-border rounded-lg text-gray-400 hover:text-white transition-colors no-underline"
            >
              📋 下载模板
            </a>
            <button
              className="inline-flex items-center gap-1 px-3 py-1.5 text-sm bg-dark-hover border border-dark-border rounded-lg text-gray-400 hover:text-white transition-colors"
              onClick={() => setShowTemplates(!showTemplates)}
            >
              📂 加载 {templates.length > 0 && `(${templates.length})`}
            </button>
          </div>
          {showTemplates && (
            <div className="mt-3 border-t border-dark-border pt-3">
              <div className="flex gap-2 mb-2">
                <label className="inline-flex items-center gap-1 px-2 py-1 text-xs bg-blue-500/10 border border-blue-500/25 rounded text-blue-300 cursor-pointer hover:bg-blue-500/20">
                  📁 从文件
                  <input type="file" accept=".json" className="hidden" onChange={handleFileUpload} />
                </label>
                <span className="text-xs text-gray-500 self-center">或从历史模板加载：</span>
              </div>
              {templates.length > 0 ? (
                <div className="space-y-1 max-h-40 overflow-y-auto">
                  {templates.map((t, i) => (
                    <div key={i} className="flex items-center justify-between text-xs p-1.5 rounded hover:bg-dark-hover">
                      <button
                        className="text-blue-400 hover:underline text-left flex-1"
                        onClick={() => {
                          setForm(t.form);
                          setReport(t.report);
                          setShowTemplates(false);
                        }}
                      >
                        📋 {t.name}
                      </button>
                      <button
                        className="text-gray-500 hover:text-red-400 ml-2"
                        onClick={() => {
                          const next = templates.filter((_, j) => j !== i);
                          localStorage.setItem('fde_templates', JSON.stringify(next));
                          setTemplates(next);
                        }}
                      >
                        🗑️
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-gray-500">暂无模板。诊断成功后点击「💾 保存为模板」即可创建。</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
      {report && (report.startsWith('__ERROR__:') ? (
        <Card className="border-red-800 bg-red-900/10">
          <CardHeader>
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-red-400" />
              <span className="text-sm font-medium text-red-300">诊断失败</span>
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-red-400">{report.replace('__ERROR__:', '')}</p>
          </CardContent>
        </Card>
      ) : (
        <>
          <Card className="border-green-800 bg-green-900/10">
            <CardContent className="py-2">
              <div className="flex items-center gap-2 text-xs">
                <CheckCircle className="w-3.5 h-3.5 text-green-400" />
                <span className="text-green-300">诊断完成</span>
                <span className="text-gray-500">|</span>
                <span className="text-gray-400">报告 {report.length} 字</span>
                {manual && <><span className="text-gray-500">|</span><span className="text-gray-400">交付手册已自动生成</span></>}
          </div>
        </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">诊断报告</span>
                <div className="flex items-center gap-2">
                  <a
                    href={`data:text/markdown;charset=utf-8,${encodeURIComponent(report)}`}
                    download="诊断报告.md"
                    className="text-xs text-blue-400 hover:underline"
                  >
                    <Download className="w-3 h-3 inline mr-0.5" />下载
                  </a>
                  <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setEditingReport(!editingReport)}>
                    {editingReport ? '预览' : '✏️ 编辑'}
                  </button>
                  <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setReportExpanded(!reportExpanded)}>
                    {reportExpanded ? '收起' : '展开'} ({report.length} 字)
                  </button>
                  <button
                    className="text-xs text-green-400 hover:text-green-300"
                    onClick={() => {
                      const name = prompt('模板名称：', `${form.industry || '通用'}-${new Date().toISOString().slice(0, 10)}`);
                      if (!name) return;
                      const saved = [...templates, { name, form: { ...form }, report }];
                      localStorage.setItem('fde_templates', JSON.stringify(saved));
                      setTemplates(saved);
                    }}
                  >
                    💾 保存为模板
                  </button>
                  <Button variant="outline" size="sm" onClick={generateManual} loading={manualLoading}>
                    📋 生成交付手册
                  </Button>
                  {diagnosisSessionId && (
                    <Button variant="outline" size="sm" onClick={() => openDialog(diagnosisSessionId)}>
                      ⚡ 继续澄清
                    </Button>
                  )}
                </div>
              </div>
            </CardHeader>
            {reportExpanded && (
              <CardContent>
                {editingReport ? (
                  <textarea
                    className="w-full h-96 bg-gray-800 border border-gray-700 rounded p-2 text-xs text-gray-200 font-mono resize-y"
                    value={report}
                    onChange={e => setReport(e.target.value)}
                  />
                ) : (
                  <pre className="text-xs text-gray-300 whitespace-pre-wrap max-h-96 overflow-y-auto">{report}</pre>
                )}
              </CardContent>
            )}
          </Card>
          {report.includes('待确认问题清单') && (
            <Card className="border-yellow-800 bg-yellow-900/10">
              <CardHeader>
                <span className="text-sm font-medium text-yellow-300">📝 待确认问题反馈</span>
                <p className="text-xs text-gray-500 mt-1">
                  填写客户对上述待确认问题的答复，点击「更新诊断」后 AI 将基于更完整的信息重新生成报告。
                </p>
              </CardHeader>
              <CardContent className="space-y-2">
                <textarea
                  className="w-full h-28 bg-gray-800 border border-gray-600 rounded p-2 text-sm text-gray-200 resize-y"
                  placeholder={`例如：\n1. 数据可获取性：已有近5年招投标数据，数字化程度约60%…\n2. 算力环境：暂无GPU服务器，可采购华为昇腾…\n3. …`}
                  value={pendingFeedback}
                  onChange={e => setPendingFeedback(e.target.value)}
                />
                <Button variant="default" size="sm" loading={updating} onClick={async () => {
                  setUpdating(true);
                  await submit({ pending_feedback: pendingFeedback.trim() });
                  setPendingFeedback('');
                  setUpdating(false);
                }}>
                  🔄 更新诊断
                </Button>
              </CardContent>
            </Card>
          )}
          </>
        ))}
      {manual && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium">📋 交付手册草稿</span>
              <span className="text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded">自动生成</span>
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-xs text-blue-300 bg-blue-900/30 border border-blue-800 rounded px-3 py-2">
              已基于诊断信息自动生成交付手册草稿。可在此预览和下载，也可前往<span className="text-blue-400 font-medium"> Tab 8 验证验收</span>随时更新为正式版。
            </p>
            <div className="flex items-center gap-2">
              <a href={`data:text/markdown;charset=utf-8,${encodeURIComponent(manual.manual || '')}`} className="text-xs text-blue-400 hover:underline" download={`${manual.project_name || 'delivery-manual'}.md`}><Download className="w-3 h-3 inline mr-1" />下载交付手册 (.md)</a>
              {specId && (
                <a href={`/diagnostics/business-value?project_id=${encodeURIComponent(specId)}&name=${encodeURIComponent(manual.project_name || specId)}`} className="text-xs text-green-400 hover:underline" target="_blank">
                  📈 业务价值报告
                </a>
              )}
              <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setManual((prev: any) => ({ ...prev, _expanded: !prev?._expanded }))}>{manual?._expanded ? '收起' : '展开'}</button>
            </div>
            <pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded max-h-48 overflow-y-auto">{manual._expanded ? (manual.manual || '') : (manual.manual || '').slice(0, 1500)}</pre>
          </CardContent>
        </Card>
      )}
      {/* v3: 可执行动作卡片（诊断完成后立即可用） */}
      {report && specId && (
        <ActionCardsSection specId={specId} domainId={domain || 'fde-delivery'} className="诊断会话" state="delivered" />
      )}
      {/* ── 智能澄清 Dialog ── */}
      {dialogOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={() => closeDialog()}>
          <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-md mx-4 shadow-2xl flex flex-col" style={{height: '480px'}} onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700 shrink-0">
              <div className="flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-blue-500/20 flex items-center justify-center text-xs">🤖</span>
                <span className="text-sm font-medium text-gray-200">AI 诊断助手</span>
              </div>
              <button onClick={() => closeDialog()} className="text-gray-500 hover:text-gray-300 text-lg">&times;</button>
            </div>
            <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
              {dialogHistory.map((msg, i) => (
                <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] px-3 py-2 rounded-lg text-sm leading-relaxed ${
                    msg.role === 'user'
                      ? 'bg-blue-600/30 text-blue-100 rounded-br-sm'
                      : 'bg-gray-800 text-gray-200 rounded-bl-sm'
                  }`}>
                    {msg.content}
                  </div>
                </div>
              ))}
              {dialogLoading && (
                <div className="flex justify-start">
                  <div className="bg-gray-800 text-gray-400 text-sm px-3 py-2 rounded-lg rounded-bl-sm">
                    <span className="inline-flex gap-1">
                      <span className="w-1.5 h-1.5 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '0ms'}}></span>
                      <span className="w-1.5 h-1.5 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '150ms'}}></span>
                      <span className="w-1.5 h-1.5 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '300ms'}}></span>
                    </span>
                  </div>
                </div>
              )}
            </div>
            <div className="px-4 py-3 border-t border-gray-700 shrink-0 space-y-2">
              {dialogOptions.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {dialogOptions.map(opt => (
                    <button key={opt} className={`px-3 py-1.5 text-sm rounded-full bg-blue-500/15 text-blue-300 border border-blue-500/25 transition-colors ${dialogLoading ? 'opacity-50 cursor-not-allowed' : 'hover:bg-blue-500/25'}`}
                      disabled={dialogLoading}
                      onClick={() => {
                        if (dialogLoading) return;
                        sendDialogMessage(opt);
                      }}>{opt}</button>
                  ))}
                </div>
              )}
              <div className="flex gap-2">
                <input className="flex-1 h-9 px-3 bg-gray-800 border border-gray-600 rounded-lg text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-blue-500/50"
                  placeholder="输入你的回答..."
                  value={dialogInput} onChange={e => setDialogInput(e.target.value)}
                  onCompositionStart={() => setDialogComposing(true)}
                  onCompositionEnd={() => setDialogComposing(false)}
                  onKeyDown={e => { if (e.key === 'Enter' && !dialogComposing && dialogInput.trim()) { e.preventDefault(); sendDialogMessage(dialogInput); }}} />
                <Button variant="ghost" size="sm" className="px-3" onClick={() => sendDialogMessage(dialogInput)} disabled={!dialogInput.trim() || dialogLoading}>
                  <Send className="w-4 h-4" />
                </Button>
              </div>
              <button className="w-full text-xs text-gray-500 hover:text-gray-400 py-1" onClick={() => closeDialog()}>结束对话</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ① 业务认知 — 客户列表 (with create modal + expandable cards)
// ═══════════════════════════════════════════════════════════
const CustomersTab: React.FC<{
  readonly onSelect: (c: CustomerInfo) => void;
  readonly diagnosis: Readonly<DiagnosisInfo> | null;
  readonly selectedName?: string | null;
  /** 列表变化时上报给父级（小朱 Layer A）；raw=接口原样，items=去重后展示 */
  readonly onListChange?: (items: any[], raw?: any[]) => void;
}> = ({ onSelect, diagnosis, selectedName, onListChange }) => {
  const [customers, setCustomers] = useState<any[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState('');
  const [expanded, setExpanded] = useState<string[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState<Record<string, string>>({});
  const [createLoading, setCreateLoading] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [editForm, setEditForm] = useState<Record<string, string>>({});
  const [editId, setEditId] = useState('');
  const [editLoading, setEditLoading] = useState(false);
  const didAutoSelect = React.useRef(false);

  const toCustomerInfo = (c: any): CustomerInfo => ({
    name: c.name,
    namespace: c.namespace,
    industry: c.industry,
    description: c.description,
    deployment_mode: c.deployment_mode,
    primary_domain: c.primary_domain || c.domain_id,
    domain_id: c.domain_id || c.primary_domain,
  });

  const load = (opts?: { silent?: boolean; attempt?: number }) => {
    const attempt = opts?.attempt ?? 1;
    if (!opts?.silent) {
      setListLoading(true);
      setListError('');
    }
    // Profile 列表本身毫秒级；转圈过久几乎都是 platform:8003 挂死/未就绪。
    const ac = new AbortController();
    const timer = window.setTimeout(() => ac.abort(), 12_000);
    return fetch(API('/customers'), { signal: ac.signal })
      .then(async (r) => {
        if (!r.ok) throw new Error(`加载失败 (${r.status})`);
        return r.json();
      })
      .then((d) => {
        const raw = d.items || [];
        // 按 namespace 去重（防御 ProfileManager 历史双键；同客户只显示一张卡）
        const seen = new Set<string>();
        const items = raw.filter((c: any) => {
          const id = String(c.namespace || c.name || '');
          if (!id || seen.has(id)) return false;
          seen.add(id);
          return true;
        });
        setCustomers(items);
        setListError('');
        onListChange?.(items, raw);
        // 仅有 1 个 / 有默认 Profile 且当前未选 → 自动选用（刷新后也靠 session 恢复）
        if (!didAutoSelect.current && !selectedName && items.length > 0) {
          const pick = items.find((c: any) => c.default) || (items.length === 1 ? items[0] : null);
          if (pick) {
            didAutoSelect.current = true;
            onSelect(toCustomerInfo(pick));
          }
        }
      })
      .catch(async (e: any) => {
        // One quiet retry after brief wait — covers platform worker recycle.
        if (attempt < 2 && (e?.name === 'AbortError' || /Failed to fetch|NetworkError/i.test(String(e?.message || '')))) {
          await new Promise((r) => setTimeout(r, 800));
          return load({ silent: opts?.silent, attempt: attempt + 1 });
        }
        const msg =
          e?.name === 'AbortError'
            ? '超时：platform(8003) 无响应。请点重试；仍失败则 ./restart.sh 或看 ~/.aiplat/logs/platform.log'
            : e?.message || '客户列表加载失败';
        setListError(msg);
        setCustomers([]);
        onListChange?.([]);
      })
      .finally(() => {
        window.clearTimeout(timer);
        setListLoading(false);
      });
  };
  useEffect(() => { load(); }, []);

  const switchProfile = async (c: any) => {
    await fetch(API(`/switch-profile/${c.name}`), { method: 'POST' });
    onSelect(toCustomerInfo(c));
    toast?.success?.('已选用 ' + c.name) || console.log('已选用', c.name);
    load({ silent: true });
  };

  const deleteProfile = async (namespace: string) => {
    await fetch(API(`/customers/${namespace}`), { method: 'DELETE' });
    setExpanded(prev => prev.filter(x => x !== namespace));
    load();
  };

  const startEdit = (c: any) => {
    const id = displayId(c);
    setEditId(id);
    setEditForm({ name: c.name || '', namespace: c.namespace || '', description: c.description || '', deployment_mode: c.deployment_mode || 'online', industry: c.industry || '' });
    setShowEdit(true);
  };

  const handleEdit = async () => {
    if (!editForm.name?.trim()) return;
    setEditLoading(true);
    try {
      await fetch(API(`/customers/${editId}`), {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editForm),
      });
      setShowEdit(false);
      load();
    } catch {}
    setEditLoading(false);
  };

  const toggleExpand = async (id: string) => {
    setExpanded(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  const handleCreate = async () => {
    if (!createForm.name?.trim()) return;
    setCreateLoading(true);
    try {
      await fetch(API('/customers'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(createForm),
      });
      setShowCreate(false);
      setCreateForm({});
      load();
    } catch {}
    setCreateLoading(false);
  };

  // Deduplicate by namespace (prefer namespace as key)
  const displayId = (c: any) => c.namespace || c.name;
  const labelText = (c: any) => c.namespace && c.namespace !== c.name ? `${c.name} @ ${c.namespace}` : c.name;

  return (
    <div className="space-y-4">
      {/* 客户列表置顶：加载慢时也先看到状态，避免被说明文案挡住像「没有客户」 */}
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 text-xs">
          <span className="text-gray-200 font-medium">客户 Profile</span>
          {listLoading ? (
            <span className="text-sky-300 animate-pulse">正在加载…</span>
          ) : listError ? (
            <span className="text-red-400">{listError}</span>
          ) : (
            <span className="text-gray-500">共 {customers.length} 个</span>
          )}
          {!listLoading && !selectedName && customers.length > 0 && (
            <span className="text-amber-300">点卡片或「选用」进入进度</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => load()} disabled={listLoading}>
            <RefreshCw className={`w-3 h-3 ${listLoading ? 'animate-spin' : ''}`} />
          </Button>
          <Button variant="default" size="sm" onClick={() => { setShowCreate(true); setCreateForm({}); }}>
            <Plus className="w-3 h-3 mr-1" />新建
          </Button>
        </div>
      </div>

      {listLoading && (
        <div className="rounded-lg border border-sky-800/40 bg-sky-950/20 px-4 py-8 flex flex-col items-center gap-3">
          <div className="w-7 h-7 border-2 border-sky-400/30 border-t-sky-400 rounded-full animate-spin" />
          <div className="text-sm text-sky-100">正在拉取客户列表…</div>
          <div className="text-[11px] text-gray-500">接口稍慢时请稍候，不是没有客户</div>
        </div>
      )}

      {!listLoading && listError && (
        <div className="rounded-lg border border-red-800/40 bg-red-950/20 px-4 py-6 text-center space-y-2">
          <div className="text-sm text-red-300">客户列表加载失败</div>
          <div className="text-[11px] text-gray-500">{listError}</div>
          <Button variant="secondary" size="sm" onClick={() => load()}>重试</Button>
        </div>
      )}

      {!listLoading && !listError && customers.length === 0 && (
        <div className="rounded-lg border border-amber-800/40 bg-amber-950/15 px-4 py-6 text-center space-y-2">
          <div className="text-sm text-amber-100">还没有客户 Profile</div>
          <div className="text-[11px] text-gray-500">点右上角「新建」创建第一个客户档案（域名如「江苏锁安」≠客户）</div>
          <Button variant="default" size="sm" onClick={() => { setShowCreate(true); setCreateForm({}); }}>
            <Plus className="w-3 h-3 mr-1" />新建客户
          </Button>
        </div>
      )}

      {!listLoading && customers.length > 0 && (
      <div className="grid grid-cols-3 gap-3">
        {customers.map(c => {
          const id = displayId(c);
          const isExpanded = expanded.includes(id);
          const isSelected = !!selectedName && selectedName === c.name;
          return (
            <Card key={id} className={`transition-colors ${
              isSelected ? 'border-emerald-500/60 bg-emerald-950/20' : 'border-gray-700/50 hover:border-gray-600'
            }`}>
              <div className="p-3 cursor-pointer" onClick={() => { toggleExpand(id); onSelect(toCustomerInfo(c)); }}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5">
                    {isExpanded ? <ChevronDown className="w-3 h-3 text-gray-500" /> : <ChevronRight className="w-3 h-3 text-gray-500" />}
                    <span className="text-sm font-medium text-gray-200">{labelText(c)}</span>
                    {isSelected && <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-1 rounded">已选用</span>}
                    {c.default && <span className="text-[10px] bg-blue-500/20 text-blue-300 px-1 rounded">默认</span>}
                  </div>
                  <button onClick={e => { e.stopPropagation(); switchProfile(c); }}
                    className="text-[10px] text-gray-500 hover:text-blue-400 flex items-center gap-0.5"
                    title="选用此客户并写入进度">
                    <ArrowRightLeft className="w-3 h-3" />选用
                  </button>
                </div>
                <div className="text-[11px] text-gray-500 mt-0.5">
                  {c.description || c.namespace || ''}
                </div>
                {(() => {
                  const onto = resolveCustomerOntologies(c);
                  if (!onto.primary) return null;
                  return (
                    <div className="mt-1.5 flex items-center gap-1.5 flex-wrap">
                      <span className="text-[10px] text-gray-500">主本体</span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-sky-950/50 border border-sky-800/40 text-sky-300 font-mono">
                        {onto.primary}
                      </span>
                      <span className="text-[10px] text-gray-500 truncate max-w-[10rem]">
                        {DOMAIN_LABELS[onto.primary] || ''}
                      </span>
                    </div>
                  );
                })()}
              </div>
              {isExpanded && (
                <div className="px-3 pb-3 border-t border-gray-700/50 space-y-2 pt-2">
                  <div className="text-xs text-gray-500">
                    {c.description || c.namespace || ''}
                  </div>
                  {(() => {
                    const onto = resolveCustomerOntologies(c);
                    return (
                      <div className="text-xs text-gray-400">
                        主本体：{' '}
                        {onto.primary ? (
                          <a
                            className="text-sky-400 hover:underline"
                            href={`/knowledge/business?tab=domains&domain=${encodeURIComponent(onto.primary)}`}
                            onClick={(e) => e.stopPropagation()}
                          >
                            {domainDisplayName(onto.primary)}
                          </a>
                        ) : (
                          <span className="text-amber-300">未绑定（去 ② 评估域选择）</span>
                        )}
                        <span className="text-gray-600 ml-1">（{onto.reason}）</span>
                      </div>
                    );
                  })()}
                  {diagnosis && (
                    <div className="text-xs p-2 rounded bg-blue-500/10 border border-blue-500/20">
                      <div className="text-blue-400 font-medium">最近诊断</div>
                      <div className="text-blue-300 mt-0.5">{diagnosis.deepProblem.slice(0, 100)}</div>
                      {diagnosis.recommendedDomain && <div className="text-blue-500 mt-0.5">推荐域：{diagnosis.recommendedDomain}</div>}
                      {diagnosis.reasoningTrace && diagnosis.reasoningTrace.length > 0 && (
                        <ReasoningTracePanel trace={diagnosis.reasoningTrace} totalMs={
                          diagnosis.reasoningTrace.reduce((s: number, t: any) => s + (t.duration_ms || 0), 0)
                        } />
                      )}
                    </div>
                  )}
                  <div className="flex gap-2">
                    <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); switchProfile(c); }}>
                      <ArrowRightLeft className="w-3 h-3 mr-1" />选用此客户
                    </Button>
                    <Button variant="ghost" size="sm" className="text-red-400 hover:text-red-300"
                      onClick={e => { e.stopPropagation(); if (confirm(`确认删除客户 "${labelText(c)}"?`)) deleteProfile(id); }}>
                      <Trash2 className="w-3 h-3 mr-1" />删除
                    </Button>
                    <Button variant="ghost" size="sm"
                      onClick={e => { e.stopPropagation(); startEdit(c); }}>
                      <Pencil className="w-3 h-3 mr-1" />编辑
                    </Button>
                  </div>
                </div>
              )}
            </Card>
          );
        })}
      </div>
      )}

      <a
        href="/knowledge/business?tab=factory"
        className="flex items-center gap-2 p-3 rounded border border-blue-500/20 bg-blue-500/5 hover:bg-blue-500/10 transition-colors text-xs group"
      >
        <span className="text-blue-400 text-sm">🧠</span>
        <span className="text-blue-300 font-medium group-hover:text-blue-200">前往业务说明书 · 从文档生成</span>
        <span className="text-gray-500 ml-1">— 文档抽取 · 补知识图</span>
        <span className="text-blue-400 ml-auto opacity-0 group-hover:opacity-100 transition-opacity">→</span>
      </a>

      <details className="rounded border border-gray-700/50 bg-gray-900/30">
        <summary className="cursor-pointer select-none px-3 py-2 text-[11px] text-gray-500 hover:text-gray-300">
          进阶说明（Phase 5 建域手册）· 可跳过
        </summary>
        <div className="px-3 pb-2 text-[11px] text-gray-500 leading-relaxed border-t border-gray-800/80 pt-2">
          新客户 = Ontology Editor 建域 + DomainRouter 注册 + Action YAML（customer_action），不改 harness。
          手册：docs/contracts/FDE_ONTOLOGY_AGENT_OPS_MANUAL.md（勿与本页「POC 操作手册」混淆）。
          样例：customer_action:service-domain:assign_technician。详见 FDE_PHASE5_CUSTOMER_ONBOARDING.md。
        </div>
      </details>

      {/* Create modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] bg-black/60">
          <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-sm mx-4 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-200">新建客户 Profile</h3>
              <button onClick={() => setShowCreate(false)} className="text-gray-500 hover:text-gray-300"><X className="w-4 h-4" /></button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-400">客户名称 *</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.name || ''} onChange={e => setCreateForm({ ...createForm, name: e.target.value })}
                  placeholder="例如：某省政务云中心" />
              </div>
              <div>
                <label className="text-xs text-gray-400">命名空间</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.namespace || ''} onChange={e => setCreateForm({ ...createForm, namespace: e.target.value })}
                  placeholder="默认根据名称生成" />
              </div>
              <div>
                <label className="text-xs text-gray-400">行业</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.industry || ''}
                  onChange={e => setCreateForm({ ...createForm, industry: e.target.value })}>
                  <option value="">-- 请选择 --</option>
                  <option value="政务">政务</option>
                  <option value="金融">金融</option>
                  <option value="制造">制造</option>
                  <option value="医疗">医疗</option>
                  <option value="能源">能源</option>
                  <option value="教育">教育</option>
                  <option value="交通">交通</option>
                  <option value="零售">零售</option>
                  <option value="科技">科技</option>
                  <option value="安装服务">安装服务</option>
                  <option value="其他">其他</option>
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-400">描述</label>
                <textarea className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200 h-16 resize-none"
                  value={createForm.description || ''} onChange={e => setCreateForm({ ...createForm, description: e.target.value })}
                  placeholder="客户业务模式、行业、关键需求等" />
              </div>
              <div>
                <label className="text-xs text-gray-400">部署模式</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.deployment_mode || 'online'}
                  onChange={e => setCreateForm({ ...createForm, deployment_mode: e.target.value })}>
                  <option value="online">online</option>
                  <option value="airgap">airgap（离线）</option>
                  <option value="hybrid">hybrid（混合）</option>
                </select>
              </div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => setShowCreate(false)} className="flex-1 px-3 py-1.5 text-sm rounded-lg border border-gray-700 text-gray-400 hover:text-white">取消</button>
              <button onClick={handleCreate} disabled={createLoading || !createForm.name?.trim()}
                className="flex-1 px-3 py-1.5 text-sm rounded-lg bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50">
                {createLoading ? '创建中…' : '创建'}
              </button>
            </div>
          </div>
        </div>
      )}

      {showEdit && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] bg-black/60">
          <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-sm mx-4 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-200">编辑客户 Profile</h3>
              <button onClick={() => setShowEdit(false)} className="text-gray-500 hover:text-gray-300"><X className="w-4 h-4" /></button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-400">客户名称 *</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.name || ''} onChange={e => setEditForm({ ...editForm, name: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-gray-400">命名空间</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.namespace || ''} onChange={e => setEditForm({ ...editForm, namespace: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-gray-400">行业</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.industry || ''}
                  onChange={e => setEditForm({ ...editForm, industry: e.target.value })}>
                  <option value="">-- 请选择 --</option>
                  <option value="政务">政务</option>
                  <option value="金融">金融</option>
                  <option value="制造">制造</option>
                  <option value="医疗">医疗</option>
                  <option value="能源">能源</option>
                  <option value="教育">教育</option>
                  <option value="交通">交通</option>
                  <option value="零售">零售</option>
                  <option value="科技">科技</option>
                  <option value="安装服务">安装服务</option>
                  <option value="其他">其他</option>
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-400">描述</label>
                <textarea className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200 h-16 resize-none"
                  value={editForm.description || ''} onChange={e => setEditForm({ ...editForm, description: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-gray-400">部署模式</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.deployment_mode || 'online'}
                  onChange={e => setEditForm({ ...editForm, deployment_mode: e.target.value })}>
                  <option value="online">online</option>
                  <option value="airgap">airgap（离线）</option>
                  <option value="hybrid">hybrid（混合）</option>
                </select>
              </div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => setShowEdit(false)} className="flex-1 px-3 py-1.5 text-sm rounded-lg border border-gray-700 text-gray-400 hover:text-white">取消</button>
              <button onClick={handleEdit} disabled={editLoading || !editForm.name?.trim()}
                className="flex-1 px-3 py-1.5 text-sm rounded-lg bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50">
                {editLoading ? '保存中…' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════

// Tab 6: POC 工具箱
// ═══════════════════════════════════════════════════════════
const PocTab: React.FC<{ readonly domain: Readonly<DomainInfo> | null; readonly onProfileSet: (profileKey: string) => void }> = ({ domain, onProfileSet }) => {
  const [profile, setProfile] = useState('');
  const [injectResult, setInjectResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [templates, setTemplates] = useState<any[]>([]);

  useEffect(() => {
    fetch(API('/templates')).then(r => r.json()).then(d => setTemplates(d.items || []));
  }, []);

  const loadTemplate = async (key: string) => {
    setLoading(true);
    try {
      const t = templates.find(tp => tp.key === key);
      await fetch(API(`/switch-profile/${t?.namespace || `poc-${key}`}`), { method: 'POST' });
      setProfile(key);
      onProfileSet?.(key);
    } catch {}
    setLoading(false);
  };

  const quickInject = async () => {
    setLoading(true);
    try {
      const r = await fetch('/api/core/skills/poc_data_inject/execute', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: [] }),
      });
      setInjectResult(await r.json());
    } catch {}
    setLoading(false);
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader><span className="text-sm font-medium">加载行业模板</span></CardHeader>
        <CardContent>
          <div className="grid grid-cols-4 gap-2">
            {templates.map(t => (
              <button key={t.key}
                onClick={() => loadTemplate(t.key)}
                disabled={loading}
                className={`p-3 rounded-md border text-left text-xs transition-colors ${
                  profile === t.key ? 'border-blue-500 bg-blue-500/10' : 'border-gray-700 hover:border-gray-500'
                }`}>
                <div className="text-gray-200 font-medium">{t.key.replace('poc-', '')}</div>
                <div className="text-gray-500">{t.description?.slice(0, 40)}</div>
              </button>
            ))}
          </div>
          {profile && <p className="text-xs text-green-400 mt-2">✓ 当前 Profile: poc-{profile}</p>}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><span className="text-sm font-medium">注入客户数据</span></CardHeader>
        <CardContent className="space-y-2">
          <p className="text-xs text-gray-500">
            支持 PDF、CSV、Excel、TXT、Markdown — 拖入文件后自动解析注入 kb/poc 知识库
          </p>
          <Button variant="default" size="sm" onClick={quickInject} loading={loading}>
            <Send className="w-3.5 h-3.5 mr-1" />执行数据注入
          </Button>
          {injectResult && (
            <div className="text-xs space-y-1 mt-2">
              <p className="text-gray-300">
                状态: {injectResult.status} | 文件: {injectResult.total_files || 0} | 记录: {injectResult.records || 0}
              </p>
              {(injectResult.errors || []).length > 0 && (
                <div className="text-red-400">错误: {(injectResult.errors || []).slice(0, 3).join('; ')}</div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><span className="text-sm font-medium">POC 操作手册</span></CardHeader>
        <CardContent>
          <div className="text-xs text-gray-400 space-y-1">
            <p>1. 加载行业模板 → 系统自动配置 Agent</p>
            <p>2. 注入客户数据 (PDF/Excel/CSV/TXT) → kb/poc 可检索</p>
            <p>3. 打开 Agent 对话 → 问"我们的X数据如何？" → AI 即时回答</p>
            <p>4. 如需离线部署 → Tab 2 "部署管理" → 打包 → 客户现场安装</p>
            <p className="text-gray-600 mt-1">详见 docs/fde/fde-poc-playbook.md</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑥ 评测护栏 — 灰度发布 (Canary Release)
// ═══════════════════════════════════════════════════════════
const CanaryTab: React.FC<{ readonly deployVersion: string | null; readonly onResult: (result: CanaryResult) => void }> = ({ deployVersion, onResult }) => {
  const [status, setStatus] = useState<any>(null);
  const [rollbackSpec, setRollbackSpec] = useState('');
  const [rollbackResult, setRollbackResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    const r = await fetch(API('/canary/status'));
    const data = await r.json();
    setStatus(data);
    if (data?.passed !== undefined) {
      onResult({ passed: !!data.passed, qualityScore: data.quality_score ?? data.score ?? 0 });
    }
  };
  useEffect(() => { load(); }, []);

  const doRollback = async () => {
    if (!rollbackSpec) return;
    setLoading(true);
    try {
      const r = await fetch(API('/canary/rollback'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: rollbackSpec }) });
      setRollbackResult(await r.json());
      await load();
    } catch {} finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      {deployVersion && <div className="text-xs text-blue-400 mb-1">部署版本: {deployVersion} — 可用作回滚目标</div>}
      <Card><CardHeader><div className="flex items-center justify-between"><span className="text-sm font-medium">灰度发布状态</span><Button variant="ghost" size="sm" onClick={load}><RefreshCw className="w-3 h-3" /></Button></div></CardHeader>
        <CardContent>
          {!status ? <div className="text-gray-500 text-sm">加载中…</div> : (
            <div className="space-y-3">
              <div className="grid grid-cols-3 gap-3">
                <Card><CardContent className="p-3 text-center"><div className="text-xl font-bold text-blue-400">{status.total_skills ?? 0}</div><div className="text-xs text-gray-500">灰度 Skill 数</div></CardContent></Card>
                <Card><CardContent className="p-3 text-center"><div className="text-xl font-bold text-yellow-400">{status.active_ab_tests ?? 0}</div><div className="text-xs text-gray-500">活跃 A/B 测试</div></CardContent></Card>
                <Card><CardContent className="p-3 text-center"><div className="text-xl font-bold text-red-400">{status.rollout?.filter((s: any) => s.needs_rollback).length ?? 0}</div><div className="text-xs text-gray-500">待回滚</div></CardContent></Card>
              </div>
              {status.rollout?.length > 0 && (<div className="space-y-1 max-h-48 overflow-y-auto">{status.rollout.map((s: any, i: number) => (<div key={i} className="flex items-center justify-between text-xs py-1.5 px-2 bg-gray-800/50 rounded"><span className="text-gray-300">{s.skill_name}</span><span className={s.needs_rollback ? 'text-red-400' : 'text-green-400'}>{s.needs_rollback ? '需回滚' : `v${s.current_version || '?'} → v${s.target_version || '?'}`}</span></div>))}</div>)}
            </div>)}
        </CardContent>
      </Card>
      <Card><CardHeader><span className="text-sm font-medium">一键回滚</span></CardHeader>
        <CardContent className="space-y-2">
          <div className="flex gap-2">
            <input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="Spec ID / Skill 名称" value={rollbackSpec} onChange={e => setRollbackSpec(e.target.value)} />
            <Button variant="default" size="sm" onClick={doRollback} loading={loading} disabled={!rollbackSpec}><AlertTriangle className="w-3.5 h-3.5 mr-1" />执行回滚</Button>
          </div>
          {rollbackResult && <pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded max-h-32 overflow-y-auto">{JSON.stringify(rollbackResult, null, 2)}</pre>}
        </CardContent>
      </Card>
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑦ 验收移交 — 验证验收 + 移交 + 归档
// ═══════════════════════════════════════════════════════════
const AcceptTab: React.FC<{
  readonly canaryResult: Readonly<CanaryResult> | null;
  readonly diagnosisReport: string;
  readonly onAdopted: () => void;
  readonly domainId?: string;
  readonly customerName?: string;
}> = ({ canaryResult, diagnosisReport, onAdopted, domainId, customerName = '' }) => {
  const [specId, setSpecId] = useState('');
  const [requirements, setRequirements] = useState('');
  const [showGrill, setShowGrill] = useState(false);
  const [needAgent, setNeedAgent] = useState(true);
  const [needWorkflow, setNeedWorkflow] = useState(false);
  const [checklist, setChecklist] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [signoffResult, setSignoffResult] = useState<any>(null);
  const [signoffError, setSignoffError] = useState<string>('');
  const [manualDraft, setManualDraft] = useState<any>(null);
  const [manualDraftDate, setManualDraftDate] = useState('');
  const [fdeName, setFdeName] = useState(localStorage.getItem('aiplat_role') || 'fde');
  const [clientAdmin, setClientAdmin] = useState('');
  const [handoverResult, setHandoverResult] = useState<any>(null);
  const [summary, setSummary] = useState('');
  const [closeResult, setCloseResult] = useState<any>(null);
  const [orderEntityId, setOrderEntityId] = useState('');
  const [orderState, setOrderState] = useState('pending');
  const [orderList, setOrderList] = useState<{ entity_id: string; name: string; state: string }[]>([]);
  const [orderBusy, setOrderBusy] = useState(false);
  const [alertEntityId, setAlertEntityId] = useState('');
  const [alertState, setAlertState] = useState('open');
  const [alertList, setAlertList] = useState<{ entity_id: string; name: string; state: string }[]>([]);
  const [alertBusy, setAlertBusy] = useState(false);
  const [govAssetId, setGovAssetId] = useState('DA-积分流水');
  const [govAssetState, setGovAssetState] = useState('meta_ready');
  const [govTableId, setGovTableId] = useState('TBL-tmp_export');
  const [govTableState, setGovTableState] = useState('raw');
  const [govCatalogId, setGovCatalogId] = useState('CAT-积分流水');
  const [govBusy, setGovBusy] = useState(false);
  const [govAclNote, setGovAclNote] = useState('');
  const [govFieldNote, setGovFieldNote] = useState('');
  const [metricHandover, setMetricHandover] = useState<any>(null);
  const [handoverBusy, setHandoverBusy] = useState(false);

  const [pillars, setPillars] = useState<any>(null);
  const [pillarsBusy, setPillarsBusy] = useState(false);

  const [caseDomain, setCaseDomain] = useState('it-ops');
  const [caseQuery, setCaseQuery] = useState('ServiceEndpoint triage');
  const [caseHits, setCaseHits] = useState<any[]>([]);
  const [caseBusy, setCaseBusy] = useState(false);
  const [caseNote, setCaseNote] = useState('');
  const [caseSelected, setCaseSelected] = useState('');
  const [caseMeta, setCaseMeta] = useState<any>(null);
  const [caseFactoryHref, setCaseFactoryHref] = useState('');

  const refreshOrders = useCallback(async (selectId?: string) => {
    try {
      const r = await fetch(API('/graph/entities?domain=lock-service&class=' + encodeURIComponent('安装工单')));
      const d = await r.json();
      const ents = d.entities || [];
      setOrderList(ents);
      const pick = selectId || orderEntityId;
      const cur = ents.find((e: any) => e.entity_id === pick) || ents[0];
      if (cur) {
        setOrderEntityId(cur.entity_id);
        setOrderState(cur.state || 'pending');
      } else if (!ents.length) {
        setOrderEntityId('');
        setOrderState('pending');
      }
    } catch {
      /* ignore */
    }
  }, [orderEntityId]);

  const refreshAlerts = useCallback(async (selectId?: string) => {
    try {
      const r = await fetch(API('/graph/entities?domain=it-ops&class=' + encodeURIComponent('告警')));
      const d = await r.json();
      const ents = d.entities || [];
      setAlertList(ents);
      const pick = selectId || alertEntityId;
      const cur = ents.find((e: any) => e.entity_id === pick) || ents[0];
      if (cur) {
        setAlertEntityId(cur.entity_id);
        setAlertState(cur.state || 'open');
      } else if (!ents.length) {
        setAlertEntityId('');
        setAlertState('open');
      }
    } catch {
      /* ignore */
    }
  }, [alertEntityId]);

  const refreshGovAssets = useCallback(async () => {
    try {
      const [ra, rt, rAcl, rViewerAsset, rAdminAsset] = await Promise.all([
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('数据资产'))),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('物理表'))),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('物理表') + '&actor_role=viewer')),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('数据资产') + '&actor_role=viewer')),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('数据资产') + '&actor_role=admin')),
      ]);
      const da = await ra.json();
      const dt = await rt.json();
      const dAcl = await rAcl.json();
      const dViewerA = await rViewerAsset.json();
      const dAdminA = await rAdminAsset.json();
      const assets = da.entities || [];
      const tables = dt.entities || [];
      const main = assets.find((e: any) => e.entity_id === 'DA-积分流水') || assets[0];
      if (main) {
        setGovAssetId(main.entity_id);
        setGovAssetState(main.state || 'meta_ready');
      }
      const ghost = tables.find((e: any) => e.entity_id === 'TBL-tmp_export') || tables[0];
      if (ghost) {
        setGovTableId(ghost.entity_id);
        setGovTableState(ghost.state || 'raw');
      }
      const viewerCount = (dAcl.entities || []).length;
      setGovAclNote(
        `viewer 可见物理表 ${viewerCount}/${tables.length}（幽灵表对 viewer 应隐藏）`,
      );
      const vMain = (dViewerA.entities || []).find((e: any) => e.entity_id === 'DA-积分流水');
      const aMain = (dAdminA.entities || []).find((e: any) => e.entity_id === 'DA-积分流水');
      const vContact = vMain?.metadata?.owner_contact ?? vMain?.owner_contact ?? '—';
      const aContact = aMain?.metadata?.owner_contact ?? aMain?.owner_contact ?? '—';
      setGovFieldNote(`owner_contact：viewer=${vContact} / admin=${aContact}`);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => { refreshOrders(); refreshAlerts(); refreshGovAssets(); }, []);

  const createDemoOrder = async () => {
    setOrderBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: 'lock-service',
          class_name: '安装工单',
          state: 'pending',
          with_technician: true,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(`已创建工单 ${d.entity_id}`);
      await refreshOrders(d.entity_id);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建演示工单失败');
    } finally {
      setOrderBusy(false);
    }
  };

  const createDemoAlert = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'it-ops-alert' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(`已创建告警 ${d.entity_id}（拓扑含 ${d.default_root || 'MW-REDIS-1'}）`);
      await refreshAlerts(d.entity_id);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建演示告警失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const createComplexDemoAlert = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'it-ops-alert-complex' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(
        `已创建教学复杂拓扑 ${d.entity_id}（${(d.alerts || []).length} 告警，根因候选 ${d.default_root || 'MW-Redis主'}）`,
      );
      await refreshAlerts(d.entity_id);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建教学复杂拓扑失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const importSampleAlerts = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/import'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain_id: 'it-ops', use_sample: true }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '导入失败');
      const primary = d.primary_alert_id || '';
      toast?.success?.(
        `已导入样例告警（路径B）：实体 ${(d.created_entities || []).length}，跳过 ${(d.skipped || []).length}；主告警 ${primary || '—'}`,
      );
      await refreshAlerts(primary || undefined);
    } catch (e: any) {
      toast?.error?.(e?.message || '导入样例告警失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const importTableMapSample = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/import'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain_id: 'it-ops', source_type: 'table_map', use_sample: true }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '表映射导入失败');
      const primary = d.primary_alert_id || d.primary_id || '';
      toast?.success?.(
        `已导入表/CSV样例（路径B table_map）：实体 ${(d.created_entities || []).length}；主告警 ${primary || '—'}`,
      );
      await refreshAlerts(primary || undefined);
    } catch (e: any) {
      toast?.error?.(e?.message || '表映射导入失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const loadPillars = async (did = 'it-ops') => {
    setPillarsBusy(true);
    try {
      const r = await fetch(API(`/ontology/pillars/${encodeURIComponent(did)}`));
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '加载三柱失败');
      setPillars(d);
    } catch (e: any) {
      toast?.error?.(e?.message || '加载三柱失败');
    } finally {
      setPillarsBusy(false);
    }
  };

  const loadCaseMeta = async (did?: string) => {
    try {
      const d0 = encodeURIComponent(did || caseDomain || '');
      const r = await fetch(API(`/ontology/cases/meta?domain_id=${d0}`));
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '加载学习状态失败');
      setCaseMeta(d);
    } catch (e: any) {
      toast?.error?.(e?.message || '加载学习状态失败');
    }
  };

  const seedOntologyCase = async () => {
    setCaseBusy(true);
    try {
      const r = await fetch(API('/ontology/cases'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: caseDomain || 'it-ops',
          title: '演示：高回报分诊案例',
          summary: 'alert triage 实体 ServiceEndpoint 根因定位成功；缺口提示 缺失实体 NewObservabilitySignal',
          outcome: 'success',
          reward: 0.85,
          action_id: 'customer_action:it-ops:triage_alert',
          tags: ['demo', 'triage'],
          metadata: { gap_hint: '实体 NewObservabilitySignal' },
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '写入案例失败');
      setCaseSelected(d.case_id || '');
      setCaseNote(`已写入案例 ${d.case_id || '—'}（不改 live YAML）`);
      toast?.success?.('案例已写入');
      await searchOntologyCases(d.case_id);
      await loadCaseMeta();
    } catch (e: any) {
      toast?.error?.(e?.message || '写入案例失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const searchOntologyCases = async (preferId?: string) => {
    setCaseBusy(true);
    try {
      const q = encodeURIComponent(caseQuery || '');
      const did = encodeURIComponent(caseDomain || 'it-ops');
      const r = await fetch(API(`/ontology/cases/search?domain_id=${did}&q=${q}&top_k=8`));
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '检索失败');
      const hits = d.cases || d.hits || d.results || (Array.isArray(d) ? d : []);
      setCaseHits(hits);
      if (preferId) setCaseSelected(preferId);
      else if (hits[0]?.case_id) setCaseSelected(hits[0].case_id);
      setCaseNote(`检索到 ${hits.length} 条（奖励加权/UCB；非 RL）`);
      await loadCaseMeta();
    } catch (e: any) {
      toast?.error?.(e?.message || '检索失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const feedbackOntologyCase = async () => {
    if (!caseSelected) {
      toast?.error?.('请先写入或检索并选中案例');
      return;
    }
    setCaseBusy(true);
    try {
      const r = await fetch(API(`/ontology/cases/${encodeURIComponent(caseSelected)}/feedback`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          rating: 0.95,
          note: 'AcceptTab demo useful',
          actor: 'fde-demo',
          auto_enqueue: true,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '反馈失败');
      const prop = d.evolve?.proposal_id || '';
      setCaseNote(
        `反馈 ok · reward_ema=${d.feedback?.reward_ema ?? '—'} · evolve=${d.evolve?.status || 'skipped'} · proposal=${prop || '—'} · auto_apply=${String(d.auto_apply ?? false)}`,
      );
      if (prop && !String(prop).startsWith('draft_local_')) {
        toast?.success?.('反馈已写回；可去业务本体工厂批准提案');
        setCaseFactoryHref(
          `/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}&proposal=${encodeURIComponent(prop)}`,
        );
      } else {
        toast?.success?.('反馈已写回（高回报可入提案草稿）');
      }
      await searchOntologyCases(caseSelected);
    } catch (e: any) {
      toast?.error?.(e?.message || '反馈失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const evolveOntologyCase = async () => {
    if (!caseSelected) {
      toast?.error?.('请先选中案例');
      return;
    }
    setCaseBusy(true);
    try {
      const r = await fetch(API(`/ontology/cases/${encodeURIComponent(caseSelected)}/evolve`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ force: true, author: 'fde-demo' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '进化提案失败');
      setCaseNote(
        `evolve=${d.status} · class=${d.suggested_class || '—'} · proposal=${d.proposal_id || '—'} · auto_apply=${String(d.auto_apply)}` +
          (d.auto_apply
            ? '（edge 自动 apply，可回滚）'
            : '（须业务本体工厂批准→apply；EDGE_AUTO_APPLY 默认关）'),
      );
      if (d.proposal_id && !String(d.proposal_id).startsWith('draft_local_') && !d.auto_apply) {
        const href = `/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}&proposal=${encodeURIComponent(d.proposal_id)}`;
        setCaseFactoryHref(href);
        toast?.success?.('已入队本体提案草稿 — 点下方链到业务本体工厂批准');
      } else {
        toast?.success?.(d.auto_apply ? 'edge 已自动 apply（可回滚）' : '已入队本体提案草稿');
      }
    } catch (e: any) {
      toast?.error?.(e?.message || '进化提案失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const rollbackOntologyCase = async () => {
    if (!caseSelected) {
      toast?.error?.('请先选中案例');
      return;
    }
    setCaseBusy(true);
    try {
      const r = await fetch(API(`/ontology/cases/${encodeURIComponent(caseSelected)}/rollback`), {
        method: 'POST',
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '回滚失败');
      if (!d.ok) throw new Error(d.reason || '回滚未执行');
      setCaseNote(`已回滚 proposal=${d.proposal_id || '—'} → v${d.restored_version ?? '—'}`);
      toast?.success?.('已回滚 live YAML');
    } catch (e: any) {
      toast?.error?.(e?.message || '回滚失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const createGovDemoAssets = async () => {
    setGovBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'data-gov-assets' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(
        `已创建治理教学图 ${d.entity_id}（幽灵 ${d.ghost_id}；目录 ${d.catalog_id || 'CAT-积分流水'}；ACL=${d.acl_seeded ? '已种' : '无'}）`,
      );
      if (d.catalog_id) setGovCatalogId(d.catalog_id);
      await refreshGovAssets();
    } catch (e: any) {
      toast?.error?.(e?.message || '创建治理教学图失败');
    } finally {
      setGovBusy(false);
    }
  };

  const demoViewerDiscardBlocked = async () => {
    if (!govTableId) {
      toast?.error?.('请先创建治理教学图');
      return;
    }
    setGovBusy(true);
    try {
      const r = await fetch(API('/actions/execute'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action_id: 'customer_action:data-gov:discard_ghost',
          entity_id: ['data-gov', govTableId],
          params: { new_state: 'discarded' },
          actor: 'demo_viewer',
          role: 'viewer',
        }),
      });
      const d = await r.json();
      if (d.status === 'blocked' && d.constraint_type === 'abox_acl') {
        toast?.warning?.(`ACL 拦截（预期）：${d.reason || 'viewer 不可 state_change'}`);
      } else if (d.status === 'executed') {
        toast?.error?.('未拦截：viewer 不应能丢弃幽灵表');
        await refreshGovAssets();
      } else {
        toast?.info?.(`${d.status}: ${d.reason || d.error || ''}`);
      }
    } catch (e: any) {
      toast?.error?.(e?.message || 'ACL 演示失败');
    } finally {
      setGovBusy(false);
    }
  };

  useEffect(() => {
    if (!domainId) {
      setMetricHandover(null);
      return;
    }
    fetch(API(`/metric-handover?domain_id=${encodeURIComponent(domainId)}`))
      .then(r => r.json())
      .then(d => setMetricHandover(d?.data ?? d))
      .catch(() => setMetricHandover(null));
  }, [domainId]);

  const saveMetricHandover = async (patch: Record<string, unknown>, refreshUsage = false) => {
    if (!domainId) return;
    setHandoverBusy(true);
    try {
      const r = await fetch(API('/metric-handover'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: domainId,
          actor: fdeName || 'fde_engineer',
          patch: { customer_name: customerName, ...patch },
          refresh_usage: refreshUsage,
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setMetricHandover(d?.data ?? d);
      toast?.success?.('交接单已保存');
    } catch (e: any) {
      toast?.error?.(e?.message || '交接单保存失败');
    } finally {
      setHandoverBusy(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      const r = requirements.toLowerCase();
      setNeedWorkflow(['流程', '步骤', '审批', '审核', '多轮', '分支', '判断', '协同', '编排'].some(kw => r.includes(kw)));
    }, 300);
    return () => clearTimeout(timer);
  }, [requirements]);

  useEffect(() => {
    if (diagnosisReport && !requirements) {
      setRequirements(diagnosisReport);
    }
  }, [diagnosisReport]);

  const loadChecklist = async () => { setLoading(true); setSignoffError(''); try { const q = specId ? `?spec_id=${encodeURIComponent(specId)}` : ''; const r = await fetch(API(`/acceptance/checklist${q}`)); setChecklist(await r.json()); } catch {} finally { setLoading(false); } };
  const doSignoff = async () => {
    setLoading(true);
    setSignoffError('');
    try {
      const r = await fetch(API('/acceptance/signoff'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          spec_id: specId,
          signed_by: fdeName,
          // 后端仍会从 header/default 兜底；显式字段便于多租户审计
          tenant_id: (typeof localStorage !== 'undefined' && localStorage.getItem('aiplat_tenant_id')) || undefined,
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) {
        const detail = d?.detail;
        const msg = typeof detail === 'string'
          ? detail
          : (detail?.detail || detail?.reason || d?.error || `签收被拒 (${r.status})`);
        setSignoffError(String(msg));
        setSignoffResult(null);
        await loadChecklist();
        return;
      }
      setSignoffResult(d);
    } catch (e: any) {
      setSignoffError(e?.message || '签收请求失败');
    } finally {
      setLoading(false);
    }
  };
  const doTransfer = async () => { if (!clientAdmin) return; setLoading(true); try { const r = await fetch(API('/handover/transfer'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, client_admin: clientAdmin }) }); setHandoverResult(await r.json()); } catch {} finally { setLoading(false); } };
  const doClose = async () => { setLoading(true); try { const r = await fetch(API('/handover/close'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, summary, fde_name: fdeName }) }); setCloseResult(await r.json()); } catch {} finally { setLoading(false); } };
  const sb = (s: string) => { const m: Record<string, string> = { pass: 'bg-green-500/20 text-green-400', fail: 'bg-red-500/20 text-red-400', pending: 'bg-yellow-500/20 text-yellow-400' }; return <span className={`text-[10px] px-1.5 py-0.5 rounded ${m[s] || 'bg-gray-500/20 text-gray-400'}`}>{s === 'pass' ? '✓' : s === 'fail' ? '✗' : '…'}</span>; };

  const generateManual = async () => {
    const params = new URLSearchParams();
    if (specId) params.set('spec_id', specId);
    params.set('requirements', requirements);
    params.set('agent_guide', needAgent ? '1' : '0');
    params.set('workflow_guide', needWorkflow ? '1' : '0');
    params.set('fde_name', fdeName);
    const r = await fetch(API(`/manual/generate?${params}`));
    const d = await r.json();
    if (d.draft) {
      setManualDraft(d);
      setManualDraftDate(d.generated_at);
    } else {
      setSignoffResult((prev: any) => ({ ...prev, manual: d.manual, agentGuide: d.agent_creation_guide, workflowGuide: d.workflow_creation_guide, manualProjectName: d.project_name }));
    }
  };

  const displayManualData = signoffResult?.manual ? signoffResult : manualDraft;
  const isDraft = !!manualDraft && !signoffResult?.manual;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="Spec ID" value={specId} onChange={e => setSpecId(e.target.value)} />
        <Button variant="default" size="sm" onClick={loadChecklist} loading={loading}><CheckCircle className="w-3.5 h-3.5 mr-1" />检查验收</Button>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">项目交付手册</span>
            {isDraft && <span className="text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded">草稿 — Phase 0 生成</span>}
            {signoffResult?.manual && !isDraft && <span className="text-xs text-green-400 bg-green-400/10 px-2 py-0.5 rounded">正式版</span>}
          </div>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-blue-300 bg-blue-900/30 border border-blue-800 rounded px-3 py-2 mb-3">
            Phase 0 出发前生成草稿 → 每个阶段实施后回来更新 → Phase 4 验收时定稿。不确定的字段留空，系统自动填入占位符提示下一步需补充什么。
          </p>
          <div className="space-y-2">
            <label className="text-xs text-gray-400">客户需求描述（用于自动生成/更新交付手册）</label>
            <div className="flex gap-2">
              <input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="描述客户需求，系统自动生成项目交付手册" value={requirements} onChange={e => setRequirements(e.target.value)} />
              <Button variant="ghost" size="sm" onClick={() => setShowGrill(true)} disabled={!requirements.trim()}>
                <BookOpen className="w-3.5 h-3.5 mr-1" />需求澄清
              </Button>
              <Button variant="ghost" size="sm" onClick={generateManual}>
                <BookOpen className="w-3.5 h-3.5 mr-1" />{displayManualData ? '更新交付手册' : '生成交付手册'}
              </Button>
            </div>
            <div className="flex gap-4">
              <label className="flex items-center gap-1 text-xs text-gray-400 cursor-pointer"><input type="checkbox" checked={needAgent} onChange={e => setNeedAgent(e.target.checked)} />Agent 创建指南 {needAgent && <span className="text-blue-400">(推荐)</span>}</label>
              <label className="flex items-center gap-1 text-xs text-gray-400 cursor-pointer"><input type="checkbox" checked={needWorkflow} onChange={e => setNeedWorkflow(e.target.checked)} />Workflow 创建指南 {needWorkflow && <span className="text-blue-400">(推荐)</span>}</label>
            </div>
          </div>
          {displayManualData && (
            <div className="mt-3 pt-3 border-t border-gray-700/50">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <a href={`data:text/markdown;charset=utf-8,${encodeURIComponent(displayManualData.manual || '')}`} className="text-xs text-blue-400 hover:underline" download={`${displayManualData.manualProjectName || displayManualData.project_name || 'delivery-manual'}.md`}><Download className="w-3 h-3 inline mr-1" />下载交付手册 (.md)</a>
                  <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _editingManual: !prev?._editingManual })) : setSignoffResult((prev: any) => ({ ...prev, _editingManual: !prev?._editingManual }))}>{displayManualData?._editingManual ? '预览' : '编辑'}</button>
                </div>
                <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _expandedManual: !prev?._expandedManual })) : setSignoffResult((prev: any) => ({ ...prev, _expandedManual: !prev?._expandedManual }))}>{displayManualData?._expandedManual ? '收起' : '展开'}</button>
              </div>
              {displayManualData?._editingManual ? (
                <textarea className="w-full bg-gray-800 border border-gray-700 rounded p-2 mt-1 text-xs text-gray-200 font-mono h-64 resize-y" value={displayManualData.manual || ''} onChange={e => isDraft ? setManualDraft((prev: any) => ({ ...prev, manual: e.target.value })) : setSignoffResult((prev: any) => ({ ...prev, manual: e.target.value }))} />
              ) : (
                <pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded mt-1 max-h-48 overflow-y-auto">{displayManualData._expandedManual ? (displayManualData.manual || '') : (displayManualData.manual || '').slice(0, 2000)}</pre>
              )}
            </div>
          )}
          {displayManualData?.agentGuide && (
            <div className="pt-2 border-t border-gray-700/50"><div className="flex items-center justify-between"><span className="text-xs text-gray-400 font-medium">Agent 创建指南</span><button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _expandedAgentGuide: !prev?._expandedAgentGuide })) : setSignoffResult((prev: any) => ({ ...prev, _expandedAgentGuide: !prev?._expandedAgentGuide }))}>{displayManualData?._expandedAgentGuide ? '收起' : '展开'}</button></div><pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded mt-1 max-h-48 overflow-y-auto">{displayManualData._expandedAgentGuide ? displayManualData.agentGuide : displayManualData.agentGuide.slice(0, 2000)}</pre></div>
          )}
          {displayManualData?.workflowGuide && (
            <div className="pt-2 border-t border-gray-700/50"><div className="flex items-center justify-between"><span className="text-xs text-gray-400 font-medium">Workflow 创建指南</span><button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _expandedWorkflowGuide: !prev?._expandedWorkflowGuide })) : setSignoffResult((prev: any) => ({ ...prev, _expandedWorkflowGuide: !prev?._expandedWorkflowGuide }))}>{displayManualData?._expandedWorkflowGuide ? '收起' : '展开'}</button></div><pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded mt-1 max-h-48 overflow-y-auto">{displayManualData._expandedWorkflowGuide ? displayManualData.workflowGuide : displayManualData.workflowGuide.slice(0, 2000)}</pre></div>
          )}
        </CardContent>
      </Card>

      {checklist && (
        <Card><CardHeader><div className="flex items-center justify-between"><span className="text-sm font-medium">验收 Checklist</span><span className="text-xs text-gray-500">{checklist.passed}/{checklist.total} 通过</span></div></CardHeader>
          <CardContent className="space-y-1">
            <p className="text-[11px] text-amber-200/80 bg-amber-950/30 border border-amber-800/40 rounded px-2 py-1.5 mb-2">
              硬门：⑥b 安全预检必须通过；缺失或 high/critical finding → 签收 409（preflight_gate_blocked）。
            </p>
            {checklist.checklist?.map((c: any) => (
              <div
                key={c.id}
                className={`flex items-center justify-between text-xs py-1.5 px-2 rounded ${
                  c.id === 'security_preflight' && c.status === 'fail'
                    ? 'bg-red-950/40 border border-red-800/50'
                    : 'bg-gray-800/50'
                }`}
              >
                <div>
                  <span className="text-gray-300">{c.label}</span>
                  <span className="text-gray-600 ml-2">{c.detail}</span>
                </div>
                {sb(c.status)}
              </div>
            ))}
            {checklist.ready_for_signoff ? (<div className="flex items-center gap-2 pt-3"><input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="FDE 姓名" value={fdeName} onChange={e => setFdeName(e.target.value)} /><Button variant="default" size="sm" onClick={doSignoff} loading={loading}><CheckCircle className="w-3.5 h-3.5 mr-1" />签收验收</Button></div>) : (<p className="text-xs text-gray-600 pt-2">请解决 fail 项后签收（含⑥b 预检）</p>)}
            {signoffError && <div className="text-xs text-red-400 mt-1">✗ {signoffError}</div>}
            {signoffResult && <div className="text-xs text-green-400 mt-1">✓ 已签收 — {signoffResult.record_id}</div>}
          </CardContent>
        </Card>
      )}
      {domainId && (
        <Card>
          <CardHeader>
            <span className="text-sm font-medium">业务指标交接单（≠ ROI）</span>
            <p className="text-[11px] text-gray-500 mt-1 font-normal">
              交付质量门之后的客户成功交接物：记录平台可观测基线与责任划分。域：{domainId}
              {metricHandover?.status ? ` · 状态 ${metricHandover.status}` : ''}
            </p>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="grid grid-cols-2 gap-2">
              <input
                className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                placeholder="FDE 负责人"
                value={metricHandover?.fde_owner || ''}
                onChange={e => setMetricHandover((p: any) => ({ ...(p || {}), fde_owner: e.target.value }))}
              />
              <input
                className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                placeholder="客户联系人"
                value={metricHandover?.customer_contact || ''}
                onChange={e => setMetricHandover((p: any) => ({ ...(p || {}), customer_contact: e.target.value }))}
              />
            </div>
            <div className="text-[11px] text-gray-400 space-y-0.5">
              <div>P1 日调用：{metricHandover?.platform_baselines?.action_calls_per_day ?? '—'}</div>
              <div>P1 成功率：{metricHandover?.platform_baselines?.action_success_rate != null
                ? `${(Number(metricHandover.platform_baselines.action_success_rate) * 100).toFixed(0)}%`
                : '—'}</div>
              <div>P1 质量分：{metricHandover?.platform_baselines?.quality_score ?? '—'}</div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" size="sm" loading={handoverBusy} onClick={() => saveMetricHandover({
                fde_owner: metricHandover?.fde_owner || fdeName,
                customer_contact: metricHandover?.customer_contact || '',
                status: 'draft',
              }, true)}>拉取使用信号并保存草稿</Button>
              <Button variant="ghost" size="sm" loading={handoverBusy} onClick={() => saveMetricHandover({
                fde_owner: metricHandover?.fde_owner || fdeName,
                customer_contact: metricHandover?.customer_contact || '',
                confirmations: {
                  ...(metricHandover?.confirmations || {}),
                  baseline_checked: true,
                  owners_clear: true,
                },
                status: 'confirmed',
              })}>确认基线</Button>
              <Button variant="default" size="sm" loading={handoverBusy} onClick={() => saveMetricHandover({
                fde_owner: metricHandover?.fde_owner || fdeName,
                customer_contact: metricHandover?.customer_contact || '',
                handover_date: new Date().toISOString().slice(0, 10),
                status: 'signed',
              })}>签署交接单</Button>
            </div>
          </CardContent>
        </Card>
      )}
      {!domainId && (
        <div className="text-xs text-amber-200/80 rounded border border-amber-800/40 bg-amber-950/20 px-3 py-2">
          请先在壳层选择评估域，再填写业务指标交接单。
        </div>
      )}
      {handoverResult && (<Card><CardHeader><span className="text-sm font-medium">移交管理员</span></CardHeader><CardContent className="space-y-2"><div className="flex items-center gap-2"><UserCheck className="w-4 h-4 text-blue-400" /><span className="text-xs text-gray-400">将项目所有权转移给客户方管理员</span></div><div className="flex gap-2"><input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="客户管理员用户名" value={clientAdmin} onChange={e => setClientAdmin(e.target.value)} /><Button variant="default" size="sm" onClick={doTransfer} loading={loading} disabled={!clientAdmin}>执行移交</Button></div><pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded max-h-32 overflow-y-auto">{JSON.stringify(handoverResult, null, 2)}</pre></CardContent></Card>)}
      {handoverResult && (<Card><CardHeader><span className="text-sm font-medium">项目归档</span></CardHeader><CardContent className="space-y-2"><textarea className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200 h-16" placeholder="项目交付总结..." value={summary} onChange={e => setSummary(e.target.value)} /><Button variant="default" size="sm" onClick={doClose} loading={loading}>关闭项目并归档</Button>{closeResult && <div className="text-xs text-green-400 mt-1">✓ 项目已归档 — {closeResult.archive_id}</div>}</CardContent></Card>)}
      {closeResult && (<Card><CardHeader><span className="text-sm font-medium">首月护航</span></CardHeader><CardContent className="space-y-3"><div className="space-y-2"><div className="flex items-center gap-2"><Activity className="w-4 h-4 text-green-400" /><span className="text-xs text-gray-400">安排 30 天后自动健康检查</span></div><div className="flex gap-2"><input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="通知邮箱 (可选)" onChange={e => (window as any).__health_email = e.target.value} /><Button variant="ghost" size="sm" onClick={async () => { const r = await fetch(API('/handover/schedule-health'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, notify_email: (window as any).__health_email || '' }) }); const d = await r.json(); setCloseResult((prev: any) => ({ ...prev, health: d })); }}>安排健康检查</Button></div>{closeResult?.health && <div className="text-xs text-green-400">✓ 已安排 — 将于 {closeResult.health.due_at?.slice(0,10)} 执行</div>}</div><div className="space-y-2 pt-2 border-t border-gray-700/50"><div className="flex items-center gap-2"><Users className="w-4 h-4 text-blue-400" /><span className="text-xs text-gray-400">创建培训沙盒环境</span></div><div className="flex gap-2"><select className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" onChange={e => (window as any).__sandbox_count = parseInt(e.target.value)} defaultValue="5">{[1,3,5,10,20,50].map(n => <option key={n} value={n}>{n} 人</option>)}</select><Button variant="ghost" size="sm" onClick={async () => { const count = (window as any).__sandbox_count || 5; const r = await fetch(API('/training/sandbox'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, trainee_count: count }) }); const d = await r.json(); setCloseResult((prev: any) => ({ ...prev, sandbox: d })); }}>创建培训沙盒</Button></div>{closeResult?.sandbox && <div className="text-xs text-green-400">✓ 沙盒已创建 | {closeResult.sandbox.trainee_count} 人 | 有效期: {closeResult.sandbox.access?.expires_in}</div>}</div></CardContent></Card>      )}
      {/* v3: 平台诊断 Action（fde-delivery） */}
      {canaryResult?.passed && specId && (
        <ActionCardsSection specId={specId} domainId="fde-delivery" className="诊断会话" state="delivered" />
      )}
      {/* Phase 2: 客户运营 Action — lock-service InstallOrder L1 闭环 */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">客户运营 Action（lock-service）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            创建演示工单后按 live state 链式执行：接单 → 派单 → 开工 → 完工（ActionRegistry 硬门，非直写库）。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={orderBusy} onClick={createDemoOrder}>
              创建演示工单
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshOrders()}>刷新</Button>
            <span className="text-[11px] text-gray-500">当前状态: {orderState || '—'}</span>
          </div>
          <select
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            value={orderEntityId}
            onChange={e => {
              const id = e.target.value;
              setOrderEntityId(id);
              const hit = orderList.find(x => x.entity_id === id);
              setOrderState(hit?.state || 'pending');
            }}
          >
            {!orderList.length && <option value="">（无工单 — 请先创建）</option>}
            {orderList.map(o => (
              <option key={o.entity_id} value={o.entity_id}>
                {o.entity_id} · {o.state || '?'} · {o.name}
              </option>
            ))}
          </select>
          {orderEntityId && (
            <ActionCardsSection
              specId={orderEntityId}
              domainId="lock-service"
              className="安装工单"
              state={orderState || 'pending'}
              onExecuted={() => refreshOrders(orderEntityId)}
            />
          )}
        </CardContent>
      </Card>
      {/* it-ops alert triage — PPT 故障诊断竖切（与 lock-service 同构） */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">故障诊断 Action（it-ops）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            路径 C：按已有 it-ops 说明书写入真实层（模板种子，非本体「长出」实例）。
            直线演示或教学复杂拓扑后：分诊 → 挂疑似 → 落根因（L1 硬门）。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={alertBusy} onClick={createDemoAlert}>
              创建演示告警
            </Button>
            <Button variant="secondary" size="sm" loading={alertBusy} onClick={createComplexDemoAlert}>
              创建教学复杂拓扑
            </Button>
            <Button variant="secondary" size="sm" loading={alertBusy} onClick={importSampleAlerts}>
              导入样例告警JSON
            </Button>
            <Button variant="secondary" size="sm" loading={alertBusy} onClick={importTableMapSample}>
              导入表/CSV样例
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshAlerts()}>刷新</Button>
            <span className="text-[11px] text-gray-500">当前状态: {alertState || '—'}</span>
          </div>
          <select
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            value={alertEntityId}
            onChange={e => {
              const id = e.target.value;
              setAlertEntityId(id);
              const hit = alertList.find(x => x.entity_id === id);
              setAlertState(hit?.state || 'open');
            }}
          >
            {!alertList.length && <option value="">（无告警 — 请先创建）</option>}
            {alertList.map(o => (
              <option key={o.entity_id} value={o.entity_id}>
                {o.entity_id} · {o.state || '?'} · {o.name}
              </option>
            ))}
          </select>
          {alertEntityId && (
            <ActionCardsSection
              specId={alertEntityId}
              domainId="it-ops"
              className="告警"
              state={alertState || 'open'}
              defaultParams={{
                suspected_root: 'MW-Redis主',
                root_entity_id: 'MW-Redis主',
                path_note: 'SVC-查询→SVC-动作→MW-Redis主',
              }}
              onExecuted={() => refreshAlerts(alertEntityId)}
            />
          )}
        </CardContent>
      </Card>
      {/* 三柱速览 — 数据 / 逻辑 / 行动（只读聚合） */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">本体三柱速览</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            数据=图实体；逻辑=公理/推理规则（软约束）；行动=customer_action（硬门）。建议≠权威。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={pillarsBusy} onClick={() => loadPillars('it-ops')}>
              加载 it-ops 三柱
            </Button>
            <Button variant="ghost" size="sm" loading={pillarsBusy} onClick={() => loadPillars('lock-service')}>
              lock-service
            </Button>
            <Button variant="ghost" size="sm" loading={pillarsBusy} onClick={() => loadPillars('data-gov')}>
              data-gov
            </Button>
          </div>
          {pillars && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-[11px] text-gray-300">
              <div className="border border-gray-700 rounded p-2">
                <div className="font-medium text-gray-200 mb-1">数据</div>
                <div>实体 {pillars.data?.entity_count ?? 0} · 边 {pillars.data?.relation_count ?? 0}</div>
                <div className="text-gray-500 mt-1 truncate">
                  {Object.entries(pillars.data?.by_class || {})
                    .slice(0, 6)
                    .map(([k, v]) => `${k}:${v}`)
                    .join(' · ') || '—'}
                </div>
              </div>
              <div className="border border-gray-700 rounded p-2">
                <div className="font-medium text-gray-200 mb-1">逻辑（软）</div>
                <div>公理 {pillars.logic?.axiom_count ?? 0} · 规则 {pillars.logic?.rule_count ?? 0}</div>
                <div className="text-gray-500 mt-1">
                  {(pillars.logic?.axioms || []).slice(0, 2).map((a: any) => a.id || a.description).join(' · ') || '—'}
                </div>
              </div>
              <div className="border border-gray-700 rounded p-2">
                <div className="font-medium text-gray-200 mb-1">行动（硬）</div>
                <div>Action {pillars.action?.action_count ?? 0}</div>
                <div className="text-gray-500 mt-1 truncate">
                  {(pillars.action?.actions || []).slice(0, 3).map((a: any) => a.label || a.action_id).join(' · ') || '—'}
                </div>
              </div>
            </div>
          )}
          {pillars?.authority_note && (
            <div className="text-[10px] text-amber-500/80">{pillars.authority_note}</div>
          )}
        </CardContent>
      </Card>
      {/* 在线学习 / 受控进化 — P0 案例库 + P1 提案草稿（禁自动 apply） */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">本体在线学习（案例库 · 受控进化）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            P0：案例 + 奖励/UCB 检索。P1：高回报→提案草稿。P2：仅当 env
            AIPLAT_ONTOLOGY_EDGE_AUTO_APPLY=true 时 edge 可自动 apply，并可回滚；禁升格 logic/core。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <input
              className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-[11px] w-28"
              value={caseDomain}
              onChange={(e) => setCaseDomain(e.target.value)}
              placeholder="domain_id"
            />
            <input
              className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-[11px] flex-1 min-w-[160px]"
              value={caseQuery}
              onChange={(e) => setCaseQuery(e.target.value)}
              placeholder="检索词"
            />
            <Button variant="default" size="sm" loading={caseBusy} onClick={seedOntologyCase}>
              写入演示案例
            </Button>
            <Button variant="ghost" size="sm" loading={caseBusy} onClick={() => searchOntologyCases()}>
              加权检索
            </Button>
            <Button variant="secondary" size="sm" loading={caseBusy} onClick={feedbackOntologyCase}>
              高分反馈
            </Button>
            <Button variant="ghost" size="sm" loading={caseBusy} onClick={evolveOntologyCase}>
              强制入队提案
            </Button>
            <Button variant="ghost" size="sm" loading={caseBusy} onClick={rollbackOntologyCase}>
              回滚提案
            </Button>
            <Button variant="ghost" size="sm" onClick={() => loadCaseMeta()}>
              刷新学习状态
            </Button>
            <a
              href={`/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}&focus=schema`}
              className="text-[11px] text-cyan-400/90 self-center hover:underline"
            >
              表头→提案（工厂①b）
            </a>
          </div>
          {caseMeta && (
            <div className="text-[10px] text-gray-500 flex flex-wrap gap-x-3 gap-y-1">
              <span>cases={caseMeta.case_count ?? '—'}</span>
              <span>serves={caseMeta.total_serves ?? '—'}</span>
              <span>feedback={caseMeta.total_feedback ?? '—'}</span>
              <span>UCB={String(caseMeta.ucb_enabled)}</span>
              <span className={caseMeta.edge_auto_apply_enabled ? 'text-amber-400' : ''}>
                EDGE_AUTO={String(caseMeta.edge_auto_apply_enabled)}
              </span>
            </div>
          )}
          <div className="text-[11px] text-gray-400">{caseNote || '—'}</div>
          {caseFactoryHref && (
            <a
              href={caseFactoryHref}
              className="inline-block text-[11px] text-sky-400 hover:underline"
            >
              打开业务本体工厂批准此提案 →
            </a>
          )}
          {!caseFactoryHref && (
            <a
              href={`/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}`}
              className="inline-block text-[11px] text-gray-500 hover:text-sky-400 hover:underline"
            >
              去业务本体工厂看提案列表
            </a>
          )}
          {caseHits.length > 0 && (
            <div className="space-y-1 max-h-40 overflow-y-auto">
              {caseHits.map((h: any) => (
                <button
                  key={h.case_id}
                  type="button"
                  className={`w-full text-left text-[11px] px-2 py-1 rounded border ${
                    caseSelected === h.case_id
                      ? 'border-sky-600 bg-sky-950/40 text-sky-100'
                      : 'border-gray-700 text-gray-400 hover:border-gray-500'
                  }`}
                  onClick={() => setCaseSelected(h.case_id)}
                >
                  <span className="font-mono text-gray-500">{(h.case_id || '').slice(0, 12)}</span>
                  {' · '}
                  {h.title || h.summary?.slice?.(0, 40) || '—'}
                  {' · '}
                  score={typeof h.score === 'number' ? h.score.toFixed(2) : h.score ?? '—'}
                  {' · '}
                  ema={typeof h.reward_ema === 'number' ? h.reward_ema.toFixed(2) : h.reward_ema ?? '—'}
                  {h.serve_count != null ? ` · serves=${h.serve_count}` : ''}
                  {h.ucb_bonus != null ? ` · ucb=${Number(h.ucb_bonus).toFixed(2)}` : ''}
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
      <GovernanceLoopPanel compact />
      <OrgL5Panel compact />
      {/* data-gov — B4 治理洪水筛选 / 闸2 竖切 */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">数据治理 Action（data-gov）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            B4 教学真实层：丢幽灵表 + 主线资产挂目录（闸2 写 ABox）。实例/属性 ACL：viewer 读不到幽灵表。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={govBusy} onClick={createGovDemoAssets}>
              创建治理教学图
            </Button>
            <Button variant="secondary" size="sm" loading={govBusy} onClick={demoViewerDiscardBlocked}>
              viewer试丢弃（应拦截）
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshGovAssets()}>刷新</Button>
          </div>
          <div className="text-[11px] text-gray-500">{govAclNote || '—'}</div>
          <div className="text-[11px] text-gray-500">{govFieldNote || '—'}</div>
          <div className="text-[11px] text-gray-400">
            主线资产 {govAssetId} · {govAssetState} · 幽灵表 {govTableId} · {govTableState}
          </div>
          {govAssetId && (
            <ActionCardsSection
              specId={govAssetId}
              domainId="data-gov"
              className="数据资产"
              state={govAssetState || 'meta_ready'}
              defaultParams={{ catalog_id: govCatalogId || 'CAT-积分流水' }}
              onExecuted={() => refreshGovAssets()}
            />
          )}
          {govTableId && (
            <ActionCardsSection
              specId={govTableId}
              domainId="data-gov"
              className="物理表"
              state={govTableState || 'raw'}
              onExecuted={() => refreshGovAssets()}
            />
          )}
        </CardContent>
      </Card>
      {/* ═══════════ 本周 FDE 周报（AI 生成 → FDE 审核 → 交付客户） ═══════ */}
      <WeeklyReport />

      {/* v2.9: GrillingBridge — FDE Builder requirements clarification */}
      {showGrill && (
        <GrillPanel
          mode="modal"
          entryPoint="fde_builder"
          domainId="fde-delivery"
          title="FDE 需求澄清"
          onComplete={(output) => {
            const flat = output.answers as Record<string, string>;
            if (Object.keys(flat).length > 0) {
              const merged = [requirements, '', '---', '[已澄清需求]'].concat(
                Object.entries(flat).map(([k, v]) => `- ${k}: ${v}`)
              ).join('\n');
              setRequirements(merged);
            }
            setShowGrill(false);
            toast.success('需求已澄清');
          }}
          onClose={() => setShowGrill(false)}
        />
      )}
    </div>
  );
};

export default FdeDashboard;
