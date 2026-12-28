/**
 * PageDataBridge — 页面 → 数字人的实时数据桥（P2-4）。
 *
 * 数字人默认只知道"当前页面叫什么"（route/label）。要让它在各画面回答
 * "当前页面上是什么状态/数值"（如诊断得分、告警数、某表单值），页面需要
 * 主动上报结构化数据。本模块提供零侵入的全局上报通道：
 *
 *   - reportPageData(route, data)   页面在数据变化时调用（useEffect 即可）
 *   - clearPageData(route)          页面卸载时清理（可选，防陈旧数据）
 *   - getPageData(route)            数字人组件读取，随 context 发送给后端
 *
 * 数据形态：普通 JSON（扁平 key-value 或嵌套对象），会被摘要后注入 LLM
 * prompt（限长），所以请上报"关键状态/数值/当前选中项"，不要塞完整列表。
 *
 * ## 防越界（与产品「当前画面三件套」对齐）
 * pageData **只报本屏会变的短事实**：绑定、进度/布尔、算好的 `*下一步`、
 * 首选去向、锁原文、列表计数。
 * **禁止**：guideGlossary 名词表、操作 howto、每页答法、「请点…」说明书、稳定规矩长文。
 * 稳定词义/机制 → CAPABILITIES / 受控 Wiki（按需 Skill）；「点哪个按钮」→ DOM（context.dom）；
 * 「下一步」→ pageData `*下一步` 字段由 Agent 读实况，不定稿答法包。
 * 例外：业务说明书画布 `*HowTo` 是给人看的 SSOT 补丁键，不进顾问定稿。
 *
 * 用法示例（某页面组件内）：
 *   useEffect(() => {
 *     reportPageData('/diagnostics', {
 *       health: 'PASS',
 *       score: 92,
 *       activeAlerts: 3,
 *       selectedTab: '架构合规',
 *     });
 *     return () => clearPageData('/diagnostics');
 *   }, [health, score, activeAlerts]);
 */
import { capturePageMap, captureVisiblePage } from './captureVisiblePage';
import type { PageMap } from './captureVisiblePage';
import {
  assertPageDataBoundary,
  sanitizePageDataBoundary,
} from './pageDataBoundary';
import { getPageInfo, PAGE_PURPOSE } from '../pageManifest';

/** 顾问上下文中的 DOM 页面地图（感知三件套·DOM，非第四数据源）。 */
export type DomPageMap = {
  route?: string;
  headings: string[];
  buttons: Array<{ label: string; disabled?: boolean; zone?: string }>;
  fields: PageMap['fields'];
  tabs: PageMap['tabs'];
  dialogs: PageMap['dialogs'];
  sparse?: boolean;
  /** 预算裁短后仍合法；禁止说「未见地图」。 */
  trimmed?: boolean;
  notes?: string[];
};

export type ConsultantPageBundle = {
  /** pageData 文本实况（不含名词表、不含地图 JSON SSOT）。 */
  pageData: string;
  /** 结构化 DOM；走 context.dom，禁止塞进可截断字符串当真相源。 */
  dom: DomPageMap | null;
};

function rankMapButtons<T extends { zone?: string }>(buttons: T[]): T[] {
  const toolbar = buttons.filter((b) => b.zone === 'toolbar');
  const rest = buttons.filter((b) => b.zone !== 'toolbar');
  return [...toolbar, ...rest];
}

function estimateDomJsonBytes(map: DomPageMap): number {
  try {
    return JSON.stringify(map).length;
  } catch {
    return Number.MAX_SAFE_INTEGER;
  }
}

/**
 * 按字节预算结构裁短 DOM 地图（永不半截 JSON）。
 *
 * Args:
 *   map: 压缩后的页面地图。
 *   cap: JSON 体积上限（字符近似）。
 */
export function trimDomPageMap(map: DomPageMap, cap: number): DomPageMap {
  const floor = Math.max(64, cap);
  let cur: DomPageMap = {
    route: map.route,
    headings: [...(map.headings || [])],
    buttons: [...(map.buttons || [])],
    fields: [...(map.fields || [])],
    tabs: [...(map.tabs || [])],
    dialogs: [...(map.dialogs || [])],
    ...(map.sparse ? { sparse: true } : {}),
    ...(map.trimmed ? { trimmed: true } : {}),
    ...(map.notes && map.notes.length ? { notes: [...map.notes] } : {}),
  };
  if (estimateDomJsonBytes(cur) <= floor) return cur;

  const markTrimmed = (m: DomPageMap): DomPageMap => ({
    ...m,
    trimmed: true,
    sparse: true,
    notes: [...(m.notes || []).filter((n) => n !== 'map_trimmed_to_budget'), 'map_trimmed_to_budget'],
  });

  const steps: Array<(m: DomPageMap) => DomPageMap> = [
    (m) => ({ ...m, fields: (m.fields || []).slice(0, 12) }),
    (m) => ({ ...m, fields: (m.fields || []).slice(0, 4) }),
    (m) => ({ ...m, fields: [] }),
    (m) => ({ ...m, dialogs: [] }),
    (m) => ({ ...m, tabs: (m.tabs || []).slice(0, 6) }),
    (m) => ({ ...m, tabs: [] }),
    (m) => ({ ...m, headings: (m.headings || []).slice(0, 6) }),
    (m) => ({ ...m, headings: (m.headings || []).slice(0, 3) }),
    (m) => markTrimmed({ ...m, buttons: rankMapButtons(m.buttons).slice(0, 28) }),
    (m) => markTrimmed({ ...m, buttons: rankMapButtons(m.buttons).slice(0, 16) }),
    (m) => markTrimmed({ ...m, buttons: rankMapButtons(m.buttons).slice(0, 8) }),
    (m) => markTrimmed({ ...m, buttons: rankMapButtons(m.buttons).slice(0, 4) }),
    (m) =>
      markTrimmed({
        route: m.route,
        headings: (m.headings || []).slice(0, 2),
        buttons: rankMapButtons(m.buttons).slice(0, 2),
        fields: [],
        tabs: [],
        dialogs: [],
      }),
  ];
  for (const step of steps) {
    cur = step(cur);
    if (estimateDomJsonBytes(cur) <= floor) return cur;
  }
  return markTrimmed({
    route: cur.route,
    headings: [],
    buttons: rankMapButtons(cur.buttons).slice(0, 1),
    fields: [],
    tabs: [],
    dialogs: [],
  });
}

/**
 * 兼容旧测：结构裁短后编码为单行（仅测试/调试；生产走 context.dom）。
 *
 * Args:
 *   map: DOM 地图。
 *   cap: 整行（含前缀）上限。
 */
export function fitPageMapJsonBlock(map: DomPageMap, cap: number): string {
  const prefix = '页面地图JSON:';
  const bodyCap = Math.max(32, cap - prefix.length);
  return `${prefix}${JSON.stringify(trimDomPageMap(map, bodyCap))}`;
}

type PageData = Record<string, unknown>;

declare global {
  interface Window {
    __AIPLAT_PAGE_DATA__?: Record<string, PageData>;
  }
}

const _listeners = new Set<() => void>();

function getStore(): Record<string, PageData> {
  if (!window.__AIPLAT_PAGE_DATA__) {
    window.__AIPLAT_PAGE_DATA__ = {};
  }
  return window.__AIPLAT_PAGE_DATA__;
}

function _notify(): void {
  _listeners.forEach((fn) => {
    try {
      fn();
    } catch {
      /* ignore */
    }
  });
}

const _LIVE_AUDIT_ID_KEYS = new Set([
  'skillId',
  'skillName',
  'agentId',
  'agentName',
  'toolId',
  'toolName',
  'mcpId',
  'mcpName',
  'auditSummary',
]);

function _isLiveAuditKey(key: string): boolean {
  return (
    key.startsWith('issue') ||
    key.startsWith('smokeIssue') ||
    key === 'smokeSummary' ||
    key === 'smokeHint' ||
    key === 'smokeAgentId' ||
    _LIVE_AUDIT_ID_KEYS.has(key)
  );
}

/** Tab/画布子组件 patch 的字段：父级 reportPageData 全量刷新时不得冲掉。 */
function _isTabPatchKey(key: string): boolean {
  if (key.startsWith('deliveryPlan')) return true;
  if (key.startsWith('diagnosisPending') || key === 'hasDiagnosisReport') return true;
  if (key === 'assessFormIsNotRequirementText') return true;
  // 业务说明书子 Tab 实况（壳刷新不得抹掉）；*HowTo 已禁，勿再保留
  return (
    key === 'domainRequiredFieldsHint' ||
    key === 'docGenSampleHeaders' ||
    key === 'domainClassNames'
  );
}

function _shouldPreserveOnReport(key: string, data: PageData): boolean {
  return !(key in data) && (_isLiveAuditKey(key) || _isTabPatchKey(key));
}

/** 上报页面数据；保留同 route 上未在本次 payload 出现的审核实况键 / Tab 补丁键。 */
export function reportPageData(route: string, data: PageData): void {
  if (!route) return;
  // 为什么：先剥除再写入，再断言——store 永不落 howto；DEV throw 逼改源
  const { cleaned, findings } = sanitizePageDataBoundary(data);
  const prev = getStore()[route] || {};
  const preserved: PageData = {};
  for (const [k, v] of Object.entries(prev)) {
    if (_shouldPreserveOnReport(k, cleaned)) preserved[k] = v;
  }
  getStore()[route] = { ...preserved, ...cleaned };
  _notify();
  if (findings.length) {
    assertPageDataBoundary(data, { route });
  }
}

/** 合并补丁到当前 route（审核弹窗用，不冲掉列表页短实况）。 */
export function patchPageData(route: string, patch: PageData): void {
  if (!route) return;
  const { cleaned, findings } = sanitizePageDataBoundary(patch);
  const prev = getStore()[route] || {};
  getStore()[route] = { ...prev, ...cleaned };
  _notify();
  if (findings.length) {
    assertPageDataBoundary(patch, { route });
  }
}

/** 清理某个 route 的页面数据（页面卸载时调用，避免陈旧数据被发送）。 */
export function clearPageData(route: string): void {
  if (!route) return;
  const store = getStore();
  delete store[route];
  _notify();
}

/** 去掉审核实况字段，保留列表页短实况上报。 */
export function clearAssetAuditPageFields(route: string): void {
  if (!route) return;
  const prev = getStore()[route];
  if (!prev) return;
  const next: PageData = {};
  for (const [k, v] of Object.entries(prev)) {
    if (!_isLiveAuditKey(k)) next[k] = v;
  }
  getStore()[route] = next;
  _notify();
}

function _isSmokeEvalKey(key: string): boolean {
  return (
    key.startsWith('smokeIssue') ||
    key === 'smokeSummary' ||
    key === 'smokeHint' ||
    key === 'smokeAgentId'
  );
}

/** Drop Eval smoke-matrix fields only (keep G2a guide + asset audit). */
export function clearSmokeEvalPageFields(route: string): void {
  if (!route) return;
  const prev = getStore()[route];
  if (!prev) return;
  const next: PageData = {};
  for (const [k, v] of Object.entries(prev)) {
    if (!_isSmokeEvalKey(k)) next[k] = v;
  }
  getStore()[route] = next;
  _notify();
}

export type AssetAuditPageKind = 'skill' | 'agent' | 'tool' | 'mcp';

/** 把 AI 审核结果写成 issue0… + *Id，供 use_page_only_brief / 小朱解读。 */
export function reportAssetAuditToPage(input: {
  route: string;
  kind: AssetAuditPageKind;
  id: string;
  name?: string;
  result: {
    issues?: AuditIssueLike[];
    summary?: {
      errors?: number;
      warnings?: number;
      info?: number;
      total?: number;
      health?: string;
    };
  } | null;
}): void {
  const { route, kind, id, name, result } = input;
  if (!route || !id) return;

  clearAssetAuditPageFields(route);

  const cleaned: PageData = {};
  if (kind === 'skill') {
    cleaned.skillId = id;
    if (name) cleaned.skillName = name;
  } else if (kind === 'agent') {
    cleaned.agentId = id;
    if (name) cleaned.agentName = name;
  } else if (kind === 'tool') {
    cleaned.toolId = id;
    if (name) cleaned.toolName = name;
  } else {
    cleaned.mcpId = id;
    if (name) cleaned.mcpName = name;
  }

  if (result) {
    const s = result.summary;
    if (s) {
      cleaned.auditSummary = `errors=${s.errors ?? 0},warnings=${s.warnings ?? 0},info=${s.info ?? 0},total=${s.total ?? 0},health=${s.health ?? ''}`;
    }
    (result.issues || []).slice(0, 8).forEach((iss, i) => {
      cleaned[`issue${i}`] = formatAuditIssueForPage(iss);
    });
  }

  patchPageData(route, cleaned);
}

/** Subscribe to page-data changes (digital human re-sends context). */
export function subscribePageData(listener: () => void): () => void {
  _listeners.add(listener);
  return () => {
    _listeners.delete(listener);
  };
}

/** 读取某个 route 的页面数据（FloatingDigitalHuman 发送 context 时调用）。 */
export function getPageData(route: string): PageData | undefined {
  return route ? getStore()[route] : undefined;
}

type AuditIssueLike = {
  severity?: string;
  category?: string;
  message?: string;
  suggestion?: string;
  create_brief?: { must_have?: string };
};

function clipFact(text: string, max: number): string {
  const t = text.replace(/\s+/g, ' ').trim();
  if (t.length <= max) return t;
  const cut = t.slice(0, max);
  const sp = Math.max(cut.lastIndexOf('。'), cut.lastIndexOf('；'), cut.lastIndexOf(' '));
  return `${sp > max * 0.55 ? cut.slice(0, sp) : cut}…`;
}

/** Prefer UI suggestion over truncated English engine message. */
export function formatAuditIssueForPage(issue: AuditIssueLike): string {
  const head = `${issue.severity || 'info'}/${issue.category || 'issue'}`;
  const suggestion = (issue.suggestion || '').trim();
  const must = (issue.create_brief?.must_have || '').trim();
  if (suggestion) {
    return clipFact(`${head}: ${suggestion}${must ? `；应具备:${must}` : ''}`, 320);
  }
  return clipFact(`${head}: ${issue.message || ''}`, 280);
}

/** 页面字段 → 中文短名（全场景注入；避免模型把 camelCase 念给用户）。 */
const PAGE_FIELD_LABELS: Record<string, string> = {
  screen: '本页说明',
  activeTab: '当前页签',
  hasCustomer: '已选客户',
  customerName: '客户名',
  customerNamespace: '客户命名空间',
  customerListCount: '客户数',
  customerList: '客户列表',
  customerListSummary: '客户列表摘要',
  customerListDuplicateHint: '客户列表提示',
  hasDomain: '已选业务域',
  domainId: '域 ID',
  hasDiagnosis: '已跑问题重构',
  hasPoc: '已跑验证价值',
  hasDeploy: '已有平台离线包',
  canaryPassed: '评测护栏通过',
  adopted: '已验收移交',
  deliveryPlanHowTo: '生成计划怎么做',
  deliveryPlanNeedsDiagnosis: '生成计划是否要先诊断',
  deliveryPlanGate0HowTo: '进场确认怎么做',
  deliveryPlanFactoryHowTo: '应用工厂并行怎么做',
  deliveryPlanNextStep: '交付计划下一步',
  planPrimaryAction: '本屏首选去向',
  planNextPhase: '计划下一步阶段',
  deliveryPlanHasExisting: '已有交付计划',
  deliveryPlanProgressPct: '交付计划完成度',
  deliveryPlanDoneStatus: '交付计划是否做完',
  deliveryPlanUploadedName: '已上传需求文件',
  deliveryPlanClearUploadHowTo: '清除已载入需求怎么做',
  deliveryPlanWhereToLookHowTo: '阶段交付物验收在哪看',
  deliveryPlanClaimCheckHowTo: '宣称边界落点怎么核',
  deliveryPlanPhaseOutline: '交付计划阶段大纲',
  deliveryPlanHonestyLocks: '交付计划诚实锁',
  deliveryPlanHonestyEditHowTo: '诚实锁怎么改',
  deliveryPlanReadyToGenerate: '可以点生成计划',
  deliveryPlanPassWhen: '当前步过关标准',
  deliveryPlanReviewLenses: '四轮评审摘要',
  fdeActiveCapabilityGap: '本步主能力缺口',
  fdeSquadRolesSummary: '拼组认领摘要',
  fdeAdoptionBrief: '采用信号摘要',
  fdeAdoptionGoLiveGate: '采用上线诚实门',
  fdeRelayHealth: '三道接力健康',
  fdeStepProgrammability: '本步可编程性',
  fdeScenarioEvalBrief: '场景Eval摘要',
  fdeEntryThreeBrief: '进场三问摘要',
  fdeFieldObsBrief: '现场观察摘要',
  fdeFieldObsWarn: '翻译缺现场观察警示',
  fdeAgentEvalWarn: '可交Agent但无Eval警示',
  fdeAgentEntryThreeWarn: '可交Agent但三问未齐警示',
  fdeOntologyLayersBrief: 'AI-Native三层摘要',
  fdeLegacyBoundaryBrief: 'CRM/ERP旁路边界',
  fdeAiNativeHonestyGate: 'AI-Native生产诚实门',
  fdeBackpropBrief: '现场回灌摘要',
  hasDiagnosisReport: '已有诊断报告',
  diagnosisPendingConfirmCount: '诊断报告待确认条数',
  diagnosisPendingConfirmSummary: '诊断报告待确认摘要',
  assessFormIsNotRequirementText: '评估表单不是规格原文',
  navMode: '导航模式',
  navModeLabel: '导航模式名',
  // 遗留键标签（只读历史文本；新上报会被 boundary 剥掉）
  structureHowTo: '结构怎么改',
  plotHowTo: '情节怎么改',
  reasoningPathHowTo: '推理路径怎么改',
  fillRelationHowTo: '补关系怎么做',
  domainRequiredFieldsHint: '本域必填字段',
  docGenSampleHeaders: '从文档表示例表头',
  domainClassNames: '本域类名',
  pendingCount: '待批提案数',
  appliedCount: '已应用提案数',
  experimentCount: '试验数',
  oldestPendingAgeHours: '最久待批小时',
  goalMetCount: '达标目标数',
  goalTotal: '目标总数',
  timelineCount: '时间线条数',
  seriesGoalCount: '曲线域数',
  e5Claimed: '宣称E5',
  feedsProductionRouting: '改生产选模',
  guideCatalog: '本页目录',
  issueGuide: '审核指引',
  skillId: 'Skill',
  skillName: 'Skill 名',
  toolId: 'Tool',
  mcpId: 'MCP',
  agentId: 'Agent',
  auditSummary: '审核摘要',
  totalSkills: 'Skill 数',
  totalTools: 'Tool 数',
  totalAgents: 'Agent 数',
  totalTeams: '团队数',
  hasCreateTeam: '有新建团队按钮',
  createTeamEntry: '新建团队入口',
  health: '健康状态',
  score: '得分',
  selectedTab: '当前页签',
  tabTitle: '当前页签名',
  route: '路由',
  what: '本页做什么',
  why: '为什么有这页',
  can: '本页能做什么',
  not: '本页不能宣称',
  honesty: '诚实边界',
  upstream: '上游模式',
  accuracyClaim: 'accuracy_claim',
  selectedRunner: '当前 runner',
  runnerTitle: 'runner 名',
  selectedProject: '当前项目',
  selectedProjectPhase: '当前项目阶段',
  selectedStageLabel: '当前卡住阶段',
  selectedHopLine: '当前 hop 实况',
  selectedWhyStuck: '当前卡住原因',
  projectCount: '项目数',
  deployedAppCount: '已部署应用数',
  stageCount: '阶段数',
  factoryStatusLine: '工厂状态一行',
  running: '跑中数',
  done: '完成数',
  failed: '失败数',
  paused: '暂停数',
  awaitingApproval: '待人审',
  stuckHintCount: '卡住提示数',
  stuckHints: '卡住提示',
  avgPassRate: '通过率',
  应用工厂下一步: '应用工厂下一步',
  factoryStopHint: '工厂如何停止',
  projectsBrief: '项目简表',
  draftDesc: '草稿描述',
};

function friendlyPageValue(v: unknown): string {
  if (typeof v === 'boolean') return v ? '是' : '否';
  if (typeof v === 'object' && v !== null) return JSON.stringify(v);
  return String(v);
}

function _pageDataKeyPriority(key: string): number {
  // 数字越小越靠前——截断预算时优先保住顾问定稿依赖的实况
  if (key.startsWith('diagnosisPending') || key === 'hasDiagnosisReport') return 0;
  // 为什么：评测中心等页签/用法键须先于一般字段，否则「在哪/怎么用」无据
  if (
    key === 'route' ||
    key === 'selectedTab' ||
    key === 'tabTitle' ||
    key === 'what' ||
    key === 'can' ||
    key === 'why' ||
    key === 'not' ||
    key === 'honesty' ||
    key === 'selectedRunner' ||
    key === 'runnerTitle' ||
    key === 'screen'
  ) {
    return 0;
  }
  // 为什么：工厂状态题审计摘仅 ~400 字；短计数/hop 须压过 projectsBrief 等长字段
  if (
    key === 'factoryStatusLine' ||
    key === '应用工厂下一步' ||
    key === 'factoryStopHint' ||
    key === 'projectCount' ||
    key === 'deployedAppCount' ||
    key === 'running' ||
    key === 'done' ||
    key === 'failed' ||
    key === 'paused' ||
    key === 'awaitingApproval' ||
    key === 'stuckHintCount' ||
    key === 'selectedProject' ||
    key === 'selectedProjectPhase' ||
    key === 'selectedStageLabel' ||
    key === 'selectedHopLine' ||
    key === 'selectedWhyStuck'
  ) {
    return 0;
  }
  if (key.startsWith('deliveryPlan') || key === 'planPrimaryAction') return 1;
  // AI-Native / 拼组 / Eval / 诚实门：小朱 stance 定稿依赖
  if (
    key.startsWith('fdeSquad') ||
    key.startsWith('fdeOntology') ||
    key.startsWith('fdeLegacy') ||
    key.startsWith('fdeAiNative') ||
    key.startsWith('fdeBackprop') ||
    key.startsWith('fdeScenario') ||
    key.startsWith('fdeEntry') ||
    key.startsWith('fdeField') ||
    key.startsWith('fdeRelay') ||
    key.startsWith('fdeActive') ||
    key.startsWith('fdeStep') ||
    key.startsWith('fdeAgent') ||
    key.startsWith('fdeAdoption') ||
    key === 'fdeAdoptionGoLiveGate'
  ) {
    return 1;
  }
  if (key === 'guideGlossary' || key === 'guideCatalog') return 2;
  return 5;
}

/** 页面数据转紧凑文本摘要（供后端注入 prompt，限长）。 */
export function pageDataToText(data: PageData | undefined, maxLen = 1400): string {
  if (!data) return '';
  const budget = maxLen;
  const lines: string[] = [];
  const entries = Object.entries(data).sort(
    ([a], [b]) => _pageDataKeyPriority(a) - _pageDataKeyPriority(b),
  );
  for (const [k, v] of entries) {
    if (k === 'consultantGuides' || k === 'guideGlossary') continue; // 已废弃
    if (v === undefined || v === null || v === '') continue;
    const val = friendlyPageValue(v);
    const label = PAGE_FIELD_LABELS[k] || k;
    // issue*/guide*/smoke* allow longer facts (Eval smoke matrix for 小朱).
    const cap =
      k === 'guideCatalog'
        ? 3600
        : k.startsWith('issue') ||
            k.startsWith('guide') ||
            k.startsWith('smoke') ||
            k.startsWith('customerList') ||
            k.startsWith('deliveryPlan') ||
            k.startsWith('diagnosisPending') ||
            k.startsWith('fdeSquad') ||
            k.startsWith('fdeOntology') ||
            k.startsWith('fdeLegacy') ||
            k.startsWith('fdeAiNative') ||
            k.startsWith('fdeBackprop') ||
            k.startsWith('fdeScenario') ||
            k.startsWith('fdeEntry') ||
            k.startsWith('fdeField') ||
            k.startsWith('fdeRelay') ||
            k.startsWith('fdeActive') ||
            k.startsWith('fdeStep') ||
            k.startsWith('fdeAgent') ||
            k.startsWith('fdeAdoption')
          ? 900
          : 120;
    if (val.length > cap) {
      lines.push(`${label}: ${val.slice(0, cap)}…`);
    } else {
      lines.push(`${label}: ${val}`);
    }
  }
  if (lines.length === 0) return '';
  let text = lines.join('；');
  if (text.length > budget) {
    text = text.slice(0, budget) + '…';
  }
  return text;
}

export function mergeConsultantPageText(
  reported: string,
  snapshot: string,
  maxLen = 2000,
): string {
  const text = [reported, snapshot].filter((s) => Boolean(s && s.trim())).join('\n');
  if (text.length > maxLen) return `${text.slice(0, maxLen)}…`;
  return text;
}

/**
 * 顾问上下文 Bundle：DOM 独立对象 + pageData 文本实况。
 *
 * 感知三件套：DOM（本字段）+ pageData（隐形短事实）+ 知识层（按需 Skill）。
 * 不注入 guideGlossary；不把地图 JSON 嵌进可截断文本当真相源。
 *
 * Args:
 *   route: 当前路由。
 *   maxLen: pageData 文本预算。
 *   question: 保留形参以兼容旧调用（不再用于裁名词表）。
 */
export function consultantPageBundle(
  route: string,
  maxLen = 2000,
  question = '',
): ConsultantPageBundle {
  void question;
  const data = getPageData(route);
  const hasEditorFacts = Boolean(
    data &&
      (data.issue0 ||
        data.smokeIssue0 ||
        data.skillId ||
        data.toolId ||
        data.mcpId ||
        data.agentId),
  );
  const totalBudget = Math.max(maxLen, 2000);

  const pageMap = capturePageMap(route);
  const compact: DomPageMap = {
    route: pageMap.route || route,
    headings: pageMap.headings,
    buttons: pageMap.buttons.map((b) => ({
      label: b.label,
      ...(b.disabled ? { disabled: true } : {}),
      ...(b.zone ? { zone: b.zone } : {}),
    })),
    fields: pageMap.fields,
    tabs: pageMap.tabs,
    dialogs: pageMap.dialogs,
    ...(pageMap.sparse ? { sparse: true } : {}),
    ...(pageMap.notes.length ? { notes: pageMap.notes } : {}),
  };
  const dom = trimDomPageMap(compact, 6000);

  const meta = getPageInfo(route);
  const purpose =
    (meta?.purpose && String(meta.purpose).trim()) ||
    PAGE_PURPOSE[route] ||
    (typeof data?.purpose === 'string' ? data.purpose : '') ||
    '';
  const orientParts = [
    `路由: ${route}`,
    meta?.label ? `页名: ${meta.label}` : '',
    purpose ? `本页目的: ${purpose}` : '',
  ].filter(Boolean);
  const orientBlock = orientParts.join('；');

  const visibleBudget = hasEditorFacts ? 0 : Math.min(1000, Math.floor(totalBudget * 0.35));
  const visiblePart = visibleBudget > 0 ? captureVisiblePage(visibleBudget) : '';

  const used =
    (orientBlock ? orientBlock.length + 1 : 0) + (visiblePart ? visiblePart.length + 1 : 0);
  const reportedBudget = Math.max(300, totalBudget - used - 20);
  // 已废弃：guideGlossary / consultantGuides 不进顾问文本
  const restData =
    data
      ? Object.fromEntries(
          Object.entries(data).filter(
            ([k]) =>
              k !== 'guideGlossary' &&
              k !== 'consultantGuides' &&
              k !== 'route' &&
              k !== 'purpose' &&
              !(k === 'screen' && purpose),
          ),
        )
      : data;
  const reported = pageDataToText(restData, reportedBudget);

  const parts = [orientBlock, visiblePart, reported].filter((s) => Boolean(s && s.trim()));
  let text = parts.join('\n');
  if (text.length > totalBudget) {
    // 只裁文本实况；DOM 在独立字段，不受影响
    text = `${text.slice(0, totalBudget - 1)}…`;
  }
  return { pageData: text, dom };
}

/**
 * 兼容旧调用：只返回 pageData 文本；DOM 请用 consultantPageBundle().dom。
 *
 * Args:
 *   route: 当前路由。
 *   maxLen: 文本预算。
 *   question: 兼容旧形参。
 */
export function consultantPagePayload(
  route: string,
  maxLen = 2000,
  question = '',
): string {
  return consultantPageBundle(route, maxLen, question).pageData;
}
