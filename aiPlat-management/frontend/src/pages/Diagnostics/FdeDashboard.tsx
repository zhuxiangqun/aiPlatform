/**
 * FdeDashboard — FDE 计划驾驶舱壳层。
 * Tab 实现见 Fde*Tab.tsx（经 FdeDashboardTabs 聚合导出）；专家顶栏见 FdeExpertChrome；共享类型见 fdeTypes.ts。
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
import BranchPanel from './BranchPanel';
import TemplatePanel from './TemplatePanel';
import RecordingPanel from './RecordingPanel';
import CompilationDashboard from './CompilationDashboard';
import EvoXPanel from './EvoXPanel';
import {
  PreflightTab, EvolutionTab, DeployTab, AssessTab, CustomersTab, PocTab, CanaryTab, AcceptTab,
} from './FdeDashboardTabs';
import FdeDomainNewPanel from './FdeDomainNewPanel';
import FdeGate0Panel from './FdeGate0Panel';
import FdeReviewLensesPanel from './FdeReviewLensesPanel';
import FdeSquadRolesPanel from './FdeSquadRolesPanel';
import FdeOntologyLayersPanel from './FdeOntologyLayersPanel';
import FdeLegacyBoundaryPanel from './FdeLegacyBoundaryPanel';
import FdeBackpropPanel from './FdeBackpropPanel';
import { formatReviewLensesSummary, loadReviewLensState } from './fdeReviewLenses';
import {
  formatActiveGapSummary,
  gapForPlanPhase,
  gapForTab,
} from './fdeCapabilityGaps';
import {
  formatSquadRolesSummary,
  loadSquadRolesState,
  outcomeOwnerClaimed,
} from './fdeSquadRoles';
import {
  formatAdoptionBrief,
  formatAdoptionGoLiveGate,
  formatRelayHealth,
} from './fdeRelayHealth';
import {
  agentWithoutEvalWarning,
  formatProgrammabilityBadge,
  formatProgrammabilitySummary,
  programmabilityForPlanPhase,
  programmabilityForTab,
} from './fdeProgrammability';
import {
  formatScenarioEvalBrief,
  loadScenarioEvalDraft,
} from './fdeScenarioEval';
import {
  formatOntologyLayersBrief,
  ontologyLayersClosed,
  probeOntologyLayers,
} from './fdeOntologyLayers';
import { formatLegacyBoundaryBrief, loadLegacyBoundary } from './fdeLegacyBoundary';
import {
  formatAiNativeHonestyGate,
} from './fdeAiNativeHonesty';
import {
  formatBackpropBrief,
  loadBackpropDraft,
} from './fdeBackprop';
import {
  agentWithoutEntryThreeWarning,
  formatEntryThreeBrief,
  loadEntryThreeDraft,
} from './fdeEntryThree';
import {
  formatFieldObsBrief,
  loadFieldObsDraft,
  translationWithoutFieldObsWarn,
} from './fdeFieldObs';
import FdeScenarioEvalPanel from './FdeScenarioEvalPanel';
import FdeEntryThreePanel from './FdeEntryThreePanel';
import FdeFieldObsPanel from './FdeFieldObsPanel';
import FdeExecStationPanel from './FdeExecStationPanel';
import FdeExpertChrome from './FdeExpertChrome';
import CapabilityBoundary from './CapabilityBoundary';
import VoiceBrainstormPanel from './VoiceBrainstormPanel';
import CognitiveSafetyPanel from './CognitiveSafetyPanel';
import type {
  CanaryResult,
  CustomerInfo,
  DiagnosisInfo,
  DomainInfo,
  SpecDomainRecommendation,
} from './fdeTypes';
import {
  FDE_PLATFORM_PLACEHOLDER_DOMAINS,
  resolveCustomerOntologies,
  domainDisplayName,
} from './fdeTypes';
import { loadFdeDeliveryPlanDraft } from './fdeDeliveryPlanDraft';
import {
  extractDiagnosisPendingConfirms,
  formatDiagnosisPendingSummary,
} from './fdeDiagnosisPending';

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
    const domainRaw =
      parsed?.domain && typeof parsed.domain.id === 'string' ? parsed.domain : null;
    // 为什么：占位域不能当交付选域；旧会话里的 ai-knowledge 恢复后会顶栏自相矛盾
    const domain =
      domainRaw && !FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(String(domainRaw.id))
        ? domainRaw
        : null;
    return {
      customer: parsed?.customer && typeof parsed.customer.name === 'string' ? parsed.customer : null,
      domain,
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
  const [reviewLensesSummary, setReviewLensesSummary] = useState('');
  const [squadRolesSummary, setSquadRolesSummary] = useState('');
  const [adoptionBrief, setAdoptionBrief] = useState('未见采用证据（未选业务域）');
  const [scenarioEvalBrief, setScenarioEvalBrief] = useState('未见场景 Eval（无用例/指标/边界）');
  const [backpropBrief, setBackpropBrief] = useState('未见现场回灌草稿（Context/Tool/停人/可进生产）');
  const [entryThreeBrief, setEntryThreeBrief] = useState(
    '未见进场三问书面答案（知什么/算正确/错到哪）',
  );
  const [fieldObsBrief, setFieldObsBrief] = useState(
    '未见现场观察草稿（谁在哪做/绕开/痛点/验收句）',
  );
  const [customer, setCustomer] = useState<CustomerInfo | null>(restored.customer);
  const [domain, setDomain] = useState<DomainInfo | null>(restored.domain);
  const legacyBoundaryBrief = React.useMemo(() => formatLegacyBoundaryBrief(loadLegacyBoundary()), []);

  // 客户/焦点步切换时同步四轮/拼组/场景 Eval/回灌/三问（面板未挂载时也要能念）
  useEffect(() => {
    const ns = String(customer?.namespace || customer?.name || '').trim();
    setReviewLensesSummary(ns ? formatReviewLensesSummary(loadReviewLensState(ns)) : '');
    setSquadRolesSummary(ns ? formatSquadRolesSummary(loadSquadRolesState(ns)) : '');
    setBackpropBrief(ns ? formatBackpropBrief(loadBackpropDraft(ns)) : '未见现场回灌草稿（Context/Tool/停人/可进生产）');
    setEntryThreeBrief(
      ns
        ? formatEntryThreeBrief(loadEntryThreeDraft(ns))
        : '未见进场三问书面答案（知什么/算正确/错到哪）',
    );
    setFieldObsBrief(
      ns
        ? formatFieldObsBrief(loadFieldObsDraft(ns))
        : '未见现场观察草稿（谁在哪做/绕开/痛点/验收句）',
    );
    const stepKey = String(planMeta?.focusPhaseId || 'global');
    const draft = ns ? loadScenarioEvalDraft(ns, stepKey) : null;
    setScenarioEvalBrief(
      ns
        ? formatScenarioEvalBrief(draft || undefined, planMeta?.focusPhaseTitle || stepKey)
        : '未见场景 Eval（无用例/指标/边界）',
    );
  }, [customer?.namespace, customer?.name, planMeta?.focusPhaseId, planMeta?.focusPhaseTitle]);

  // ⑧ 采用信号：壳层轻量拉取，不依赖 EvolutionTab 是否挂载
  useEffect(() => {
    const domainId = String(domain?.id || '').trim();
    if (!domainId) {
      setAdoptionBrief(formatAdoptionBrief({}));
      return;
    }
    let cancelled = false;
    const load = async () => {
      try {
        const [sigR, baseR] = await Promise.all([
          fetch(
            `/api/platform/apps/fde/usage-signal?domain_id=${encodeURIComponent(domainId)}`,
          ),
          fetch(
            `/api/platform/apps/fde/usage-baseline?domain_id=${encodeURIComponent(domainId)}`,
          ),
        ]);
        const sigJ = await sigR.json();
        const baseJ = await baseR.json();
        if (cancelled) return;
        const usage = sigJ?.data ?? sigJ;
        const baseline = baseJ?.data ?? baseJ;
        const hasBaseline = Boolean(
          baseline && baseline.status !== 'unavailable' && (baseline.recorded || baseline.baseline),
        );
        setAdoptionBrief(
          formatAdoptionBrief({
            domainId,
            usage: usage
              ? { ...usage, baseline_recorded: hasBaseline || Boolean(usage.baseline_recorded) }
              : { status: 'unavailable' },
          }),
        );
      } catch {
        if (!cancelled) {
          setAdoptionBrief(formatAdoptionBrief({ domainId, usage: { status: 'unavailable' } }));
        }
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [domain?.id]);
  const [diagnosis, setDiagnosis] = useState<DiagnosisInfo | null>(null);
  const [pocProfile, setPocProfile] = useState<string | null>(null);
  const [deployVersion, setDeployVersion] = useState<string | null>(null);
  const [canaryResult, setCanaryResult] = useState<CanaryResult | null>(null);
  const [adopted, setAdopted] = useState(false);
  /** 服务层探针：域上可列动作数（真拉取，非空勾） */
  const [domainActionCount, setDomainActionCount] = useState(0);

  // 服务层证据：绑域后轻量拉 /actions count（空 class/state = 域可见动作）
  useEffect(() => {
    const domainId = String(domain?.id || '').trim();
    if (!domainId) {
      setDomainActionCount(0);
      return;
    }
    let cancelled = false;
    const load = async () => {
      try {
        const r = await fetch(
          `${API('/actions')}?domain=${encodeURIComponent(domainId)}&include_cross_domain=true`,
        );
        const j = await r.json();
        if (cancelled) return;
        const n = Number(j?.count ?? (Array.isArray(j?.actions) ? j.actions.length : 0));
        setDomainActionCount(Number.isFinite(n) ? n : 0);
      } catch {
        if (!cancelled) setDomainActionCount(0);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [domain?.id]);

  const hasScenarioEvalLive = !String(scenarioEvalBrief || '').includes('未见场景 Eval');
  const ontologyLayersInput = React.useMemo(
    () => ({
      hasDomain: !!domain,
      domainId: domain?.id || null,
      hasPassWhen: Boolean(planMeta?.focusPassWhen),
      hasScenarioEval: hasScenarioEvalLive,
      hasHonestyLocks: Boolean(hasDeliveryPlan),
      actionCount: domainActionCount,
      canaryPassed: !!canaryResult?.passed,
      adopted,
    }),
    [
      domain,
      planMeta?.focusPassWhen,
      hasScenarioEvalLive,
      hasDeliveryPlan,
      domainActionCount,
      canaryResult?.passed,
      adopted,
    ],
  );
  const ontologyProbes = React.useMemo(
    () => probeOntologyLayers(ontologyLayersInput),
    [ontologyLayersInput],
  );
  const ontologyBrief = React.useMemo(
    () => formatOntologyLayersBrief(ontologyProbes),
    [ontologyProbes],
  );
  const honestyGate = React.useMemo(() => {
    const ns = String(customer?.namespace || customer?.name || '').trim();
    const squad = ns ? loadSquadRolesState(ns) : null;
    const prog =
      (navMode === 'focus' && planMeta?.focusPhaseId
        ? programmabilityForPlanPhase(planMeta.focusPhaseId)
        : null) || programmabilityForTab(tab);
    const agentWarn = Boolean(agentWithoutEvalWarning(prog, hasScenarioEvalLive));
    return formatAiNativeHonestyGate({
      outcomeOwnerClaimed: squad ? outcomeOwnerClaimed(squad) : false,
      hasScenarioEval: hasScenarioEvalLive,
      ontologyLayersClosed: ontologyLayersClosed(ontologyProbes),
      agentWithoutEval: agentWarn,
      legacyBoundaryBrief,
      adoptionBrief,
    });
  }, [
    customer?.namespace,
    customer?.name,
    navMode,
    planMeta?.focusPhaseId,
    tab,
    hasScenarioEvalLive,
    ontologyProbes,
    adoptionBrief,
    legacyBoundaryBrief,
    // 为什么：认领结果签收席后须重算诚实门；摘要变化即 localStorage 已写
    squadRolesSummary,
  ]);

  const [workflowStages, setWorkflowStages] = useState<any[]>([]);
  const [workflowState, setWorkflowState] = useState<Record<string, any>>({});
  const [workflowName, setWorkflowName] = useState('');
  const [domainStats, setDomainStats] = useState<Record<string, number>>({});
  const [domainStatsExpanded, setDomainStatsExpanded] = useState(false);
  const [scenarioRecommendations, setScenarioRecommendations] = useState<any[]>([]);
  const [scenarioLoading, setScenarioLoading] = useState(false);
  /** ① 规格 → 本体适配裁决（一次 understand-spec，②/③ 共用） */
  const [specDomainRec, setSpecDomainRec] = useState<SpecDomainRecommendation | null>(null);
  const [specAssessFields, setSpecAssessFields] = useState<Record<string, string> | null>(null);
  /** understand-spec 的 method；仅 llm 时把域裁决当真推荐，避免 fallback 空壳当 create_new */
  const [specUnderstandMethod, setSpecUnderstandMethod] = useState<string | null>(null);
  const [specDomainRecLoading, setSpecDomainRecLoading] = useState(false);
  const specUnderstandNsRef = useRef('');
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
    // 为什么：报告待确认挂在壳层 diagnosis，不依赖 AssessTab 是否挂载（计划驾驶舱常不在评估页）
    const reportText = String(diagnosis?.reportText || '');
    const pendingItems = extractDiagnosisPendingConfirms(reportText);
    const pendingSummary = formatDiagnosisPendingSummary(pendingItems);
    const hasReportBody = !!(
      reportText && !reportText.startsWith('__ERROR__:') && reportText.length > 80
    );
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
      hasDiagnosisReport: hasReportBody || undefined,
      diagnosisPendingConfirmCount: pendingItems.length || undefined,
      diagnosisPendingConfirmSummary: pendingSummary || undefined,
      deliveryPlanNeedsDiagnosis: false,
      hasDeliveryPlan,
      currentPlanPhase: planMeta?.focusPhaseTitle || undefined,
      currentPlanPhaseId: planMeta?.focusPhaseId || undefined,
      planNextPhase: planMeta?.nextPhaseTitle || undefined,
      planPrimaryAction: planMeta?.primaryAction || undefined,
      deliveryPlanProgressPct: planMeta?.hasPlan ? planMeta.progressPct : undefined,
      deliveryPlanPassWhen: planMeta?.focusPassWhen || undefined,
      deliveryPlanReviewLenses: reviewLensesSummary || undefined,
      fdeActiveCapabilityGap:
        formatActiveGapSummary({
          tab,
          planPhaseId: planMeta?.focusPhaseId,
          preferPlanPhase: navMode === 'focus' && !!planMeta?.focusPhaseId,
        }) || undefined,
      fdeSquadRolesSummary: squadRolesSummary || undefined,
      fdeAdoptionBrief: adoptionBrief || undefined,
      fdeAdoptionGoLiveGate: (() => {
        const atEnd =
          tab === 'accept' ||
          tab === 'evolution' ||
          planMeta?.focusPhaseId === 'fde7' ||
          planMeta?.focusPhaseId === 'fde8';
        return formatAdoptionGoLiveGate(adoptionBrief, atEnd) || undefined;
      })(),
      fdeRelayHealth:
        formatRelayHealth({
          squadSummary: squadRolesSummary,
          lensesSummary: reviewLensesSummary,
          passWhen: planMeta?.focusPassWhen,
          hasPlanFocus: Boolean(planMeta?.focusPhaseId) && !planMeta?.isHandoff,
          adoptionBrief,
        }) || undefined,
      fdeStepProgrammability:
        formatProgrammabilitySummary({
          tab,
          planPhaseId: planMeta?.focusPhaseId,
          preferPlanPhase: navMode === 'focus' && !!planMeta?.focusPhaseId,
        }) || undefined,
      fdeScenarioEvalBrief: scenarioEvalBrief || undefined,
      fdeEntryThreeBrief: entryThreeBrief || undefined,
      fdeFieldObsBrief: fieldObsBrief || undefined,
      fdeFieldObsWarn: (() => {
        const gap =
          (navMode === 'focus' && planMeta?.focusPhaseId
            ? gapForPlanPhase(planMeta.focusPhaseId)
            : null) || gapForTab(tab);
        const ns = String(customer?.namespace || customer?.name || '').trim();
        return (
          translationWithoutFieldObsWarn(
            gap?.id,
            ns ? loadFieldObsDraft(ns) : null,
          ) || undefined
        );
      })(),
      fdeAgentEvalWarn:
        agentWithoutEvalWarning(
          (navMode === 'focus' && planMeta?.focusPhaseId
            ? programmabilityForPlanPhase(planMeta.focusPhaseId)
            : null) || programmabilityForTab(tab),
          !String(scenarioEvalBrief || '').includes('未见场景 Eval'),
        ) || undefined,
      fdeAgentEntryThreeWarn: (() => {
        const prog =
          (navMode === 'focus' && planMeta?.focusPhaseId
            ? programmabilityForPlanPhase(planMeta.focusPhaseId)
            : null) || programmabilityForTab(tab);
        const ns = String(customer?.namespace || customer?.name || '').trim();
        return (
          agentWithoutEntryThreeWarning(
            prog?.id === 'agent_executable',
            ns ? loadEntryThreeDraft(ns) : null,
          ) || undefined
        );
      })(),
      fdeOntologyLayersBrief: ontologyBrief || undefined,
      fdeLegacyBoundaryBrief: legacyBoundaryBrief || undefined,
      fdeAiNativeHonestyGate: honestyGate || undefined,
      fdeBackpropBrief: backpropBrief || undefined,
      hasPoc: !!pocProfile,
      hasDeploy: !!deployVersion,
      canaryPassed: !!canaryResult?.passed,
      adopted,
      guideGlossary: fdeGlossaryPromptText(3600),
    });
  }, [
    tab,
    navMode,
    planMeta,
    reviewLensesSummary,
    squadRolesSummary,
    adoptionBrief,
    scenarioEvalBrief,
    entryThreeBrief,
    fieldObsBrief,
    backpropBrief,
    legacyBoundaryBrief,
    ontologyBrief,
    honestyGate,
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

  // 为什么：不可把 clear 放进带 deps 的 effect——切 Tab 会先清掉子 Tab 的 diagnosisPending*
  useEffect(() => {
    return () => clearPageData('/diagnostics/fde');
  }, []);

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

  // 有本机规格草稿时：一次 understand-spec → 域裁决（不落盘原文）
  useEffect(() => {
    const ns = String(customer?.namespace || customer?.name || '').trim();
    if (!ns) {
      setSpecDomainRec(null);
      setSpecAssessFields(null);
      setSpecUnderstandMethod(null);
      setSpecDomainRecLoading(false);
      specUnderstandNsRef.current = '';
      return;
    }
    const draft = loadFdeDeliveryPlanDraft(ns);
    const text = (draft?.requirementText || '').trim();
    if (!text) {
      setSpecDomainRec(null);
      setSpecAssessFields(null);
      setSpecUnderstandMethod(null);
      setSpecDomainRecLoading(false);
      specUnderstandNsRef.current = '';
      return;
    }
    const cacheKey = `${ns}:${text.length}:${text.slice(0, 80)}`;
    // 已成功理解过同一草稿：不再转圈
    if (specUnderstandNsRef.current === cacheKey) {
      setSpecDomainRecLoading(false);
      return;
    }
    let cancelled = false;
    let settled = false;
    setSpecDomainRecLoading(true);
    (async () => {
      try {
        const r = await fetch(API('/understand-spec-for-fde'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            requirement_text: text.slice(0, 16000),
            customer_namespace: ns,
          }),
        });
        const raw = await r.json();
        if (cancelled) return;
        const data = raw?.data && typeof raw.data === 'object' ? raw.data : raw;
        const method = String(data?.method || '');
        setSpecUnderstandMethod(method || null);
        const fields =
          data?.assess_fields && typeof data.assess_fields === 'object'
            ? (data.assess_fields as Record<string, string>)
            : null;
        setSpecAssessFields(fields);
        // 为什么：fallback/parse_error 空壳也带 create_new，不能当真实「建议新建」
        const rec = data?.domain_recommendation;
        if (method !== 'llm' || !rec || typeof rec !== 'object') {
          setSpecDomainRec(null);
          // 不写 cacheKey：切回②可重试，避免一次 parse_error 永久无推荐
          return;
        }
        // 为什么：仅 llm 成功才记 cacheKey；请求被 cancel 时允许重试，否则绿条永久「理解中」
        settled = true;
        specUnderstandNsRef.current = cacheKey;
        const decision = String(rec.decision || '');
        const domainId = String(rec.domain_id || '').trim();
        const confidence = Number(rec.confidence) || 0;
        const next: SpecDomainRecommendation = {
          decision,
          domain_id: domainId,
          confidence,
          reason: String(rec.reason || ''),
          create_meta:
            rec.create_meta && typeof rec.create_meta === 'object' ? rec.create_meta : undefined,
          runner_up: rec.runner_up,
        };
        setSpecDomainRec(next);
        // 高置信 bind：无域 / 当前为占位域时预选（不覆盖用户已绑的非占位业务域）
        if (
          decision === 'bind_existing' &&
          domainId &&
          confidence >= 0.55 &&
          !FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(domainId)
        ) {
          setDomain((prev) => {
            if (prev?.id && prev.id === domainId) return prev;
            if (prev?.id && !FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(prev.id)) return prev;
            return {
              id: domainId,
              maturity: prev?.maturity || 'growing',
              skillsAvailable: prev?.skillsAvailable || 0,
            };
          });
        }
      } catch {
        if (!cancelled) {
          setSpecDomainRec(null);
          setSpecAssessFields(null);
          setSpecUnderstandMethod(null);
        }
      } finally {
        if (!cancelled) setSpecDomainRecLoading(false);
      }
    })();
    return () => {
      cancelled = true;
      // 为什么：cleanup 不清 loading 时，切 tab / StrictMode 会永久卡在「正在按规格理解…」
      setSpecDomainRecLoading(false);
      if (!settled && specUnderstandNsRef.current === cacheKey) {
        specUnderstandNsRef.current = '';
      }
    };
  }, [customer?.namespace, customer?.name, hasDeliveryPlan, tab]);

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
    if (FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(id)) {
      toast?.error?.(
        `${id} 是平台占位域，不能作为客户交付业务域。请按规格选业务域，或新建域。`,
      );
      return;
    }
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

  // 已打开页里的旧会话占位域：清掉，避免顶栏「已选 AI知识」又「未绑定」
  useEffect(() => {
    if (domain?.id && FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(domain.id)) {
      setDomain(null);
    }
  }, [domain?.id]);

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
                        {showHealth ? '隐藏系统健康/域成熟度' : '显示系统健康/域成熟度'}
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
       </div>
      {navMode === 'all' ? (
        <FdeExpertChrome
          workflowName={workflowName}
          onLoadWorkflow={(name) => void loadWorkflow(name)}
          onBackToPlan={() => switchNavMode('focus')}
          showHealth={showHealth}
          showHealthDetail={showHealthDetail}
          setShowHealth={setShowHealth}
          setShowHealthDetail={setShowHealthDetail}
          healthData={healthData}
          onToggleSubsystem={(name) => {
            if (name === 'Scenario') setShowSimulation((v) => !v);
            else if (name === 'Lineage') setShowLineage((v) => !v);
            else if (name === 'Branching') setShowBranching((v) => !v);
            else if (name === 'EvoX') setShowEvoX((v) => !v);
            else if (name === 'KnowledgeROI') setShowCompilation((v) => !v);
          }}
          domainStats={domainStats}
          domainStatsExpanded={domainStatsExpanded}
          setDomainStatsExpanded={setDomainStatsExpanded}
        />
      ) : null}
      {/* 计划视图：客户/域/进度 SSOT 在 FdePlanShell 顶栏，此处不再重复绿条 */}
      {navMode === 'all' && customer && (() => {
        const onto = resolveCustomerOntologies(customer);
        const selectedId = domain?.id || '';
        const selectedIsPlaceholder =
          !!selectedId && FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(selectedId);
        const specBindId =
          specUnderstandMethod === 'llm' &&
          specDomainRec?.decision === 'bind_existing' &&
          specDomainRec.domain_id &&
          !FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(specDomainRec.domain_id)
            ? specDomainRec.domain_id
            : '';
        const suggestedId = onto.primary || specBindId;
        const suggestedReason = onto.primary
          ? onto.reason
          : specBindId
            ? `规格理解推荐（置信 ${((specDomainRec?.confidence || 0) * 100).toFixed(0)}%）`
            : onto.reason;
        return (
          <div className="sticky top-0 z-20 flex flex-wrap items-center gap-x-4 gap-y-1.5 px-3 py-2 rounded-lg border border-emerald-800/40 bg-emerald-950/95 backdrop-blur-sm text-xs shadow-sm">
            <span className="text-gray-400">当前客户</span>
            <span className="text-emerald-100 font-medium">{customer.name}</span>
            {customer.namespace && (
              <span className="font-mono text-[10px] text-gray-500">{customer.namespace}</span>
            )}
            <span className="text-gray-600">·</span>
            <span className="text-gray-400">建议业务域</span>
            {suggestedId ? (
              <a
                href={`/knowledge/business?tab=domains&domain=${encodeURIComponent(suggestedId)}`}
                className="text-sky-300 hover:underline font-medium"
                title={suggestedReason}
              >
                {domainDisplayName(suggestedId)}
              </a>
            ) : (
              <span className="text-amber-300">未指定 — 请在②选业务域</span>
            )}
            {selectedId && !selectedIsPlaceholder && (
              <>
                <span className="text-gray-600">·</span>
                <span className="text-gray-400">已选业务域</span>
                <span className="text-gray-200 font-medium">{domainDisplayName(selectedId)}</span>
                {suggestedId && selectedId !== suggestedId && (
                  <span className="text-amber-300/90">（与建议不一致，可在②改选）</span>
                )}
              </>
            )}
            {selectedIsPlaceholder && (
              <>
                <span className="text-gray-600">·</span>
                <span className="text-amber-300">
                  ② 当前是占位域 {domainDisplayName(selectedId)} — 请改选业务域
                </span>
              </>
            )}
            {!selectedId && (
              <>
                <span className="text-gray-600">·</span>
                <span className="text-amber-300">② 尚未选业务域</span>
              </>
            )}
            <span className="text-[10px] text-gray-500 w-full sm:w-auto sm:ml-auto">
              {suggestedReason}
            </span>
          </div>
        );
      })()}
      {/* 专家健康/域成熟度：默认隐藏（更多→显示系统健康/域成熟度）；计划进度 SSOT 在 FdePlanShell */}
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
              <>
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
                <FdeReviewLensesPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onSummaryChange={setReviewLensesSummary}
                />
                <FdeSquadRolesPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onSummaryChange={setSquadRolesSummary}
                />
                <FdeFieldObsPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onBriefChange={setFieldObsBrief}
                />
                <FdeEntryThreePanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onBriefChange={setEntryThreeBrief}
                />
                <FdeScenarioEvalPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  stepKey={String(planMeta?.focusPhaseId || 'gate0')}
                  stepLabel={planMeta?.focusPhaseTitle || 'Gate0'}
                  onBriefChange={setScenarioEvalBrief}
                />
                <FdeOntologyLayersPanel input={ontologyLayersInput} />
                <FdeLegacyBoundaryPanel />
                <FdeBackpropPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onBriefChange={setBackpropBrief}
                />
              </>
            ) : null}
            {/* 签收/演进焦点：结果签收席 + 三层 + 旁路 + 回灌（Delta 工位） */}
            {navMode === 'focus' &&
            customer &&
            (planMeta?.focusPhaseId === 'fde7' || planMeta?.focusPhaseId === 'fde8') ? (
              <>
                <FdeSquadRolesPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onSummaryChange={setSquadRolesSummary}
                />
                <FdeEntryThreePanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onBriefChange={setEntryThreeBrief}
                />
                <FdeOntologyLayersPanel input={ontologyLayersInput} />
                <FdeLegacyBoundaryPanel />
                <FdeBackpropPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  onBriefChange={setBackpropBrief}
                />
                <FdeScenarioEvalPanel
                  customerNamespace={String(customer.namespace || customer.name || '').trim()}
                  stepKey={String(planMeta?.focusPhaseId || 'fde7')}
                  stepLabel={planMeta?.focusPhaseTitle || '签收/演进'}
                  onBriefChange={setScenarioEvalBrief}
                />
              </>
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
        const progMode =
          programmabilityForPlanPhase(planMeta?.focusPhaseId) || programmabilityForTab(tab);
        const hasScenarioEval = !String(scenarioEvalBrief || '').includes('未见场景 Eval');
        const deliveryPhases = new Set(['factory', 'fde4', 'fde5', 'fde6', 'fde7', 'fde8']);
        const deliveryTabs = new Set([
          'poc',
          'deploy',
          'canary',
          'accept',
          'evolution',
          'preflight',
        ]);
        const showExecStation =
          Boolean(customer) &&
          (progMode?.id === 'agent_executable' ||
            (progMode?.id === 'hybrid' &&
              (deliveryTabs.has(tab) ||
                deliveryPhases.has(String(planMeta?.focusPhaseId || '')))));
        const workArea = (
          <>
            {showExecStation ? (
              <>
                <FdeEntryThreePanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  onBriefChange={setEntryThreeBrief}
                />
                <FdeScenarioEvalPanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  stepKey={String(planMeta?.focusPhaseId || tab)}
                  stepLabel={planMeta?.focusPhaseTitle || tab}
                  onBriefChange={setScenarioEvalBrief}
                />
                <FdeExecStationPanel
                  mode={progMode}
                  hasEval={hasScenarioEval}
                  onGotoCanary={() => goTab('canary')}
                  onGotoEvolution={() => goTab('evolution')}
                  onGotoAccept={() => goTab('accept')}
                />
              </>
            ) : null}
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
                    llmCreateMeta={
                      specDomainRec?.decision === 'create_new'
                        ? specDomainRec.create_meta || null
                        : null
                    }
                    onBind={handleDomainBind}
                  />
                ) : null}
                <CapabilityBoundary
                  industry={customer?.industry}
                  customerName={customer?.name || null}
                  customerNamespace={customer?.namespace || null}
                  focusDomainId={domain?.id ?? null}
                  specRecommendation={specDomainRec}
                  specRecommendLoading={specDomainRecLoading}
                  onSelect={handleDomainBind}
                />
              </>
            )}
            {tab === 'assess' && (
              <>
                <FdeFieldObsPanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  onBriefChange={setFieldObsBrief}
                />
                <AssessTab
                  domain={domain?.id ?? null}
                  customerDesc={customer?.description || ''}
                  customerName={customer?.name || ''}
                  customerIndustry={customer?.industry || ''}
                  customerNamespace={customer?.namespace || customer?.name || null}
                  sharedAssessFields={specAssessFields}
                  sharedAssessMethod={specUnderstandMethod === 'llm' ? 'llm' : null}
                  onReport={setDiagnosis}
                />
              </>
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
              <>
                <FdeSquadRolesPanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  onSummaryChange={setSquadRolesSummary}
                />
                <FdeOntologyLayersPanel input={ontologyLayersInput} />
                <FdeLegacyBoundaryPanel />
                <FdeBackpropPanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  onBriefChange={setBackpropBrief}
                />
                <AcceptTab
                  canaryResult={canaryResult}
                  diagnosisReport={diagnosis?.reportText || ''}
                  onAdopted={() => setAdopted(true)}
                  domainId={domain?.id}
                  customerName={customer?.name || ''}
                />
              </>
            )}
            {tab === 'evolution' && (
              <>
                <FdeSquadRolesPanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  onSummaryChange={setSquadRolesSummary}
                />
                <FdeBackpropPanel
                  customerNamespace={String(customer?.namespace || customer?.name || '').trim()}
                  onBriefChange={setBackpropBrief}
                />
                <FdeOntologyLayersPanel input={ontologyLayersInput} />
                <FdeLegacyBoundaryPanel />
                <EvolutionTab
                  namespace={customer?.namespace ?? null}
                  domainId={domain?.id}
                  onGotoTab={(t) => goTab(t as TabKey)}
                />
              </>
            )}
            {tab === 'rapid_insight' && (
              <RapidInsightTab onGotoTab={(t) => goTab(t as TabKey)} />
            )}
          </>
        );
        if (navMode === 'focus' && customer) {
          const ns = String(customer.namespace || customer.name || '').trim();
          const relayHealth = formatRelayHealth({
            squadSummary: squadRolesSummary,
            lensesSummary: reviewLensesSummary,
            passWhen: planMeta?.focusPassWhen,
            hasPlanFocus: Boolean(planMeta?.focusPhaseId) && !planMeta?.isHandoff,
            adoptionBrief,
          });
          const relaySoftBreak = relayHealth.includes('断在');
          const atDeliveryEnd =
            tab === 'accept' ||
            tab === 'evolution' ||
            planMeta?.focusPhaseId === 'fde7' ||
            planMeta?.focusPhaseId === 'fde8';
          const adoptionGoLive = formatAdoptionGoLiveGate(adoptionBrief, atDeliveryEnd);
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
                    prev.primaryAction === m.primaryAction &&
                    prev.focusPassWhen === m.focusPassWhen
                  ) {
                    return prev;
                  }
                  return m;
                });
                setHasDeliveryPlan(m.hasPlan);
              }}
            >
              {relaySoftBreak ? (
                <div className="mb-3 rounded border border-amber-800/50 bg-amber-950/25 px-3 py-2 text-[11px] text-amber-100/90 leading-relaxed">
                  {relayHealth}
                  <span className="text-amber-200/60">
                    （软提示，不拦勾选/生成计划；先补拼组认领、四轮或过关/采用实况）
                  </span>
                </div>
              ) : null}
              {agentWithoutEvalWarning(progMode, hasScenarioEval) ? (
                <div className="mb-3 rounded border border-fuchsia-800/50 bg-fuchsia-950/25 px-3 py-2 text-[11px] text-fuchsia-100/90 leading-relaxed">
                  {agentWithoutEvalWarning(progMode, hasScenarioEval)}
                </div>
              ) : null}
              {agentWithoutEntryThreeWarning(
                progMode?.id === 'agent_executable',
                loadEntryThreeDraft(ns),
              ) ? (
                <div className="mb-3 rounded border border-teal-800/50 bg-teal-950/25 px-3 py-2 text-[11px] text-teal-100/90 leading-relaxed">
                  {agentWithoutEntryThreeWarning(
                    progMode?.id === 'agent_executable',
                    loadEntryThreeDraft(ns),
                  )}
                  <span className="text-teal-200/60">
                    （软门：三问有书面答案再交 Agent；不拦勾选）
                  </span>
                </div>
              ) : null}
              {(() => {
                const gap =
                  gapForPlanPhase(planMeta?.focusPhaseId) || gapForTab(tab);
                const w = translationWithoutFieldObsWarn(
                  gap?.id,
                  loadFieldObsDraft(ns),
                );
                if (!w) return null;
                return (
                  <div className="mb-3 rounded border border-lime-800/50 bg-lime-950/25 px-3 py-2 text-[11px] text-lime-100/90 leading-relaxed">
                    {w}
                    <span className="text-lime-200/60">
                      （软门：先写现场观察再空写方案；不拦勾选）
                    </span>
                  </div>
                );
              })()}
              {honestyGate.includes('禁宣称') ? (
                <div className="mb-3 rounded border border-rose-800/50 bg-rose-950/25 px-3 py-2 text-[11px] text-rose-100/90 leading-relaxed">
                  {honestyGate}
                  <span className="text-rose-200/60">
                    （软门：补签收席、Eval、三层、旁路、采用后再谈生产闭环；旁路不替代 CRM/ERP）
                  </span>
                </div>
              ) : null}
              {adoptionGoLive.includes('禁宣称已上线') ? (
                <div className="mb-3 rounded border border-cyan-800/50 bg-cyan-950/25 px-3 py-2 text-[11px] text-cyan-100/90 leading-relaxed">
                  {adoptionGoLive}
                  <span className="text-cyan-200/60">
                    （软门：别人开始依赖才算上线；看⑧使用信号/基线，不拦勾选）
                  </span>
                </div>
              ) : null}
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
