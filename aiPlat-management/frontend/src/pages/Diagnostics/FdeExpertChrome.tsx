/**
 * FDE 专家工具箱顶栏：琥珀提示、健康条、域成熟度、推荐绑域（从 FdeDashboard 拆出）。
 */
import React from 'react';
import PurposeContext from '../../components/security/PurposeContext';
import { ManageActionsButton } from './fdeManageActions';

const MATURITY_COLORS: Record<string, string> = {
  'production-ready': 'text-green-400',
  stable: 'text-blue-400',
  building: 'text-yellow-400',
  growing: 'text-orange-400',
  seeding: 'text-gray-500',
};
const MATURITY_LABELS: Record<string, string> = {
  'production-ready': '生产',
  stable: '稳定',
  building: '构建中',
  growing: '成长',
  seeding: '播种',
};
const MATURITY_ORDER = ['production-ready', 'stable', 'building', 'growing', 'seeding'] as const;

export type ExpertHealthData = {
  overall?: boolean;
  okCount?: number;
  totalCount?: number;
  subsystems?: Record<string, { ok?: boolean; msg?: string }>;
};

export type ExpertScenarioRec = {
  domain_id?: string;
  level?: string;
  skills_available?: number;
  maturity_score?: number;
  recommendation?: string;
};

type Props = {
  readonly workflowName: string;
  readonly onLoadWorkflow: (name: string) => void;
  readonly onBackToPlan: () => void;
  readonly showHealth: boolean;
  readonly showHealthDetail: boolean;
  readonly setShowHealth: (v: boolean) => void;
  readonly setShowHealthDetail: (v: boolean) => void;
  readonly healthData: ExpertHealthData;
  readonly onToggleSubsystem: (name: string) => void;
  readonly domainStats: Record<string, number>;
  readonly domainStatsExpanded: boolean;
  readonly setDomainStatsExpanded: (v: boolean) => void;
  readonly scenarioRecommendations: readonly ExpertScenarioRec[];
  readonly scenarioLoading: boolean;
  readonly onBindDomain: (d: { id: string; maturity: string; skillsAvailable: number }) => void;
};

/**
 * 专家模式顶栏块（计划驾驶舱不渲染）。
 *
 * Args:
 *   workflowName / onLoadWorkflow: 自由模式 vs 标准交付 session
 *   onBackToPlan: 回计划驾驶舱
 *   showHealth* / healthData / onToggleSubsystem: 系统健康条
 *   domainStats*: 域成熟度药丸
 *   scenarioRecommendations / onBindDomain: 推荐绑域
 */
export const FdeExpertChrome: React.FC<Props> = ({
  workflowName,
  onLoadWorkflow,
  onBackToPlan,
  showHealth,
  showHealthDetail,
  setShowHealth,
  setShowHealthDetail,
  healthData,
  onToggleSubsystem,
  domainStats,
  domainStatsExpanded,
  setDomainStatsExpanded,
  scenarioRecommendations,
  scenarioLoading,
  onBindDomain,
}) => (
  <>
    <div className="flex flex-wrap items-center gap-2 px-3 py-2 rounded-lg border border-amber-800/40 bg-amber-950/40 text-[11px] text-amber-100/90 -mt-1">
      <span className="font-medium text-amber-50">专家工具箱</span>
      <span className="text-amber-100/75">
        这里不是交付主线。进度与「下一步」只认「计划」驾驶舱左栏清单。
      </span>
      <button
        type="button"
        onClick={onBackToPlan}
        className="ml-auto px-2 py-0.5 rounded bg-sky-600/80 hover:bg-sky-500 text-white text-[11px] font-semibold"
      >
        回计划驾驶舱
      </button>
    </div>

    <div className="flex flex-wrap items-center gap-2">
      <select
        onChange={(e) => onLoadWorkflow(e.target.value)}
        value={workflowName ? 'fde_delivery_v1' : ''}
        className="text-xs bg-gray-800 border border-gray-700 rounded px-2 py-1 text-gray-400"
      >
        <option value="">自由模式（默认）</option>
        <option value="fde_delivery_v1">FDE 标准交付 v1（可启动服务端 session）</option>
      </select>
      <ManageActionsButton />
      <PurposeContext />
    </div>

    {showHealth && (
      <div>
        <button
          type="button"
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
          <span
            role="button"
            tabIndex={0}
            onClick={(e) => {
              e.stopPropagation();
              setShowHealth(false);
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.stopPropagation();
                setShowHealth(false);
              }
            }}
            className="text-gray-600 hover:text-gray-400 ml-1 cursor-pointer"
          >
            ×
          </span>
        </button>
        {showHealthDetail && healthData?.subsystems && (
          <div className="grid grid-cols-4 gap-1 mt-1 text-[9px]">
            {Object.entries(healthData.subsystems).map(([name, info]) => {
              const clickable = ['Scenario', 'Lineage', 'Branching', 'EvoX', 'KnowledgeROI'].includes(name);
              const msg = info?.msg || '';
              const tip = clickable ? `${name}: ${msg} (点击打开)` : `${name}: ${msg}`;
              return (
                <span
                  key={name}
                  onClick={clickable ? () => onToggleSubsystem(name) : undefined}
                  className={`px-2 py-0.5 rounded ${clickable ? 'cursor-pointer hover:opacity-80 hover:ring-1 ring-green-500/30' : ''} ${
                    info?.ok ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'
                  }`}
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

    {Object.keys(domainStats).length > 0 && (
      <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs text-gray-400">
        <span className="text-gray-500">域健康：</span>
        {domainStatsExpanded ? (
          <>
            {MATURITY_ORDER.map((m) => {
              const cnt = domainStats[m] || 0;
              if (!cnt) return null;
              return (
                <span key={m} className={`px-1.5 py-0.5 rounded ${MATURITY_COLORS[m] || ''} bg-gray-700/30`}>
                  {MATURITY_LABELS[m]} {cnt}
                </span>
              );
            })}
            {Object.values(domainStats).every((v) => v === 0 || v === undefined) ? (
              <span className="text-gray-600">无数据</span>
            ) : domainStats.error ? (
              <span className="text-red-500">API 不可达</span>
            ) : null}
            <button
              type="button"
              onClick={() => setDomainStatsExpanded(false)}
              className="text-gray-600 hover:text-gray-400 ml-1"
            >
              ▲
            </button>
          </>
        ) : (
          <>
            <span className="text-gray-500">
              {MATURITY_ORDER.filter((m) => domainStats[m])
                .map((m) => `${MATURITY_LABELS[m]} ${domainStats[m]}`)
                .join('  ') || '无数据'}
            </span>
            <button
              type="button"
              onClick={() => setDomainStatsExpanded(true)}
              className="text-gray-600 hover:text-gray-400 ml-1"
            >
              ▼
            </button>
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

    {!scenarioLoading && scenarioRecommendations.length > 0 && (
      <div className="flex items-center gap-2 px-3 py-1.5 rounded bg-gray-800/50 border border-gray-700/50 text-xs">
        <span className="text-gray-500">推荐：</span>
        {scenarioRecommendations.slice(0, 3).map((r, i) => (
          <button
            key={i}
            type="button"
            title={`绑定评估域 ${r.domain_id}`}
            onClick={() => {
              const id = String(r.domain_id || '').trim();
              if (!id) return;
              onBindDomain({
                id,
                maturity: r.level || 'growing',
                skillsAvailable: Number(r.skills_available || 0),
              });
            }}
            className={`px-1.5 py-0.5 rounded cursor-pointer hover:ring-1 hover:ring-sky-500/50 ${
              r.recommendation === 'build_first'
                ? 'bg-green-900/50 text-green-400'
                : r.recommendation === 'plan_second'
                  ? 'bg-blue-900/50 text-blue-400'
                  : 'bg-gray-700/30 text-gray-500'
            }`}
          >
            {r.domain_id} {r.maturity_score || '?'}分
          </button>
        ))}
      </div>
    )}
  </>
);

export default FdeExpertChrome;
