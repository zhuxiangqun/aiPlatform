/**
 * 交付计划需求草稿（本浏览器 localStorage，同机多窗口共享）。
 *
 * 为何不用 sessionStorage：建域深链 target=_blank 会开新标签，session 按窗口隔离，
 * 新窗只有服务端文件名 → 假「已载入 0 字」，原窗正文仍在。localStorage 同 origin 共享。
 *
 * 服务端 generate 仍只落 text_sha256 / 文件名，不存规格原文。
 */

import compliancePresetsJson from './compliancePresets.json';

export const FDE_DELIVERY_PLAN_DRAFT_PREFIX = 'aiplat.fde.delivery_plan_draft.v1:';
export const FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS = 200_000;

/**
 * 评估页常用合规勾选项（SSOT 镜像：`compliancePresets.json`，
 * 与 core `srs_delivery_review/compliance_presets.json` 须保持一致，见 sync 单测）。
 * 规格全文合规走自由文本；近义归一在 understand-spec，不在前端别名表。
 */
export const COMPLIANCE_PRESET_OPTIONS: readonly string[] = Object.freeze(
  (Array.isArray((compliancePresetsJson as { presets?: unknown })?.presets)
    ? (compliancePresetsJson as { presets: string[] }).presets
    : []
  )
    .map((s) => String(s || '').trim())
    .filter(Boolean),
);

/**
 * 拆合规字符串：与预设**字面相等**的进勾选，其余进自由文本。
 * 不做「不出海→不出境」代码别名表——同义由规格理解 LLM 写成预设字面量。
 *
 * Args:
 *   value: 逗号/顿号/分号/换行分隔的合规串。
 */
export function splitComplianceRequirements(value: string): {
  presets: string[];
  other: string;
} {
  const parts = String(value || '')
    .split(/[,，;；、\n]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const presetSet = new Set<string>(COMPLIANCE_PRESET_OPTIONS);
  const presets: string[] = [];
  const otherParts: string[] = [];
  const seen = new Set<string>();
  for (const p of parts) {
    if (seen.has(p)) continue;
    seen.add(p);
    if (presetSet.has(p)) presets.push(p);
    else otherParts.push(p);
  }
  return { presets, other: otherParts.join('，') };
}

/**
 * 合并预设勾选与「其他合规」自由文本为单一表单值（去重，不改写同义词）。
 *
 * Args:
 *   presets: 已勾选的预设项。
 *   other: 规格归纳的其它合规短语。
 */
export function joinComplianceRequirements(presets: string[], other: string): string {
  const extras = String(other || '')
    .split(/[,，;；、\n]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const out: string[] = [];
  const seen = new Set<string>();
  for (const x of [...presets, ...extras]) {
    if (!x || seen.has(x)) continue;
    seen.add(x);
    out.push(x);
  }
  return out.join(', ');
}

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

/** ③ 诊断表字段（空串=未理解到）。抽取只走 understand-spec。 */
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

/**
 * 诊断表字段不再从草稿碰词；保留空壳供调用方类型对齐。
 * 真正抽取：understand-spec-for-fde（读懂 SRS）。
 */
export function extractAssessFieldsFromDraft(
  _draft?: FdeDeliveryPlanDraft | null,
): AssessFieldsFromDraft {
  return {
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
