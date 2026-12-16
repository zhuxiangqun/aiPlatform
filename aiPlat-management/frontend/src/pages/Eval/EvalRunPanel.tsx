/**
 * UI-1 — unified Eval Run Panel.
 * Sync plane: cohost CoreFacade (match_only / prompt runs / kb-eval).
 * Job plane: package enqueue + poll/cancel when upstream mode=proxy.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, Play, Square, RefreshCw } from 'lucide-react';
import { apiClient } from '../../services';
import { patchPageData } from '../../lib/pageDataBridge';
import {
  evalExecutionErrorCode,
  messageForEvalExecutionPayload,
} from './evalExecutionErrors';
import {
  defaultArenaPayload,
  defaultCodeReviewJobPayload,
  defaultContextMgmtPayload,
  defaultMemoryPersistPayload,
  defaultSelfLearnPayload,
  defaultSessionEvalPayload,
  defaultSkillSuitePayload,
  defaultXiaozhuAnswerJobPayload,
  formatEvalJobSummary,
  isEvalJobTerminal,
} from './evalRunPanelHelpers';

export type EvalRunKind =
  | 'code_review'
  | 'xiaozhu'
  | 'prompt_eval'
  | 'kb_rag'
  | 'session_eval'
  | 'arena'
  | 'skill_suite'
  | 'context_mgmt'
  | 'memory_persist'
  | 'self_learn';

/** 验管道 Tab 默认可选的 runner（扩展只改此表，不加新 Tab）。 */
export const PIPE_RUNNERS: readonly EvalRunKind[] = [
  'code_review',
  'xiaozhu',
  'session_eval',
  'skill_suite',
] as const;

type Props = {
  /** 初始 / 固定 runner；有 runnerSelect 时可被下拉覆盖。 */
  kind: EvalRunKind;
  /** 非空时显示 runner 下拉（验管道统一入口）。 */
  runnerSelect?: readonly EvalRunKind[];
  upstreamMode?: string | null;
  tenantId?: string;
};

type Envelope<T> = { data?: T } & T;

function unwrap<T>(res: Envelope<T>): T {
  return (res?.data ?? res) as T;
}

type JobRow = {
  job_id?: string;
  status?: string;
  runner_id?: string;
  detail?: string;
  result_json?: unknown;
};

type KindMeta = {
  title: string;
  syncHint: string;
  packagePath: string;
  runnerId: string;
  /** Job-only kinds have no cohost sync path. */
  jobOnly?: boolean;
};

const KIND_META: Record<EvalRunKind, KindMeta> = {
  code_review: {
    title: 'Code-review gold',
    syncHint: 'Cohost match_only（fixture predicted，无 LLM）',
    packagePath: '/platform/apps/eval/package/code-review-gold/run',
    runnerId: 'code_review_gold',
  },
  xiaozhu: {
    title: '小朱答法金标',
    syncHint: 'Cohost guides/verify_gate（问句+pageData，无 LLM）',
    packagePath: '/platform/apps/eval/package/xiaozhu-answer-gold/run',
    runnerId: 'xiaozhu_answer_gold',
  },
  prompt_eval: {
    title: 'Prompt eval',
    syncHint: 'Cohost POST …/prompts/eval/runs（需 template + 两版本）',
    packagePath: '/platform/apps/eval/package/prompts/eval/runs',
    runnerId: 'prompt_eval',
  },
  kb_rag: {
    title: 'Knowledge eval',
    syncHint: 'Cohost POST …/kb-eval/run（样本库为空会 404）',
    packagePath: '/platform/apps/eval/package/kb-eval/run',
    runnerId: 'kb_rag',
  },
  session_eval: {
    title: 'Session · 多轮对话评测',
    syncHint: '预制多轮对账；成功只证明链路通，不是真实准确率',
    packagePath: '/platform/apps/eval/package/session-eval/run',
    runnerId: 'session_eval',
    jobOnly: true,
  },
  arena: {
    title: 'Arena · 长度烟雾测试',
    syncHint: '默认比谁更长，不是质量裁判；不打开质量门禁',
    packagePath: '/platform/apps/eval/package/arena/run',
    runnerId: 'arena',
    jobOnly: true,
  },
  skill_suite: {
    title: 'Skill · 技能 fixture',
    syncHint: 'Enqueue 前请先启动 Docker；无沙箱会 sandbox_required。不会真跑 live 工具',
    packagePath: '/platform/apps/eval/package/skill-evals/suites/ui-fixture/run',
    runnerId: 'skill_suite',
    jobOnly: true,
  },
  context_mgmt: {
    title: 'P2 · 上下文管理',
    syncHint: '工程自检门；不能替代 Session，也不能宣称准确率',
    packagePath: '/platform/apps/eval/package/context-mgmt/run',
    runnerId: 'context_mgmt',
    jobOnly: true,
  },
  memory_persist: {
    title: 'P2 · 记忆持久化',
    syncHint: '工程自检门；不等于生产 Memory 已写回',
    packagePath: '/platform/apps/eval/package/memory-persist/run',
    runnerId: 'memory_persist',
    jobOnly: true,
  },
  self_learn: {
    title: 'P2 · 自学习',
    syncHint: '工程自检门；writeback 未授权，不会写回生产',
    packagePath: '/platform/apps/eval/package/self-learn/run',
    runnerId: 'self_learn',
    jobOnly: true,
  },
};

function buildJobPayload(kind: EvalRunKind, extras: {
  templateId: string;
  versionA: string;
  versionB: string;
  kbTag: string;
}): Record<string, unknown> {
  const stamp = Date.now();
  if (kind === 'code_review') return defaultCodeReviewJobPayload();
  if (kind === 'xiaozhu') return defaultXiaozhuAnswerJobPayload();
  if (kind === 'prompt_eval') {
    return {
      idempotency_key: `ui1-prompt-${stamp}`,
      template_id: extras.templateId.trim() || 'demo',
      version_a: extras.versionA.trim() || 'v1',
      version_b: extras.versionB.trim() || 'v2',
    };
  }
  if (kind === 'kb_rag') {
    const body: Record<string, unknown> = { idempotency_key: `ui1-kb-${stamp}` };
    if (extras.kbTag.trim()) body.tag = extras.kbTag.trim();
    return body;
  }
  if (kind === 'session_eval') return defaultSessionEvalPayload();
  if (kind === 'arena') return defaultArenaPayload();
  if (kind === 'skill_suite') return defaultSkillSuitePayload();
  if (kind === 'context_mgmt') return defaultContextMgmtPayload();
  if (kind === 'memory_persist') return defaultMemoryPersistPayload();
  return defaultSelfLearnPayload();
}

export default function EvalRunPanel({
  kind: kindProp,
  runnerSelect,
  upstreamMode,
  tenantId = 'eval-v1',
}: Props) {
  const [kind, setKind] = useState<EvalRunKind>(kindProp);
  useEffect(() => {
    setKind(kindProp);
  }, [kindProp]);

  const meta = KIND_META[kind];
  const jobPlane = String(upstreamMode || '').toLowerCase() === 'proxy';
  const syncEnabled = !meta.jobOnly;
  const showRunnerSelect = Array.isArray(runnerSelect) && runnerSelect.length > 0;

  // 为什么：小朱要认「当前 runner」；与 EvalCenter selectedTab 合并上报
  useEffect(() => {
    if (!showRunnerSelect) return;
    patchPageData('/eval', {
      selectedRunner: meta.runnerId,
      runnerTitle: meta.title,
    });
  }, [showRunnerSelect, meta.runnerId, meta.title]);

  const [syncBusy, setSyncBusy] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const [liveBusy, setLiveBusy] = useState(false);
  const [liveMsg, setLiveMsg] = useState<string | null>(null);
  const [reportsPreview, setReportsPreview] = useState<string>('');

  const [templateId, setTemplateId] = useState('');
  const [versionA, setVersionA] = useState('v1');
  const [versionB, setVersionB] = useState('v2');
  const [kbTag, setKbTag] = useState('');

  const [jobBusy, setJobBusy] = useState(false);
  const [job, setJob] = useState<JobRow | null>(null);
  const [jobMsg, setJobMsg] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPoll = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  useEffect(() => () => stopPoll(), [stopPoll]);

  const loadReports = useCallback(async () => {
    try {
      if (kind === 'code_review') {
        const res = await apiClient.get<Envelope<{ items?: unknown[]; total?: number }>>(
          `/platform/apps/eval/code-review-gold/reports?tenant_id=${encodeURIComponent(tenantId)}&limit=5`,
        );
        const d = unwrap(res) as { items?: unknown[]; total?: number };
        const n = d?.total ?? (Array.isArray(d?.items) ? d.items.length : 0);
        setReportsPreview(`reports total≈${n}（最近 ${Math.min(5, n)} 条可读）`);
      } else if (kind === 'xiaozhu') {
        const res = await apiClient.get<Envelope<{ items?: unknown[]; total?: number }>>(
          `/platform/apps/eval/xiaozhu-answer-gold/reports?tenant_id=${encodeURIComponent(tenantId)}&limit=5`,
        );
        const d = unwrap(res) as { items?: unknown[]; total?: number };
        const n = d?.total ?? (Array.isArray(d?.items) ? d.items.length : 0);
        setReportsPreview(`xiaozhu reports total≈${n}`);
      } else if (kind === 'prompt_eval') {
        const res = await apiClient.get<Envelope<{ items?: unknown[]; total?: number }>>(
          `/platform/apps/eval/prompts/eval/runs?limit=5`,
        );
        const d = unwrap(res) as { items?: unknown[]; total?: number };
        const n = d?.total ?? (Array.isArray(d?.items) ? d.items.length : 0);
        setReportsPreview(`prompt runs ≈${n}`);
      } else if (kind === 'kb_rag') {
        const res = await apiClient.get<Envelope<{ items?: unknown[]; total?: number }>>(
          `/platform/apps/eval/kb-eval/reports?limit=5`,
        );
        const d = unwrap(res) as { items?: unknown[]; total?: number };
        const n = d?.total ?? (Array.isArray(d?.items) ? d.items.length : 0);
        setReportsPreview(`kb reports ≈${n}`);
      } else {
        setReportsPreview(
          jobPlane
            ? `job plane · runner=${meta.runnerId} · enqueue 后看 job 摘要`
            : `需 AIPLAT_EVAL_SERVICE_URL（mode=proxy）才能 enqueue ${meta.runnerId}`,
        );
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      setReportsPreview(`读取失败: ${msg}`);
    }
  }, [kind, tenantId, jobPlane, meta.runnerId]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  useEffect(() => {
    setLiveMsg(null);
  }, [kind]);

  const runXiaozhuLiveSmoke = async () => {
    if (kind !== 'xiaozhu') return;
    setLiveBusy(true);
    setLiveMsg(null);
    try {
      const res = await apiClient.post<{
        data?: {
          ok?: boolean;
          passed?: number;
          total?: number;
          holdout_available?: number;
          honesty?: string;
        };
      }>(
        `/platform/apps/eval/store/xiaozhu-capability-live-smoke?limit=4&tenant_id=${encodeURIComponent(tenantId)}`,
        {},
      );
      const d = unwrap(res) as {
        ok?: boolean;
        passed?: number;
        total?: number;
        holdout_available?: number;
        honesty?: string;
      };
      setLiveMsg(
        `live smoke ${d?.ok ? 'ok' : 'fail'} · passed=${d?.passed ?? '—'}/${d?.total ?? '—'} · holdout=${d?.holdout_available ?? '—'} · claim=false · ≠准确率`,
      );
    } catch (e: unknown) {
      setLiveMsg(`live smoke 失败: ${e instanceof Error ? e.message : String(e)}`);
    } finally {
      setLiveBusy(false);
    }
  };

  const runSync = async () => {
    if (!syncEnabled) return;
    setSyncBusy(true);
    setSyncMsg(null);
    try {
      if (kind === 'code_review') {
        const res = await apiClient.post<{
          data?: {
            ok?: boolean;
            reason?: string;
            precision?: number | null;
            recall?: number | null;
            p0_recall?: number | null;
            case_count?: number;
            gold_dir?: string;
            tip?: string;
          };
        }>('/platform/apps/eval/code-review-gold/evaluate', {
          match_only: true,
          persist: true,
          limit: 5,
          record_novel: false,
          profile: 'balanced',
          tenant_id: tenantId,
        });
        const d = unwrap(res) as {
          ok?: boolean;
          reason?: string;
          precision?: number | null;
          recall?: number | null;
          p0_recall?: number | null;
          case_count?: number;
          gold_dir?: string;
          tip?: string;
        };
        if (!d?.ok) {
          const tip =
            d?.tip ||
            `python3 scripts/eval_code_review_gold.py --install-seeds --tenant-id ${tenantId}`;
          setSyncMsg(
            `失败: ${d?.reason || 'unknown'}${d?.gold_dir ? ` · dir=${d.gold_dir}` : ''} · tip: ${tip}`,
          );
        } else {
          setSyncMsg(
            `match-only ok · cases=${d.case_count ?? '—'} · P=${d.precision ?? '—'} · R=${d.recall ?? '—'} · P0=${d.p0_recall ?? '—'}`,
          );
        }
      } else if (kind === 'xiaozhu') {
        const res = await apiClient.post<{
          data?: {
            ok?: boolean;
            reason?: string;
            pass_rate?: number | null;
            pass_count?: number;
            fail_count?: number;
            case_count?: number;
            gold_dir?: string;
            tip?: string;
          };
        }>('/platform/apps/eval/xiaozhu-answer-gold/evaluate', {
          persist: true,
          tenant_id: tenantId,
        });
        const d = unwrap(res) as {
          ok?: boolean;
          reason?: string;
          pass_rate?: number | null;
          pass_count?: number;
          fail_count?: number;
          case_count?: number;
          gold_dir?: string;
          tip?: string;
        };
        if (!d?.ok) {
          const tip =
            d?.tip ||
            `python3 scripts/eval_xiaozhu_answer_gold.py --install-seeds --tenant-id ${tenantId}`;
          setSyncMsg(
            `失败: ${d?.reason || 'unknown'}${d?.gold_dir ? ` · dir=${d.gold_dir}` : ''} · tip: ${tip}`,
          );
        } else {
          setSyncMsg(
            `match-only ok · cases=${d.case_count ?? '—'} · pass=${d.pass_count ?? '—'} · fail=${d.fail_count ?? '—'} · rate=${d.pass_rate ?? '—'}`,
          );
        }
      } else if (kind === 'prompt_eval') {
        if (!templateId.trim()) {
          setSyncMsg('请填写 template_id');
          return;
        }
        const res = await apiClient.post<Envelope<{ run_id?: string; status?: string; ok?: boolean }>>(
          '/platform/apps/eval/prompts/eval/runs',
          {
            template_id: templateId.trim(),
            version_a: versionA.trim() || 'v1',
            version_b: versionB.trim() || 'v2',
            model: '',
            case_ids: [],
          },
        );
        const d = unwrap(res) as { run_id?: string; status?: string; ok?: boolean; id?: string };
        setSyncMsg(
          `sync run · id=${d.run_id || d.id || '—'} · status=${d.status || (d.ok ? 'ok' : '—')}`,
        );
      } else if (kind === 'kb_rag') {
        const body: Record<string, unknown> = {};
        if (kbTag.trim()) body.tag = kbTag.trim();
        const res = await apiClient.post<Envelope<{ session_id?: string; ok?: boolean; status?: string }>>(
          '/platform/apps/eval/kb-eval/run',
          body,
        );
        const d = unwrap(res) as { session_id?: string; ok?: boolean; status?: string };
        setSyncMsg(
          `kb sync · session=${d.session_id || '—'} · status=${d.status || (d.ok ? 'ok' : '—')}`,
        );
      }
      await loadReports();
    } catch (e: unknown) {
      const err = e as { message?: string; payload?: unknown };
      const mapped = messageForEvalExecutionPayload(err?.payload);
      setSyncMsg(mapped || `请求失败: ${err?.message || String(e)}`);
    } finally {
      setSyncBusy(false);
    }
  };

  const pollJob = useCallback(
    async (jobId: string) => {
      try {
        const res = await apiClient.get<Envelope<JobRow>>(
          `/platform/apps/eval/jobs/${encodeURIComponent(jobId)}`,
        );
        const row = unwrap(res) as JobRow;
        setJob(row);
        setJobMsg(formatEvalJobSummary(row));
        if (isEvalJobTerminal(row.status)) {
          stopPoll();
          setJobBusy(false);
        }
      } catch (e: unknown) {
        const err = e as { message?: string; payload?: unknown };
        const code = evalExecutionErrorCode(err?.payload);
        const mapped = messageForEvalExecutionPayload(err?.payload);
        setJobMsg(mapped || `poll 失败: ${err?.message || String(e)}${code ? ` (${code})` : ''}`);
        stopPoll();
        setJobBusy(false);
      }
    },
    [stopPoll],
  );

  const enqueueJob = async () => {
    if (!jobPlane) return;
    setJobBusy(true);
    setJobMsg(null);
    setJob(null);
    stopPoll();
    try {
      const body = buildJobPayload(kind, { templateId, versionA, versionB, kbTag });
      const res = await apiClient.post<Envelope<JobRow>>(meta.packagePath, body);
      const row = unwrap(res) as JobRow;
      const jobId = String(row.job_id || '');
      if (!jobId) {
        setJobMsg('enqueue 无 job_id');
        setJobBusy(false);
        return;
      }
      setJob(row);
      setJobMsg(formatEvalJobSummary(row));
      pollRef.current = setInterval(() => {
        void pollJob(jobId);
      }, 2000);
      void pollJob(jobId);
    } catch (e: unknown) {
      const err = e as { message?: string; payload?: unknown };
      const mapped = messageForEvalExecutionPayload(err?.payload);
      setJobMsg(mapped || `enqueue 失败: ${err?.message || String(e)}`);
      setJobBusy(false);
    }
  };

  const cancelJob = async () => {
    const jobId = job?.job_id;
    if (!jobId) return;
    try {
      const res = await apiClient.post<Envelope<JobRow & { ok?: boolean; job?: JobRow }>>(
        `/platform/apps/eval/jobs/${encodeURIComponent(jobId)}/cancel`,
        {},
      );
      const body = unwrap(res) as { ok?: boolean; job?: JobRow };
      const next = body.job || (body as JobRow);
      setJob(next);
      setJobMsg(formatEvalJobSummary(next));
      if (isEvalJobTerminal(next.status)) {
        stopPoll();
        setJobBusy(false);
      }
    } catch (e: unknown) {
      const err = e as { message?: string; payload?: unknown };
      const mapped = messageForEvalExecutionPayload(err?.payload);
      setJobMsg(mapped || `cancel 失败: ${err?.message || String(e)}`);
    }
  };

  return (
    <div
      className="rounded-lg border border-gray-700 bg-gray-900/50 p-4 space-y-4 text-sm"
      data-testid="eval-run-panel"
      data-kind={kind}
    >
      <div
        className="rounded border border-sky-800/40 bg-sky-950/20 px-3 py-2 text-xs text-sky-100/90"
        data-testid="eval-run-pipe-banner"
      >
        <strong className="font-medium text-sky-50">评测对象：评测管道（fixture）</strong>
        <span className="text-sky-200/70"> · 不是某个 Agent / 模型 / 真实项目。要评成果物请去「评测 Agent」。</span>
      </div>

      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div className="space-y-2 min-w-0 flex-1">
          {showRunnerSelect ? (
            <label className="block space-y-1 max-w-sm">
              <span className="text-xs text-gray-500">runner（扩展只改注册表，不加 Tab）</span>
              <select
                data-testid="eval-run-runner-select"
                className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-200"
                value={kind}
                onChange={(e) => {
                  const next = e.target.value as EvalRunKind;
                  setKind(next);
                  setSyncMsg(null);
                  setJobMsg(null);
                  setJob(null);
                }}
              >
                {(runnerSelect || []).map((id) => (
                  <option key={id} value={id}>
                    {KIND_META[id]?.title || id}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          <div>
            <h3 className="font-medium text-gray-100">{meta.title} · Run</h3>
            <p className="text-gray-500 mt-0.5">{meta.syncHint}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadReports()}
          className="inline-flex items-center gap-1.5 px-2 py-1 rounded border border-gray-600 text-xs text-gray-300 hover:bg-gray-800"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          刷新报告
        </button>
      </div>

      {kind === 'prompt_eval' ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <label className="space-y-1">
            <span className="text-xs text-gray-500">template_id</span>
            <input
              className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-200"
              value={templateId}
              onChange={(e) => setTemplateId(e.target.value)}
              placeholder="prompt template id"
            />
          </label>
          <label className="space-y-1">
            <span className="text-xs text-gray-500">version_a</span>
            <input
              className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-200"
              value={versionA}
              onChange={(e) => setVersionA(e.target.value)}
            />
          </label>
          <label className="space-y-1">
            <span className="text-xs text-gray-500">version_b</span>
            <input
              className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-200"
              value={versionB}
              onChange={(e) => setVersionB(e.target.value)}
            />
          </label>
        </div>
      ) : null}

      {kind === 'kb_rag' ? (
        <label className="block space-y-1 max-w-xs">
          <span className="text-xs text-gray-500">tag（可选）</span>
          <input
            className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-200"
            value={kbTag}
            onChange={(e) => setKbTag(e.target.value)}
            placeholder="filter samples by tag"
          />
        </label>
      ) : null}

      <div className="flex flex-wrap gap-2 items-center">
        {syncEnabled ? (
          <button
            type="button"
            data-testid="eval-run-sync"
            disabled={syncBusy || liveBusy}
            onClick={() => void runSync()}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded bg-blue-700/80 hover:bg-blue-600 disabled:opacity-50 text-white"
          >
            {syncBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            {kind === 'code_review' || kind === 'xiaozhu' ? 'Run match-only' : 'Run sync'}
          </button>
        ) : null}
        {kind === 'xiaozhu' ? (
          <>
            <button
              type="button"
              data-testid="eval-run-xiaozhu-live-smoke"
              disabled={liveBusy || syncBusy}
              title="真调 generate_answer（≤4 题）；慢；claim=false；≠准确率"
              onClick={() => void runXiaozhuLiveSmoke()}
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-violet-600/80 text-violet-200 hover:bg-violet-950/40 disabled:opacity-50"
            >
              {liveBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              Run live smoke
            </button>
            <Link
              data-testid="eval-run-xiaozhu-quota-link"
              to="/eval?tab=xiaozhu-regression"
              className="inline-flex items-center px-2.5 py-1.5 rounded border border-gray-600 text-xs text-gray-300 hover:bg-gray-800"
            >
              小朱配额盘
            </Link>
          </>
        ) : null}
        {jobPlane ? (
          <>
            <button
              type="button"
              data-testid="eval-run-enqueue"
              disabled={jobBusy && !job?.job_id}
              onClick={() => void enqueueJob()}
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-violet-600/80 text-violet-200 hover:bg-violet-950/40 disabled:opacity-50"
            >
              {jobBusy && !isEvalJobTerminal(job?.status) ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Play className="w-4 h-4" />
              )}
              Enqueue job
            </button>
            <button
              type="button"
              data-testid="eval-run-cancel"
              disabled={!job?.job_id || isEvalJobTerminal(job?.status)}
              onClick={() => void cancelJob()}
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-gray-600 text-gray-300 hover:bg-gray-800 disabled:opacity-40"
            >
              <Square className="w-3.5 h-3.5" />
              Cancel
            </button>
          </>
        ) : (
          <span className="text-xs text-gray-500">
            Job 平面需 <code className="text-gray-400">AIPLAT_EVAL_SERVICE_URL</code>（mode=proxy）
            {meta.jobOnly ? ' · 本 runner 仅 job 平面' : ''}
          </span>
        )}
      </div>

      {syncMsg ? (
        <p className="text-gray-300 font-mono text-xs whitespace-pre-wrap" data-testid="eval-run-sync-msg">
          {syncMsg}
        </p>
      ) : null}
      {liveMsg ? (
        <p
          className="text-violet-200/90 font-mono text-xs whitespace-pre-wrap"
          data-testid="eval-run-live-msg"
        >
          {liveMsg}
        </p>
      ) : null}
      {jobMsg ? (
        <p className="text-violet-200/90 font-mono text-xs whitespace-pre-wrap" data-testid="eval-run-job-msg">
          {jobMsg}
        </p>
      ) : null}
      {reportsPreview ? <p className="text-gray-500 text-xs">{reportsPreview}</p> : null}
      <p className="text-[11px] text-gray-600">
        accuracy_claim=false · process_split_authorized=false · runner={meta.runnerId}
      </p>
    </div>
  );
}
