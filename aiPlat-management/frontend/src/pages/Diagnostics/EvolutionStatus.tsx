/**
 * 进化运营面：健康切片 + 人批工作台 + 实验代理（≠ E5 / ≠ 域全集 / ≠ 生产选模）。
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, RefreshCw, Check, X, Undo2, ChevronDown, ChevronRight, Copy } from 'lucide-react';
import ReactEChartsCore from 'echarts-for-react/lib/core';
import * as echarts from 'echarts/core';
import { LineChart } from 'echarts/charts';
import {
  TooltipComponent,
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

import { Badge, Button, Card, CardContent, CardHeader, toast } from '../../components/ui';
import { toastGateError } from '../../components/ui';
import { diagnosticsApi } from '../../services';
import { clearPageData, reportPageData } from '../../lib/pageDataBridge';
import { evolutionStatusGlossaryText } from '../../lib/consultantLayerA';
echarts.use([
  LineChart,
  TooltipComponent,
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
  CanvasRenderer,
]);

type SeriesPoint = {
  ts?: number;
  value?: number | string | null;
  meets?: boolean | null;
  baseline_missing?: boolean;
};

type GoalRow = {
  goal_id?: string;
  domain?: string;
  title?: string;
  description?: string;
  benefit?: string;
  meets?: boolean | null;
  value?: number | string | null;
  baseline_missing?: boolean;
  measured_at?: number;
  threshold?: number;
  reason?: string;
};

type HonestyLocks = {
  e5_claimed?: boolean;
  certified?: boolean;
  production_write?: boolean;
  feeds_production_routing?: boolean;
  claim_eligible?: boolean;
};

type ProposalRow = {
  id: string;
  kind?: string;
  title?: string;
  summary?: string;
  status?: string;
  created_at?: number;
  updated_at?: number;
  goal_id?: string;
  domain_id?: string;
  genome_id?: string;
  experiment_id?: string;
  budget_ref?: string;
  evidence_ref?: string;
  expected_benefit?: string;
  suggested_action?: string;
  rejection_reason?: string;
  age_hours?: number;
  age_seconds?: number;
  approved_at?: number;
  approval_expires_at?: number;
  approval_expired?: boolean;
  honesty_locks?: HonestyLocks;
  decision?: { actor?: string; at?: number; decision?: string; reason?: string };
};

type ExperimentRow = {
  experiment_id?: string;
  proxy?: boolean;
  proposal_id?: string;
  domain_id?: string;
  genome_id?: string;
  hypothesis?: string;
  budget_ref?: string;
  status?: string;
  kind?: string;
  note?: string;
};

type TimelineEvent = {
  ts?: number;
  event?: string;
  proposal_id?: string;
  kind?: string;
  title?: string;
  status?: string;
  reason?: string;
  summary?: string;
};

type BehaviorLessonRow = {
  rule_id?: string;
  id?: string;
  source?: string;
  risk?: string;
  status?: string;
  stage?: string;
  verify_count?: number;
  success_case_count?: number;
  promote_threshold?: number;
  require_review?: boolean;
  promote_draft_preview?: string;
  has_promote_draft?: boolean;
  /** Lauren：arch_guard | eslint | constitution_pytest */
  guard_kind?: string;
  /** 可粘贴进对应守卫文件的草案（人工合入） */
  patch_stub?: string;
  has_guard_stub?: boolean;
  verified_behavior_asset?: boolean;
  expression_proposal_id?: string;
  expression_hg_status?: string;
  hg_ledger_acked?: boolean;
  production_expression?: boolean;
  expression_gate?: string;
  skill_md_auto_write?: boolean;
  honesty_locks?: HonestyLocks;
};

type TabKey = 'health' | 'gate' | 'experiments' | 'behavior';

function fmtTs(ts?: number): string {
  if (!ts) return '—';
  try {
    return new Date(ts * 1000).toLocaleString();
  } catch {
    return String(ts);
  }
}

function fmtAge(hours?: number): string {
  if (hours == null || !Number.isFinite(hours)) return '—';
  if (hours < 1) return `${Math.round((hours || 0) * 60)} 分钟`;
  if (hours < 48) return `${hours.toFixed(1)} 小时`;
  return `${(hours / 24).toFixed(1)} 天`;
}

function statusBadge(st?: string) {
  const s = (st || '').toUpperCase();
  if (s === 'HUMAN_GATE') return <Badge variant="warning">待批</Badge>;
  if (s === 'APPLIED') return <Badge variant="success">已应用</Badge>;
  if (s === 'APPROVED') return <Badge variant="info">已批准</Badge>;
  if (s === 'REJECTED' || s === 'HUMAN_REJECTED') return <Badge variant="error">已拒绝</Badge>;
  if (s === 'SAFETY_REJECTED') return <Badge variant="error">安全拒绝</Badge>;
  if (s === 'ROLLED_BACK') return <Badge variant="default">已回滚</Badge>;
  return <Badge variant="default">{st || '—'}</Badge>;
}

function HonestyChips({ locks }: { locks?: HonestyLocks }) {
  const L = locks || {};
  const items: Array<[string, boolean]> = [
    ['e5', !!L.e5_claimed],
    ['certified', !!L.certified],
    ['prod_write', !!L.production_write],
    ['routing', !!L.feeds_production_routing],
    ['claim', !!L.claim_eligible],
  ];
  return (
    <div className="flex flex-wrap gap-1 mt-1">
      {items.map(([k, on]) => (
        <span
          key={k}
          className={`text-[10px] px-1.5 py-0.5 rounded border ${
            on
              ? 'border-amber-700/60 text-amber-300'
              : 'border-slate-700 text-slate-500'
          }`}
        >
          {k}={on ? 'true' : 'false'}
        </span>
      ))}
    </div>
  );
}

function GoalSeriesChart({
  goalId,
  points,
  proposals,
  threshold,
}: {
  goalId: string;
  points: SeriesPoint[];
  proposals: ProposalRow[];
  threshold?: number;
}) {
  const option = useMemo(() => {
    const xs = points.map((p) => fmtTs(p.ts));
    const ys = points.map((p) => {
      const v = p.value;
      if (v == null || v === '') return null;
      const n = Number(v);
      return Number.isFinite(n) ? n : null;
    });
    void goalId;
    void proposals;
    return {
      backgroundColor: 'transparent',
      grid: { left: 40, right: 12, top: 24, bottom: 28 },
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: xs, axisLabel: { color: '#64748b', fontSize: 10 } },
      yAxis: {
        type: 'value',
        axisLabel: { color: '#64748b', fontSize: 10 },
        splitLine: { lineStyle: { color: '#1e293b' } },
      },
      series: [
        {
          type: 'line',
          data: ys,
          smooth: true,
          showSymbol: points.length < 24,
          lineStyle: { width: 2, color: '#38bdf8' },
          markLine:
            threshold != null
              ? {
                  silent: true,
                  data: [{ yAxis: threshold, name: '达标线' }],
                  lineStyle: { color: '#34d399', type: 'dashed' },
                  label: { color: '#34d399', fontSize: 10 },
                }
              : undefined,
        },
      ],
    };
  }, [goalId, points, proposals, threshold]);

  if (!points.length) {
    return <div className="h-24 flex items-center text-[11px] text-slate-600">暂无历史点（打开本页后开始记）</div>;
  }
  return <ReactEChartsCore echarts={echarts} option={option} style={{ height: 140 }} />;
}

const EvolutionStatus: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any>(null);
  const [busyId, setBusyId] = useState('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [tab, setTab] = useState<TabKey>('gate');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await diagnosticsApi.getEvolutionStatus({ limit: 50 });
      setData(res);
    } catch (e: any) {
      setData(null);
      toastGateError(e, '加载进化运营状态失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const goals = (data?.goals?.goals || data?.goals || []) as GoalRow[];
    const goalList = Array.isArray(goals) ? goals : [];
    const pending = (data?.pending || []) as ProposalRow[];
    const applied = (data?.applied || []) as ProposalRow[];
    reportPageData('/diagnostics/evolution-status', {
      guideGlossary: evolutionStatusGlossaryText(),
      pendingCount: data?.pending_count ?? pending.length,
      appliedCount: applied.length,
      experimentCount: Array.isArray(data?.experiments) ? data.experiments.length : 0,
      oldestPendingAgeHours: data?.oldest_pending_age_hours ?? null,
      goalMetCount: goalList.filter((g) => g?.meets === true).length,
      goalTotal: goalList.length,
      timelineCount: Array.isArray(data?.timeline) ? data.timeline.length : 0,
      seriesGoalCount: Object.keys(data?.series || {}).length,
      e5Claimed: false,
      feedsProductionRouting: false,
    });
    return () => clearPageData('/diagnostics/evolution-status');
  }, [data]);

  const decide = async (id: string, decision: 'approve' | 'reject') => {
    let reason = '';
    if (decision === 'reject') {
      reason = window.prompt('拒绝原因（必填，写入台账）', '') || '';
      if (!reason.trim()) {
        toast.error('拒绝必须填写原因');
        return;
      }
    }
    setBusyId(id);
    try {
      const res = await diagnosticsApi.decideEvolutionProposal(id, {
        decision,
        reason: reason.trim() || undefined,
      });
      if (res?.ok === false) {
        toast.error(String(res?.reason || '操作失败'));
      } else {
        toast.success(decision === 'approve' ? '已批准（有界应用；未改生产选模）' : '已拒绝');
        await load();
      }
    } catch (e: any) {
      toastGateError(e, '决策失败');
    } finally {
      setBusyId('');
    }
  };

  const rollback = async (id: string) => {
    const reason = window.prompt('纠偏原因（将写入台账）', '方向不对') || '';
    if (!reason.trim()) {
      toast.error('请填写回滚原因');
      return;
    }
    setBusyId(id);
    try {
      const res = await diagnosticsApi.rollbackEvolutionProposal(id, { reason: reason.trim() });
      if (res?.ok === false) {
        toast.error(String(res?.reason || '回滚失败'));
      } else {
        toast.success('已回滚（有界撤销；不改生产选模）');
        await load();
      }
    } catch (e: any) {
      toastGateError(e, '回滚失败');
    } finally {
      setBusyId('');
    }
  };

  const goalsRaw = data?.goals?.goals ?? data?.goals ?? [];
  const goals: GoalRow[] = Array.isArray(goalsRaw) ? goalsRaw : [];
  const pending: ProposalRow[] = Array.isArray(data?.pending) ? data.pending : [];
  const applied: ProposalRow[] = Array.isArray(data?.applied) ? data.applied : [];
  const rejected: ProposalRow[] = Array.isArray(data?.rejected) ? data.rejected : [];
  const experiments: ExperimentRow[] = Array.isArray(data?.experiments) ? data.experiments : [];
  const timeline: TimelineEvent[] = Array.isArray(data?.timeline) ? data.timeline : [];
  const behaviorLessons = data?.behavior_lessons || {};
  const behaviorItems: BehaviorLessonRow[] = Array.isArray(behaviorLessons?.items)
    ? behaviorLessons.items
    : [];
  const seriesMap: Record<string, SeriesPoint[]> =
    data?.series && typeof data.series === 'object' ? data.series : {};
  const allProposals: ProposalRow[] = [
    ...pending,
    ...applied,
    ...(Array.isArray(data?.proposals) ? data.proposals : []),
  ];
  const ui = data?.ui || {};
  const locks: HonestyLocks = data?.honesty_locks || {};

  const tabs: Array<{ key: TabKey; label: string; count?: number }> = [
    { key: 'gate', label: ui.gate_label || '人批工作台', count: pending.length },
    { key: 'experiments', label: ui.experiment_label || '实验运营', count: experiments.length },
    {
      key: 'behavior',
      label: ui.behavior_label || '行为资产（EV20）',
      count: Number(behaviorLessons?.count ?? behaviorItems.length) || 0,
    },
    { key: 'health', label: ui.health_label || '健康切片', count: goals.length },
  ];

  return (
    <div className="p-6 space-y-6 max-w-6xl mx-auto">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="flex items-center gap-3">
          <Link to="/diagnostics" className="text-slate-400 hover:text-slate-200">
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div>
            <h1 className="text-xl font-semibold text-slate-100">{ui.title || '进化运营'}</h1>
            <p className="text-sm text-slate-400">
              人批队列 + 实验台账 + 行为资产（EV20）+ 健康切片。切片 ≠ 系统进化域 `D.*` 全集，也不是
              Genome；不宣称 E5 / certified；不改生产选模 / 全局路由。
            </p>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={load} disabled={loading}>
          <RefreshCw className={`w-4 h-4 mr-1 ${loading ? 'animate-spin' : ''}`} />
          刷新
        </Button>
      </div>

      <Card>
        <CardContent className="py-3">
          <div className="text-xs text-slate-400 mb-1">页面诚实锁（附录 O）</div>
          <HonestyChips locks={locks} />
          {data?.oldest_pending_age_hours != null ? (
            <div className="text-xs text-amber-400/90 mt-2">
              最久待批账龄：{fmtAge(Number(data.oldest_pending_age_hours))}
            </div>
          ) : null}
          {data?.freeze?.active ? (
            <div className="text-xs text-rose-300 mt-2">
              冻结窗开启（EV18）：禁止新 production_write；允许 rollback。原因：
              {String(data.freeze.reason || '—')}
            </div>
          ) : (
            <div className="text-xs text-slate-500 mt-2">
              冻结窗：未开启 · OD4 仅 Owner/security_veto 可开闭
              {Array.isArray(data?.freeze_policy?.actors) && data.freeze_policy.actors.length
                ? `（${data.freeze_policy.actors.join(' · ')}）`
                : ''}
              {data?.search_policy?.require_experiment_active
                ? ' · 受管搜索已强制（env）'
                : ' · Facade 默认受管 / harness 套件 opt-in'}
              {data?.core_approval?.core_ready
                ? ` · 文书 core_ready=${String(data.core_approval.record_id || 'yes')}`
                : data?.raci?.core_ready_eligible === false
                  ? ' · RACI 未签字（不得 core_ready）'
                  : ' · 文书 core_ready 未批准'}
              {data?.drills?.latest
                ? ` · 最近演练 ${fmtAge(Number(data.drills.latest_age_days) * 24)}前`
                : ' · 尚无 EV19 演练记录'}
              {data?.production_auth
                ? ` · 生产写授权 active=${data.production_auth.active_count ?? 0}`
                : ''}
              {data?.negatives
                ? ` · N.2 ${data.negatives.passed ?? 0}/${data.negatives.total ?? 0}（套件字段≠徽章）`
                : ''}
              {data?.fitness
                ? ` · EV04 硬约束自检=${data.fitness.self_check?.ok ? 'pass' : 'fail'}（评测桥草稿=${data.fitness.eval_bridge?.status ?? 'n/a'}；生产评测桥接=${String(data.fitness.production_eval_bridged ?? false)}）`
                : ''}
            </div>
          )}
          <div className="flex flex-wrap gap-2 mt-3">
            <Button
              variant="outline"
              size="sm"
              disabled={busyId === 'neg'}
              onClick={async () => {
                setBusyId('neg');
                try {
                  const res = await diagnosticsApi.runEvolutionNegatives();
                  if (res?.ok === false) {
                    toastGateError('负向套件未全过');
                  } else {
                    const badge = data?.core_approval?.core_ready
                      ? `文书已批 ${data.core_approval.record_id || ''}`.trim()
                      : '文书未批';
                    toast.success(
                      `N.2 通过 ${res?.suite?.passed ?? 0}/${res?.suite?.total ?? 0}（套件字段恒 false；${badge}）`,
                    );
                  }
                  await load();
                } catch (e: unknown) {
                  toastGateError(e instanceof Error ? e.message : String(e));
                } finally {
                  setBusyId('');
                }
              }}
            >
              跑负向套件
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={busyId === 'stub'}
              onClick={async () => {
                setBusyId('stub');
                try {
                  const res = await diagnosticsApi.runEvolutionStubHostJourney();
                  if (res?.ok === false) {
                    toastGateError(String(res?.error || 'stub_failed'));
                    return;
                  }
                  toast.success(`假宿主旅程 ${res?.status || 'HUMAN_GATE'}（非认证）`);
                  await load();
                } catch (e: unknown) {
                  toastGateError(e instanceof Error ? e.message : String(e));
                } finally {
                  setBusyId('');
                }
              }}
            >
              假宿主旅程
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={busyId === 'drill'}
              onClick={async () => {
                setBusyId('drill');
                try {
                  const res = await diagnosticsApi.runEvolutionDrill({
                    persist_evidence: true,
                  });
                  if (res?.ok === false) {
                    toastGateError(String(res?.error || res?.reason || 'drill_failed'));
                    return;
                  }
                  toast.success(
                    res?.ev19_recorded
                      ? `演练已记录 ${res?.drill_record?.drill_id || ''}`
                      : '演练完成',
                  );
                  await load();
                } catch (e: unknown) {
                  toastGateError(e instanceof Error ? e.message : String(e));
                } finally {
                  setBusyId('');
                }
              }}
            >
              跑回滚演练
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={busyId === 'freeze'}
              onClick={async () => {
                const defaultActor =
                  (Array.isArray(data?.freeze_policy?.actors) && data.freeze_policy.actors[0]) ||
                  'security-oncall';
                const actor = window.prompt(
                  '操作人（须为名册 Owner 或 security_veto）',
                  defaultActor,
                );
                if (actor == null || !String(actor).trim()) return;
                const reason = window.prompt(
                  data?.freeze?.active ? '关闭冻结窗备注（可空）' : '开启冻结窗原因（必填）',
                  data?.freeze?.active ? '' : 'release-window',
                );
                if (!data?.freeze?.active && (reason == null || !String(reason).trim())) return;
                setBusyId('freeze');
                try {
                  const res = await diagnosticsApi.setEvolutionFreeze({
                    active: !Boolean(data?.freeze?.active),
                    actor: String(actor).trim(),
                    reason: String(reason || ''),
                    duration_sec: data?.freeze?.active ? 0 : 7 * 86400,
                  });
                  if (res?.ok === false) {
                    toastGateError(String(res?.reason || res?.code || 'freeze_failed'));
                    return;
                  }
                  toast.success(res?.active ? '冻结窗已开启' : '冻结窗已关闭');
                  await load();
                } catch (e: unknown) {
                  toastGateError(e instanceof Error ? e.message : String(e));
                } finally {
                  setBusyId('');
                }
              }}
            >
              {data?.freeze?.active ? '关闭冻结窗' : '开启冻结窗'}
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-2">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`text-sm px-3 py-1.5 rounded-md ${
              tab === t.key
                ? 'bg-slate-800 text-slate-100'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            {t.label}
            {t.count != null ? (
              <span className="ml-1 text-slate-500">({t.count})</span>
            ) : null}
          </button>
        ))}
      </div>

      {tab === 'gate' ? (
        <>
          <section className="space-y-3">
            <h2 className="text-sm font-medium text-slate-300">
              待批 HUMAN_GATE（{pending.length}）
            </h2>
            <p className="text-xs text-slate-500">
              任何生产表达须经人批；拒绝必须写原因。批准仅为有界应用，不等于 production_write。
            </p>
            <div className="space-y-2">
              {pending.length === 0 && (
                <div className="text-sm text-slate-400">{loading ? '加载中…' : '无待批提案'}</div>
              )}
              {pending.map((p) => (
                <Card key={p.id}>
                  <CardContent className="py-3 flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        {statusBadge(p.status)}
                        <span className="text-slate-200 text-sm">{p.title || p.id}</span>
                        <span className="text-xs text-slate-500">{p.kind}</span>
                        <Badge variant="default">账龄 {fmtAge(p.age_hours)}</Badge>
                      </div>
                      <div className="text-xs text-slate-400 mt-1">{p.summary || '—'}</div>
                      {p.expected_benefit ? (
                        <div className="text-xs text-emerald-400/80 mt-1">
                          预期好处：{p.expected_benefit}
                        </div>
                      ) : null}
                      {p.suggested_action ? (
                        <div className="text-xs text-slate-500 mt-1">建议：{p.suggested_action}</div>
                      ) : null}
                      <div className="text-xs text-slate-500 mt-1 space-y-0.5">
                        <div>
                          {fmtTs(p.created_at)} · goal={p.goal_id || '—'} · domain=
                          {p.domain_id || '—'}
                        </div>
                        {(p.genome_id || p.evidence_ref || p.budget_ref) && (
                          <div className="font-mono text-[11px] text-slate-600 break-all">
                            genome={p.genome_id || '—'} · evidence={p.evidence_ref || '—'} ·
                            budget={p.budget_ref || '—'}
                          </div>
                        )}
                      </div>
                      <HonestyChips locks={p.honesty_locks} />
                    </div>
                    <div className="flex gap-2 shrink-0">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busyId === p.id}
                        onClick={() => decide(p.id, 'approve')}
                      >
                        <Check className="w-3 h-3 mr-1" />
                        批准
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busyId === p.id}
                        onClick={() => decide(p.id, 'reject')}
                      >
                        <X className="w-3 h-3 mr-1" />
                        拒绝
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>

          <section className="space-y-3">
            <h2 className="text-sm font-medium text-slate-300">
              已应用（可回滚 · {applied.length}）
            </h2>
            <div className="space-y-2">
              {applied.length === 0 && <div className="text-sm text-slate-400">无已应用提案</div>}
              {applied.map((p) => (
                <Card key={p.id}>
                  <CardContent className="py-3 flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        {statusBadge(p.status)}
                        <span className="text-slate-200 text-sm">{p.title || p.id}</span>
                        <span className="text-xs text-slate-500">{p.kind}</span>
                      </div>
                      <div className="text-xs text-slate-400 mt-1">{p.summary || '—'}</div>
                      <div className="text-xs text-slate-500 mt-1">
                        {fmtTs(p.updated_at || p.created_at)}
                        {p.approval_expires_at
                          ? ` · 批准时效至 ${fmtTs(p.approval_expires_at)}${
                              p.approval_expired ? '（已过期）' : ''
                            }`
                          : ''}
                      </div>
                      <HonestyChips locks={p.honesty_locks} />
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busyId === p.id}
                      onClick={() => rollback(p.id)}
                    >
                      <Undo2 className="w-3 h-3 mr-1" />
                      回滚
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>

          {rejected.length > 0 ? (
            <section className="space-y-3">
              <h2 className="text-sm font-medium text-slate-300">
                已拒绝（近页 · {rejected.length}）
              </h2>
              <div className="space-y-2">
                {rejected.slice(0, 10).map((p) => (
                  <Card key={p.id}>
                    <CardContent className="py-3">
                      <div className="flex items-center gap-2 flex-wrap">
                        {statusBadge(p.status)}
                        <span className="text-slate-200 text-sm">{p.title || p.id}</span>
                      </div>
                      <div className="text-xs text-amber-400/90 mt-1">
                        原因：{p.rejection_reason || p.decision?.reason || '—'}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </section>
          ) : null}

          <section className="space-y-3">
            <h2 className="text-sm font-medium text-slate-300">时间线</h2>
            <Card>
              <CardContent className="py-3 space-y-2 max-h-72 overflow-y-auto">
                {timeline.length === 0 && (
                  <div className="text-sm text-slate-400">{loading ? '加载中…' : '暂无事件'}</div>
                )}
                {timeline.map((ev, i) => (
                  <div
                    key={`${ev.proposal_id}-${ev.event}-${ev.ts}-${i}`}
                    className="flex gap-3 text-sm border-b border-slate-800/60 pb-2 last:border-0"
                  >
                    <div className="w-40 shrink-0 text-xs text-slate-500">{fmtTs(ev.ts)}</div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-slate-200">{ev.event || 'event'}</span>
                        {statusBadge(ev.status)}
                        <span className="text-xs text-slate-500">{ev.kind}</span>
                      </div>
                      <div className="text-slate-400 truncate">{ev.title || ev.proposal_id}</div>
                      {(ev.reason || ev.summary) && (
                        <div className="text-xs text-slate-500 truncate">
                          {ev.reason || ev.summary}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </section>
        </>
      ) : null}

      {tab === 'experiments' ? (
        <section className="space-y-3">
          <div className="flex items-start justify-between gap-3 flex-wrap">
            <div>
              <h2 className="text-sm font-medium text-slate-300">实验运营</h2>
              <p className="text-xs text-slate-500 mt-1">
                已持久化实验 + 提案派生代理。创建实验不会开搜、不会写生产；e5_claimed 恒 false。
                {data?.experiment_stored_count != null
                  ? ` 当前 stored=${data.experiment_stored_count} / proxy=${data.experiment_proxy_count ?? 0}。`
                  : ''}
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              disabled={loading}
              onClick={async () => {
                const genome_id =
                  window.prompt('genome_id（必填）', 'routing.weights.v1') || '';
                if (!genome_id.trim()) return;
                const hypothesis =
                  window.prompt('hypothesis（必填）', 'Holdout 指标改善且不破硬约束') || '';
                if (!hypothesis.trim()) return;
                const budget_ref =
                  window.prompt('budget_ref（必填）', 'budget.evo.exec.monthly') || '';
                if (!budget_ref.trim()) return;
                try {
                  const res = await diagnosticsApi.createEvolutionExperiment({
                    domain_id: 'D.exec',
                    genome_id: genome_id.trim(),
                    hypothesis: hypothesis.trim(),
                    budget_ref: budget_ref.trim(),
                    evaluation_profile: 'routing_replay_v1',
                    production_write_intent: false,
                    e5_claimed: false,
                  });
                  if (res?.ok === false) {
                    toast.error(String(res?.reason || '创建失败'));
                  } else {
                    toast.success(`已创建实验 ${res?.experiment?.experiment_id || ''}`);
                    await load();
                  }
                } catch (e: any) {
                  toastGateError(e, '创建实验失败');
                }
              }}
            >
              新建实验
            </Button>
          </div>
          <div className="space-y-2">
            {experiments.length === 0 && (
              <div className="text-sm text-slate-400">
                {loading ? '加载中…' : '暂无实验（可新建，或由试点提案生成代理行）'}
              </div>
            )}
            {experiments.map((ex) => (
              <Card key={`${ex.experiment_id}-${ex.proposal_id}`}>
                <CardContent className="py-3 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    {statusBadge(ex.status)}
                    <span className="text-slate-200 text-sm font-mono">
                      {ex.experiment_id}
                    </span>
                    {ex.proxy ? (
                      <Badge variant="default">proxy</Badge>
                    ) : (
                      <Badge variant="success">stored</Badge>
                    )}
                    <span className="text-xs text-slate-500">{ex.kind}</span>
                  </div>
                  <div className="text-xs text-slate-400">{ex.hypothesis || '—'}</div>
                  <div className="text-[11px] text-slate-600 font-mono break-all">
                    domain={ex.domain_id || '—'} · genome={ex.genome_id || '—'} · budget=
                    {ex.budget_ref || '—'} · proposal={ex.proposal_id || '—'}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      ) : null}

      {tab === 'behavior' ? (
        <section className="space-y-3">
          <div>
            <h2 className="text-sm font-medium text-slate-300">行为资产（EV20）</h2>
            <p className="text-xs text-slate-500 mt-1">
              登记 → 双 case 验证 → 可粘贴守卫草案（arch_guard / eslint /
              constitution_pytest）。已验证 ≠ 生产表达；禁止只写进 SKILL.md；人工粘贴合入守卫；生产仍须
              HUMAN_GATE。不宣称 E5 / certified。
            </p>
            <div className="text-xs text-slate-500 mt-2 flex flex-wrap gap-3">
              <span>共 {Number(behaviorLessons?.count ?? 0)}</span>
              <span>已验证资产 {Number(behaviorLessons?.verified_asset_count ?? 0)}</span>
              <span>草案 {Number(behaviorLessons?.draft_only_count ?? 0)}</span>
              <span>
                skill_md_auto_write=
                {String(behaviorLessons?.skill_md_auto_write ?? false)}
              </span>
              <span>
                production_expression=
                {String(behaviorLessons?.production_expression_enabled ?? false)}
              </span>
            </div>
            {behaviorLessons?.counts_by_stage &&
            typeof behaviorLessons.counts_by_stage === 'object' ? (
              <div className="text-[11px] text-slate-600 mt-1 font-mono">
                stages:{' '}
                {Object.entries(behaviorLessons.counts_by_stage as Record<string, number>)
                  .map(([k, v]) => `${k}×${v}`)
                  .join(' · ') || '—'}
              </div>
            ) : null}
          </div>
          <div className="space-y-2">
            {behaviorItems.length === 0 && (
              <div className="text-sm text-slate-400">
                {loading ? '加载中…' : '暂无行为教训（experience_feedback 空）'}
              </div>
            )}
            {behaviorItems.map((b) => (
              <Card key={b.id || b.rule_id}>
                <CardContent className="py-3 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    {statusBadge(b.stage || b.status)}
                    <span className="text-slate-200 text-sm font-mono">{b.rule_id || b.id}</span>
                    {b.verified_behavior_asset ? (
                      <Badge variant="success">已验证行为资产</Badge>
                    ) : (
                      <Badge variant="default">候选/沉淀</Badge>
                    )}
                    {b.hg_ledger_acked ? (
                      <Badge variant="success">人批台账已确认</Badge>
                    ) : b.expression_hg_status === 'HUMAN_GATE' ? (
                      <Badge variant="warning">表达待批</Badge>
                    ) : null}
                    {b.require_review ? <Badge variant="warning">待人工确认</Badge> : null}
                    <Badge variant="default">risk={b.risk || 'low'}</Badge>
                  </div>
                  <div className="text-xs text-slate-400">
                    验证 {b.verify_count ?? 0}/{b.promote_threshold ?? 2} · 独立成功 case{' '}
                    {b.success_case_count ?? 0} · source={b.source || '—'}
                  </div>
                  {b.has_guard_stub && b.patch_stub ? (
                    <div className="mt-2 rounded border border-dark-border/60 bg-dark-bg/60 p-2 space-y-1.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <Badge variant="default">guard={b.guard_kind || '—'}</Badge>
                        <span className="text-[11px] text-slate-500">
                          粘贴到对应守卫文件；勿只写进 Markdown
                        </span>
                        <Button
                          size="sm"
                          variant="ghost"
                          icon={<Copy size={12} />}
                          onClick={async () => {
                            try {
                              await navigator.clipboard.writeText(String(b.patch_stub || ''));
                              toast.success(`已复制 ${b.guard_kind || 'stub'}`);
                            } catch {
                              toast.error('复制失败');
                            }
                          }}
                        >
                          复制 stub
                        </Button>
                      </div>
                      <pre className="text-[10px] text-slate-400 whitespace-pre-wrap break-all max-h-40 overflow-auto font-mono">
                        {b.patch_stub}
                      </pre>
                    </div>
                  ) : b.promote_draft_preview ? (
                    <div className="text-xs text-slate-500 mt-1 line-clamp-3">
                      草案预览：{b.promote_draft_preview}
                    </div>
                  ) : null}
                  <div className="text-[11px] text-slate-600">
                    表达：{b.production_expression ? '已表达' : '未写 SKILL/路由'} · 门禁=
                    {b.expression_gate || 'HUMAN_GATE_required'} · skill_md_auto_write=
                    {String(b.skill_md_auto_write ?? false)}
                    {b.expression_proposal_id
                      ? ` · proposal=${b.expression_proposal_id}`
                      : ''}
                  </div>
                  <HonestyChips locks={b.honesty_locks} />
                  {b.verified_behavior_asset &&
                  !b.hg_ledger_acked &&
                  b.expression_hg_status !== 'HUMAN_GATE' ? (
                    <div className="pt-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busyId === `bl-${b.rule_id}`}
                        onClick={async () => {
                          const rid = String(b.rule_id || '');
                          if (!rid) return;
                          setBusyId(`bl-${rid}`);
                          try {
                            const res = await diagnosticsApi.proposeBehaviorLessonExpression({
                              rule_id: rid,
                            });
                            if (res?.ok === false) {
                              toast.error(String(res?.reason || '送人批失败'));
                            } else {
                              toast.success(
                                `已送人批 ${res?.proposal?.id || ''}（不改 SKILL.md）`,
                              );
                              await load();
                            }
                          } catch (e: unknown) {
                            toastGateError(e instanceof Error ? e.message : String(e));
                          } finally {
                            setBusyId('');
                          }
                        }}
                      >
                        送表达人批
                      </Button>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      ) : null}

      {tab === 'health' ? (
        <section className="space-y-3">
          <div>
            <h2 className="text-sm font-medium text-slate-300">健康切片（顾问可见目标）</h2>
            <p className="text-xs text-slate-500 mt-1">
              这是仪表传感器打包，不是系统进化域 `D.*` 全集，也不是 Genome。缺测会标「还缺数据」。
            </p>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {goals.length === 0 && (
              <Card>
                <CardContent className="py-4 text-sm text-slate-400">
                  {loading ? '加载中…' : '暂无目标测量（或缺测）'}
                </CardContent>
              </Card>
            )}
            {goals.map((g) => {
              const gid = g.goal_id || g.title || 'goal';
              const open = !!expanded[gid];
              const related = allProposals.filter((p) => p.goal_id && p.goal_id === g.goal_id);
              const pts = Array.isArray(seriesMap[g.goal_id || ''])
                ? seriesMap[g.goal_id || '']
                : [];
              return (
                <Card key={gid}>
                  <CardHeader className="pb-2">
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        className="flex items-start gap-1 text-left min-w-0"
                        onClick={() => setExpanded((s) => ({ ...s, [gid]: !open }))}
                      >
                        {open ? (
                          <ChevronDown className="w-4 h-4 mt-0.5 text-slate-500 shrink-0" />
                        ) : (
                          <ChevronRight className="w-4 h-4 mt-0.5 text-slate-500 shrink-0" />
                        )}
                        <span className="text-sm font-medium text-slate-100 leading-snug">
                          {g.title || g.goal_id || '目标'}
                        </span>
                      </button>
                      {g.meets === true ? (
                        <Badge variant="success">达标</Badge>
                      ) : g.baseline_missing ? (
                        <Badge variant="warning">还缺数据</Badge>
                      ) : (
                        <Badge variant="default">未达标</Badge>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="text-xs text-slate-400 space-y-2">
                    {g.description ? (
                      <p className="text-slate-400 leading-relaxed">{g.description}</p>
                    ) : null}
                    {g.benefit ? (
                      <p className="text-emerald-400/80 leading-relaxed">带来的好处：{g.benefit}</p>
                    ) : null}
                    <div>
                      当前进度：{g.value == null ? '—' : String(g.value)}
                      {g.threshold != null ? `（达标线 ≥ ${g.threshold}）` : ''}
                    </div>
                    <div>更新：{fmtTs(g.measured_at)}</div>
                    {g.reason ? <div className="text-amber-400/90">{g.reason}</div> : null}
                    <GoalSeriesChart
                      goalId={g.goal_id || ''}
                      points={pts}
                      proposals={related}
                      threshold={typeof g.threshold === 'number' ? g.threshold : undefined}
                    />
                    {open ? (
                      <div className="pt-2 border-t border-slate-800 space-y-2">
                        <div className="text-[11px] text-slate-600 font-mono break-all">
                          机读 id：{g.goal_id || '—'} · domain：{g.domain || '—'}
                        </div>
                        {related.length === 0 ? (
                          <div className="text-slate-500">尚无关联提案</div>
                        ) : (
                          related.slice(0, 6).map((p) => (
                            <div key={p.id} className="rounded-md bg-slate-900/60 px-2 py-1.5">
                              <div className="flex items-center gap-2 flex-wrap">
                                {statusBadge(p.status)}
                                <span className="text-slate-200">{p.title || p.id}</span>
                              </div>
                            </div>
                          ))
                        )}
                      </div>
                    ) : null}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>
      ) : null}
    </div>
  );
};

export default EvolutionStatus;
