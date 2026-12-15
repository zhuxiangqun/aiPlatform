/**
 * FDE 计划驾驶舱：左清单 + 右栏当前步骤。
 * P0 壳；P1 说明卡/完成本步/深链；P2 上报 PlanShellMeta 供小朱跟当前计划步骤。
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, CheckCircle2, ClipboardList, Loader2, RefreshCw } from 'lucide-react';
import { toast } from '../../components/ui';
import type { FdeStepKey } from './fdeSteps';
import { FDE_STEP_DEFS } from './fdeSteps';
import { formatGapBadge, gapForPlanPhase, gapForTab } from './fdeCapabilityGaps';
import {
  formatProgrammabilityBadge,
  programmabilityForPlanPhase,
  programmabilityForTab,
} from './fdeProgrammability';

const API = (path: string) => `/api/platform/apps/fde${path}`;

type PlanStep = {
  id?: string;
  title?: string;
  status?: string;
  ops?: string[];
  auto_check?: string | null;
  pass_when?: string;
};

type PlanPhase = {
  id?: string;
  title?: string;
  fde_tab?: string;
  steps?: PlanStep[];
};

type DeliveryPlan = {
  plan_id?: string;
  summary?: { title?: string };
  phases?: PlanPhase[];
  progress?: { done?: number; total?: number; pct?: number };
};

export type PlanShellPipeline = {
  customer: boolean;
  domain: boolean;
  diagnosis: boolean;
  pocProfile: boolean;
  deployVersion: boolean;
  canaryResult: boolean;
  adopted: boolean;
};

/** 上报给 Dashboard / 小朱：当前计划步骤实况（非整站总览）。 */
export type PlanShellMeta = {
  hasPlan: boolean;
  progressPct: number;
  progressDone: number;
  progressTotal: number;
  /** 右栏对齐的计划阶段（本步；交接卡时=清单下一步，勿报已勾完的旧阶段） */
  focusPhaseId: string | null;
  focusPhaseTitle: string | null;
  focusTab: string | null;
  focusOpenStepTitles: string[];
  /** 计划清单里下一未完成阶段 */
  nextPhaseId: string | null;
  nextPhaseTitle: string | null;
  nextTab: string | null;
  /** 本 Tab 步骤已齐，说明卡在推「去下一步」 */
  isHandoff: boolean;
  /** 问「四个去向去哪」时的首选（一句实况，供小朱念） */
  primaryAction: string | null;
  /** 当前焦点阶段首个未完成步的过关证据（供小朱念） */
  focusPassWhen: string | null;
};

function metaKey(m: PlanShellMeta): string {
  return [
    m.hasPlan ? 1 : 0,
    m.progressPct,
    m.progressDone,
    m.progressTotal,
    m.focusPhaseId || '',
    m.focusPhaseTitle || '',
    m.focusTab || '',
    m.focusOpenStepTitles.join('|'),
    m.nextPhaseId || '',
    m.nextPhaseTitle || '',
    m.nextTab || '',
    m.isHandoff ? 1 : 0,
    m.primaryAction || '',
    m.focusPassWhen || '',
  ].join('\0');
}

/** 与说明卡同一套 focus：本 Tab 未完成优先；本 Tab 都齐则指向清单 next（交接）。 */
function resolveFocusPhase(
  phases: PlanPhase[],
  tab: FdeStepKey,
  next: PlanPhase | null,
): { focus: PlanPhase | null; tabDone: boolean } {
  const onTab = phases.filter((ph) => (ph.fde_tab || 'plan') === tab);
  const activeOnTab = onTab.find((ph) => phaseActive(ph));
  const tabDone = onTab.length > 0 && onTab.every((ph) => phaseDone(ph));
  if (activeOnTab) return { focus: activeOnTab, tabDone };
  if (tabDone && next) return { focus: next, tabDone };
  return { focus: onTab[0] || null, tabDone };
}

/** @internal 单测 / 小朱 planPrimaryAction */
export function buildPrimaryAction(opts: {
  hasPlan: boolean;
  isHandoff: boolean;
  focus: PlanPhase | null;
  next: PlanPhase | null;
  openTitles: string[];
}): string | null {
  if (!opts.hasPlan) {
    return '首选：打开「交付计划」生成计划。业务说明书/问题重构这轮先别去。';
  }
  const nextTitle = opts.next?.title || opts.next?.id || '';
  const nextDest = nextStepDestination(opts.next);
  if (opts.isHandoff && nextTitle) {
    // domain_new 与 ②选业务域同页签；交接勿写成「去选业务域」
    if (opts.next?.id === 'domain_new') {
      return (
        `首选：点「去下一步」或顶栏继续，进入${nextDest}。` +
        '本页建域/说明书深链先别点；打开交付计划只是回看。'
      );
    }
    return (
      `首选：点「去下一步」或顶栏继续，进入${nextDest || `「${nextTitle}」`}。` +
      '打开交付计划只是回看明细；业务说明书仅补本体时用；问题重构仅当清单下一步已是③时才去。'
    );
  }
  if (opts.openTitles.length) {
    const t = opts.focus?.title || opts.focus?.id || '当前阶段';
    return `首选：留在本步「${t}」做完未完成子步（${opts.openTitles.join('、')}）。不要跳去问题重构或说明书，除非本步说明里写了深链。`;
  }
  if (nextTitle) {
    return `首选：按清单进入${nextDest || `「${nextTitle}」`}。`;
  }
  return '计划清单已齐；可核对接送或看运营监控。';
}

/** 目的一句话；更细的「怎么做」来自 step.ops。 */
const PHASE_PURPOSE: Record<string, string> = {
  gate0: '进场前锁定部署/性能/合规/范围：在①客户工作区内嵌清单勾选；诚实锁去交付计划页改。',
  fde1: '选定当前客户 Profile，后续计划与域都跟这个客户走。',
  domain_new:
    '插段（不是②）：没有可复用域时才新建。优先用工作区内嵌向导绑已有/按计划草稿建空白域；Vault/画类进阶旁路。Vault≠计划 SRS。',
  fde2: '把平台业务知识域绑到当前客户（≠应用工厂项目）。绑好后新建域插段可跳过。',
  fde3: '跑现场诊断，把表层需求变成深层问题与方案报告。',
  factory: '并行：在应用工厂推进指定应用（可与③④并行）。',
  fde4: 'POC/黄金路径演示，确认价值方向。',
  fde5: '按部署模式打平台离线包并记录版本。',
  fde6: '灰度与质量门通过后才能签收。',
  fde7: '对照签收清单完成客户签收与移交。',
  fde8: '上线后运营指标与护航监控。',
};

const AUTO_ACCEPT: Record<string, string> = {
  customer: '已选用客户 Profile',
  domain: '已绑定业务域',
  diagnosis: '已有诊断报告',
  pocProfile: '已写入 POC Profile',
  deployVersion: '已有部署/离线包版本',
  canaryResult: '评测护栏已通过',
  adopted: '客户已签收',
};

function unwrapPlan(payload: any): DeliveryPlan | null {
  const d = payload?.data ?? payload;
  if (!d || d.plan === null) return null;
  if (d.phases || d.plan_id) return d as DeliveryPlan;
  if (d.plan && (d.plan.phases || d.plan.plan_id)) return d.plan as DeliveryPlan;
  return null;
}

function phaseDone(ph: PlanPhase): boolean {
  const steps = ph.steps || [];
  if (!steps.length) return false;
  if (steps.every((s) => s.status === 'skipped')) return true;
  return steps.every((s) => s.status === 'done' || s.status === 'skipped');
}

function phaseActive(ph: PlanPhase): boolean {
  const steps = ph.steps || [];
  if (!steps.length) return false;
  if (steps.every((s) => s.status === 'skipped')) return false;
  return steps.some((s) => s.status !== 'done' && s.status !== 'skipped');
}

function tabLabel(tab: string | undefined): string {
  if (!tab) return '';
  const hit = FDE_STEP_DEFS.find((s) => s.key === tab);
  return hit?.plain || tab;
}

/**
 * 计划下一步去向文案。domain_new 与 ②选业务域同页签，禁止写成「去选业务域」误导。
 * @internal 单测
 */
export function nextStepDestination(phase: PlanPhase | null | undefined): string {
  if (!phase) return '';
  const title = String(phase.title || phase.id || '').trim();
  if (!title) return '';
  if (phase.id === 'domain_new') {
    return `「${title}」说明与建域入口`;
  }
  const tab = tabLabel(phase.fde_tab);
  if (tab && tab !== title && !title.includes(tab)) {
    return `「${title}」（页签「${tab}」）`;
  }
  return `「${title}」`;
}

type Props = {
  readonly customerNamespace: string;
  readonly customerName?: string;
  readonly domainId?: string | null;
  readonly activeTab: FdeStepKey;
  readonly onGotoTab: (tab: FdeStepKey) => void;
  readonly pipeline: PlanShellPipeline;
  readonly children: React.ReactNode;
  /** 有无计划（兼容旧用法） */
  readonly onPlanLoaded?: (hasPlan: boolean) => void;
  /** 当前计划步骤实况 → 小朱 / 顶栏 */
  readonly onPlanMeta?: (meta: PlanShellMeta) => void;
};

function emptyMeta(): PlanShellMeta {
  return {
    hasPlan: false,
    progressPct: 0,
    progressDone: 0,
    progressTotal: 0,
    focusPhaseId: null,
    focusPhaseTitle: null,
    focusTab: null,
    focusOpenStepTitles: [],
    nextPhaseId: null,
    nextPhaseTitle: null,
    nextTab: null,
    isHandoff: false,
    primaryAction: null,
    focusPassWhen: null,
  };
}

/** 焦点阶段首个未完成步的过关句（≤120，供 pageData / 小朱）。 */
function firstOpenPassWhen(focus: PlanPhase | null, isHandoff: boolean): string | null {
  if (!focus || isHandoff) return null;
  const open = (focus.steps || []).find(
    (s) => s.status !== 'done' && s.status !== 'skipped',
  );
  const pw = String(open?.pass_when || '').trim();
  return pw ? pw.slice(0, 120) : null;
}

const FdePlanShell: React.FC<Props> = ({
  customerNamespace,
  customerName,
  domainId,
  activeTab,
  onGotoTab,
  pipeline,
  children,
  onPlanLoaded,
  onPlanMeta,
}) => {
  const ns = customerNamespace.trim();
  const [plan, setPlan] = useState<DeliveryPlan | null>(null);
  const [loading, setLoading] = useState(false);
  /** 默认折叠：交接卡展开；本步工作时收起，把视口留给工作区（防「仍偏挤」） */
  const [briefOpen, setBriefOpen] = useState(false);

  // 父组件常传内联回调；用 ref 避免 emitMeta 变身份 → effect 死循环抖屏
  const onPlanMetaRef = useRef(onPlanMeta);
  const onPlanLoadedRef = useRef(onPlanLoaded);
  onPlanMetaRef.current = onPlanMeta;
  onPlanLoadedRef.current = onPlanLoaded;
  const lastMetaKeyRef = useRef('');
  const activeTabRef = useRef(activeTab);
  activeTabRef.current = activeTab;
  const pipelineRef = useRef(pipeline);
  pipelineRef.current = pipeline;
  const loadGenRef = useRef(0);
  const loadAbortRef = useRef<AbortController | null>(null);
  /** 与下方 pipeline 静默重算配对；GET 后清空以强制再 sync */
  const pipelineSyncKeyRef = useRef('');

  const emitMeta = useCallback((p: DeliveryPlan | null, tab: FdeStepKey) => {
    let meta: PlanShellMeta;
    if (!p?.phases?.length) {
      meta = {
        ...emptyMeta(),
        primaryAction: buildPrimaryAction({
          hasPlan: false,
          isHandoff: false,
          focus: null,
          next: null,
          openTitles: [],
        }),
      };
    } else {
      const next = p.phases.find((ph) => phaseActive(ph)) || null;
      const { focus, tabDone } = resolveFocusPhase(p.phases || [], tab, next);
      const isHandoff = Boolean(focus && next && tabDone && focus.id === next.id);
      const openTitles = isHandoff
        ? []
        : (focus?.steps || [])
            .filter((s) => s.status !== 'done' && s.status !== 'skipped')
            .map((s) => String(s.title || s.id || ''))
            .filter(Boolean)
            .slice(0, 6);
      meta = {
        hasPlan: true,
        progressPct: p.progress?.pct ?? 0,
        progressDone: p.progress?.done ?? 0,
        progressTotal: p.progress?.total ?? 0,
        focusPhaseId: focus?.id || null,
        focusPhaseTitle: focus?.title || null,
        focusTab: focus?.fde_tab || tab,
        focusOpenStepTitles: openTitles,
        nextPhaseId: next?.id || null,
        nextPhaseTitle: next?.title || null,
        nextTab: next?.fde_tab || null,
        isHandoff,
        primaryAction: buildPrimaryAction({
          hasPlan: true,
          isHandoff,
          focus,
          next,
          openTitles,
        }),
        focusPassWhen: firstOpenPassWhen(focus, isHandoff),
      };
    }
    const key = metaKey(meta);
    if (key === lastMetaKeyRef.current) return;
    lastMetaKeyRef.current = key;
    onPlanLoadedRef.current?.(meta.hasPlan);
    onPlanMetaRef.current?.(meta);
  }, []);

  const loadPlan = useCallback(async () => {
    if (!ns) {
      loadAbortRef.current?.abort();
      setPlan(null);
      emitMeta(null, activeTabRef.current);
      return null as DeliveryPlan | null;
    }
    // 取消上一次；防止 effect/HMR/旧环并发打爆 platform
    loadAbortRef.current?.abort();
    const ac = new AbortController();
    loadAbortRef.current = ac;
    const gen = ++loadGenRef.current;
    setLoading(true);
    try {
      const r = await fetch(API(`/delivery-plan?customer_namespace=${encodeURIComponent(ns)}`), {
        signal: ac.signal,
      });
      if (gen !== loadGenRef.current) return null;
      const j = await r.json();
      if (gen !== loadGenRef.current) return null;
      const p = unwrapPlan(j);
      // 强制下一拍用当前 pipeline 重算（GET 不带 snapshot，可能是旧的「域已绑」落盘态）
      pipelineSyncKeyRef.current = '';
      setPlan(p);
      emitMeta(p, activeTabRef.current);
      return p;
    } catch (e: any) {
      if (e?.name === 'AbortError') return null;
      if (gen !== loadGenRef.current) return null;
      setPlan(null);
      emitMeta(null, activeTabRef.current);
      return null;
    } finally {
      if (gen === loadGenRef.current) setLoading(false);
    }
  }, [ns, emitMeta]);

  useEffect(() => {
    void loadPlan();
    return () => {
      loadAbortRef.current?.abort();
    };
  }, [loadPlan]);

  const refreshProgress = useCallback(async (opts?: { silent?: boolean }) => {
    if (!ns) return;
    if (!opts?.silent) setLoading(true);
    try {
      const r = await fetch(API('/delivery-plan/refresh'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          customer_namespace: ns,
          pipeline_snapshot: pipelineRef.current,
        }),
      });
      const j = await r.json();
      if (!r.ok) {
        if (!opts?.silent) toast?.error?.(j?.detail || `刷新失败 HTTP ${r.status}`);
        return;
      }
      const p = unwrapPlan(j);
      setPlan(p);
      emitMeta(p, activeTabRef.current);
      if (!opts?.silent) toast?.success?.('计划进度已刷新');
    } catch (e: any) {
      if (!opts?.silent) toast?.error?.(`刷新失败: ${(e?.message || String(e)).slice(0, 80)}`);
    } finally {
      if (!opts?.silent) setLoading(false);
    }
  }, [ns, emitMeta]);

  const toggleManual = useCallback(
    async (step: PlanStep, done: boolean) => {
      if (!ns || !step.id || step.auto_check) return;
      try {
        const r = await fetch(API(`/delivery-plan/steps/${encodeURIComponent(step.id)}`), {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            customer_namespace: ns,
            manual_done: done,
            pipeline_snapshot: pipelineRef.current,
          }),
        });
        const j = await r.json();
        if (!r.ok) {
          toast?.error?.(j?.detail || `勾选失败 HTTP ${r.status}`);
          return;
        }
        const p = unwrapPlan(j);
        setPlan(p);
        emitMeta(p, activeTabRef.current);
      } catch (e: any) {
        toast?.error?.(`勾选失败: ${(e?.message || String(e)).slice(0, 80)}`);
      }
    },
    [ns, emitMeta],
  );

  const nextPhase = useMemo(() => {
    if (!plan?.phases?.length) return null;
    return plan.phases.find((ph) => phaseActive(ph)) || null;
  }, [plan]);

  /**
   * 本步说明对齐谁（与 emitMeta 同一 resolveFocusPhase）：
   * - 本 Tab 还有未完成阶段 → 那个阶段
   * - 本 Tab 都齐了但计划还有下一步 → 交接卡（指向 nextPhase，避免仍显示已勾完的 Gate0）
   * - 否则 → 本 Tab 第一段（或 null）
   */
  const focusPhase = useMemo(() => {
    const { focus } = resolveFocusPhase(plan?.phases || [], activeTab, nextPhase);
    return focus;
  }, [plan, activeTab, nextPhase]);

  const tabPhasesDone = useMemo(() => {
    const { tabDone } = resolveFocusPhase(plan?.phases || [], activeTab, nextPhase);
    return tabDone;
  }, [plan, activeTab, nextPhase]);

  const briefingIsHandoff =
    Boolean(focusPhase && nextPhase && tabPhasesDone && focusPhase.id === nextPhase.id);

  // 换步/交接态变化时重置展开：交接默认开，本步默认关（用户仍可手动点标题切换）
  useEffect(() => {
    setBriefOpen(briefingIsHandoff);
  }, [focusPhase?.id, briefingIsHandoff]);

  // 仅 plan / activeTab 变化时同步 meta（emitMeta 身份稳定，不会抖屏）
  useEffect(() => {
    emitMeta(plan, activeTab);
  }, [plan, activeTab, emitMeta]);

  // 用当前 pipeline 静默重算清单（含「解绑」）：避免顶栏「尚未绑定」而清单②仍✓
  // 旧逻辑仅在 domainId 有值时刷新，解绑后 GET 落盘态永远不会把 domain auto_check 打回 pending
  useEffect(() => {
    if (!ns || !plan?.phases?.length) return;
    const snap = pipelineRef.current;
    const key = [
      ns,
      plan.plan_id || '',
      domainId || '',
      Number(!!snap.customer),
      Number(!!snap.domain),
      Number(!!snap.diagnosis),
      Number(!!snap.pocProfile),
      Number(!!snap.deployVersion),
      Number(!!snap.canaryResult),
      Number(!!snap.adopted),
    ].join('|');
    if (pipelineSyncKeyRef.current === key) return;
    pipelineSyncKeyRef.current = key;
    void refreshProgress({ silent: true });
  }, [
    ns,
    domainId,
    plan?.plan_id,
    plan?.phases?.length,
    pipeline.customer,
    pipeline.domain,
    pipeline.diagnosis,
    pipeline.pocProfile,
    pipeline.deployVersion,
    pipeline.canaryResult,
    pipeline.adopted,
    refreshProgress,
  ]);

  const openSteps = useMemo(() => {
    if (!focusPhase || briefingIsHandoff) return [] as PlanStep[];
    return (focusPhase.steps || []).filter(
      (s) => s.status !== 'done' && s.status !== 'skipped',
    );
  }, [focusPhase, briefingIsHandoff]);

  const nextTab = (nextPhase?.fde_tab || 'plan') as FdeStepKey;
  const pct = plan?.progress?.pct ?? 0;
  const done = plan?.progress?.done ?? 0;
  const total = plan?.progress?.total ?? 0;
  const hasPlan = Boolean(plan?.plan_id || plan?.phases?.length);

  const continueLabel = !hasPlan
    ? '去生成交付计划'
    : nextPhase
      ? `继续：${nextPhase.title || tabLabel(nextTab)}`
      : '计划清单已齐 · 看运营监控';

  const onContinue = () => {
    if (!hasPlan) {
      onGotoTab('plan');
      return;
    }
    if (nextPhase?.fde_tab) {
      onGotoTab(nextTab);
      return;
    }
    onGotoTab('evolution');
  };

  const onCompleteStep = async () => {
    await refreshProgress();
    // 刷新后用最新 plan 判断是否可跳下一阶段
    const r = await fetch(API(`/delivery-plan?customer_namespace=${encodeURIComponent(ns)}`));
    const j = await r.json();
    const p = unwrapPlan(j);
    setPlan(p);
    emitMeta(p, activeTab);
    const still = (p?.phases || []).find((ph) => ph.id === focusPhase?.id);
    if (still && phaseActive(still)) {
      toast?.info?.('本阶段还有未完成步骤：请按说明操作，或勾选手动步后再点「完成本步」');
      return;
    }
    const nxt = (p?.phases || []).find((ph) => phaseActive(ph));
    if (nxt?.fde_tab) {
      onGotoTab(nxt.fde_tab as FdeStepKey);
      toast?.success?.(`已进入：${nxt.title || nxt.fde_tab}`);
    } else {
      toast?.success?.('本阶段已完成');
    }
  };

  const returnQ = `&returnTo=fde&step=${encodeURIComponent(focusPhase?.id || activeTab)}`;
  const domainQ = domainId ? `&domain=${encodeURIComponent(domainId)}` : '';
  // 业务说明书壳只有 factory|domains|editor。
  // 诚实：交付计划 generate 不落规格原文；Vault 弹窗扫的是 Vault md，不会自动带出计划上传文件。
  const planNsQ = ns ? `&ns=${encodeURIComponent(ns)}` : '';
  // 交接卡只推「去下一步」。domain_new 主路径已内嵌 FdeDomainNewPanel；说明书深链降为进阶旁路。
  const deepLinks = briefingIsHandoff
    ? []
    : focusPhase?.id === 'domain_new' && !domainId
      ? [
          {
            href: `/knowledge/business?tab=domains&action=generate${returnQ}`,
            label: '进阶：从 Vault 生成域（≠计划规格）',
          },
          {
            href: `/knowledge/business?tab=domains&action=wiki${returnQ}`,
            label: '进阶：从 Wiki 集合生成域',
          },
          {
            href: `/knowledge/business?tab=domains&action=create&from=plan_draft${planNsQ}${returnQ}`,
            label: '进阶：说明书页建空白域',
          },
        ]
      : activeTab === 'capability' || focusPhase?.id === 'domain_new'
        ? [
            {
              href: `/knowledge/business?tab=domains${domainQ}${returnQ}`,
              label: '业务说明书 · 手动画类/结构图',
            },
            {
              href: `/knowledge/business?tab=factory${domainQ}${returnQ}`,
              label: '从文档生成（写入本域）',
            },
          ]
        : activeTab === 'assess' && domainId
          ? [
              {
                href: `/knowledge/business?tab=domains&domain=${encodeURIComponent(domainId)}${returnQ}`,
                label: '检查本域结构图',
              },
            ]
          : activeTab === 'poc'
            ? [{ href: `/app/factory?returnTo=fde&step=poc`, label: '应用工厂（并行·同页）' }]
            : [];

  return (
    <div className="space-y-3">
      <div className="sticky top-0 z-20 flex flex-wrap items-center gap-x-2.5 gap-y-1.5 px-2.5 py-1.5 rounded-lg border border-emerald-800/40 bg-emerald-950/90 backdrop-blur-sm text-[11px] shadow-sm">
        <span className="text-emerald-100 font-medium text-xs">{customerName || ns}</span>
        {domainId ? (
          <span className="text-gray-500 truncate max-w-[10rem]" title={domainId}>
            业务域 <span className="text-gray-300 font-mono">{domainId}</span>
          </span>
        ) : (
          <span className="text-amber-300/90">未选业务域</span>
        )}
        <span className="text-gray-500">
          {hasPlan
            ? `${pct}%${total ? ` · ${done}/${total}` : ''}`
            : '无计划'}
        </span>
        <button
          type="button"
          onClick={onContinue}
          className="ml-auto px-2.5 py-1 rounded-md bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
        >
          {continueLabel} →
        </button>
        <button
          type="button"
          title="刷新计划进度"
          onClick={() => void refreshProgress()}
          className="p-1 rounded border border-gray-700 text-gray-400 hover:text-gray-200"
        >
          {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-3 items-start">
        <aside className="rounded-lg border border-gray-700/60 bg-gray-900/50 p-3 space-y-2 lg:sticky lg:top-14">
          <div className="flex items-center gap-1.5 text-xs font-medium text-sky-200">
            <ClipboardList className="w-3.5 h-3.5" />
            交付计划清单
          </div>
          {!hasPlan ? (
            <div className="text-[11px] text-gray-500 leading-relaxed space-y-2">
              <p>还没有计划。右侧生成计划后，这里会列出 Gate0→①…⑧。</p>
              <button
                type="button"
                className="text-sky-300 hover:text-sky-200 underline text-[11px]"
                onClick={() => onGotoTab('plan')}
              >
                打开交付计划 →
              </button>
            </div>
          ) : (
            <ul className="space-y-1 max-h-[70vh] overflow-y-auto pr-1">
              {(plan?.phases || []).map((ph) => {
                const donePh = phaseDone(ph);
                const activePh = phaseActive(ph);
                const tab = (ph.fde_tab || 'plan') as FdeStepKey;
                const onThisTab = activeTab === tab;
                return (
                  <li key={ph.id || ph.title}>
                    <button
                      type="button"
                      onClick={() => onGotoTab(tab)}
                      className={`w-full text-left px-2 py-1.5 rounded text-[11px] leading-snug border transition-colors ${
                        activePh
                          ? 'border-blue-500/50 bg-blue-950/40 text-blue-100'
                          : donePh
                            ? 'border-transparent text-green-400/90 hover:bg-gray-800/60'
                            : 'border-transparent text-gray-500 hover:bg-gray-800/60 hover:text-gray-300'
                      } ${onThisTab ? 'ring-1 ring-blue-500/40' : ''}`}
                    >
                      <span className="mr-1">{donePh ? '✓' : activePh ? '→' : '○'}</span>
                      {ph.title || ph.id}
                      {ph.id === 'domain_new' ? (
                        <span className="block text-[10px] text-amber-700/90 mt-0.5 pl-4">
                          插段 · 同②工作区
                        </span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          <button
            type="button"
            className="w-full mt-1 text-[11px] text-gray-500 hover:text-gray-300 text-left px-2"
            onClick={() => onGotoTab('plan')}
          >
            {hasPlan ? '打开交付计划（规格/诚实锁）…' : '去生成计划…'}
          </button>
        </aside>

        <section className="min-w-0 space-y-3">
          {hasPlan && focusPhase && activeTab !== 'plan' ? (
            <div className="rounded-lg border border-sky-800/40 bg-sky-950/20 px-3 py-2.5 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  className="text-xs font-medium text-sky-100 hover:text-white"
                  onClick={() => setBriefOpen((v) => !v)}
                >
                  {briefOpen ? '▼' : '▶'}{' '}
                  {briefingIsHandoff
                    ? `本页已齐 · 下一步：${focusPhase.title || focusPhase.id}`
                    : `本步说明 · ${focusPhase.title || focusPhase.id}`}
                </button>
                <span className="text-[10px] text-amber-200/85">
                  {formatGapBadge(
                    gapForPlanPhase(focusPhase.id) || gapForTab(activeTab),
                  )}
                </span>
                <span className="text-[10px] text-cyan-200/85">
                  {formatProgrammabilityBadge(
                    programmabilityForPlanPhase(focusPhase.id) ||
                      programmabilityForTab(activeTab),
                  )}
                </span>
                {briefingIsHandoff ? (
                  <span className="text-[10px] text-sky-300/90">离开本页继续计划</span>
                ) : phaseDone(focusPhase) ? (
                  <span className="text-[10px] text-green-400 flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" /> 本阶段已勾完
                  </span>
                ) : (
                  <span className="text-[10px] text-amber-300/90">未完成 {openSteps.length} 步</span>
                )}
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => {
                    if (briefingIsHandoff) {
                      onContinue();
                      return;
                    }
                    void onCompleteStep();
                  }}
                  className="ml-auto px-2.5 py-1 rounded-md bg-emerald-700/80 hover:bg-emerald-600 text-white text-[11px] font-semibold disabled:opacity-40"
                >
                  {briefingIsHandoff ? '去下一步' : '完成本步 / 刷新进度'}
                </button>
              </div>

              {briefOpen ? (
                <div className="space-y-2 text-[11px] text-gray-300 leading-relaxed border-t border-sky-900/50 pt-2">
                  <div>
                    <div className="text-gray-500 mb-0.5">目的</div>
                    <p>
                      {briefingIsHandoff
                        ? `本页（${tabLabel(activeTab)}）相关计划步已齐。计划清单下一步是「${focusPhase.title || focusPhase.id}」——点「去下一步」或顶栏继续。${
                            focusPhase.id === 'domain_new' && domainId
                              ? '你已绑定业务域：点顶栏刷新进度可自动跳过「新建域」插段。'
                              : ''
                          }`
                        : PHASE_PURPOSE[String(focusPhase.id || '')] ||
                          FDE_STEP_DEFS.find((s) => s.key === activeTab)?.hint ||
                          '按计划完成本阶段。'}
                    </p>
                  </div>
                  <div>
                    <div className="text-gray-500 mb-0.5">怎么做</div>
                    {briefingIsHandoff ? (
                      <p className="text-sky-200/90">
                        {focusPhase.id === 'domain_new' && domainId
                          ? '已有业务域绑定时，「新建域」插段可跳过：点顶栏刷新图标重算进度，再进问题重构。'
                          : focusPhase.id === 'domain_new'
                            ? `点「去下一步」或顶栏「${continueLabel}」进入${nextStepDestination(
                                focusPhase,
                              )}。本页建域/说明书深链先别点——入口在下一步说明卡。清单「② 选业务域」是再下一步。`
                            : `点「去下一步」或顶栏「${continueLabel}」进入${nextStepDestination(
                                focusPhase,
                              )}。本页「业务说明书」只是补本体旁路，不是这条计划下一步。`}
                      </p>
                    ) : openSteps.length === 0 ? (
                      <p className="text-green-400/90">本阶段步骤已齐，可点「完成本步」跳下一阶段。</p>
                    ) : (
                      <ul className="space-y-2">
                        {focusPhase.id === 'domain_new' && !domainId ? (
                          <li className="rounded border border-amber-800/50 bg-amber-950/30 px-2 py-1.5 text-amber-100/90 space-y-1">
                            <p>
                              优先：用下方工作区内嵌「新建域插段」绑已有域，或按本机计划草稿创建空白域并绑定——
                              <strong className="font-medium">不必离开 FDE</strong>。绑定后点顶栏刷新可跳过本插段。
                            </p>
                            <p>
                              服务端<strong className="font-medium">不落规格原文</strong>（只留哈希/文件名）。
                              创建后可选同页「从文档生成」灌草稿；Vault/Wiki 扫的是知识库，
                              <strong className="font-medium">不会</strong>自动引用你上传的那份规格。
                            </p>
                          </li>
                        ) : null}
                        {focusPhase.id === 'gate0' ? (
                          <li className="rounded border border-violet-800/40 bg-violet-950/25 px-2 py-1.5 text-violet-100/90 space-y-1">
                            <p>
                              Gate0 勾选只在下方工作区「Gate0 进场决策」面板（①）。说明卡与交付计划页均为只读进度，避免三处勾选打架。
                            </p>
                            <ul className="text-gray-400 space-y-0.5">
                              {openSteps.map((st) => (
                                <li key={st.id || st.title}>
                                  ○ {st.title || st.id}
                                  {st.pass_when ? (
                                    <span className="block text-[10px] text-violet-200/75 pl-3">
                                      过关：{st.pass_when}
                                    </span>
                                  ) : null}
                                </li>
                              ))}
                            </ul>
                          </li>
                        ) : (
                          openSteps.map((st) => (
                          <li
                            key={st.id || st.title}
                            className="rounded border border-gray-800/80 bg-gray-950/40 px-2 py-1.5"
                          >
                            <div className="flex items-start gap-2">
                              {!st.auto_check ? (
                                <input
                                  type="checkbox"
                                  className="mt-0.5"
                                  checked={st.status === 'done'}
                                  onChange={(e) => void toggleManual(st, e.target.checked)}
                                  title="手动勾选"
                                />
                              ) : (
                                <span className="text-gray-600 mt-0.5">○</span>
                              )}
                              <div className="min-w-0 flex-1">
                                <div className="text-gray-200">{st.title || st.id}</div>
                                {st.pass_when ? (
                                  <div className="mt-0.5 text-[10px] text-emerald-300/85">
                                    过关：{st.pass_when}
                                  </div>
                                ) : null}
                                {(st.ops || []).length > 0 ? (
                                  <ul className="mt-1 list-disc pl-4 text-gray-500">
                                    {st.ops!.map((op, i) => (
                                      <li key={i}>{op}</li>
                                    ))}
                                  </ul>
                                ) : null}
                                {st.auto_check ? (
                                  <div className="mt-1 text-[10px] text-sky-400/90">
                                    验收：{AUTO_ACCEPT[st.auto_check] || `auto:${st.auto_check}`}
                                    （做完后点「刷新进度」）
                                  </div>
                                ) : (
                                  <div className="mt-1 text-[10px] text-gray-500">
                                    验收：人工勾选左侧框
                                  </div>
                                )}
                              </div>
                            </div>
                          </li>
                          ))
                        )}
                      </ul>
                    )}
                  </div>
                  {deepLinks.length > 0 ? (
                    <div className="space-y-1 pt-1">
                      <div className="flex flex-wrap gap-2">
                        {deepLinks.map((l) => (
                          <a
                            key={l.href}
                            href={l.href}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-gray-700 text-sky-300 hover:text-sky-200 text-[10px]"
                          >
                            <BookOpen className="w-3 h-3" />
                            {l.label}
                          </a>
                        ))}
                      </div>
                      <p className="text-[10px] text-gray-600">
                        {focusPhase?.id === 'domain_new' && !domainId
                          ? '主路径用下方内嵌向导；以上为说明书全页进阶。同页打开，做完点「返回 FDE 工作台」再刷新进度。'
                          : '同页打开业务说明书（不再新开窗口）。做完后点顶栏「返回 FDE 工作台」，再「完成本步 / 刷新进度」。'}
                      </p>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          ) : null}

          <div className="rounded-lg border border-gray-800/80 bg-gray-950/30 p-3 sm:p-4">
            {/* 有计划时说明卡/顶栏已标步骤；仅无计划或缺 focus 时补一行工作区名 */}
            {(!hasPlan || !focusPhase || activeTab === 'plan') && (
              <div className="text-[11px] text-gray-500 mb-2 flex flex-wrap gap-2 items-center">
                <span>
                  工作区
                  <span className="text-gray-300 ml-1">
                    {FDE_STEP_DEFS.find((s) => s.key === activeTab)?.label || activeTab}
                  </span>
                </span>
              </div>
            )}
            {children}
          </div>
        </section>
      </div>
    </div>
  );
};

export default FdePlanShell;
