import { useState, useEffect } from 'react';
import { Shield, CheckCircle, AlertTriangle, Activity, RefreshCw, FileText } from 'lucide-react';
import { apiClient } from '../../services';
import { reportPageData, clearPageData } from '../../lib/pageDataBridge';

interface MechanismStatus {
  status: string;
  detail: string;
}

interface DashboardData {
  overall_health: number;
  health_level: string;
  mechanism_status: Record<string, MechanismStatus>;
  pending_approvals: number;
  mapping_coverage: Array<{ domain_id: string; source_id: string; coverage: number; status: string }>;
  cycle_history: Array<{ cycle_id: string; domain_id: string; overall_health: number; health_level: string }>;
  audit_summary: { total_events_today: number; denied_calls: number };
}

// HarnessEval 落地：评测观测聚合视图（证据树 + 路由 trace + 经验状态）
interface EvalObservabilityData {
  sources: Array<{ kind: string; path: string; present: boolean }>;
  evidence_tree: null | {
    present: boolean;
    verdict?: { score: number; confidence?: string; summary?: string };
    known_gaps?: Array<{ claim?: string; file?: string; line?: number }>;
    cross_check_issues?: number;
  };
  guard_trace: null | {
    present: boolean;
    mode?: string;
    verdict?: string;
    failed_guards?: string[];
    skipped_checks?: Array<{ check?: string; reason_skipped?: string | null }>;
  };
  experiences: {
    count: number;
    by_status: Record<string, number>;
    recent: Array<{ rule_id?: string; status?: string; content?: string }>;
  };
  org_harness?: OrgHarnessData | null;
}

/** Duty-board verdict — never invent success_rate */
interface DutyBoard {
  status?: 'go' | 'watch' | 'block' | 'unavailable' | string;
  label?: string;
  reasons?: string[];
  availability?: { runs?: boolean; gold?: boolean; approvals?: boolean };
  checks?: Record<string, string>;
  thresholds?: Record<string, number>;
  thresholds_source?: string;
  release_habit?: string;
  playbook?: string[];
  playbook_source?: string;
  gold_trend_summary?: {
    n?: number;
    direction?: 'up' | 'down' | 'flat' | 'unavailable' | string;
    first?: { precision?: number | null; recall?: number | null; p0_recall?: number | null; written_at?: string } | null;
    last?: { precision?: number | null; recall?: number | null; p0_recall?: number | null; written_at?: string } | null;
  } | null;
  /** Merge-gate posture — exemptions as visible debt (no silent backdoor) */
  merge_gates?: {
    physical?: {
      status?: string;
      mode?: string;
      block_after?: string;
      days_until_block?: number | null;
      exemptions?: Array<{
        id?: string;
        owner?: string;
        reason?: string;
        expires?: string;
        gates?: string[];
      }>;
    };
    testability?: {
      status?: string;
      mode?: string;
      block_after?: string;
      days_until_block?: number | null;
    };
    active_exemption_count?: number;
    exemptions_visible?: boolean;
    debt_severity?: string;
    exemption_debt?: {
      max_active?: number;
      active_count?: number;
      over_cap?: boolean;
      severity?: string;
      expired?: Array<{ id?: string; owner?: string; expires?: string }>;
      invalid?: Array<{ id?: string; missing?: string[] }>;
      reasons?: string[];
    };
    meta_severity?: string;
    gate_meta?: {
      status?: string;
      severity?: string;
      n_runs?: number;
      n_skips?: number;
      n_appeals?: number;
      block_rate?: number | null;
      exemption_rate?: number | null;
      skip_rate?: number | null;
      appeal_rate?: number | null;
      window_days?: number;
      reasons?: string[];
    };
    health_severity?: string;
    repo_health?: {
      status?: string;
      severity?: string;
      n_snapshots?: number;
      latest?: {
        py_loc?: number;
        god_files?: number;
        multi_base_classes?: number;
        high_fanout_files?: number;
        dep_entries?: number;
        written_at?: string;
      } | null;
      deltas?: {
        loc_growth_pct?: number | null;
        dep_delta?: number | null;
      };
      reasons?: string[];
    };
  } | null;
  /** P0-G §2.4 switch posture — local process; never invent production values */
  p0g_switches?: {
    status?: string;
    severity?: string;
    prodish?: boolean;
    profile?: string;
    rbac_mode?: string;
    harness_change_hard?: boolean;
    drift_fail_open_in_prodish?: boolean;
    approvals_disabled?: boolean;
    reasons?: string[];
    probe_hint?: string;
    switches?: Record<string, string>;
  } | null;
  /** Evidence Envelope summary — block only when allow_release_block */
  envelope?: {
    issue_count?: number;
    allow_block_count?: number;
    block_allowed?: boolean;
    by_status?: Record<string, number>;
    by_confidence?: Record<string, number>;
    primary?: {
      status?: string;
      confidence?: string;
      limitations?: string[];
      next_check?: string;
      evidence?: Array<{ type?: string; ref?: string; snippet?: string }>;
    } | null;
    whys?: string[];
  } | null;
  /** Process proxies (tool success, gold, approval wait). Not business outcomes. */
  scorecard?: {
    measure_scope?: string;
    business_outcomes?: string;
    dims?: Record<string, { score?: number | null; status?: string }>;
    release?: { measure_scope?: string; business_outcomes?: string; status?: string };
  } | null;
  /** Task model-route hold — display only; does not change go/watch/block */
  model_route?: {
    available?: boolean;
    tasks?: number;
    rows?: number;
    by_purpose?: Record<string, {
      tasks?: number;
      success_rate?: number;
      upgrade_rate?: number;
      avg_elapsed_ms?: number | null;
      final_models?: Record<string, number>;
    }>;
  };
}

/** Org harness dark ledger — HITL / approvals + gold P/R / P0 miss */
interface OrgHarnessData {
  ok?: boolean;
  scope?: string;
  data_available?: boolean;
  availability?: { runs?: boolean; gold?: boolean; approvals?: boolean };
  duty_board?: DutyBoard;
  summary?: {
    runs_scanned?: number;
    hitl_wait_sec_total?: number;
    avg_serial_ratio?: number | null;
    serial_ratio?: number | null;
    wall_sec?: number | null;
    approval_count?: number;
    approval_pending?: number;
    avg_approval_latency_sec?: number | null;
    avg_approvals_per_run?: number | null;
    hitl_episode_count?: number;
    open_unresolved?: number;
    gold_precision?: number | null;
    gold_recall?: number | null;
    gold_p0_recall?: number | null;
    p0_miss_rate?: number | null;
    gold_regressing?: boolean;
    gold_novel_count?: number | null;
    gold_avg_comment_count?: number | null;
    gold_elapsed_sec?: number | null;
  };
  recommendations?: Array<{ severity?: string; action?: string; detail?: string }>;
  runs?: Array<{
    run_id?: string;
    serial_ratio?: number | null;
    hitl_wait_sec_total?: number;
    wall_sec?: number | null;
  }>;
  gold_regression?: {
    report_count?: number;
    p0_miss_rate?: number | null;
    regressing?: boolean;
    latest?: {
      precision?: number | null;
      recall?: number | null;
      p0_recall?: number | null;
      novel_count?: number | null;
      avg_comment_count?: number | null;
      elapsed_sec?: number | null;
      written_at?: string;
      profile?: string;
      harness_factors?: Record<string, unknown> | null;
    } | null;
    delta_vs_prev?: {
      precision?: number | null;
      recall?: number | null;
      p0_recall?: number | null;
      avg_comment_count?: number | null;
      elapsed_sec?: number | null;
    } | null;
    harness_factor_delta?: Record<string, { from?: unknown; to?: unknown }>;
    trend?: Array<{
      written_at?: string;
      precision?: number | null;
      recall?: number | null;
      p0_recall?: number | null;
    }>;
    trend_summary?: DutyBoard['gold_trend_summary'];
  };
  notes?: string[];
}

/** Task / intervention KPIs (Agent vs chat) — never invent fake success_rate */
interface AdoptionReport {
  total_agent_calls?: number;
  total_users?: number;
  active_users_7d?: number;
  grill_trigger_rate?: number;
  grill_completion_rate?: number;
  hitl_approval_rate?: number;
  hitl_rejection_rate?: number;
  adoption_trend?: string;
  resistance_hotspots?: Array<{ reason?: string; count?: number } | string>;
  recommendations?: string[];
  computed_at?: string;
  howl_interventions?: number | null;
  howl_by_reason?: Record<string, number>;
  howl_status?: string;
}

const statusIcons: Record<string, string> = { good: '✅', warning: '⚠️', attention: '🟡', unknown: '❓' };
const statusLabels: Record<string, string> = {
  version_management: '版本管理', change_approval: '变更审批', mapping_validation: '映射验证',
  asset_publishing: '资产发布', agent_audit: 'Agent审计', quality_evaluation: '质量评估',
  feedback_loop: '反馈闭环',
};

export default function GovernanceDashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [evalObs, setEvalObs] = useState<EvalObservabilityData | null>(null);
  const [orgHarness, setOrgHarness] = useState<OrgHarnessData | null>(null);
  const [adoption, setAdoption] = useState<AdoptionReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [goldBusy, setGoldBusy] = useState(false);
  const [goldCtaMsg, setGoldCtaMsg] = useState<string | null>(null);
  const [repoHealthBusy, setRepoHealthBusy] = useState(false);
  const [repoHealthCtaMsg, setRepoHealthCtaMsg] = useState<string | null>(null);

  const fetchOrgHarness = async () => {
    const oh = await apiClient.get<OrgHarnessData>('/governance/org-harness?recent_limit=10');
    if (oh?.ok) setOrgHarness(oh);
  };

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get<DashboardData>('/platform/apps/ontology-editor/governance/dashboard');
      setData(res);
    } catch {}
    try {
      const ev = await apiClient.get<EvalObservabilityData>('/governance/eval-observability');
      setEvalObs(ev);
      if (ev?.org_harness?.ok) setOrgHarness(ev.org_harness);
    } catch {}
    try {
      await fetchOrgHarness();
    } catch {}
    try {
      const ad = await apiClient.get<{ status?: string; report?: AdoptionReport }>(
        '/core/diagnostics/adoption-metrics',
      );
      setAdoption(ad?.report || null);
    } catch {
      setAdoption(null);
    }
    setLoading(false);
  };

  /** Release-habit CTA: match-only gold → persist report → refresh duty board. */
  const runGoldMatchOnly = async () => {
    setGoldBusy(true);
    setGoldCtaMsg(null);
    try {
      const res = await apiClient.post<{
        data?: {
          ok?: boolean;
          reason?: string;
          precision?: number | null;
          recall?: number | null;
          p0_recall?: number | null;
          case_count?: number;
          gold_dir?: string;
          report_path?: string;
        };
      }>('/platform/apps/eval/code-review-gold/evaluate', {
        match_only: true,
        persist: true,
        limit: 5,
        record_novel: false,
        profile: 'balanced',
      });
      const d = res?.data ?? (res as { ok?: boolean; reason?: string });
      if (!d?.ok) {
        const reason = (d as { reason?: string })?.reason || 'unknown';
        const gdir = (d as { gold_dir?: string })?.gold_dir;
        setGoldCtaMsg(
          `Gold 失败: ${reason}${gdir ? ` · dir=${gdir}` : ''} · tip: ops_harness_ready_check.sh --install-seeds`,
        );
      } else {
        const row = d as {
          case_count?: number;
          precision?: number | null;
          recall?: number | null;
          p0_recall?: number | null;
        };
        setGoldCtaMsg(
          `match-only ok · cases=${row.case_count ?? '—'} · P=${row.precision ?? '—'} · R=${row.recall ?? '—'} · P0=${row.p0_recall ?? '—'}`,
        );
      }
      try {
        await fetchOrgHarness();
      } catch {
        /* board refresh best-effort */
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      setGoldCtaMsg(`Gold 请求失败: ${msg}`);
    } finally {
      setGoldBusy(false);
    }
  };

  /** Ops CTA: full-tree repo health scan → persist JSONL → leave unavailable / refresh board. */
  const runRepoHealthScan = async () => {
    setRepoHealthBusy(true);
    setRepoHealthCtaMsg(null);
    try {
      const res = await apiClient.post<{
        severity?: string;
        n_snapshots?: number;
        persisted?: string | null;
        scan?: {
          py_loc?: number;
          god_files?: number;
          high_fanout_files?: number;
          dep_entries?: number;
        };
        reasons?: string[];
      }>('/governance/repo-health/scan', { persist: true }, { timeoutMs: 600_000 });
      const sev = res?.severity || 'unavailable';
      const scan = res?.scan || {};
      setRepoHealthCtaMsg(
        `repo_health=${sev} · loc=${scan.py_loc ?? '—'} · god=${scan.god_files ?? '—'} · fanout=${scan.high_fanout_files ?? '—'} · deps=${scan.dep_entries ?? '—'} · n=${res?.n_snapshots ?? '—'}`,
      );
      try {
        await fetchOrgHarness();
      } catch {
        /* board refresh best-effort */
      }
    } catch (e: unknown) {
      const err = e as { status?: number; message?: string };
      const msg = err?.message || (e instanceof Error ? e.message : String(e));
      const tip =
        err?.status === 401 || err?.status === 403
          ? ' · tip: 需有效平台鉴权（X-AIPLAT-API-KEY 对齐 AIPLAT_API_KEY）；未配 key 的本机 dev 应直接放行——请重启 platform 后再试'
          : '';
      setRepoHealthCtaMsg(`Repo health 扫描失败: ${msg}${tip}`);
    } finally {
      setRepoHealthBusy(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  // Must run every render (before any early return) — loading gate used to skip this hook → React #310.
  useEffect(() => {
    if (!data) return;
    const mechanism = Object.fromEntries(
      Object.entries(data.mechanism_status || {}).map(([k, v]) => [k, v.status])
    );
    const attentionCount = Object.values(data.mechanism_status || {}).filter(v => v.status !== 'good').length;
    // what/can/not 不进 pageData：操作看 DOM/UI，定向靠 purpose
    reportPageData('/governance', {
      route: '/governance',
      screen: '治理仪表盘',
      purpose: '治理仪表盘：策略、审批、值班板与合规健康总览',
      overallHealth: data.overall_health,
      healthLevel: data.health_level,
      pendingApprovals: data.pending_approvals,
      todayCalls: data.audit_summary?.total_events_today || 0,
      deniedCalls: data.audit_summary?.denied_calls || 0,
      mechanismsNeedingAttention: attentionCount,
      mechanismStatus: mechanism,
    });
    return () => clearPageData('/governance');
  }, [data]);

  if (loading) return <div style={{ padding: 20, color: '#888', fontFamily: 'monospace' }}>Loading...</div>;
  if (!data) return <div style={{ padding: 20, color: '#f88', fontFamily: 'monospace' }}>Failed to load governance data</div>;

  const hColor =
    data.health_level === 'good' ? '#4a4'
    : data.health_level === 'warning' ? '#aa4'
    : data.health_level === 'unknown' || data.overall_health == null ? '#666'
    : '#a44';

  // Server-authoritative duty board (org-harness already merges adoption/HITL/Howl).
  // Never invent success_rate; missing board → unavailable.
  const duty: DutyBoard = orgHarness?.duty_board || {
    status: 'unavailable',
    label: 'UNAVAILABLE',
    reasons: ['org-harness duty_board unavailable — never invent success_rate'],
    checks: {
      gold: 'unavailable',
      serial: 'unavailable',
      approvals: 'unavailable',
      hitl: 'unavailable',
      howl: 'unavailable',
    },
    release_habit: 'run ops_harness_ready_check.sh + gold match-only before release',
  };
  const dutyColors: Record<string, string> = {
    go: '#4a4', watch: '#aa4', block: '#a44', unavailable: '#666',
  };
  const dutyColor = dutyColors[String(duty.status || 'unavailable')] || '#666';
  const checkOrUnavailable = (key: string) =>
    duty.checks?.[key] || 'unavailable';
  const goldAvail = orgHarness?.availability?.gold === true;
  const runsAvail = orgHarness?.availability?.runs === true;
  const serialVal =
    orgHarness?.summary?.avg_serial_ratio ?? orgHarness?.summary?.serial_ratio ?? null;
  const goldP = orgHarness?.summary?.gold_precision;
  const p0Miss = orgHarness?.summary?.p0_miss_rate;
  const approvalLat = orgHarness?.summary?.avg_approval_latency_sec;

  return (
    <div style={{ padding: 24, fontFamily: 'monospace', fontSize: 13, background: '#0f0f1a', minHeight: '100vh', color: '#d0d0d0' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 20 }}>
        <h2 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
          <Shield size={22} /> 治理仪表盘
        </h2>
        <button onClick={fetchData} style={iconBtnStyle}><RefreshCw size={16} /> 刷新</button>
      </div>

      {/* Health cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 20 }}>
        <Card
          title="治理健康"
          value={data.overall_health == null ? 'unavailable' : `${data.overall_health}/100`}
          color={hColor}
          icon={<Activity size={18} />}
        />
        <Card title="健康等级" value={data.health_level || 'unknown'} color={hColor} icon={<Shield size={18} />} />
        <Card title="待审批" value={String(data.pending_approvals)} color="#aa4" icon={<AlertTriangle size={18} />} />
        <Card title="今日调用" value={String(data.audit_summary?.total_events_today || 0)} color="#4af" icon={<FileText size={18} />} />
      </div>

      {/* Duty board — release habit; never invent success_rate */}
      <div style={{
        marginBottom: 20, padding: '12px 16px', borderRadius: 8,
        border: `1px solid ${dutyColor}`, background: '#141422',
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Shield size={18} color={dutyColor} />
            <span style={{ fontWeight: 700, color: dutyColor, fontSize: 15 }}>
              值班板 {duty.label || 'UNAVAILABLE'}
            </span>
            <span style={{ fontSize: 11, color: '#666' }}>
              gold={checkOrUnavailable('gold')}
              {' · '}serial={checkOrUnavailable('serial')}
              {' · '}approvals={checkOrUnavailable('approvals')}
              {' · '}hitl={checkOrUnavailable('hitl')}
              {' · '}howl={checkOrUnavailable('howl')}
              {' · '}gates={checkOrUnavailable('merge_gates')}
              {' · '}p0g={checkOrUnavailable('p0g_switches')}
              {' · '}env={checkOrUnavailable('envelope')}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span style={{ fontSize: 11, color: '#888' }}>
              {orgHarness?.availability
                ? `avail runs=${orgHarness.availability.runs ? 'y' : 'n'} gold=${orgHarness.availability.gold ? 'y' : 'n'} appr=${orgHarness.availability.approvals ? 'y' : 'n'}`
                : 'avail unknown'}
            </span>
            <button
              type="button"
              onClick={runGoldMatchOnly}
              disabled={goldBusy || repoHealthBusy}
              title="POST /api/platform/apps/eval/code-review-gold/evaluate match_only+persist · 同 ops_harness_ready_check 发布习惯"
              style={{
                ...iconBtnStyle,
                opacity: goldBusy ? 0.6 : 1,
                borderColor: goldAvail ? '#3a5a3a' : '#555',
                color: goldBusy ? '#888' : '#cfc',
              }}
            >
              <CheckCircle size={14} />
              {goldBusy ? 'Gold…' : 'Gold match-only'}
            </button>
            <button
              type="button"
              onClick={runRepoHealthScan}
              disabled={repoHealthBusy || goldBusy}
              title="POST /api/governance/repo-health/scan persist · 同 scripts/scan_repo_health.py / cron repo_health_weekly"
              style={{
                ...iconBtnStyle,
                opacity: repoHealthBusy ? 0.6 : 1,
                borderColor: '#3a4a5a',
                color: repoHealthBusy ? '#888' : '#cdf',
              }}
            >
              <Activity size={14} />
              {repoHealthBusy ? 'Scan…' : 'Repo health scan'}
            </button>
          </div>
        </div>
        {(duty.reasons?.length || 0) > 0 && (
          <div style={{ marginTop: 8, fontSize: 12, color: '#aaa' }}>
            {duty.reasons!.slice(0, 4).map((r, i) => (
              <div key={i}>· {r}</div>
            ))}
          </div>
        )}
        {duty.release_habit && (
          <div style={{ marginTop: 6, fontSize: 11, color: '#666' }}>{duty.release_habit}</div>
        )}
        <div style={{ marginTop: 6, fontSize: 11, color: '#888' }}>
          过程指标
          {duty.scorecard?.dims && Object.keys(duty.scorecard.dims).length > 0
            ? `（${Object.keys(duty.scorecard.dims).join('、')}）`
            : '（工具成功率、黄金集、审批等待、选模升级）'}
          。经营结果：{(() => {
            const raw =
              duty.scorecard?.business_outcomes ||
              duty.scorecard?.release?.business_outcomes ||
              '';
            if (!raw || raw === 'unmeasured' || raw === 'unavailable') return '未测';
            return raw;
          })()}
        </div>
        {(() => {
          const mr = duty.model_route;
          if (!mr?.available || !mr.by_purpose || Object.keys(mr.by_purpose).length === 0) {
            return (
              <div style={{ marginTop: 8, fontSize: 11, color: '#555' }}>
                model routes: no samples yet (task hold logs after agent runs)
              </div>
            );
          }
          return (
            <div style={{ marginTop: 8, fontSize: 11, color: '#aaa' }}>
              <span style={{ color: '#888' }}>
                model routes · {mr.tasks ?? 0} tasks
              </span>
              {Object.entries(mr.by_purpose).slice(0, 6).map(([purpose, row]) => {
                const top = Object.entries(row.final_models || {}).sort((a, b) => b[1] - a[1])[0];
                const ok = row.success_rate != null ? `${Math.round(row.success_rate * 100)}%` : '—';
                const up = row.upgrade_rate != null ? `${Math.round(row.upgrade_rate * 100)}%` : '—';
                return (
                  <div key={purpose}>
                    · {purpose}: ok {ok} · up {up}
                    {top ? ` · ${top[0]}` : ''}
                  </div>
                );
              })}
            </div>
          );
        })()}
        {(() => {
          const ts = duty.gold_trend_summary
            || orgHarness?.gold_regression?.trend_summary
            || null;
          if (!ts || !ts.n) return null;
          const dir = String(ts.direction || 'unavailable');
          const dirColor = dir === 'up' ? '#4a4' : dir === 'down' ? '#a44' : '#888';
          return (
            <div style={{ marginTop: 8, fontSize: 11, color: '#aaa' }}>
              Gold 趋势 n={ts.n} ·{' '}
              <span style={{ color: dirColor, fontWeight: 600 }}>{dir}</span>
              {' · '}P0 {ts.first?.p0_recall ?? '—'}→{ts.last?.p0_recall ?? '—'}
              {' · '}P {ts.first?.precision ?? '—'}→{ts.last?.precision ?? '—'}
            </div>
          );
        })()}
        {(() => {
          const p0g = duty.p0g_switches;
          if (!p0g) return null;
          const sev = String(p0g.severity || 'go');
          const color = sev === 'block' ? '#a44' : sev === 'watch' ? '#aa4' : '#666';
          return (
            <div style={{ marginTop: 8, fontSize: 11, color: '#aaa' }}>
              <span style={{ color, fontWeight: sev !== 'go' ? 600 : 400 }}>
                P0-G switches={sev}
              </span>
              {' · '}profile={p0g.profile || '—'}
              {' · '}rbac={p0g.rbac_mode || '—'}
              {' · '}harness_change_hard={p0g.harness_change_hard ? 'y' : 'n'}
              {' · '}prodish={p0g.prodish ? 'y' : 'n'}
              {p0g.drift_fail_open_in_prodish ? ' · drift_fail_open' : ''}
              {p0g.approvals_disabled ? ' · approvals_disabled' : ''}
              {(p0g.reasons || []).slice(0, 3).map((r, i) => (
                <div key={`p0g-${i}`} style={{ marginLeft: 8, color: sev === 'block' ? '#a66' : '#886' }}>
                  · {r}
                </div>
              ))}
              {p0g.probe_hint ? (
                <div style={{ marginLeft: 8, color: '#666' }}>· probe: {p0g.probe_hint}</div>
              ) : null}
            </div>
          );
        })()}
        {(() => {
          const mg = duty.merge_gates;
          if (!mg) return null;
          const phys = mg.physical || {};
          const tb = mg.testability || {};
          const nEx = mg.active_exemption_count ?? 0;
          const debtSev = String(mg.debt_severity || mg.exemption_debt?.severity || 'go');
          const debt = mg.exemption_debt || {};
          const nExpired = (debt.expired || []).length;
          const nInvalid = (debt.invalid || []).length;
          const exColor =
            debtSev === 'block' ? '#a44' : nEx > 0 || debtSev === 'watch' ? '#aa4' : '#666';
          return (
            <div style={{ marginTop: 8, fontSize: 11, color: '#aaa' }}>
              合入闸门 phys={phys.mode || '—'}
              {phys.block_after ? `→block@${phys.block_after}` : ''}
              {' · '}testability={tb.mode || '—'}
              {tb.block_after ? `→block@${tb.block_after}` : ''}
              {' · '}
              <span style={{ color: exColor, fontWeight: nEx > 0 || debtSev !== 'go' ? 600 : 400 }}>
                debt={debtSev} exemptions={nEx}/{debt.max_active ?? '—'}
                {nExpired > 0 ? ` expired=${nExpired}` : ''}
                {nInvalid > 0 ? ` invalid=${nInvalid}` : ''}
                {debt.over_cap ? ' over_cap' : ''}
              </span>
              {nEx > 0 && (phys.exemptions || []).slice(0, 3).map((ex, i) => (
                <div key={i} style={{ marginLeft: 8, color: '#886' }}>
                  · {ex.id || '?'} owner={ex.owner || '?'} exp={ex.expires || '—'} {ex.reason || ''}
                </div>
              ))}
              {(debt.reasons || []).slice(0, 2).map((r, i) => (
                <div key={`dr-${i}`} style={{ marginLeft: 8, color: debtSev === 'block' ? '#a66' : '#886' }}>
                  · {r}
                </div>
              ))}
              {(() => {
                const gm = mg.gate_meta || {};
                const metaSev = String(mg.meta_severity || gm.severity || 'unavailable');
                if (metaSev === 'unavailable' && !(gm.n_runs || gm.n_skips)) return null;
                const metaColor =
                  metaSev === 'block' ? '#a44' : metaSev === 'watch' ? '#aa4' : '#666';
                const fmt = (v: number | null | undefined) =>
                  v == null || Number.isNaN(v) ? '—' : `${(Number(v) * 100).toFixed(0)}%`;
                return (
                  <div style={{ marginTop: 4 }}>
                    <span style={{ color: metaColor, fontWeight: metaSev !== 'go' ? 600 : 400 }}>
                      gate_meta={metaSev}
                    </span>
                    {' · '}runs={gm.n_runs ?? 0}
                    {' · '}ex={fmt(gm.exemption_rate)}
                    {' · '}skip={fmt(gm.skip_rate)}
                    {' · '}appeal={fmt(gm.appeal_rate)}
                    {' · '}block={fmt(gm.block_rate)}
                    {(gm.reasons || []).slice(0, 2).map((r, i) => (
                      <div key={`gm-${i}`} style={{ marginLeft: 8, color: metaSev === 'block' ? '#a66' : '#886' }}>
                        · {r}
                      </div>
                    ))}
                  </div>
                );
              })()}
              {(() => {
                const rh = mg.repo_health || {};
                const healthSev = String(mg.health_severity || rh.severity || 'unavailable');
                const latest = rh.latest || {};
                // Always show (incl. unavailable) so Repo health scan CTA has context — never invent green.
                const healthColor =
                  healthSev === 'block' ? '#a44'
                    : healthSev === 'watch' ? '#aa4'
                      : healthSev === 'go' ? '#4a4'
                        : '#666';
                const locPct = rh.deltas?.loc_growth_pct;
                return (
                  <div style={{ marginTop: 4 }}>
                    <span style={{ color: healthColor, fontWeight: healthSev !== 'go' ? 600 : 400 }}>
                      repo_health={healthSev}
                    </span>
                    {' · '}loc={latest.py_loc ?? '—'}
                    {' · '}god={latest.god_files ?? '—'}
                    {' · '}fanout={latest.high_fanout_files ?? '—'}
                    {' · '}deps={latest.dep_entries ?? '—'}
                    {locPct != null && !Number.isNaN(Number(locPct))
                      ? ` · Δloc=${Number(locPct).toFixed(1)}%`
                      : ''}
                    {' · '}n={rh.n_snapshots ?? 0}
                    {(rh.reasons || []).slice(0, 2).map((r, i) => (
                      <div key={`rh-${i}`} style={{ marginLeft: 8, color: healthSev === 'block' ? '#a66' : '#886' }}>
                        · {r}
                      </div>
                    ))}
                  </div>
                );
              })()}
            </div>
          );
        })()}
        {(() => {
          const env = duty.envelope;
          const primary = env?.primary;
          if (!env || (!primary && !(env.issue_count))) return null;
          const st = String(primary?.status || '—');
          const cf = String(primary?.confidence || '—');
          const allow = !!env.block_allowed;
          const allowColor = allow ? '#a44' : '#888';
          const lim = (primary?.limitations || []).slice(0, 2);
          return (
            <div style={{ marginTop: 8, fontSize: 11, color: '#aaa' }}>
              证据信封 status={st} · confidence={cf} ·{' '}
              <span style={{ color: allowColor, fontWeight: allow ? 600 : 400 }}>
                allow_block={allow ? 'y' : 'n'}
              </span>
              {env.whys?.[0] ? ` (${env.whys[0]})` : ''}
              {lim.map((l, i) => (
                <div key={i} style={{ marginLeft: 8, color: '#775' }}>· lim: {l}</div>
              ))}
              {primary?.next_check ? (
                <div style={{ marginLeft: 8, color: '#556' }}>→ {primary.next_check}</div>
              ) : null}
            </div>
          );
        })()}
        {(duty.playbook?.length || 0) > 0 && (
          <div style={{ marginTop: 8, fontSize: 12, color: '#9ab' }}>
            <div style={{ fontSize: 10, color: '#666', marginBottom: 4 }}>
              值班员剧本 ({duty.status || 'unavailable'})
            </div>
            {duty.playbook!.slice(0, 4).map((step, i) => (
              <div key={i}>→ {step}</div>
            ))}
          </div>
        )}
        {goldCtaMsg && (
          <div style={{
            marginTop: 8, fontSize: 11, fontFamily: 'monospace',
            color: goldCtaMsg.startsWith('match-only ok') ? '#4a4' : '#aa4',
          }}>
            {goldCtaMsg}
          </div>
        )}
        {repoHealthCtaMsg && (
          <div style={{
            marginTop: 8, fontSize: 11, fontFamily: 'monospace',
            color: repoHealthCtaMsg.startsWith('Repo health 扫描失败')
              ? '#aa4'
              : repoHealthCtaMsg.includes('repo_health=block')
                ? '#a44'
                : repoHealthCtaMsg.includes('repo_health=go')
                  ? '#4a4'
                  : '#aa4',
          }}>
            {repoHealthCtaMsg}
          </div>
        )}
        {duty.thresholds_source && (
          <div style={{ marginTop: 4, fontSize: 10, color: '#555' }}>
            thresholds={duty.thresholds_source}
            {duty.thresholds?.p0_miss_rate_block != null
              ? ` · p0_block=${duty.thresholds.p0_miss_rate_block}`
              : ''}
            {duty.thresholds?.serial_ratio_high != null
              ? ` · serial_high=${duty.thresholds.serial_ratio_high}`
              : ''}
          </div>
        )}
      </div>

      {/* 7 mechanism status */}
      <div style={{ marginBottom: 20 }}>
        <h4 style={{ margin: '0 0 10px', fontSize: 14, color: '#888' }}>7 机制状态</h4>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          {Object.entries(data.mechanism_status || {}).map(([key, val]) => (
            <span key={key} style={{
              padding: '6px 12px', borderRadius: 6, fontSize: 12,
              background: val.status === 'good' ? '#1a2a1a' : val.status === 'warning' ? '#2a2a1a' : '#1a1a2a',
              border: `1px solid ${val.status === 'good' ? '#3a3' : val.status === 'warning' ? '#aa3' : '#333'}`,
            }}>
              {statusIcons[val.status] || '❓'} {statusLabels[key] || key}: {val.detail?.slice(0, 40)}
            </span>
          ))}
        </div>
      </div>

      {/* Mapping coverage + Cycle History */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        {/* Mapping coverage */}
        <div>
          <h4 style={{ margin: '0 0 10px', fontSize: 14, color: '#888' }}>数据→语义映射覆盖率</h4>
          {data.mapping_coverage?.length ? (
            data.mapping_coverage.map((m, i) => (
              <div key={i} style={{ padding: '8px 12px', marginBottom: 6, borderRadius: 4,
                background: m.coverage >= 80 ? '#1a2a1a' : m.coverage >= 50 ? '#2a2a1a' : '#2a1a1a',
                display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                <span>{m.domain_id || m.source_id}</span>
                <span style={{ color: m.coverage >= 80 ? '#4a4' : m.coverage >= 50 ? '#aa4' : '#a44' }}>
                  {m.coverage}% {m.status === 'good' ? '✅' : m.status === 'warning' ? '⚠️' : '🔴'}
                </span>
              </div>
            ))
          ) : <div style={{ color: '#555', fontSize: 12 }}>No data sources configured</div>}
        </div>

        {/* Cycle history */}
        <div>
          <h4 style={{ margin: '0 0 10px', fontSize: 14, color: '#888' }}>治理循环历史</h4>
          {data.cycle_history?.length ? (
            data.cycle_history.map((c, i) => (
              <div key={i} style={{ padding: '6px 10px', marginBottom: 4, borderRadius: 4,
                background: c.overall_health >= 80 ? '#1a2a1a' : c.overall_health >= 60 ? '#2a2a1a' : '#2a1a1a',
                display: 'flex', justifyContent: 'space-between', fontSize: 11 }}>
                <span>{c.domain_id}</span>
                <span style={{ color: c.overall_health >= 80 ? '#4a4' : c.overall_health >= 60 ? '#aa4' : '#a44' }}>
                  {c.overall_health} {c.health_level === 'good' ? '✅' : c.health_level === 'warning' ? '⚠️' : '🔴'}
                </span>
              </div>
            ))
          ) : <div style={{ color: '#555', fontSize: 12 }}>No cycles run yet. Click [运行全量] to start.</div>}
        </div>
      </div>

      {/* Agent task KPIs — success is intervention + adoption, not chat length */}
      <div style={{ marginTop: 24, borderTop: '1px solid #222', paddingTop: 16 }}>
        <h4 style={{ margin: '0 0 10px', fontSize: 14, color: '#888' }}>
          <CheckCircle size={14} style={{ verticalAlign: -2, marginRight: 4 }} />
          任务采纳 / 干预（Agent KPI，非对话时长）
        </h4>
        {!adoption ? (
          <div style={{ color: '#555', fontSize: 12 }}>采纳指标暂不可用（unavailable，不展示假成功率）</div>
        ) : (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 12, marginBottom: 12 }}>
              <Card title="任务成功率" value="unavailable" color="#666" />
              <Card title="Agent 调用" value={String(adoption.total_agent_calls ?? '—')} color="#4af" />
              <Card title="7 日活跃用户" value={String(adoption.active_users_7d ?? '—')} color="#4a4" />
              <Card
                title="HITL 通过率"
                value={
                  adoption.hitl_approval_rate != null
                    ? `${(Number(adoption.hitl_approval_rate) * 100).toFixed(0)}%`
                    : 'unavailable'
                }
                color={adoption.hitl_approval_rate != null ? '#aa4' : '#666'}
              />
              <Card
                title="HITL 驳回率"
                value={
                  adoption.hitl_rejection_rate != null
                    ? `${(Number(adoption.hitl_rejection_rate) * 100).toFixed(0)}%`
                    : 'unavailable'
                }
                color={adoption.hitl_rejection_rate != null ? '#a44' : '#666'}
                icon={<AlertTriangle size={18} />}
              />
            </div>
            <div style={{ fontSize: 11, color: '#555', marginBottom: 8 }}>
              任务成功率未接组织级口径 → 标 unavailable（禁止用对话时长假绿）
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginBottom: 8 }}>
              <Card
                title="澄清触发 / 完成"
                value={
                  adoption.grill_trigger_rate != null || adoption.grill_completion_rate != null
                    ? `${adoption.grill_trigger_rate ?? 'unavailable'} / ${adoption.grill_completion_rate ?? 'unavailable'}`
                    : 'unavailable'
                }
                color="#888"
              />
              <Card title="采纳趋势" value={String(adoption.adoption_trend || 'unavailable')} color="#666" />
              <Card
                title="Howl 干预次数"
                value={
                  adoption.howl_interventions != null
                    ? String(adoption.howl_interventions)
                    : 'unavailable'
                }
                color={adoption.howl_interventions != null ? '#a84' : '#666'}
              />
            </div>
            {adoption.howl_by_reason && Object.keys(adoption.howl_by_reason).length > 0 && (
              <div style={{ fontSize: 11, color: '#666', marginBottom: 8 }}>
                干预原因：{Object.entries(adoption.howl_by_reason).map(([k, v]) => `${k}=${v}`).join(' · ')}
              </div>
            )}
            {adoption.computed_at && (
              <div style={{ fontSize: 11, color: '#555', marginBottom: 8 }}>@ {adoption.computed_at}</div>
            )}
          </>
        )}
      </div>

      {/* Org harness — HITL serial / approval Amdahl dark ledger */}
      <div style={{ marginTop: 24, borderTop: '1px solid #222', paddingTop: 16 }}>
        <h4 style={{ margin: '0 0 10px', fontSize: 14, color: '#888' }}>
          <Activity size={14} style={{ verticalAlign: -2, marginRight: 4 }} />
          组织 Harness（HITL / 审批 / 黄金集 / P0 漏检）
        </h4>
        {!orgHarness?.ok ? (
          <div style={{ color: '#555', fontSize: 12 }}>未获取到组织 harness 指标（无近期 pipeline 运行或审批记录）</div>
        ) : (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 12 }}>
              <Card
                title="串行比 serial_ratio"
                value={serialVal != null ? String(serialVal) : 'unavailable'}
                color={serialVal != null ? '#aa4' : '#666'}
                icon={<Activity size={18} />}
              />
              <Card
                title="HITL 等待(s)"
                value={runsAvail ? String(orgHarness.summary?.hitl_wait_sec_total ?? 0) : 'unavailable'}
                color={runsAvail ? '#4af' : '#666'}
              />
              <Card
                title="审批数 / 待审"
                value={`${orgHarness.summary?.approval_count ?? 0} / ${orgHarness.summary?.approval_pending ?? 0}`}
                color="#a84"
                icon={<AlertTriangle size={18} />}
              />
              <Card
                title="审批均延迟(s)"
                value={approvalLat != null ? String(approvalLat) : 'unavailable'}
                color={approvalLat != null ? '#4a4' : '#666'}
              />
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 12 }}>
              <Card
                title="Gold Precision"
                value={goldP != null ? String(goldP) : 'unavailable'}
                color={
                  !goldAvail || goldP == null
                    ? '#666'
                    : orgHarness.summary?.gold_regressing
                      ? '#a44'
                      : '#4a4'
                }
              />
              <Card
                title="Gold Recall / P0"
                value={
                  goldAvail
                    ? `${orgHarness.summary?.gold_recall ?? '—'} / ${orgHarness.summary?.gold_p0_recall ?? '—'}`
                    : 'unavailable'
                }
                color={goldAvail ? '#4af' : '#666'}
              />
              <Card
                title="P0 漏检率"
                value={p0Miss != null ? String(p0Miss) : 'unavailable'}
                color={
                  p0Miss == null
                    ? '#666'
                    : p0Miss > 0
                      ? '#a44'
                      : '#4a4'
                }
                icon={<AlertTriangle size={18} />}
              />
              <Card
                title="评论数 / 耗时(s)"
                value={
                  goldAvail
                    ? `${orgHarness.summary?.gold_avg_comment_count ?? '—'} / ${orgHarness.summary?.gold_elapsed_sec ?? '—'}`
                    : 'unavailable'
                }
                color="#888"
              />
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 12, marginBottom: 12 }}>
              <Card
                title="Novel / 回归"
                value={
                  goldAvail
                    ? `${orgHarness.summary?.gold_novel_count ?? '—'} / ${orgHarness.summary?.gold_regressing ? '↓' : 'ok'}`
                    : 'unavailable'
                }
                color={
                  !goldAvail
                    ? '#666'
                    : orgHarness.summary?.gold_regressing
                      ? '#a44'
                      : '#888'
                }
              />
              <Card
                title="四指标口径"
                value="P · R · P0miss · comments/time"
                color="#666"
              />
            </div>
            {orgHarness.gold_regression?.delta_vs_prev && (
              <div style={{ fontSize: 11, color: '#666', marginBottom: 8 }}>
                Δ vs 上次：P {orgHarness.gold_regression.delta_vs_prev.precision ?? '—'}
                {' · '}R {orgHarness.gold_regression.delta_vs_prev.recall ?? '—'}
                {' · '}P0 {orgHarness.gold_regression.delta_vs_prev.p0_recall ?? '—'}
                {' · '}comments {orgHarness.gold_regression.delta_vs_prev.avg_comment_count ?? '—'}
                {' · '}time {orgHarness.gold_regression.delta_vs_prev.elapsed_sec ?? '—'}
                {orgHarness.gold_regression.latest?.written_at
                  ? ` · @ ${orgHarness.gold_regression.latest.written_at}`
                  : ''}
              </div>
            )}
            {orgHarness.gold_regression?.harness_factor_delta &&
              Object.keys(orgHarness.gold_regression.harness_factor_delta).length > 0 && (
              <div style={{ marginBottom: 10 }}>
                <div style={{ fontSize: 11, color: '#888', marginBottom: 6 }}>
                  Harness 因子漂移（同 profile 下非 model 变更）
                </div>
                {Object.entries(orgHarness.gold_regression.harness_factor_delta).slice(0, 8).map(([k, v]) => (
                  <div key={k} style={{
                    padding: '4px 10px', marginBottom: 3, borderRadius: 4, background: '#111',
                    fontSize: 11, color: '#aaa',
                  }}>
                    <span style={{ color: '#4af' }}>{k}</span>
                    {': '}
                    {String(v?.from ?? '—')} → {String(v?.to ?? '—')}
                  </div>
                ))}
              </div>
            )}
            {(orgHarness.recommendations?.length || 0) > 0 && (
              <div style={{ marginBottom: 10 }}>
                <div style={{ fontSize: 11, color: '#888', marginBottom: 6 }}>串行链改造建议</div>
                {orgHarness.recommendations!.slice(0, 5).map((rec, i) => (
                  <div key={i} style={{
                    padding: '6px 10px', marginBottom: 4, borderRadius: 4, background: '#111',
                    borderLeft: `3px solid ${rec.severity === 'high' ? '#a44' : rec.severity === 'medium' ? '#aa4' : '#444'}`,
                    fontSize: 11,
                  }}>
                    <span style={{ color: '#aaa' }}>[{rec.action}]</span> {rec.detail}
                  </div>
                ))}
              </div>
            )}
            {(orgHarness.runs?.length || 0) > 0 && (
              <div style={{ marginBottom: 8 }}>
                <div style={{ fontSize: 11, color: '#666', marginBottom: 6 }}>
                  近期 runs（{orgHarness.summary?.runs_scanned ?? orgHarness.runs!.length}）
                </div>
                {orgHarness.runs!.slice(0, 8).map((r, i) => (
                  <div key={i} style={{
                    padding: '6px 10px', marginBottom: 4, borderRadius: 4, background: '#111',
                    display: 'flex', justifyContent: 'space-between', fontSize: 11,
                  }}>
                    <span style={{ color: '#aaa' }}>{r.run_id || '—'}</span>
                    <span>
                      ratio {r.serial_ratio ?? '—'} · wait {r.hitl_wait_sec_total ?? 0}s
                      {r.wall_sec != null ? ` / wall ${r.wall_sec}s` : ''}
                    </span>
                  </div>
                ))}
              </div>
            )}
            {(orgHarness.notes?.length || 0) > 0 && (
              <div style={{ fontSize: 11, color: '#666' }}>{orgHarness.notes![0]}</div>
            )}
          </>
        )}
      </div>

      {/* HarnessEval 落地：评测观测（证据树 + 路由 trace + 经验状态） */}
      <div style={{ marginTop: 24, borderTop: '1px solid #222', paddingTop: 16 }}>
        <h4 style={{ margin: '0 0 10px', fontSize: 14, color: '#888' }}>
          <FileText size={14} style={{ verticalAlign: -2, marginRight: 4 }} />
          评测观测（证据树 / 路由 trace / 经验回写）
        </h4>
        {!evalObs ? (
          <div style={{ color: '#555', fontSize: 12 }}>未获取到评测观测数据（运行时未配置评测产物）</div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
            {/* 证据树 */}
            <div style={{ padding: 10, borderRadius: 6, background: '#111', border: '1px solid #333' }}>
              <div style={{ fontSize: 11, color: '#888', marginBottom: 6 }}>证据树 Evidence Tree</div>
              {evalObs.evidence_tree?.verdict ? (
                <>
                  <div style={{ fontSize: 16, fontWeight: 700, color: evalObs.evidence_tree.verdict.score >= 1 ? '#4a4' : '#a44' }}>
                    score {evalObs.evidence_tree.verdict.score}
                  </div>
                  <div style={{ fontSize: 11, color: '#777', marginTop: 4 }}>{evalObs.evidence_tree.verdict.summary}</div>
                </>
              ) : <div style={{ color: '#555', fontSize: 12 }}>无产物</div>}
              {(evalObs.evidence_tree?.known_gaps?.length || 0) > 0 && (
                <div style={{ marginTop: 6, fontSize: 11, color: '#aa4' }}>
                  ⚠️ known_gaps: {evalObs.evidence_tree!.known_gaps!.length}
                </div>
              )}
              {(evalObs.evidence_tree?.cross_check_issues || 0) > 0 && (
                <div style={{ marginTop: 4, fontSize: 11, color: '#aa4' }}>
                  ⚠️ cross_check_issues: {evalObs.evidence_tree!.cross_check_issues}
                </div>
              )}
            </div>
            {/* 路由 trace */}
            <div style={{ padding: 10, borderRadius: 6, background: '#111', border: '1px solid #333' }}>
              <div style={{ fontSize: 11, color: '#888', marginBottom: 6 }}>守卫路由 trace</div>
              {evalObs.guard_trace?.verdict ? (
                <>
                  <div style={{ fontSize: 16, fontWeight: 700, color: evalObs.guard_trace.verdict === 'pass' ? '#4a4' : '#a44' }}>
                    {evalObs.guard_trace.verdict}
                    <span style={{ fontSize: 11, color: '#777', marginLeft: 8 }}>{evalObs.guard_trace.mode} 模式</span>
                  </div>
                  {(evalObs.guard_trace.skipped_checks?.length || 0) > 0 && (
                    <div style={{ marginTop: 6, fontSize: 11, color: '#777' }}>
                      跳过: {evalObs.guard_trace!.skipped_checks!.map(c => c.check).join(', ')}
                    </div>
                  )}
                  {(evalObs.guard_trace.failed_guards?.length || 0) > 0 && (
                    <div style={{ marginTop: 4, fontSize: 11, color: '#a44' }}>
                      ❌ {evalObs.guard_trace!.failed_guards!.join(', ')}
                    </div>
                  )}
                </>
              ) : <div style={{ color: '#555', fontSize: 12 }}>无产物</div>}
            </div>
            {/* 经验状态 */}
            <div style={{ padding: 10, borderRadius: 6, background: '#111', border: '1px solid #333' }}>
              <div style={{ fontSize: 11, color: '#888', marginBottom: 6 }}>经验回写 L2</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: '#4af' }}>{evalObs.experiences.count}</div>
              <div style={{ fontSize: 11, color: '#777', marginTop: 4 }}>
                pending {evalObs.experiences.by_status.pending || 0} · promoted {evalObs.experiences.by_status.promoted || 0}
                {' · '}rejected {evalObs.experiences.by_status.rejected || 0}
                {' · '}待确认 {(evalObs.experiences.by_status['promoted:review'] || 0)}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function Card({ title, value, color, icon }: { title: string; value: string; color: string; icon?: any }) {
  return (
    <div style={{ padding: 16, borderRadius: 8, background: '#111', border: `1px solid ${color}44` }}>
      <div style={{ fontSize: 11, color: '#888', marginBottom: 4, display: 'flex', alignItems: 'center', gap: 6 }}>
        {icon} {title}
      </div>
      <div style={{ fontSize: 22, fontWeight: 700, color }}>{value}</div>
    </div>
  );
}

const iconBtnStyle: React.CSSProperties = {
  background: '#222', border: '1px solid #444', color: '#ccc', cursor: 'pointer',
  padding: '6px 12px', borderRadius: 4, fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 4,
};
