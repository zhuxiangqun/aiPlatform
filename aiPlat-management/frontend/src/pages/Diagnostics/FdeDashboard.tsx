/**
 * FdeDashboard — FDE 计划驾驶舱壳层。
 * Tab 实现见 Fde*Tab.tsx（经 FdeDashboardTabs 聚合导出）；共享类型见 fdeTypes.ts。
 */
import React, { useEffect, useState, useCallback, useRef } from 'react';
import { Button, toast } from '../../components/ui';
import {
  Activity, BookOpen, CheckCircle, ClipboardList, FileText, GitBranch, GitCommit, GitFork,
  Package, Play, Shield, Target, TrendingUp, Users, Wrench, Zap, ChevronDown,
} from 'lucide-react';
import FloatingFeedback from './FloatingFeedback';
import RapidInsightTab from './RapidInsightTab';
import FdeDeliveryPlanTab from './FdeDeliveryPlanTab';
import FdePlanShell, { type PlanShellMeta } from './FdePlanShell';
import { fdeGlossaryPromptText } from './fdeGlossary';
import { FDE_STEP_DEFS, fdeScreenForTab, type FdeStepKey } from './fdeSteps';
import { reportPageData, clearPageData } from '../../lib/pageDataBridge';
import SimulationPanel from './SimulationPanel';
import LineageViewer from './LineageViewer';
import PurposeContext from '../../components/security/PurposeContext';
import BranchPanel from './BranchPanel';
import TemplatePanel from './TemplatePanel';
import RecordingPanel from './RecordingPanel';
import CompilationDashboard from './CompilationDashboard';
import EvoXPanel from './EvoXPanel';
import { ManageActionsButton } from './fdeManageActions';
import {
  PreflightTab, EvolutionTab, DeployTab, AssessTab, CustomersTab, PocTab, CanaryTab, AcceptTab,
} from './FdeDashboardTabs';
import FdeDomainNewPanel from './FdeDomainNewPanel';
import FdeGate0Panel from './FdeGate0Panel';
import type { CanaryResult, CustomerInfo, DiagnosisInfo, DomainInfo } from './fdeTypes';
import { resolveCustomerOntologies, domainDisplayName } from './fdeTypes';

// re-export for CapabilityBoundary etc.
export { INDUSTRY_DOMAIN_MAP, resolveCustomerOntologies } from './fdeTypes';

const API = (path: string) => `/api/platform/apps/fde${path}`;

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

/** v3：默认「计划」驾驶舱；all=专家工具箱（非平行主线） */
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
  // 计划视图不展示平台健康条；专家工具默认藏，可从「更多」打开
  const [showHealth, setShowHealth] = useState(false);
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
      navModeLabel: navMode === 'focus' ? '计划' : '专家工具',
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
      guideGlossary: fdeGlossaryPromptText(3600),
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
    const prevNs = String(customer?.namespace || customer?.name || '').trim();
    const nextNs = String(c.namespace || c.name || '').trim();
    const sameCustomer = Boolean(prevNs && nextNs && prevNs === nextNs);

    setCustomer(c);
    // 域跟客户走：有建议则预选。
    // 无建议时：仅换客户才清空（防串客户）；同一客户再点「选用」必须保留已绑域——
    // 否则顶栏变「尚未绑定」、清单②仍✓，用户会以为「从没解绑过却丢了」。
    const onto = resolveCustomerOntologies(c);
    if (onto.primary) {
      setDomain((prev) => ({
        id: onto.primary,
        maturity: prev?.id === onto.primary ? (prev.maturity || 'growing') : 'growing',
        skillsAvailable: prev?.id === onto.primary ? (prev.skillsAvailable || 0) : 0,
      }));
    } else if (!sameCustomer) {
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

  /** ② 点选业务域：写入会话 domain，并打到当前客户 Profile 字段（仅前端态；防再次选用时推不出域） */
  const handleDomainBind = (d: { id: string; maturity: string; skillsAvailable: number }) => {
    const id = String(d?.id || '').trim();
    if (!id) return;
    setDomain(d);
    setCustomer((prev) =>
      prev
        ? {
            ...prev,
            primary_domain: id,
            domain_id: id,
          }
        : prev,
    );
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

  // 进度 SSOT = 交付计划清单（FdePlanShell）。已删除壳层页签进度链 + 蓝条 nextStepHint，避免双轨。

  return (
    <div className="space-y-4 p-4">
        <div className="flex items-center justify-between">
          <h1 className="text-lg font-semibold text-gray-100">
            FDE 工作台
            <span className="text-xs text-gray-500 ml-2 font-normal">
              {navMode === 'focus' ? '计划驾驶舱' : '专家工具'}
              {workflowName ? ` · ${workflowName}` : ''}
            </span>
          </h1>
          <div className="flex items-center gap-2 flex-wrap">
            <div
              className="flex p-0.5 rounded-lg bg-gray-900/80 border border-gray-700"
              title="计划=唯一主线（进度=左栏清单）；专家工具=沙盒/血缘等，进度请回计划。"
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
                专家工具
              </button>
            </div>
            <div className="relative">
              <Button variant="ghost" size="sm" onClick={() => setShowMore(!showMore)}
                className={`text-[10px] text-gray-500 hover:text-gray-300`}>
                <ChevronDown className={`w-3 h-3 mr-1 transition-transform ${showMore ? 'rotate-180' : ''}`} />更多
              </Button>
              {showMore && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setShowMore(false)} />
                  <div className="absolute right-0 top-full mt-1 w-48 bg-gray-900 border border-gray-700 rounded-lg shadow-xl z-50 p-1">
                    {navMode === 'focus' && (
                      <>
                        <button
                          type="button"
                          onClick={() => { switchNavMode('all'); setShowMore(false); }}
                          className="w-full text-left px-3 py-1.5 text-xs text-sky-300 hover:bg-gray-800 rounded"
                        >
                          打开专家工具箱
                        </button>
                        <div className="border-t border-gray-800 my-1" />
                      </>
                    )}
                    {navMode === 'all' && (
                      <>
                        <button
                          type="button"
                          onClick={() => { switchNavMode('focus'); setShowMore(false); }}
                          className="w-full text-left px-3 py-1.5 text-xs text-sky-300 hover:bg-gray-800 rounded"
                        >
                          回计划驾驶舱
                        </button>
                        <div className="border-t border-gray-800 my-1" />
                      </>
                    )}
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
                    <button onClick={() => { goTab('rapid_insight'); setShowMore(false); if (navMode === 'focus') switchNavMode('all'); }}
                      className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-cyan-400 rounded flex items-center gap-2">
                      <Zap className="w-3 h-3" />快速认知（专家）
                    </button>
                    {navMode === 'all' && (
                      <button
                        type="button"
                        onClick={() => {
                          setShowHealth((v) => !v);
                          setShowMore(false);
                        }}
                        className="w-full text-left px-3 py-1.5 text-xs text-gray-400 hover:bg-gray-800 hover:text-emerald-400 rounded"
                      >
                        {showHealth ? '隐藏系统健康条' : '显示系统健康条'}
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
       </div>
       {navMode === 'all' ? (
         <div className="flex flex-wrap items-center gap-2 px-3 py-2 rounded-lg border border-amber-800/40 bg-amber-950/40 text-[11px] text-amber-100/90 -mt-1">
           <span className="font-medium text-amber-50">专家工具箱</span>
           <span className="text-amber-100/75">
             这里不是交付主线。进度与「下一步」只认「计划」驾驶舱左栏清单。
           </span>
           <button
             type="button"
             onClick={() => switchNavMode('focus')}
             className="ml-auto px-2 py-0.5 rounded bg-sky-600/80 hover:bg-sky-500 text-white text-[11px] font-semibold"
           >
             回计划驾驶舱
           </button>
         </div>
       ) : null}
       {navMode === 'all' ? (
         <div className="flex flex-wrap items-center gap-2">
           <select onChange={e => loadWorkflow(e.target.value)} value={workflowName ? 'fde_delivery_v1' : ''}
             className="text-xs bg-gray-800 border border-gray-700 rounded px-2 py-1 text-gray-400">
             <option value="">自由模式（默认）</option>
             <option value="fde_delivery_v1">FDE 标准交付 v1（可启动服务端 session）</option>
           </select>
           <ManageActionsButton />
           <PurposeContext />
         </div>
       ) : null}
      {/* 计划视图：客户/域/进度 SSOT 在 FdePlanShell 顶栏，此处不再重复绿条 */}
      {navMode === 'all' && customer && (() => {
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
      {/* 系统健康：仅专家工具按需显示；计划驾驶舱不占位 */}
      {navMode === 'all' && showHealth && (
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
      {/* 计划进度/下一步文案：SSOT 在 FdePlanShell 顶栏「计划 xx%」+「继续」，此处不再重复 */}
      {/* 域成熟度 / 本体编辑器：仅专家工具。计划驾驶舱不展示。 */}
      {navMode === 'all' && Object.keys(domainStats).length > 0 && (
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
          <a
            href="/knowledge/business?tab=editor&returnTo=fde"
            className="flex items-center gap-1 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs text-blue-400 hover:text-blue-300"
          >
            📝 本体编辑器
          </a>
        </div>
       )}
      {/* 计划·未绑域捷径：domain_new 已有内嵌 FdeDomainNewPanel，避免顶栏再叠一条 */}
      {navMode === 'focus' &&
        tab === 'capability' &&
        !domain?.id &&
        planMeta?.focusPhaseId !== 'domain_new' &&
        !scenarioLoading &&
        scenarioRecommendations.length > 0 && (
        <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs flex-wrap">
          <span className="text-gray-500">一键绑定已有域：</span>
          {scenarioRecommendations.slice(0, 3).map((r: any, i: number) => (
            <button
              key={i}
              type="button"
              title={`绑定评估域 ${r.domain_id}`}
              onClick={() => {
                const id = String(r.domain_id || '').trim();
                if (!id) return;
                handleDomainBind({
                  id,
                  maturity: r.level || 'growing',
                  skillsAvailable: Number(r.skills_available || 0),
                });
              }}
              className={`px-1.5 py-0.5 rounded cursor-pointer hover:ring-1 hover:ring-sky-500/50 ${
                r.recommendation === 'build_first' ? 'bg-green-900/50 text-green-400' :
                r.recommendation === 'plan_second' ? 'bg-blue-900/50 text-blue-400' : 'bg-gray-700/30 text-gray-500'
              }`}
            >
              {r.domain_id} {r.maturity_score || '?'}分
            </button>
          ))}
        </div>
      )}
      {/* 专家工具：推荐可贴在域健康旁 */}
      {navMode === 'all' && !scenarioLoading && scenarioRecommendations.length > 0 && (
        <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs">
          <span className="text-gray-500">推荐：</span>
          {scenarioRecommendations.slice(0, 3).map((r: any, i: number) => (
            <button
              key={i}
              type="button"
              title={`绑定评估域 ${r.domain_id}`}
              onClick={() => {
                const id = String(r.domain_id || '').trim();
                if (!id) return;
                handleDomainBind({
                  id,
                  maturity: r.level || 'growing',
                  skillsAvailable: Number(r.skills_available || 0),
                });
              }}
              className={`px-1.5 py-0.5 rounded cursor-pointer hover:ring-1 hover:ring-sky-500/50 ${
                r.recommendation === 'build_first' ? 'bg-green-900/50 text-green-400' :
                r.recommendation === 'plan_second' ? 'bg-blue-900/50 text-blue-400' : 'bg-gray-700/30 text-gray-500'
              }`}
            >
              {r.domain_id} {r.maturity_score || '?'}分
            </button>
          ))}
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
          <>
            {navMode === 'focus' &&
            customer &&
            (planMeta?.focusPhaseId === 'gate0' || planMeta?.focusPhaseId === 'fde1') ? (
              <FdeGate0Panel
                customerNamespace={String(customer.namespace || customer.name || '').trim()}
                customer={{
                  deployment_mode: customer.deployment_mode,
                  description: customer.description,
                  industry: customer.industry,
                }}
                pipeline={{
                  customer: !!customer,
                  domain: !!domain,
                  diagnosis: !!diagnosis,
                  pocProfile: !!pocProfile,
                  deployVersion: !!deployVersion,
                  canaryResult: !!canaryResult?.passed,
                  adopted,
                }}
                onGotoPlanTab={() => goTab('plan')}
              />
            ) : null}
          <CustomersTab
            onSelect={handleCustomerSelect}
            diagnosis={diagnosis}
            selectedName={customer?.name || null}
            planIsHandoff={navMode === 'focus' && Boolean(planMeta?.isHandoff)}
            planNextTitle={
              navMode === 'focus'
                ? planMeta?.nextPhaseTitle || planMeta?.focusPhaseTitle || null
                : null
            }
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
          </>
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
              <>
                {planMeta?.focusPhaseId === 'domain_new' && !domain?.id && customer ? (
                  <FdeDomainNewPanel
                    customerNamespace={String(customer.namespace || customer.name || '').trim()}
                    recommendations={scenarioRecommendations}
                    onBind={handleDomainBind}
                  />
                ) : null}
                <CapabilityBoundary
                  industry={customer?.industry}
                  customerName={customer?.name || null}
                  customerNamespace={customer?.namespace || null}
                  focusDomainId={domain?.id ?? null}
                  onSelect={handleDomainBind}
                />
              </>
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


export default FdeDashboard;
