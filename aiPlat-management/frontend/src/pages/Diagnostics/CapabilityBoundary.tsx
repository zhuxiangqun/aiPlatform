import { useEffect, useState } from 'react';
import { BarChart3, ChevronDown, ChevronRight, AlertTriangle, CheckCircle, X, Circle, Zap, BookOpen, Database } from 'lucide-react';
import {
  FDE_PLATFORM_PLACEHOLDER_DOMAINS,
  INDUSTRY_DOMAIN_MAP,
  type SpecDomainRecommendation,
} from './fdeTypes';

type Maturity = 'seeding' | 'growing' | 'building' | 'stable' | 'production-ready';

interface DomainMetrics {
  wiki_entities: number;
  wiki_relations: number;
  skills_available: number;
  skills_enabled: number;
  golden_queries: number;
  golden_query_pass_rate: number;
  adopted_count: number;
  last_ingest_at: string | null;
  domain_prompt_ready: boolean;
  seed_data_ready: boolean;
  graph_traversal_depth: number;
  cross_domain_links: number;
}

interface DomainSkill {
  name: string;
  execution_type: string;
  triggers: string[];
  pass_rate: number;
  total_executions: number;
  last_executed_at: string | null;
}

interface KnownGap {
  severity: 'critical' | 'high' | 'medium' | 'low';
  gap: string;
  mitigation: string;
}

interface DomainData {
  name: string;
  maturity: Maturity | string;
  metrics: DomainMetrics;
  skills: DomainSkill[];
  known_gaps: KnownGap[];
  recommend_next: string[];
  recommend_platform?: string[];
}

interface CapabilityBoundaryData {
  version: string;
  generated_at: string;
  overall_maturity: string;
  summary: {
    total_domains: number;
    seeding_domains: number;
    growing_domains?: number;
    building_domains: number;
    stable_domains: number;
    production_ready_domains: number;
    domains_with_no_data: number;
    total_unwired_skills: number;
    total_domain_skills: number;
  };
  domains: Record<string, DomainData>;
}

type MaturityStyle = { label: string; color: string; bg: string; order: number };

const MATURITY_CONFIG: Record<Maturity, MaturityStyle> = {
  'production-ready': { label: '生产就绪', color: 'text-green-400', bg: 'bg-green-500/20', order: 0 },
  stable: { label: '稳定', color: 'text-blue-400', bg: 'bg-blue-500/20', order: 1 },
  building: { label: '构建中', color: 'text-yellow-400', bg: 'bg-yellow-500/20', order: 2 },
  growing: { label: '成长中', color: 'text-cyan-400', bg: 'bg-cyan-500/20', order: 3 },
  seeding: { label: '播种中', color: 'text-gray-400', bg: 'bg-gray-500/20', order: 4 },
};

const FALLBACK_MATURITY: MaturityStyle = {
  label: '未知',
  color: 'text-gray-400',
  bg: 'bg-gray-500/20',
  order: 99,
};

function maturityStyle(level: string | undefined | null): MaturityStyle {
  if (level && level in MATURITY_CONFIG) {
    return MATURITY_CONFIG[level as Maturity];
  }
  return FALLBACK_MATURITY;
}

const SEVERITY_CONFIG: Record<string, { icon: any; color: string }> = {
  critical: { icon: X, color: 'text-red-400 bg-red-500/10' },
  high: { icon: AlertTriangle, color: 'text-orange-400 bg-orange-500/10' },
  medium: { icon: Circle, color: 'text-yellow-400 bg-yellow-500/10' },
  low: { icon: Circle, color: 'text-blue-400 bg-blue-500/10' },
};

interface CapabilityBoundaryProps {
  readonly industry?: string | null;
  /** 当前 FDE 客户（域名≠客户名；勿把「江苏锁安」当成已选客户） */
  readonly customerName?: string | null;
  readonly customerNamespace?: string | null;
  /** 当前 FDE 已选业务域 — 置顶并默认展开，避免 20+ 域淹没交付建议 */
  readonly focusDomainId?: string | null;
  /** ① 规格理解得到的本体适配推荐（优先于行业 map） */
  readonly specRecommendation?: SpecDomainRecommendation | null;
  readonly specRecommendLoading?: boolean;
  readonly onSelect?: ((domain: { id: string; maturity: string; skillsAvailable: number }) => void) | null;
}

const CapabilityBoundary: React.FC<CapabilityBoundaryProps> = ({
  industry,
  customerName,
  customerNamespace,
  focusDomainId,
  specRecommendation,
  specRecommendLoading,
  onSelect,
}) => {
  const [data, setData] = useState<CapabilityBoundaryData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [l6Status, setL6Status] = useState<{[k: string]: boolean}>({});
  const [onlyFocus, setOnlyFocus] = useState(!!focusDomainId);

  useEffect(() => {
    fetch('/api/core/diagnostics/capability-boundary')
      .then(r => r.json())
      .then(d => { setData(d); setLoading(false); })
      .catch(e => { setError(e.message); setLoading(false); });
    // Phase 39-41: fetch L6 capability status from system overview
    fetch('/api/core/system/overview')
      .then(r => r.json())
      .then(d => {
        const live = d.live || {};
        setL6Status({
          goal_decomposition: live.goal_decomposition?.enabled ?? false,
          deploy_engine: live.deploy_engine?.enabled ?? false,
          discovery: live.discovery?.enabled ?? false,
        });
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!focusDomainId) return;
    setOnlyFocus(true);
    setExpanded((prev) => ({ ...prev, [focusDomainId]: true }));
  }, [focusDomainId]);

  useEffect(() => {
    const sid =
      specRecommendation?.decision === 'bind_existing'
        ? String(specRecommendation.domain_id || '').trim()
        : '';
    if (!sid) return;
    setExpanded((prev) => ({ ...prev, [sid]: true }));
  }, [specRecommendation?.decision, specRecommendation?.domain_id]);

  const toggleExpand = (id: string) => {
    setExpanded(prev => ({ ...prev, [id]: !prev[id] }));
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-400" />
      </div>
    );
  }

  if (error || !data || !data.domains) {
    return (
      <div className="flex items-center justify-center h-64 text-red-400">
        <AlertTriangle className="w-5 h-5 mr-2" />
        {error || '无法加载能力边界数据（API 未就绪）'}
      </div>
    );
  }

  const specBindId =
    specRecommendation?.decision === 'bind_existing' && specRecommendation.domain_id
      ? specRecommendation.domain_id
      : '';
  const industryHits =
    industry
      ? INDUSTRY_DOMAIN_MAP[industry.toLowerCase()] || INDUSTRY_DOMAIN_MAP[industry] || []
      : [];

  const sortedDomains = Object.entries(data.domains || {})
    .filter(([id]) => {
      if (!onlyFocus || !focusDomainId) return true;
      return id === focusDomainId;
    })
    .sort(([idA, a], [idB, b]) => {
      if (focusDomainId) {
        if (idA === focusDomainId) return -1;
        if (idB === focusDomainId) return 1;
      }
      if (specBindId) {
        if (idA === specBindId) return -1;
        if (idB === specBindId) return 1;
      }
      return maturityStyle(a.maturity).order - maturityStyle(b.maturity).order;
    });

  const allSeeding = sortedDomains.length > 0 && sortedDomains.every(
    ([, d]) => d.maturity === 'seeding'
  );

  if (allSeeding && !focusDomainId) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center space-y-4">
        <Database className="w-10 h-10 text-gray-600" />
        <div className="text-sm text-gray-400 max-w-md">
          系统中还没有业务域数据。首次进场时所有域都处于播种阶段——这是正常状态。
        </div>
        <div className="text-xs text-gray-500 max-w-md space-y-2">
          <p>
            下一步：打开侧边栏「知识 → 业务说明书」，
            选择与客户行业最接近的域，从文档生成并确认写入知识图。
          </p>
          <p>FDE 主路径仍是 ①客户 → ②选域 → ③诊断，不必先补 Skill / Golden Query。</p>
        </div>
      </div>
    );
  }

  const focusMeta = focusDomainId ? data.domains[focusDomainId] : null;

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-gray-700/50 bg-gray-900/40 px-4 py-2.5 text-xs text-gray-400">
        {customerName ? (
          <>
            为客户{' '}
            <span className="text-emerald-200 font-medium">{customerName}</span>
            {customerNamespace ? (
              <span className="font-mono text-[10px] text-gray-500 ml-1">({customerNamespace})</span>
            ) : null}{' '}
            选交付域。下方列表是<strong className="text-gray-300 font-normal">全平台业务域目录</strong>
            （如「江苏锁安」是 lock-service 域的显示名），不是客户档案。有①规格时优先「按规格理解选用业务域」。
          </>
        ) : (
          <>请先在①选用客户；本页列出全平台业务域，点选一行即绑定为当前客户的已选业务域。</>
        )}
      </div>
      {(specRecommendLoading || specRecommendation) && (
        <div className="rounded-lg border border-emerald-700/40 bg-emerald-950/20 px-4 py-3 space-y-2">
          <div className="text-sm text-emerald-100 font-medium">
            {specRecommendLoading ? '正在按规格理解选用业务域…' : '按规格理解选用业务域'}
          </div>
          {!specRecommendLoading && specRecommendation ? (
            <>
              <div className="text-[11px] text-gray-300 leading-relaxed whitespace-pre-wrap">
                {specRecommendation.reason || '（无理由）'}
              </div>
              <div className="flex flex-wrap items-center gap-2 text-[11px]">
                {specRecommendation.decision === 'bind_existing' && specBindId ? (
                  <>
                    <span className="text-emerald-300">
                      推荐绑定{' '}
                      <span className="font-mono">{specBindId}</span>
                      {typeof specRecommendation.confidence === 'number'
                        ? ` · 置信 ${(specRecommendation.confidence * 100).toFixed(0)}%`
                        : ''}
                    </span>
                    {focusDomainId &&
                      focusDomainId !== specBindId &&
                      !FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(focusDomainId) && (
                        <span className="text-amber-200/90">
                          （Profile/当前已绑 {focusDomainId}；规格更适 {specBindId}）
                        </span>
                      )}
                    {data.domains[specBindId] && onSelect ? (
                      <button
                        type="button"
                        className="text-sky-300 hover:text-sky-200 underline-offset-2 hover:underline"
                        onClick={() =>
                          onSelect({
                            id: specBindId,
                            maturity: data.domains[specBindId].maturity,
                            skillsAvailable: data.domains[specBindId].metrics.skills_available,
                          })
                        }
                      >
                        按规格理解选用 →
                      </button>
                    ) : null}
                  </>
                ) : (
                  <span className="text-amber-200">
                    建议新建域
                    {specRecommendation.create_meta?.name
                      ? `「${specRecommendation.create_meta.name}」`
                      : ''}
                    （无合适已有本体）— 可用上方「新建域」插段，创建后本页灌规格。
                  </span>
                )}
              </div>
            </>
          ) : null}
        </div>
      )}
      {focusDomainId && FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(focusDomainId) && (
        <div className="rounded-lg border border-amber-700/50 bg-amber-950/25 px-4 py-2.5 text-xs text-amber-100/90 flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-400" />
          <span>
            当前绑定的是平台占位域 <span className="font-mono">{focusDomainId}</span>
            ，不适合作为客户交付默认。请按规格选用业务域，或新建域。
          </span>
        </div>
      )}
      {focusDomainId && (
        <div className="rounded-lg border border-sky-700/40 bg-sky-950/25 px-4 py-3 space-y-2">
          <div className="text-sm text-sky-100 font-medium">
            {customerName ? (
              <span className="text-emerald-200/90 font-normal mr-2">{customerName} →</span>
            ) : null}
            当前交付域：{focusMeta?.name || focusDomainId}
            <span className="ml-2 font-mono text-[11px] text-gray-500">{focusDomainId}</span>
          </div>
          <div className="text-[11px] text-gray-400 leading-relaxed">
            「{focusMeta?.name || focusDomainId}」是业务域，不是客户名。FDE 主路径看上方进度条（通常下一步是③问题重构）。
            下面「交付下一步」才是图数据缺口；Skill / Golden 在「平台完善（可选）」，不是进场阻塞。
          </div>
          <div className="flex items-center gap-3 text-[11px]">
            <button
              type="button"
              onClick={() => setOnlyFocus((v) => !v)}
              className="text-sky-300 hover:text-sky-200 underline-offset-2 hover:underline"
            >
              {onlyFocus ? '显示全部域' : '只看当前交付域'}
            </button>
            <a
              href={`/knowledge/business?tab=factory&domain=${encodeURIComponent(focusDomainId)}`}
              className="text-emerald-300/90 hover:text-emerald-200"
            >
              去业务说明书补图 →
            </a>
          </div>
        </div>
      )}

      {/* Summary bar */}
      <div className="grid grid-cols-5 gap-3">
        {(['production-ready', 'stable', 'building', 'growing', 'seeding'] as Maturity[]).map(m => {
          const style = maturityStyle(m);
          const summaryKey = `${m.replace(/-/g, '_')}_domains` as keyof typeof data.summary;
          return (
            <div key={m} className={`rounded-lg p-3 ${style.bg} border border-white/10`}>
              <div className={`text-lg font-bold ${style.color}`}>
                {data.summary[summaryKey] ?? 0}
              </div>
              <div className="text-xs text-gray-400 mt-1">{style.label}</div>
            </div>
          );
        })}
      </div>

      {/* Phase 39-41: L6 自主能力状态 */}
      {(l6Status.goal_decomposition !== undefined || l6Status.deploy_engine !== undefined) && (
        <div className="grid grid-cols-3 gap-3">
          <div className={`rounded-lg p-3 border ${l6Status.goal_decomposition ? 'bg-purple-500/10 border-purple-500/30' : 'bg-gray-800/30 border-gray-700/30'}`}>
            <div className={`text-sm font-bold ${l6Status.goal_decomposition ? 'text-purple-400' : 'text-gray-500'}`}>
              {l6Status.goal_decomposition ? '已启用' : '未启用'}
            </div>
            <div className="text-xs text-gray-400 mt-1">目标分解</div>
          </div>
          <div className={`rounded-lg p-3 border ${l6Status.deploy_engine ? 'bg-purple-500/10 border-purple-500/30' : 'bg-gray-800/30 border-gray-700/30'}`}>
            <div className={`text-sm font-bold ${l6Status.deploy_engine ? 'text-purple-400' : 'text-gray-500'}`}>
              {l6Status.deploy_engine ? '已启用' : '未启用'}
            </div>
            <div className="text-xs text-gray-400 mt-1">自主部署</div>
          </div>
          <div className={`rounded-lg p-3 border ${l6Status.discovery ? 'bg-purple-500/10 border-purple-500/30' : 'bg-gray-800/30 border-gray-700/30'}`}>
            <div className={`text-sm font-bold ${l6Status.discovery ? 'text-purple-400' : 'text-gray-500'}`}>
              {l6Status.discovery ? '已启用' : '未启用'}
            </div>
            <div className="text-xs text-gray-400 mt-1">外部发现</div>
          </div>
        </div>
      )}

      {/* Domain cards */}
      <div className="space-y-3">
         {sortedDomains.map(([id, domain]) => {
           const mc = maturityStyle(domain.maturity);
           const isExpanded = expanded[id] ?? false;
           const isFocus = !!focusDomainId && id === focusDomainId;
           const isSpecRecommended = !!specBindId && id === specBindId;
           const isIndustryRecommended =
             !isSpecRecommended && industryHits.includes(id);
           const isPlaceholder = FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(id);
           const platformRecs = domain.recommend_platform || [];

           return (
             <div key={id} className={`rounded-lg bg-gray-800/50 border overflow-hidden ${
               isFocus
                 ? 'border-sky-500/60'
                 : isSpecRecommended
                   ? 'border-emerald-500/60'
                   : isIndustryRecommended
                     ? 'border-green-500/50'
                     : isPlaceholder
                       ? 'border-amber-700/40'
                       : 'border-gray-700/50'
             }`}>
               {/* Header — clickable */}
               <div
                 className="flex items-center justify-between px-4 py-3 cursor-pointer hover:bg-gray-800/70"
                 onClick={() => { toggleExpand(id); onSelect?.({ id, maturity: domain.maturity, skillsAvailable: domain.metrics.skills_available }); }}
               >
                 <div className="flex items-center gap-3">
                   {isExpanded ? <ChevronDown className="w-4 h-4 text-gray-500" /> : <ChevronRight className="w-4 h-4 text-gray-500" />}
                   <span className="font-medium text-gray-200">{domain.name}</span>
                   {isFocus && <span className="text-[10px] bg-sky-500/20 text-sky-300 px-1.5 py-0.5 rounded-full">当前交付</span>}
                   {isSpecRecommended && (
                     <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-1.5 py-0.5 rounded-full">
                       规格推荐
                     </span>
                   )}
                   {isIndustryRecommended && !isFocus && (
                     <span className="text-[10px] bg-green-500/20 text-green-400 px-1.5 py-0.5 rounded-full">
                       行业提示
                     </span>
                   )}
                   {isPlaceholder && (
                     <span className="text-[10px] bg-amber-500/15 text-amber-300 px-1.5 py-0.5 rounded-full">
                       平台占位
                     </span>
                   )}
                   <span className={`text-xs px-2 py-0.5 rounded-full ${mc.bg} ${mc.color}`}>
                    {mc.label}
                  </span>
                </div>
                <div className="flex items-center gap-4 text-xs text-gray-400">
                  <span className="flex items-center gap-1"><Database className="w-3 h-3" />{domain.metrics.wiki_entities}</span>
                  <span className="flex items-center gap-1 text-gray-500">边 {domain.metrics.wiki_relations}</span>
                  <span className="flex items-center gap-1"><Zap className="w-3 h-3" />{domain.metrics.skills_available}</span>
                  <span className="flex items-center gap-1"><BookOpen className="w-3 h-3" />{domain.metrics.golden_queries}</span>
                </div>
              </div>

              {/* Expanded panel */}
              {isExpanded && (
                <div className="px-4 pb-4 space-y-4 border-t border-gray-700/50 pt-3">
                  {/* Metrics grid */}
                  <div className="grid grid-cols-4 gap-2">
                    <MetricBox label="wiki实体" value={domain.metrics.wiki_entities} />
                    <MetricBox label="图谱关系" value={domain.metrics.wiki_relations} />
                    <MetricBox label="可用SKILL" value={`${domain.metrics.skills_available}`} />
                    <MetricBox label="通过率" value={`${(domain.metrics.golden_query_pass_rate * 100).toFixed(0)}%`} />
                    <MetricBox label="Gold Qs" value={domain.metrics.golden_queries} />
                    <MetricBox label="采纳数" value={domain.metrics.adopted_count} />
                    <MetricBox label="遍历深度" value={domain.metrics.graph_traversal_depth} />
                    <MetricBox label="跨域链接" value={domain.metrics.cross_domain_links} />
                  </div>

                  {/* Skills */}
                  {domain.skills.length > 0 && (
                    <div>
                      <div className="text-xs font-semibold text-gray-400 mb-2">领域SKILL</div>
                      {domain.skills.map(s => (
                        <div key={s.name} className="flex items-center justify-between py-1.5 px-2 rounded bg-gray-700/30 text-xs">
                          <span className="text-gray-300">{s.name}</span>
                          <span className="text-gray-500">{s.execution_type} | {s.triggers.slice(0, 2).join(', ')}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Known gaps */}
                  {domain.known_gaps.length > 0 && (
                    <div>
                      <div className="text-xs font-semibold text-gray-400 mb-2">已知缺口</div>
                      <div className="space-y-1.5">
                        {domain.known_gaps.map((g, i) => {
                          const sc = SEVERITY_CONFIG[g.severity] || SEVERITY_CONFIG.low;
                          const Icon = sc.icon;
                          return (
                            <div key={i} className={`flex items-start gap-2 p-2 rounded text-xs ${sc.color}`}>
                              <Icon className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                              <div>
                                <div>{g.gap}</div>
                                <div className="text-gray-500 mt-0.5">{g.mitigation}</div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Delivery recommendations */}
                  {domain.recommend_next.length > 0 && (
                    <div>
                      <div className="text-xs font-semibold text-amber-300/90 mb-2">交付下一步（优先）</div>
                      <ul className="space-y-1">
                        {domain.recommend_next.map((rec, i) => (
                          <li key={i} className="text-xs text-amber-100/90 flex items-start gap-1">
                            <span className="text-amber-400 mt-0.5">→</span>
                            {rec}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Platform hygiene — collapsed by default via details */}
                  {platformRecs.length > 0 && (
                    <details className="rounded border border-gray-700/50 bg-gray-900/40">
                      <summary className="cursor-pointer select-none px-2.5 py-1.5 text-xs text-gray-500 hover:text-gray-300">
                        平台完善（可选 · 非交付阻塞）· {platformRecs.length} 项
                      </summary>
                      <ul className="px-2.5 pb-2 space-y-1">
                        {platformRecs.map((rec, i) => (
                          <li key={i} className="text-xs text-gray-500 flex items-start gap-1">
                            <span className="text-gray-600 mt-0.5">·</span>
                            {rec}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

const MetricBox: React.FC<{ label: string; value: string | number }> = ({ label, value }) => (
  <div className="bg-gray-700/30 rounded p-2 text-center">
    <div className="text-lg font-bold text-gray-200">{value}</div>
    <div className="text-[10px] text-gray-500">{label}</div>
  </div>
);

export default CapabilityBoundary;
