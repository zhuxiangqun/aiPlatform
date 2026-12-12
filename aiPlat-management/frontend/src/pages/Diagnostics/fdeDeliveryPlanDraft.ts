/**
 * 交付计划需求草稿（本浏览器 localStorage，同机多窗口共享）。
 *
 * 为何不用 sessionStorage：建域深链 target=_blank 会开新标签，session 按窗口隔离，
 * 新窗只有服务端文件名 → 假「已载入 0 字」，原窗正文仍在。localStorage 同 origin 共享。
 *
 * 服务端 generate 仍只落 text_sha256 / 文件名，不存规格原文。
 */

export const FDE_DELIVERY_PLAN_DRAFT_PREFIX = 'aiplat.fde.delivery_plan_draft.v1:';
export const FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS = 200_000;

export type FdeDeliveryPlanDraft = {
  title: string;
  requirementText: string;
  uploadedName: string | null;
  inputMode: 'paste' | 'upload';
};

export function fdeDeliveryPlanDraftKey(ns: string): string {
  return `${FDE_DELIVERY_PLAN_DRAFT_PREFIX}${ns}`;
}

function parseDraftRaw(raw: string | null): FdeDeliveryPlanDraft | null {
  if (!raw) return null;
  try {
    const d = JSON.parse(raw) as Partial<FdeDeliveryPlanDraft>;
    if (typeof d.requirementText !== 'string') return null;
    const requirementText = d.requirementText.slice(0, FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS);
    // 只有文件名、没有正文 → 视为陈旧；不当作已载入
    const uploadedName =
      typeof d.uploadedName === 'string' && requirementText.trim().length > 0
        ? d.uploadedName
        : null;
    return {
      title: typeof d.title === 'string' ? d.title : '',
      requirementText,
      uploadedName,
      inputMode: d.inputMode === 'upload' && uploadedName ? 'upload' : 'paste',
    };
  } catch {
    return null;
  }
}

/** 读取当前客户命名空间下的计划需求草稿；无则 null。 */
export function loadFdeDeliveryPlanDraft(ns: string): FdeDeliveryPlanDraft | null {
  if (!ns || typeof localStorage === 'undefined') return null;
  const key = fdeDeliveryPlanDraftKey(ns);
  try {
    let raw = localStorage.getItem(key);
    // 迁移：旧版写在 sessionStorage，新窗读不到——读一次后升到 localStorage
    if (!raw && typeof sessionStorage !== 'undefined') {
      const legacy = sessionStorage.getItem(key);
      if (legacy) {
        raw = legacy;
        try {
          localStorage.setItem(key, legacy);
          sessionStorage.removeItem(key);
        } catch {
          /* quota */
        }
      }
    }
    return parseDraftRaw(raw);
  } catch {
    return null;
  }
}

/**
 * 写入或清空（全空则 remove）计划需求草稿。
 * @returns 是否写入成功（配额满 / 隐私模式失败返回 false）
 */
export function saveFdeDeliveryPlanDraft(ns: string, draft: FdeDeliveryPlanDraft): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  const key = fdeDeliveryPlanDraftKey(ns);
  try {
    const payload: FdeDeliveryPlanDraft = {
      ...draft,
      // 无正文时不保留 uploadedName，避免「已载入 0 字」假状态
      uploadedName:
        draft.requirementText.trim().length > 0 ? draft.uploadedName : null,
      requirementText: draft.requirementText.slice(0, FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS),
    };
    if (!payload.requirementText.trim() && !payload.uploadedName && !payload.title.trim()) {
      localStorage.removeItem(key);
      try {
        sessionStorage.removeItem(key);
      } catch {
        /* ignore */
      }
      return true;
    }
    localStorage.setItem(key, JSON.stringify(payload));
    try {
      sessionStorage.removeItem(key);
    } catch {
      /* ignore */
    }
    return true;
  } catch {
    return false;
  }
}

export type DomainMetaSuggestion = {
  id: string;
  name: string;
  description: string;
  /** 预填依据，便于 UI 提示 */
  basis: 'draft_title' | 'draft_text' | 'uploaded_name' | 'customer_ns' | 'fallback';
};

const TITLE_NOISE = /交付计划|需求规格说明书|需求说明书|规格说明书|SRS|PRD|访谈纪要|草稿/gi;

/** 英文域名：小写、连字符、去首尾连字符；冲突则加 -2/-3。 */
function toDomainIdSlug(raw: string, existingIds: Set<string>): string {
  let s = raw
    .toLowerCase()
    .replace(/\.md$|\.docx?$|\.pdf$|\.txt$/i, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48);
  if (!s || s.length < 2) s = 'delivery-domain';
  if (/^\d/.test(s)) s = `d-${s}`;
  let candidate = s;
  let n = 2;
  while (existingIds.has(candidate)) {
    candidate = `${s.slice(0, 40)}-${n}`;
    n += 1;
  }
  return candidate;
}

function firstLatinSlug(text: string): string {
  const hits = text.match(/[A-Za-z][A-Za-z0-9_-]{1,31}/g) || [];
  const skip = new Set(['srs', 'prd', 'fde', 'http', 'https', 'www', 'docx', 'pdf', 'md']);
  const parts = hits
    .map((h) => h.replace(/_/g, '-'))
    .filter((h) => !skip.has(h.toLowerCase()))
    .slice(0, 3);
  return parts.join('-');
}

function chineseProductName(text: string): string {
  const m =
    text.match(/([\u4e00-\u9fff]{2,16})(?:平台|系统|业务|管理|中台|门户|应用)/) ||
    text.match(/项目[名称题]?[：:\s]*([^\n，。；;]{2,24})/) ||
    text.match(/系统[名称题]?[：:\s]*([^\n，。；;]{2,24})/);
  return (m?.[1] || '').trim();
}

function cleanTitle(title: string): string {
  return title.replace(TITLE_NOISE, ' ').replace(/\s+/g, ' ').trim();
}

function descSnippet(text: string, max = 100): string {
  const line = text
    .replace(/\r\n/g, '\n')
    .split('\n')
    .map((l) => l.trim())
    .find((l) => l.length >= 8 && !/^[#*\-=]{2,}/.test(l));
  const body = (line || text.trim()).replace(/\s+/g, ' ');
  if (body.length <= max) return body;
  return `${body.slice(0, max - 1)}…`;
}

/** ③ 诊断表可从规格草稿启发式抽出的字段（空串表示未命中）。 */
export type AssessFieldsFromDraft = {
  company_name: string;
  industry: string;
  custom_industry: string;
  team_size: string;
  pain_points: string;
  existing_tech_stack: string;
  internal_data_sources: string;
  external_data_sources: string;
  compliance_requirements: string;
  budget_range: string;
  poc_timeline: string;
  production_timeline: string;
  current_flow: string;
};

const ASSESS_INDUSTRY_OPTIONS = [
  '政务',
  '金融',
  '制造',
  '医疗',
  '能源',
  '教育',
  '交通',
  '零售',
  '科技',
  '安装服务',
] as const;

const COMPLIANCE_OPTIONS = ['等保二级', '等保三级', 'GDPR', '数据不出境', '信创适配'] as const;

function labeledValue(text: string, labels: string[]): string {
  for (const lab of labels) {
    const re = new RegExp(
      `${lab}\\s*[：:\\s]\\s*([^\\n。；;]{2,80})`,
      'i',
    );
    const m = text.match(re);
    if (m?.[1]) return m[1].trim();
  }
  return '';
}

function sectionBullets(text: string, headings: string[], maxItems = 8): string[] {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const headingRe = new RegExp(
    `^(?:#{1,4}\\s*)?(?:\\d+[\\.、)]\\s*)?(?:${headings.map((h) => h.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`,
    'i',
  );
  let capturing = false;
  const out: string[] = [];
  for (const raw of lines) {
    const line = raw.trim();
    if (!line) {
      if (capturing && out.length) break;
      continue;
    }
    if (headingRe.test(line)) {
      capturing = true;
      const after = line.replace(headingRe, '').replace(/^[：:\s]+/, '').trim();
      if (after.length >= 4) out.push(after.replace(/^[-*•·\d.、)\s]+/, ''));
      continue;
    }
    if (!capturing) continue;
    if (/^(?:#{1,4}\s*)?(?:\d+[\.、)]\s*)?[\u4e00-\u9fffA-Za-z]{2,12}$/.test(line) && !/^[-*•·]/.test(line)) {
      // 下一节标题（短行无列表符）
      if (!/^[-*•·\d]/.test(line) && line.length <= 16) break;
    }
    if (/^[-*•·]|^\d+[\.、)]/.test(line) || capturing) {
      const item = line.replace(/^[-*•·\d.、)\s]+/, '').trim();
      if (item.length >= 4) out.push(item);
      if (out.length >= maxItems) break;
    }
  }
  return out;
}

function matchIndustry(text: string): { industry: string; custom_industry: string } {
  // 优先显式「行业：」标签，避免公司名里的「科技」抢先匹配
  const labeled = labeledValue(text, ['行业', '所属行业', '业务行业', 'industry']);
  if (labeled) {
    for (const opt of ASSESS_INDUSTRY_OPTIONS) {
      if (labeled.includes(opt)) return { industry: opt, custom_industry: '' };
    }
    if (labeled.length <= 24) return { industry: '其他', custom_industry: labeled };
  }
  const hay = text.slice(0, 3000);
  // 较长/更具体的选项优先（安装服务 > 科技）
  const ordered = [...ASSESS_INDUSTRY_OPTIONS].sort((a, b) => b.length - a.length);
  for (const opt of ordered) {
    if (hay.includes(opt)) return { industry: opt, custom_industry: '' };
  }
  if (/安装|门锁|锁具|安防施工/.test(hay)) return { industry: '安装服务', custom_industry: '' };
  if (/政府|机关|公检法/.test(hay)) return { industry: '政务', custom_industry: '' };
  if (/银行|保险|证券/.test(hay)) return { industry: '金融', custom_industry: '' };
  if (/医院|诊疗/.test(hay)) return { industry: '医疗', custom_industry: '' };
  if (/工厂|产线|制造/.test(hay)) return { industry: '制造', custom_industry: '' };
  return { industry: '', custom_industry: '' };
}

function extractTechStack(text: string): string {
  const labeled = labeledValue(text, ['技术栈', '现有技术', '技术选型', 'tech stack', '技术基础']);
  if (labeled) return labeled;
  const known = [
    'Python',
    'Java',
    'Go',
    'Node.js',
    'TypeScript',
    'React',
    'Vue',
    'PostgreSQL',
    'MySQL',
    'Oracle',
    'MongoDB',
    'Redis',
    'Kafka',
    'Kubernetes',
    'K8s',
    'Docker',
    'Spring',
    'Flink',
    'Spark',
    'Elasticsearch',
  ];
  const hits = known.filter((k) => new RegExp(`\\b${k.replace('.', '\\.')}\\b`, 'i').test(text));
  return hits.slice(0, 12).join(', ');
}

function extractCompliance(text: string): string {
  const hits = COMPLIANCE_OPTIONS.filter((c) => text.includes(c));
  if (/等保(?!二级|三级)/.test(text) && !hits.includes('等保二级') && !hits.includes('等保三级')) {
    hits.push('等保二级');
  }
  if (/信创/.test(text) && !hits.includes('信创适配')) hits.push('信创适配');
  if (/不出境|数据本地/.test(text) && !hits.includes('数据不出境')) hits.push('数据不出境');
  return hits.join(',');
}

/**
 * 从本机规格草稿启发式抽取 ③ 诊断表字段（不调 LLM）。
 * 仅返回有证据的字段；空串表示未命中。调用方应「仅填空」。
 */
export function extractAssessFieldsFromDraft(
  draft: FdeDeliveryPlanDraft | null | undefined,
): AssessFieldsFromDraft {
  const empty: AssessFieldsFromDraft = {
    company_name: '',
    industry: '',
    custom_industry: '',
    team_size: '',
    pain_points: '',
    existing_tech_stack: '',
    internal_data_sources: '',
    external_data_sources: '',
    compliance_requirements: '',
    budget_range: '',
    poc_timeline: '',
    production_timeline: '',
    current_flow: '',
  };
  if (!draft) return empty;
  const text = `${draft.title || ''}\n${draft.requirementText || ''}`.slice(0, 80_000);
  if (!text.trim()) return empty;

  const company =
    labeledValue(text, ['企业名称', '公司名称', '客户名称', '甲方', '单位名称', 'company']) ||
    (() => {
      const m = text.match(
        /([\u4e00-\u9fff]{2,20}(?:有限公司|股份有限公司|集团|科技|信息|电子))/,
      );
      return m?.[1] || '';
    })();

  const { industry, custom_industry } = matchIndustry(text);

  const teamRaw =
    labeledValue(text, ['团队规模', '团队人数', '人员规模', '研发人数']) ||
    (text.match(/(?:团队|研发|技术)\s*(?:约|大约)?\s*(\d{1,5})\s*人/) || [])[1] ||
    '';

  const painBullets = sectionBullets(text, [
    '痛点',
    '核心痛点',
    '业务痛点',
    '问题',
    '挑战',
    '现状问题',
  ]);
  const painLabeled = labeledValue(text, ['痛点', '核心痛点', '业务痛点']);
  const pain_points =
    painBullets.length > 0
      ? painBullets.join('\n')
      : painLabeled
        ? painLabeled
        : '';

  const internal =
    labeledValue(text, ['内部数据源', '内部数据', '已有数据']) ||
    sectionBullets(text, ['内部数据源', '内部数据']).slice(0, 5).join(', ');
  const external =
    labeledValue(text, ['外部数据源', '外部数据', '可接入数据']) ||
    sectionBullets(text, ['外部数据源', '外部数据']).slice(0, 5).join(', ');

  const budget =
    labeledValue(text, ['预算', '预算范围', '投资规模', '建设费用']) ||
    (text.match(/(?:预算|投资)[^\n]{0,20}?(\d+(?:\.\d+)?\s*[-~～到至]\s*\d+(?:\.\d+)?\s*万)/) ||
      [])[1] ||
    (text.match(/(\d+(?:\.\d+)?\s*万(?:元)?(?:\s*[/／]\s*年)?)/) || [])[1] ||
    '';

  const poc =
    labeledValue(text, ['POC', 'POC 期望', 'POC时间', '试点周期', '验证周期']) ||
    (text.match(/POC[^\n]{0,12}?(\d+\s*(?:个)?月)/i) || [])[1] ||
    '';
  const prod =
    labeledValue(text, ['正式上线', '上线时间', '投产时间', '交付周期']) ||
    (text.match(/(?:上线|投产)[^\n]{0,12}?(\d+\s*(?:个)?月)/) || [])[1] ||
    '';

  const flowBullets = sectionBullets(text, ['业务流程', '现状流程', '业务现状', '当前流程', '业务描述'], 6);
  const current_flow =
    flowBullets.length > 0
      ? flowBullets.join('\n')
      : descSnippet(text, 200);

  return {
    company_name: company.slice(0, 80),
    industry,
    custom_industry: custom_industry.slice(0, 40),
    team_size: String(teamRaw).replace(/[^\d]/g, '').slice(0, 6),
    pain_points: pain_points.slice(0, 4000),
    existing_tech_stack: extractTechStack(text).slice(0, 500),
    internal_data_sources: internal.slice(0, 500),
    external_data_sources: external.slice(0, 500),
    compliance_requirements: extractCompliance(text),
    budget_range: budget.slice(0, 80),
    poc_timeline: poc.slice(0, 40),
    production_timeline: prod.slice(0, 40),
    current_flow: current_flow.slice(0, 800),
  };
}

/** 将抽出字段合并进表单：仅覆盖空值（或 force=true 时强制）。 */
export function mergeAssessFieldsFillEmpty(
  current: Record<string, string>,
  incoming: Partial<AssessFieldsFromDraft> | Record<string, string>,
  opts?: { force?: boolean; skipKeys?: Iterable<string> },
): Record<string, string> {
  const next = { ...current };
  const force = !!opts?.force;
  const skip = new Set([...(opts?.skipKeys || [])].map(String));
  for (const [k, v] of Object.entries(incoming || {})) {
    if (typeof v !== 'string') continue;
    if (skip.has(k)) continue;
    const val = v.trim();
    if (!val) continue;
    const cur = String(next[k] || '').trim();
    if (force || !cur) next[k] = val;
  }
  return next;
}

/**
 * 根据 FDE 计划草稿（本机）启发式预填域标识/中文名/描述，供人工改后创建。
 * 不调 LLM；服务端无规格原文时仍可用。
 * 仅作 create_new 初值，不参与「绑哪个域」的语义裁决。
 */
export function suggestDomainMetaFromPlanDraft(opts: {
  ns?: string;
  draft?: FdeDeliveryPlanDraft | null;
  existingIds?: Iterable<string>;
}): DomainMetaSuggestion {
  const ns = (opts.ns || '').trim();
  const draft = opts.draft || null;
  const existing = new Set(
    [...(opts.existingIds || [])].map((x) => String(x || '').trim().toLowerCase()).filter(Boolean),
  );
  // 平台占位域勿撞名
  for (const id of ['ai-knowledge', 'ai-solution', 'default', 'fde-delivery', 'aiplat-system']) {
    existing.add(id);
  }

  const title = cleanTitle(draft?.title || '');
  const textHead = (draft?.requirementText || '').slice(0, 4000);
  const uploaded = (draft?.uploadedName || '').trim();
  const product = chineseProductName(`${title}\n${textHead}`);

  let basis: DomainMetaSuggestion['basis'] = 'fallback';
  let name = '';
  let idSeed = '';

  if (title && /[\u4e00-\u9fff]/.test(title)) {
    name = title.slice(0, 32);
    basis = 'draft_title';
  } else if (product) {
    name = /平台|系统|业务|管理/.test(product) ? product : `${product}业务`;
    basis = 'draft_text';
  } else if (title) {
    name = title.slice(0, 32);
    basis = 'draft_title';
  } else if (ns) {
    name = `${ns} 业务域`;
    basis = 'customer_ns';
  } else {
    name = '新建交付域';
  }

  const latinFromTitle = firstLatinSlug(title);
  const latinFromFile = firstLatinSlug(uploaded.replace(/\.[^.]+$/, ''));
  const latinFromText = firstLatinSlug(textHead.slice(0, 800));
  if (latinFromFile && latinFromFile.length >= 3) {
    idSeed = latinFromFile;
    if (basis === 'fallback') basis = 'uploaded_name';
  } else if (latinFromTitle && latinFromTitle.length >= 2) {
    idSeed = latinFromTitle;
  } else if (ns && /[A-Za-z]/.test(ns)) {
    idSeed = ns;
    if (basis === 'fallback') basis = 'customer_ns';
  } else if (latinFromText && latinFromText.length >= 3) {
    idSeed = latinFromText;
    if (basis === 'fallback' || basis === 'draft_text') basis = 'draft_text';
  } else if (ns) {
    idSeed = ns;
  } else {
    idSeed = 'delivery-domain';
  }

  // 纯中文名时用 ns/产品拉丁兜底；名称侧加「域」后缀避免与客户名完全同字
  if (name && !/域|平台|系统|业务/.test(name) && name.length <= 12) {
    name = `${name}域`;
  }

  const id = toDomainIdSlug(idSeed, existing);
  const snip = descSnippet(textHead || title || name);
  const description =
    (snip ? `${snip}。` : '') +
    '（据 FDE 计划草稿预填，可改；创建后跳转「从文档生成」灌入草稿全文）';

  return { id, name, description, basis };
}
