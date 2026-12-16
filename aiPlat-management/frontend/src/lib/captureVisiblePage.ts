/**
 * Visible-page chrome for 小朱 — generic perception, not per-page reportPageData.
 *
 * Not a full DOM dump: skips digital-human chrome, huge tables, and code editors.
 * Goal: answer「画面上有几个/两张一样的卡 / 顶栏有没有沙盒推演」without every
 * screen hand-wiring button catalogs into pageData.
 */

const SKIP = '[data-digital-human]';

export type PageMapButton = { label: string; disabled?: boolean; zone?: 'toolbar' | 'dialog' | 'main' };
export type PageMapField = { label: string; value?: string };
export type PageMapTab = { label: string; selected?: boolean };

/** Structured page map consumed by analyze_page (页面地图JSON). */
export type PageMap = {
  route?: string;
  headings: string[];
  buttons: PageMapButton[];
  fields: PageMapField[];
  tabs: PageMapTab[];
  statusChips: string[];
  dialogs: Array<{ title: string }>;
  notes: string[];
  sparse?: boolean;
};

function skipped(el: Element): boolean {
  return Boolean(el.closest?.(SKIP));
}

function norm(s: string): string {
  return s.replace(/\s+/g, ' ').trim();
}

/** Duck-type HTMLElement：测试 stub / SSR 下可能无 HTMLElement 全局。 */
function isDomEl(el: unknown): el is HTMLElement {
  if (!el || typeof el !== 'object') return false;
  if (typeof HTMLElement !== 'undefined') {
    try {
      if (el instanceof HTMLElement) return true;
    } catch {
      /* ignore */
    }
  }
  return typeof (el as HTMLElement).getAttribute === 'function';
}

function isToolbarish(el: HTMLElement): boolean {
  if (el.closest?.('header, [role="banner"], .sticky')) return true;
  try {
    const top = el.getBoundingClientRect?.().top ?? 999;
    // 首屏顶带：计划/全体、沙盒推演等通常在这里
    if (top >= 0 && top < 160) return true;
  } catch {
    /* ignore */
  }
  return false;
}

function collectButtons(
  root: ParentNode,
  n: number,
  zone: PageMapButton['zone'],
): PageMapButton[] {
  const out: PageMapButton[] = [];
  const seen = new Set<string>();
  const nodes = root.querySelectorAll('button, [role="button"], a[role="button"]');
  for (let i = 0; i < nodes.length && out.length < n; i += 1) {
    const b = nodes[i];
    if (!isDomEl(b) || skipped(b)) continue;
    // aria-label 优先：方案卡片等可给短名，避免 innerText 带副标题过长被丢掉
    const t = norm(b.getAttribute('aria-label') || b.innerText || '');
    if (!t || t.length > 64 || seen.has(t)) continue;
    seen.add(t);
    const z = zone === 'main' && isToolbarish(b) ? 'toolbar' : zone;
    out.push({
      label: t,
      disabled: Boolean((b as HTMLButtonElement).disabled) || b.getAttribute('aria-disabled') === 'true',
      zone: z,
    });
  }
  return out;
}

/**
 * 空控件是否仍进页面地图：有可读标签才保留（供「要填什么」类问题）。
 *
 * Args:
 *   label: 控件标签/aria/placeholder
 *   value: 当前值
 */
export function includeEmptyField(label: string, value: string): boolean {
  if (norm(value)) return true;
  return norm(label).length >= 2;
}

function fieldLines(root: Element, n = 24): PageMapField[] {
  const raw: PageMapField[] = [];
  const nodes = root.querySelectorAll('input, select, textarea');
  for (let i = 0; i < nodes.length && raw.length < n * 2; i += 1) {
    const el = nodes[i];
    if (!isDomEl(el) || skipped(el)) continue;
    const tag = (el.tagName || '').toLowerCase();
    if (tag !== 'input' && tag !== 'select' && tag !== 'textarea') continue;
    const type = (el.getAttribute('type') || '').toLowerCase();
    if (['password', 'hidden', 'file', 'checkbox', 'radio', 'submit', 'button'].includes(type)) continue;
    const name = norm(
      el.getAttribute('aria-label')
        || el.getAttribute('title')
        || (el.closest('label')?.innerText || '')
        || (el.previousElementSibling instanceof HTMLElement ? el.previousElementSibling.innerText : '')
        || el.getAttribute('placeholder')
        || el.getAttribute('name')
        || '',
    );
    if (/搜索|查找|filter|search/i.test(name) && !String((el as HTMLInputElement).value || '').trim()) {
      continue;
    }
    if (tag === 'select') {
      const sel = el as HTMLSelectElement;
      const opts = Array.from(sel.options || [])
        .map((o) => norm(o.text || o.label || o.value || ''))
        .filter(Boolean);
      const picked = norm(
        sel.selectedOptions?.[0]?.text
          || sel.options?.[sel.selectedIndex]?.text
          || String(sel.value || ''),
      );
      if (!picked && !opts.length) continue;
      const label = name.slice(0, 40) || '下拉';
      const value = opts.length
        ? `${picked || '—'}（选项:${opts.slice(0, 8).join('/')}）`
        : picked;
      raw.push({ label, value: value.slice(0, 120) });
      continue;
    }
    const value = norm('value' in el ? String((el as HTMLInputElement).value || '') : '');
    // 为什么：空草稿也要进地图，否则顾问在证据闭集下只能说「本轮证据未见字段」
    if (!includeEmptyField(name, value)) continue;
    if (tag !== 'textarea' && value.length > 80) continue;
    const label = name.slice(0, 40) || '字段';
    raw.push({ label, value: value.slice(0, tag === 'textarea' ? 80 : 80) });
  }
  raw.sort((a, b) => {
    const av = (a.value || '').trim() ? 1 : 0;
    const bv = (b.value || '').trim() ? 1 : 0;
    if (bv !== av) return bv - av;
    return (b.label || '').length - (a.label || '').length;
  });
  const seen = new Set<string>();
  const out: PageMapField[] = [];
  for (const f of raw) {
    const key = `${f.label}=${f.value || ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(f);
    if (out.length >= n) break;
  }
  return out;
}

function headingLines(root: ParentNode, n = 10): string[] {
  const out: string[] = [];
  const seen = new Set<string>();
  const nodes = root.querySelectorAll('h1, h2, h3, [role="heading"]');
  for (let i = 0; i < nodes.length && out.length < n; i += 1) {
    const el = nodes[i];
    if (!isDomEl(el) || skipped(el)) continue;
    const t = norm(el.innerText || '');
    if (!t || t.length > 80 || seen.has(t)) continue;
    if (el.closest('nav, aside, [role="navigation"]')) continue;
    seen.add(t);
    out.push(t);
  }
  return out;
}

function tabLines(root: ParentNode, n = 16): PageMapTab[] {
  const out: PageMapTab[] = [];
  const seen = new Set<string>();
  const nodes = root.querySelectorAll('[role="tab"], [aria-selected]');
  for (let i = 0; i < nodes.length && out.length < n; i += 1) {
    const el = nodes[i];
    if (!isDomEl(el) || skipped(el)) continue;
    const t = norm(el.innerText || el.getAttribute('aria-label') || '');
    if (!t || t.length > 40 || seen.has(t)) continue;
    // 排除顶栏「计划/全体」已在 buttons；页签通常更长或带圈号
    if (t === '计划' || t === '全体') continue;
    seen.add(t);
    out.push({
      label: t,
      selected:
        el.getAttribute('aria-selected') === 'true'
        || el.className.includes('border-blue')
        || el.className.includes('text-white'),
    });
  }
  return out;
}

/** 列表/卡片区可见短文案：共 N 个、已选用、卡标题行等（通用，不绑 FDE）。 */
function listAndCardLines(root: ParentNode, n = 18): string[] {
  const out: string[] = [];
  const seen = new Set<string>();

  const push = (raw: string) => {
    const t = norm(raw);
    if (!t || t.length < 2 || t.length > 72 || seen.has(t)) return;
    if ((t.match(/[。；;]/g) || []).length >= 2) return;
    seen.add(t);
    out.push(t);
  };

  const allTextNodes = root.querySelectorAll('span, div, p, li, article, section');
  for (let i = 0; i < allTextNodes.length && out.length < n; i += 1) {
    const el = allTextNodes[i];
    if (!isDomEl(el) || skipped(el)) continue;
    if (el.closest('nav, aside, [role="navigation"], script, style')) continue;
    if ((el.children?.length || 0) > 4) continue;
    const t = norm(el.innerText || '');
    if (!t) continue;
    if (/共\s*\d+|已选用|已选中|默认|新建|Profile|客户/.test(t) && t.length <= 72) {
      push(t);
    }
  }

  const tiles = root.querySelectorAll(
    '.grid > *, [class*="grid-cols"] > *, [class*="Card"], [class*="card"]',
  );
  for (let i = 0; i < tiles.length && out.length < n; i += 1) {
    const el = tiles[i];
    if (!isDomEl(el) || skipped(el)) continue;
    if (el.closest('nav, aside')) continue;
    const hit = el.querySelector?.('h1, h2, h3, h4, .font-medium, .font-semibold');
    const line =
      norm(isDomEl(hit) ? hit.innerText || '' : '') ||
      norm((el.innerText || '').split('\n')[0] || '');
    if (line) push(line);
  }

  return out.slice(0, n);
}

/**
 * Build structured page map for analyze_page.
 *
 * Args:
 *   route: optional current route hint.
 */
export function capturePageMap(route?: string): PageMap {
  if (typeof document === 'undefined') {
    return {
      route,
      headings: [],
      buttons: [],
      fields: [],
      tabs: [],
      statusChips: [],
      dialogs: [],
      notes: ['非浏览器环境，无 DOM'],
      sparse: true,
    };
  }

  const dialogsEls = Array.from(
    document.querySelectorAll('[role="dialog"], [aria-modal="true"]'),
  ).filter((el) => !skipped(el));

  const dialogs: Array<{ title: string }> = [];
  const buttons: PageMapButton[] = [];
  const fields: PageMapField[] = [];

  for (const d of dialogsEls) {
    const titleEl = d.querySelector?.('h1, h2, h3');
    const title = isDomEl(titleEl) ? norm(titleEl.innerText) : '';
    if (title) dialogs.push({ title });
    buttons.push(...collectButtons(d as ParentNode, 18, 'dialog'));
    if (isDomEl(d)) fields.push(...fieldLines(d, 10));
  }

  const main = document.querySelector('main') || document.body;
  const headings = headingLines(main, 8);
  const tabs = tabLines(main, 14);

  if (dialogsEls.length === 0) {
    const all = collectButtons(main, 36, 'main');
    // 顶栏优先：保证「沙盒推演」等不被下方页内按钮挤掉
    const toolbar = all.filter((b) => b.zone === 'toolbar');
    const rest = all.filter((b) => b.zone !== 'toolbar');
    buttons.push(...toolbar, ...rest);
    fields.push(...fieldLines(main instanceof Element ? main : document.body, 24));
  }

  const sparse = buttons.length + fields.length + tabs.length < 2 && headings.length < 2;
  // notes 只放采集元信息，禁止页面旁白 / data-consultant-note 喂顾问
  return {
    route,
    headings,
    buttons: buttons.slice(0, 40),
    fields: fields.slice(0, 28),
    tabs,
    statusChips: [],
    dialogs,
    notes: sparse ? ['稀疏地图：仅当前可见控件'] : [],
    sparse,
  };
}

/**
 * Capture visible chrome for consultant context (human-readable).
 *
 * Args:
 *   maxLen: hard cap on returned string.
 */
export function captureVisiblePage(maxLen = 1100): string {
  if (typeof document === 'undefined') return '';
  const map = capturePageMap();
  const parts: string[] = [];

  if (map.dialogs.length) {
    parts.push(`弹窗: ${map.dialogs.map((d) => d.title).join(' / ')}`);
    const dlgBtns = map.buttons.filter((b) => b.zone === 'dialog').map((b) => b.label);
    if (dlgBtns.length) parts.push(`弹窗按钮: ${dlgBtns.join('、')}`);
  } else {
    if (map.headings.length) parts.push(`标题: ${map.headings.join(' / ')}`);
    const main = document.querySelector('main') || document.body;
    const listish = listAndCardLines(main, 16);
    if (listish.length) parts.push(`可见条目: ${listish.join(' | ')}`);
    const toolbar = map.buttons.filter((b) => b.zone === 'toolbar').map((b) => b.label);
    const other = map.buttons.filter((b) => b.zone !== 'toolbar').map((b) => b.label);
    if (toolbar.length) parts.push(`顶栏按钮: ${toolbar.join('、')}`);
    if (other.length) parts.push(`按钮: ${other.join('、')}`);
    if (map.tabs.length) {
      parts.push(
        `页签: ${map.tabs.map((t) => (t.selected ? `【${t.label}】` : t.label)).join('、')}`,
      );
    }
    if (map.fields.length) {
      parts.push(
        `表单: ${map.fields.map((f) => `${f.label}=${f.value || ''}`).join('；')}`,
      );
    }
  }

  let text = parts.join('\n');
  if (text.length > maxLen) text = `${text.slice(0, maxLen)}…`;
  return text;
}
