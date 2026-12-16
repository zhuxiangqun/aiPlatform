/**
 * pageData 形状门禁 — 防止把 howto / 每页答法塞进 reportPageData。
 * 契约：XIAOZHU.md §1.1a / 产品「当前画面三件套」。
 */

/**
 * *HowTo 一律禁止进 pageData（画布答法 SSOT 已退役）。
 * 操作靠 DOM；UI 文案留在组件内，不经 reportPageData。
 */
export const PAGE_DATA_HOWTO_KEY_ALLOWLIST = new Set<string>();

/** 允许的 *Guide 键：仅目录；guideGlossary 已停用（词义走知识层）。 */
export const PAGE_DATA_GUIDE_KEY_ALLOWLIST = new Set([
  'guideCatalog',
]);

/** 说明书键：应留在 UI / Layer B，禁止 reportPageData。 */
export const PAGE_DATA_HOWTO_DUMP_KEYS = new Set([
  'what',
  'can',
  'why',
  'not',
]);

const FORBIDDEN_KEY_SUBSTR = [
  'preferredpath',
  'answerguide',
  'pageguide',
  'writeguide',
  'buttonguide',
  'fillguide',
  '答法',
  '操作说明',
  '填写说明',
  'howto ste',
];

/** 长字符串里像「操作说明书」而非短状态。 */
const HOWTO_VALUE_RE =
  /请点|先建|走「|不要把|勿把|本浏览器若|自动跳过本插段|不是 Vault|≠计划规格|步骤：\s*\d|点击下方「/;

const MAX_FACT_STRING = 240;

export type PageDataBoundaryFinding = {
  key: string;
  reason: string;
};

function _isPlainObject(v: unknown): v is Record<string, unknown> {
  return Boolean(v) && typeof v === 'object' && !Array.isArray(v);
}

function _keyLooksForbidden(key: string): string | null {
  const k = key.trim();
  if (!k) return null;
  const low = k.toLowerCase();
  // 为什么：人工名词表已退役；词义走 CAPABILITIES / query_platform_knowledge
  if (k === 'guideGlossary' || low === 'guideglossary') {
    return `键「${k}」已停用；词义走知识查询，勿再 reportPageData`;
  }
  // 为什么：曾把 UI 心智卡 what/can 塞进 pageData「修」定向；定向靠 purpose+DOM
  if (PAGE_DATA_HOWTO_DUMP_KEYS.has(low)) {
    return `键「${k}」是说明书（what/can/why/not）；改放 UI 文案或 Layer B，定向用 purpose+DOM`;
  }
  if (low.endsWith('howto') || low.endsWith('how_to')) {
    return `howto 键「${k}」禁止进 pageData；操作靠 DOM，UI 文案留组件内`;
  }
  // 为什么：曾用 *WriteGuide/*ButtonGuide 把知识塞进 pageData 绕闭集；名词进 guideGlossary
  if (
    (low.endsWith('guide') || low.endsWith('writeguide') || low.endsWith('buttonguide')) &&
    !PAGE_DATA_GUIDE_KEY_ALLOWLIST.has(k)
  ) {
    return `键「${k}」像说明书/答法兜底，禁止进 pageData；词义走知识查询，操作靠 DOM`;
  }
  for (const s of FORBIDDEN_KEY_SUBSTR) {
    if (low.includes(s)) {
      return `键「${k}」像答法/路径说明书，禁止进 pageData`;
    }
  }
  return null;
}

function _valueLooksHowto(key: string, value: unknown): string | null {
  if (typeof value !== 'string') return null;
  // catalog / screen 允许较长目录；其余长串+操作口吻 → 越界
  if (key === 'guideCatalog' || key === 'screen' || key.endsWith('Summary')) {
    return null;
  }
  const t = value.trim();
  if (t.length < 48) return null;
  if (HOWTO_VALUE_RE.test(t) || (t.length > MAX_FACT_STRING && /请|点|先|再|不要|禁止/.test(t))) {
    return `键「${key}」值为操作 howto（len=${t.length}）；改放 UI 文案或 Layer B 心智卡`;
  }
  return null;
}

/**
 * 检查即将写入 pageData 的对象是否越界。
 *
 * Args:
 *   data: reportPageData / patchPageData 的 payload（只扫一层 + 一层嵌套对象的字符串）。
 */
export function checkPageDataBoundary(data: Record<string, unknown> | null | undefined): PageDataBoundaryFinding[] {
  if (!_isPlainObject(data)) return [];
  const out: PageDataBoundaryFinding[] = [];
  const seen = new Set<string>();

  const push = (key: string, reason: string) => {
    const id = `${key}:${reason}`;
    if (seen.has(id)) return;
    seen.add(id);
    out.push({ key, reason });
  };

  for (const [key, value] of Object.entries(data)) {
    const kr = _keyLooksForbidden(key);
    if (kr) push(key, kr);
    const vr = _valueLooksHowto(key, value);
    if (vr) push(key, vr);
    if (_isPlainObject(value)) {
      for (const [k2, v2] of Object.entries(value)) {
        const path = `${key}.${k2}`;
        const kr2 = _keyLooksForbidden(k2);
        if (kr2) push(path, kr2);
        const vr2 = _valueLooksHowto(k2, v2);
        if (vr2) push(path, vr2);
      }
    }
  }
  return out;
}

function _isViteDev(): boolean {
  try {
    // Vite：开发态硬拦，避免「只 warn 又继续塞 what/can」
    return Boolean((import.meta as { env?: { DEV?: boolean } }).env?.DEV);
  } catch {
    return false;
  }
}

/**
 * 剥除越界键/值，保证写入 store 的 payload 不会毒害顾问。
 *
 * Args:
 *   data: 原始 report/patch payload。
 * Returns:
 *   cleaned + findings（findings 非空时调用方应告警或 throw）。
 */
export function sanitizePageDataBoundary(
  data: Record<string, unknown> | null | undefined,
): { cleaned: Record<string, unknown>; findings: PageDataBoundaryFinding[] } {
  const findings = checkPageDataBoundary(data);
  if (!_isPlainObject(data)) return { cleaned: {}, findings };
  if (!findings.length) return { cleaned: { ...data }, findings };

  const cleaned: Record<string, unknown> = { ...data };
  for (const f of findings) {
    const parts = f.key.split('.');
    if (parts.length === 1) {
      delete cleaned[parts[0]];
      continue;
    }
    if (parts.length === 2 && _isPlainObject(cleaned[parts[0]])) {
      const nested = { ...(cleaned[parts[0]] as Record<string, unknown>) };
      delete nested[parts[1]];
      cleaned[parts[0]] = nested;
    }
  }
  return { cleaned, findings };
}

/**
 * 边界断言：默认开发态 throw；生产 warn。
 * 测试可显式 `throwOnViolation`。
 */
export function assertPageDataBoundary(
  data: Record<string, unknown> | null | undefined,
  opts?: { throwOnViolation?: boolean; route?: string },
): PageDataBoundaryFinding[] {
  const findings = checkPageDataBoundary(data);
  if (!findings.length) return findings;
  const head = opts?.route ? `[pageData boundary] ${opts.route}` : '[pageData boundary]';
  const msg = findings.map((f) => `  - ${f.key}: ${f.reason}`).join('\n');
  const shouldThrow =
    opts?.throwOnViolation === true ||
    (opts?.throwOnViolation !== false && _isViteDev());
  if (shouldThrow) {
    throw new Error(`${head}\n${msg}`);
  }
  if (typeof console !== 'undefined' && typeof console.warn === 'function') {
    console.warn(`${head}\n${msg}`);
  }
  return findings;
}
