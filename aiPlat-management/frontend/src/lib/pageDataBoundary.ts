/**
 * pageData 形状门禁 — 防止把 howto / 每页答法塞进 reportPageData。
 * 契约：XIAOZHU.md §1.1a / 产品「当前画面三件套」。
 */

/** 画布给人看的 SSOT 补丁键（不经答法包定稿）；其余 *HowTo 视为越界。 */
export const PAGE_DATA_HOWTO_KEY_ALLOWLIST = new Set([
  'structureHowTo',
  'plotHowTo',
  'reasoningPathHowTo',
  'fillRelationHowTo',
]);

const FORBIDDEN_KEY_SUBSTR = [
  'preferredpath',
  'answerguide',
  'pageguide',
  '答法',
  '操作说明',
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
  if (low.endsWith('howto') || low.endsWith('how_to')) {
    if (!PAGE_DATA_HOWTO_KEY_ALLOWLIST.has(k)) {
      return `howto 键「${k}」不在画布 allowlist；稳定规矩进心智卡，操作靠 DOM`;
    }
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
  // glossary / screen 允许较长名词释义；其余长串+操作口吻 → 越界
  if (key === 'guideGlossary' || key === 'screen' || key.endsWith('Summary')) return null;
  if (PAGE_DATA_HOWTO_KEY_ALLOWLIST.has(key)) return null;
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

/** 开发态告警；测试可用 throwOnViolation 强拦。 */
export function assertPageDataBoundary(
  data: Record<string, unknown> | null | undefined,
  opts?: { throwOnViolation?: boolean; route?: string },
): PageDataBoundaryFinding[] {
  const findings = checkPageDataBoundary(data);
  if (!findings.length) return findings;
  const head = opts?.route ? `[pageData boundary] ${opts.route}` : '[pageData boundary]';
  const msg = findings.map((f) => `  - ${f.key}: ${f.reason}`).join('\n');
  if (opts?.throwOnViolation) {
    throw new Error(`${head}\n${msg}`);
  }
  if (typeof console !== 'undefined' && typeof console.warn === 'function') {
    console.warn(`${head}\n${msg}`);
  }
  return findings;
}
