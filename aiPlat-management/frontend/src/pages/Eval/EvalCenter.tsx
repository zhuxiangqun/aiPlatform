/**
 * EVAL_V1 E6 — /eval 评测中心 v1（G2a 后）。
 * Honesty: engineering calibration only — never claim accuracy / κ / external gate.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { apiClient } from '../../services';
import { clearPageData, reportPageData } from '../../lib/pageDataBridge';
import EvalCollapsibleBanner from './EvalCollapsibleBanner';
import EvalExecutionPlaneBanner from './EvalExecutionPlaneBanner';
import EvalAgentsPanel from './EvalAgentsPanel';
import EvalGeneratedAppsPanel from './EvalGeneratedAppsPanel';
import EvalEvidencePanel from './EvalEvidencePanel';
import EvalSkillsPanel from './EvalSkillsPanel';
import EvalGatesPanel from './EvalGatesPanel';
import EvalG2bPanel from './EvalG2bPanel';
import EvalMethodTrackPanel from './EvalMethodTrackPanel';
import EvalP1RegressionPanel from './EvalP1RegressionPanel';
import EvalP4StatusPanel from './EvalP4StatusPanel';
import EvalPromptRegressionPanel from './EvalPromptRegressionPanel';
import EvalWorkflowRegressionPanel from './EvalWorkflowRegressionPanel';
import EvalModelRegressionPanel from './EvalModelRegressionPanel';
import EvalToolRegressionPanel from './EvalToolRegressionPanel';
import EvalSessionRegressionPanel from './EvalSessionRegressionPanel';
import EvalKbRegressionPanel from './EvalKbRegressionPanel';
import EvalCodeReviewRegressionPanel from './EvalCodeReviewRegressionPanel';
import EvalXiaozhuRegressionPanel from './EvalXiaozhuRegressionPanel';
import EvalMultiAgentRegressionPanel from './EvalMultiAgentRegressionPanel';
import EvalSkillRegressionPanel from './EvalSkillRegressionPanel';
import EvalGeneratedAppRegressionPanel from './EvalGeneratedAppRegressionPanel';
import EvalApiRegressionPanel from './EvalApiRegressionPanel';
import EvalDatasetRegressionPanel from './EvalDatasetRegressionPanel';
import EvalSystemRegressionPanel from './EvalSystemRegressionPanel';
import EvalSubjectRegressionInventoryPanel from './EvalSubjectRegressionInventoryPanel';
import EvalLabsHubPanel from './EvalLabsHubPanel';
import EvalOverviewPanel from './EvalOverviewPanel';
import EvalPreferencePanel from './EvalPreferencePanel';
import EvalReportsPanel from './EvalReportsPanel';
import EvalScorecardPanel from './EvalScorecardPanel';
import EvalReviewPanel from './EvalReviewPanel';
import EvalRunPanel, { PIPE_RUNNERS } from './EvalRunPanel';
import EvalSetsPanel from './EvalSetsPanel';
import EvalSettingsPanel from './EvalSettingsPanel';
import EvalTabGuide from './EvalTabGuide';
import EvalTypedPlanPanel from './EvalTypedPlanPanel';
import EvalCasePackPanel from './EvalCasePackPanel';
import EvalCaseEditorPanel from './EvalCaseEditorPanel';
import EvalWorksheetPanel from './EvalWorksheetPanel';
import { EVAL_TAB_GUIDES, evalConsultantPageData } from './evalTabGuides';
import {
  EVAL_PRIMARY_TABS,
  EVAL_TABS,
  evalTabLabel,
  evalToolTabsByBucket,
  isEvalToolsMenuTab,
  isEvalToolsTab,
  type EvalTabId,
} from './evalTabs';
import {
  EXECUTION_NOT_MIGRATED_COPY,
  shouldShowExecutionPlaneBanner,
} from './evalExecutionErrors';

type G2aStatus = {
  ok?: boolean;
  schema_version?: string;
  tenant_id?: string;
  set_id?: string;
  task_count?: number;
  labels_pending?: number;
  labels_adjudicated?: number;
  v0_lock_target?: number;
  v0_lock_ready?: boolean;
  v0_locked?: boolean;
  g2a_ready?: boolean;
  accuracy_claim?: boolean;
  kappa?: number | null;
  note?: string;
};

type EvalSet = { set_id?: string; name?: string; version?: string; status?: string };
type GateRow = {
  gate_id?: string;
  kind?: string;
  gate_claim?: boolean;
  accuracy_claim?: boolean;
  created_at?: string;
};
type ReviewQueue = {
  pending?: unknown[];
  adjudicated?: unknown[];
  items?: unknown[];
};

type Envelope<T> = { data?: T; items?: T } & T;

function unwrap<T>(res: Envelope<T>): T {
  return (res?.data ?? res) as T;
}

function unwrapList<T>(res: Envelope<T[]> | { data?: { items?: T[] }; items?: T[] }): T[] {
  const body = res as any;
  if (Array.isArray(body?.data?.items)) return body.data.items;
  if (Array.isArray(body?.items)) return body.items;
  if (Array.isArray(body?.data)) return body.data;
  if (Array.isArray(body)) return body;
  return [];
}

/** 页签真名 SSOT = evalTabs.ts */
const PRIMARY_TABS = EVAL_PRIMARY_TABS;
const TABS = EVAL_TABS;
const TOOL_GROUPS = evalToolTabsByBucket();
type TabId = EvalTabId;

const TENANT = 'eval-v1';

const EvalCenter: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const tabParam = (params.get('tab') || 'overview').toLowerCase();
  const tab: TabId = (TABS.some((t) => t.id === tabParam) ? tabParam : 'overview') as TabId;
  const onTools = isEvalToolsTab(tab);
  const onToolsMenu = isEvalToolsMenuTab(tab);
  const tabMeta = TABS.find((t) => t.id === tab);
  const onSubjectTrail = tabMeta?.bucket === 'subject';
  const onLabsTrail = tabMeta?.bucket === 'labs';
  const pipePanelRef = useRef<HTMLElement | null>(null);

  const focusPipePanel = useCallback(() => {
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        pipePanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });
  }, []);

  useEffect(() => {
    if (tab === 'pipe') focusPipePanel();
  }, [tab, focusPipePanel]);

  const setTab = useCallback(
    (next: TabId) => {
      const p = new URLSearchParams(params);
      p.set('tab', next);
      setParams(p, { replace: true });
    },
    [params, setParams],
  );

  const [status, setStatus] = useState<G2aStatus | null>(null);
  const [sets, setSets] = useState<EvalSet[]>([]);
  const [gates, setGates] = useState<GateRow[]>([]);
  const [queue, setQueue] = useState<ReviewQueue | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [upstreamMode, setUpstreamMode] = useState<string | null>(null);
  const [b1lStubs, setB1lStubs] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [st, setsRes, gatesRes, qRes, upRes] = await Promise.all([
        apiClient.get<Envelope<G2aStatus>>(
          `/platform/apps/eval/store/g2a-status?tenant_id=${TENANT}`,
        ),
        apiClient.get<Envelope<EvalSet[]>>(
          `/platform/apps/eval/store/sets?tenant_id=${TENANT}`,
        ),
        apiClient.get<Envelope<GateRow[]>>(
          `/platform/apps/eval/store/gates?tenant_id=${TENANT}`,
        ),
        apiClient.get<Envelope<ReviewQueue>>(
          `/platform/apps/eval/store/review-queue?tenant_id=${TENANT}`,
        ),
        apiClient
          .get<Envelope<{ mode?: string; enabled?: boolean }>>(
            `/platform/apps/eval/store/upstream-status`,
          )
          .catch(() => null),
      ]);
      setStatus(unwrap(st));
      setSets(unwrapList(setsRes));
      setGates(unwrapList(gatesRes));
      setQueue(unwrap(qRes));
      const up = upRes ? unwrap(upRes) : null;
      setUpstreamMode(up?.mode ? String(up.mode) : null);
      // Standalone B1-L advertises stubs on product healthz; optional when proxied.
      setB1lStubs(false);
      if (up?.mode === 'proxy') {
        try {
          const hz = await apiClient.get<Envelope<{ b1l_execution_stubs?: boolean }>>(
            `/platform/apps/eval/healthz`,
          );
          const body = unwrap(hz) as { b1l_execution_stubs?: boolean };
          setB1lStubs(Boolean(body?.b1l_execution_stubs));
        } catch {
          // Proxy without product healthz still means standalone store → show banner.
          setB1lStubs(true);
        }
      }
    } catch (e: any) {
      setError(String(e?.message || e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const accuracy = Boolean(status?.accuracy_claim);
  const pendingCount = useMemo(() => {
    if (typeof status?.labels_pending === 'number') return status.labels_pending;
    if (Array.isArray(queue?.pending)) return queue.pending.length;
    if (Array.isArray(queue?.items)) return queue.items.length;
    return null;
  }, [queue, status]);

  // P2-4: feed 小朱 — current tab guide + all-tab catalog + live G2a snapshot.
  useEffect(() => {
    reportPageData(
      '/eval',
      evalConsultantPageData({
        tabId: tab,
        upstreamMode,
        accuracyClaim: accuracy,
        g2aReady: Boolean(status?.g2a_ready),
        v0Locked: Boolean(status?.v0_locked),
        pending: pendingCount,
        setsCount: sets.length,
        gatesCount: gates.length,
      }),
    );
    return () => clearPageData('/eval');
  }, [
    tab,
    upstreamMode,
    accuracy,
    status?.g2a_ready,
    status?.v0_locked,
    pendingCount,
    sets.length,
    gates.length,
  ]);

  const showExecBanner = shouldShowExecutionPlaneBanner({
    upstreamMode,
    b1lExecutionStubs: b1lStubs,
  });

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-5 text-gray-200">
      <header className="space-y-2">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <h1 className="text-2xl font-semibold tracking-tight">评测中心</h1>
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded border border-gray-600 text-sm hover:bg-gray-800"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            刷新
          </button>
        </div>
        <p className="text-sm text-gray-400">
          <strong className="text-violet-200/90 font-medium">主路径</strong>
          ：评成果物或验管道 ·
          <strong className="text-gray-300 font-medium">Subject / 实验</strong>
          ：枢纽入口 ·
          <strong className="text-gray-300 font-medium">更多</strong>
          ：复核 / 门禁 / Case Pack 等
        </p>
      </header>

      {showExecBanner ? (
        <EvalExecutionPlaneBanner
          code="execution_not_migrated"
          detail={
            upstreamMode === 'proxy'
              ? `当前上游 mode=proxy（本机 Job 已接到 :8010）· 产品上仍记「${EXECUTION_NOT_MIGRATED_COPY}」`
              : '当前上游 mode=cohost：Session/Arena/Skill 等 Job 需先起本地 eval proxy'
          }
        />
      ) : null}

      <EvalCollapsibleBanner
        storageKey="eval.banner.honesty.open"
        testId="eval-honesty-banner"
        toneClassName="border-amber-700/50 bg-amber-950/30 text-amber-100"
        icon={<AlertTriangle className="w-5 h-5 text-amber-400" />}
        summary={
          <>
            诚实约束（强制）· 防误读
            <span className="font-normal text-amber-100/70 text-xs sm:text-sm ml-2">
              accuracy_claim={String(accuracy)} · 点击展开
            </span>
          </>
        }
      >
        <p className="text-amber-100/80 text-xs sm:text-sm">
          页面上的分数、κ、门禁，默认都是「工程自检」，不要当成「模型已经测准」或「可以对外发布」。
        </p>
        <ul className="list-disc pl-5 text-amber-100/90 space-y-0.5">
          <li>
            <code>accuracy_claim</code>＝是否宣称准确率 · 必须为 false（当前：
            {String(accuracy)}）
          </li>
          <li>
            κ（kappa）＝两个人标得是否一致 · 本地单人复核时为 null；G2b 的 κ 也不是准确率
          </li>
          <li>
            <code>gate_claim</code>＝本机门禁过了没 · 不等于外部 / staging / 生产授权
          </li>
        </ul>
      </EvalCollapsibleBanner>

      <nav className="border-b border-gray-700 pb-3 space-y-2" aria-label="Eval tabs">
        <div className="flex flex-wrap gap-1 items-center" data-testid="eval-nav-primary">
          {PRIMARY_TABS.map((t) => {
            const active = tab === t.id;
            const isPipe = t.id === 'pipe';
            return (
              <button
                key={t.id}
                type="button"
                data-testid={isPipe ? 'eval-nav-pipe-tab' : undefined}
                title={EVAL_TAB_GUIDES[t.id]?.what || t.label}
                onClick={() => setTab(t.id)}
                className={`px-3 py-1.5 text-sm rounded ${
                  active
                    ? isPipe
                      ? 'bg-sky-950/60 text-sky-50 border border-sky-600/60'
                      : 'bg-violet-950/50 text-violet-50 border border-violet-600/50'
                    : isPipe
                      ? 'text-sky-200/80 border border-sky-900/40 hover:bg-sky-950/30'
                      : 'text-gray-400 hover:text-gray-200 border border-transparent'
                }`}
              >
                {t.label}
              </button>
            );
          })}
          <button
            type="button"
            data-testid="eval-nav-subject"
            title="Subject 回归总入口"
            onClick={() => setTab('subject-regression-inventory')}
            className={`px-2.5 py-1.5 text-xs rounded border ${
              onSubjectTrail
                ? 'border-gray-500 bg-gray-800 text-gray-100'
                : 'border-gray-700 text-gray-400 hover:text-gray-200'
            }`}
          >
            Subject
          </button>
          <button
            type="button"
            data-testid="eval-nav-labs"
            title="实验与看板"
            onClick={() => setTab('labs')}
            className={`px-2.5 py-1.5 text-xs rounded border ${
              onLabsTrail
                ? 'border-gray-500 bg-gray-800 text-gray-100'
                : 'border-gray-700 text-gray-400 hover:text-gray-200'
            }`}
          >
            实验
          </button>
          <label className="inline-flex items-center gap-1.5 text-xs text-gray-400">
            <span className="sr-only">更多工具</span>
            <select
              data-testid="eval-nav-tools-select"
              aria-label="更多工具"
              className={`max-w-[11rem] px-2 py-1.5 rounded bg-gray-950 border text-sm ${
                onToolsMenu &&
                tab !== 'subject-regression-inventory' &&
                tab !== 'labs'
                  ? 'border-gray-500 text-gray-100'
                  : 'border-gray-700 text-gray-400'
              }`}
              value={
                onToolsMenu &&
                tab !== 'subject-regression-inventory' &&
                tab !== 'labs'
                  ? tab
                  : ''
              }
              onChange={(e) => {
                const id = e.target.value;
                if (id) setTab(id as TabId);
              }}
            >
              <option value="">更多…</option>
              {TOOL_GROUPS.filter((g) => g.bucket === 'ops').map((g) =>
                g.tabs.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                )),
              )}
            </select>
          </label>
        </div>
        {onTools ? (
          <p className="text-[11px] text-gray-500" data-testid="eval-nav-tools-crumb">
            工具 · {evalTabLabel(tab) || tab}
            {onSubjectTrail && tab !== 'subject-regression-inventory' ? (
              <button
                type="button"
                className="ml-2 underline text-gray-400 hover:text-gray-200"
                onClick={() => setTab('subject-regression-inventory')}
              >
                Subject
              </button>
            ) : null}
            {onLabsTrail && tab !== 'labs' ? (
              <button
                type="button"
                className="ml-2 underline text-gray-400 hover:text-gray-200"
                onClick={() => setTab('labs')}
              >
                实验
              </button>
            ) : null}
            <button
              type="button"
              className="ml-2 underline text-gray-400 hover:text-gray-200"
              onClick={() => setTab('overview')}
            >
              回总览
            </button>
          </p>
        ) : null}
      </nav>

      {tab !== 'overview' ? <EvalTabGuide tabId={tab} /> : null}

      {error ? (
        <div className="rounded border border-red-800 bg-red-950/40 px-4 py-3 text-sm text-red-200">
          无法加载评测 store：{error}
        </div>
      ) : null}

      {tab === 'overview' && (
        <EvalOverviewPanel
          status={status}
          loading={loading}
          pendingCount={pendingCount}
          setsCount={sets.length}
          gatesCount={gates.length}
          upstreamMode={upstreamMode}
          onNavigate={(t) => setTab(t as TabId)}
        />
      )}

      {tab === 'sets' && <EvalSetsPanel tenantId={TENANT} />}

      {tab === 'review' && <EvalReviewPanel tenantId={TENANT} />}

      {tab === 'gates' && <EvalGatesPanel tenantId={TENANT} />}

      {tab === 'typed-plan' && <EvalTypedPlanPanel />}

      {tab === 'case-packs' && <EvalCasePackPanel />}

      {tab === 'case-editor' && <EvalCaseEditorPanel />}

      {tab === 'reports' && <EvalReportsPanel tenantId={TENANT} />}

      {tab === 'method-track' && <EvalMethodTrackPanel tenantId={TENANT} />}

      {tab === 'p1-regression' && <EvalP1RegressionPanel tenantId={TENANT} />}

      {tab === 'subject-regression-inventory' && (
        <EvalSubjectRegressionInventoryPanel tenantId={TENANT} />
      )}

      {tab === 'labs' && (
        <EvalLabsHubPanel onNavigate={(t) => setTab(t)} />
      )}

      {tab === 'prompt-regression' && <EvalPromptRegressionPanel tenantId={TENANT} />}

      {tab === 'workflow-regression' && (
        <EvalWorkflowRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'model-regression' && <EvalModelRegressionPanel tenantId={TENANT} />}

      {tab === 'tool-regression' && <EvalToolRegressionPanel tenantId={TENANT} />}

      {tab === 'session-regression' && (
        <EvalSessionRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'kb-regression' && <EvalKbRegressionPanel tenantId={TENANT} />}

      {tab === 'code-review-regression' && (
        <EvalCodeReviewRegressionPanel tenantId={TENANT} />
      )}
      {tab === 'xiaozhu-regression' && (
        <EvalXiaozhuRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'multi-agent-regression' && (
        <EvalMultiAgentRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'skill-regression' && (
        <EvalSkillRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'generated-app-regression' && (
        <EvalGeneratedAppRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'api-regression' && (
        <EvalApiRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'dataset-regression' && (
        <EvalDatasetRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'system-regression' && (
        <EvalSystemRegressionPanel tenantId={TENANT} />
      )}

      {tab === 'p4-status' && <EvalP4StatusPanel tenantId={TENANT} />}

      {tab === 'g2b' && <EvalG2bPanel tenantId={TENANT} />}

      {tab === 'preference' && <EvalPreferencePanel tenantId={TENANT} />}

      {tab === 'scorecard' && <EvalScorecardPanel tenantId={TENANT} />}

      {tab === 'evidence' && <EvalEvidencePanel tenantId={TENANT} />}
      {tab === 'worksheets' && <EvalWorksheetPanel tenantId={TENANT} />}

      {tab === 'agents' && (
        <EvalAgentsPanel tenantId={TENANT} />
      )}

      {tab === 'skills' && <EvalSkillsPanel tenantId={TENANT} />}

      {tab === 'apps' && <EvalGeneratedAppsPanel />}

      {tab === 'knowledge' && (
        <section className="space-y-3 text-sm">
          <EvalRunPanel kind="kb_rag" upstreamMode={upstreamMode} tenantId={TENANT} />
          <div className="rounded-lg border border-gray-700 bg-gray-900/40 p-4 space-y-2">
            <p className="text-gray-400">知识库管理（非评测主入口）：</p>
            <Link className="text-blue-400 hover:underline" to="/knowledge/library?tab=eval">
              打开 Knowledge · library
            </Link>
          </div>
        </section>
      )}

      {tab === 'prompts' && (
        <section className="space-y-3 text-sm">
          <EvalRunPanel kind="prompt_eval" upstreamMode={upstreamMode} tenantId={TENANT} />
          <div className="rounded-lg border border-gray-700 bg-gray-900/40 p-4 space-y-2">
            <p className="text-gray-400">模板管理入口：</p>
            <Link className="text-blue-400 hover:underline" to="/core/prompts">
              打开 Prompts
            </Link>
          </div>
        </section>
      )}

      {tab === 'pipe' && (
        <section
          ref={pipePanelRef}
          id="eval-pipe-panel"
          data-testid="eval-pipe-panel"
          className="space-y-3 text-sm scroll-mt-4"
        >
          <div className="rounded-lg border border-sky-800/40 bg-sky-950/20 px-4 py-3 text-xs text-sky-100/90">
            管道自检：下拉选 runner（Code-review / Session / Skill / 小朱答法…）。多数是
            match-only 或 fixture，不评产品准确率。各 Subject 配额与回归在顶栏「工具」下拉的
            Subject 分组，不是本页总闸。
          </div>
          <EvalRunPanel
            kind="code_review"
            runnerSelect={PIPE_RUNNERS}
            upstreamMode={upstreamMode}
            tenantId={TENANT}
          />
          <div className="rounded-lg border border-gray-700 bg-gray-900/40 p-4 space-y-2">
            <p className="text-gray-400">值班板一键 Gold 仍在 Governance：</p>
            <Link className="text-blue-400 hover:underline" to="/governance">
              打开 Governance
            </Link>
          </div>
        </section>
      )}

      {tab === 'arena' && (
        <section className="space-y-3 text-sm">
          <div className="rounded-lg border border-amber-700/40 bg-amber-950/20 px-4 py-3 text-xs text-amber-100/90">
            默认只比「谁写得更长」（烟雾测试），不是质量裁判；盲评结果只当证据展示，不打开质量门禁。
          </div>
          <EvalRunPanel kind="arena" upstreamMode={upstreamMode} tenantId={TENANT} />
        </section>
      )}

      {tab === 'research' && (
        <section className="space-y-4 text-sm">
          <div className="rounded-lg border border-amber-700/40 bg-amber-950/20 px-4 py-3 text-xs text-amber-100/90">
            三项都是工程自检门（上下文 / 记忆 / 自学习）。通过 ≠ 生产已写回记忆或授权自学习上线。
          </div>
          <EvalRunPanel kind="context_mgmt" upstreamMode={upstreamMode} tenantId={TENANT} />
          <EvalRunPanel kind="memory_persist" upstreamMode={upstreamMode} tenantId={TENANT} />
          <EvalRunPanel kind="self_learn" upstreamMode={upstreamMode} tenantId={TENANT} />
        </section>
      )}

      {tab === 'settings' && <EvalSettingsPanel tenantId={TENANT} />}
    </div>
  );
};

export default EvalCenter;
