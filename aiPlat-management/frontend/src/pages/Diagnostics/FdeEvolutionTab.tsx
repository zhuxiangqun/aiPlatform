/**
 * EvolutionTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import {
  RefreshCw
} from 'lucide-react';
import {
  backpropHasContent,
  loadBackpropDraft,
  suggestEvolveFromBackprop,
} from './fdeBackprop';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const EvolutionTab: React.FC<{
  readonly namespace: string | null;
  readonly domainId?: string;
  /** 回流深链：回③问题重构 / 回交付计划改范围（不自动改状态） */
  readonly onGotoTab?: (tab: string) => void;
}> = ({ namespace, domainId, onGotoTab }) => {
  const [data, setData] = useState<any>(null);
  const [scores, setScores] = useState<any>(null);
  const [evolveKeys, setEvolveKeys] = useState('model_config.temperature');
  const [evolveValue, setEvolveValue] = useState('0.3');
  const [evolveSummary, setEvolveSummary] = useState('');
  /** Evolve 四元组：优化对象 / 目标 / 验证 / 修改边界（人定，Agent 搜索） */
  const [evolveOptimizeWhat, setEvolveOptimizeWhat] = useState('');
  const [evolveGoal, setEvolveGoal] = useState('');
  const [evolveVerifyHow, setEvolveVerifyHow] = useState('');
  const [evolveChangeBounds, setEvolveChangeBounds] = useState('');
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

  const buildEvolveSummary = () => {
    const tuple = [
      evolveOptimizeWhat.trim() && `优化对象:${evolveOptimizeWhat.trim()}`,
      evolveGoal.trim() && `目标:${evolveGoal.trim()}`,
      evolveVerifyHow.trim() && `验证:${evolveVerifyHow.trim()}`,
      evolveChangeBounds.trim() && `边界:${evolveChangeBounds.trim()}`,
    ]
      .filter(Boolean)
      .join(' | ');
    const note = (evolveSummary || '').trim();
    if (tuple && note) return `${tuple} || ${note}`.slice(0, 500);
    return (tuple || note || 'workbench evolve proposal').slice(0, 500);
  };

  const enqueueEvolve = async () => {
    if (!evolveOptimizeWhat.trim() || !evolveGoal.trim() || !evolveVerifyHow.trim()) {
      toast?.warning?.(
        '请先填 Evolve 四元组中的：优化对象、目标、验证方法（修改边界建议填写）。无 Eval/验证就上自进化等于没刹车。',
      );
      return;
    }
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
          summary: buildEvolveSummary(),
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
      {onGotoTab ? (
        <div className="rounded border border-violet-800/40 bg-violet-950/20 px-3 py-2 space-y-1.5">
          <div className="text-xs font-medium text-violet-100">回流（发现问题 → 人工回跳，不自动改诊断/计划）</div>
          <p className="text-[11px] text-violet-100/75 leading-relaxed">
            指标异常或护航告警时，用下面入口回③重梳问题，或回交付计划改范围/诚实锁；不会代写报告正文。
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onGotoTab('assess')}
            >
              回③问题重构
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onGotoTab('plan')}
            >
              回交付计划改范围
            </Button>
          </div>
        </div>
      ) : null}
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
          <p className="text-[11px] text-amber-200/85 leading-relaxed">
            人只定四元组（优化对象 / 目标 / 验证 / 修改边界）；配置搜索与提案由门禁后入队。无验证方法禁止入队。
            可从本客户「现场回灌」预填（不代提交）。
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={!namespace || !backpropHasContent(loadBackpropDraft(String(namespace || '')))}
              onClick={() => {
                const sug = suggestEvolveFromBackprop(
                  loadBackpropDraft(String(namespace || '').trim()),
                );
                if (!sug) {
                  toast?.error?.('未见现场回灌草稿，请先在签收/演进旁填写回灌卡');
                  return;
                }
                setEvolveOptimizeWhat(sug.optimizeWhat);
                setEvolveGoal(sug.goal);
                setEvolveVerifyHow(sug.verifyHow);
                setEvolveChangeBounds(sug.changeBounds);
                toast?.success?.('已从现场回灌预填四元组（请人审后再入队）');
              }}
            >
              从现场回灌预填
            </Button>
          </div>
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="① 优化对象（必填）例：库存分配 Prompt+Model"
            value={evolveOptimizeWhat}
            onChange={(e) => setEvolveOptimizeWhat(e.target.value)}
          />
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="② 目标（必填）例：降低 Compute Cost，用例不回归"
            value={evolveGoal}
            onChange={(e) => setEvolveGoal(e.target.value)}
          />
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="③ 验证方法（必填）例：10 个代表用例全过；对照场景 Eval"
            value={evolveVerifyHow}
            onChange={(e) => setEvolveVerifyHow(e.target.value)}
          />
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="④ 修改边界（建议）例：只改 Model/Prompt，最多 5 轮；禁动 Ontology"
            value={evolveChangeBounds}
            onChange={(e) => setEvolveChangeBounds(e.target.value)}
          />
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
            placeholder="附加备注（可选）"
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
