/**
 * 从诊断报告正文抽出「待确认」条目（短事实，供 pageData / 小朱引用）。
 * 按语义识别，不绑定固定章节号（勿写死 §8）。
 */

/** 标题行是否像「待确认」专节（任意编号 / 无编号均可）。 */
const PENDING_HEADING_RE =
  /^#{2,3}\s*(?:\d+[.．、]|[一二三四五六七八九十]+[节章]?[.．、]?)?\s*.*待确认/;

/** 报告是否含待确认专节或条目标记（反馈卡展示门闩）。 */
export function reportHasPendingConfirmSection(report: string): boolean {
  const t = String(report || '');
  if (!t.trim()) return false;
  if (PENDING_HEADING_RE.test(t) || /待确认问题清单|风险与待确认|待确认事项/.test(t)) {
    return true;
  }
  return /（待确认）|\(待确认\)/.test(t);
}

/**
 * 抽出待确认 bullet / 表格问题列。
 *
 * Args:
 *   report: 诊断报告 markdown。
 *   limit: 最多条数。
 */
export function extractDiagnosisPendingConfirms(
  report: string,
  limit = 8,
): string[] {
  const raw = String(report || '');
  if (!raw.trim()) return [];
  const body = _pendingSectionBody(raw);
  if (body.trim()) {
    const fromSection = _itemsFromBlock(body, limit);
    if (fromSection.length) return fromSection;
  }
  // 无专节时：全文带「（待确认）」的短行兜底
  return _linesWithPendingMark(raw, limit);
}

function _pendingSectionBody(raw: string): string {
  const lines = raw.split('\n');
  let start = -1;
  for (let i = 0; i < lines.length; i++) {
    const s = lines[i].trim();
    if (PENDING_HEADING_RE.test(s) || /待确认问题清单|风险与待确认|待确认事项/.test(s)) {
      start = i + 1;
      break;
    }
  }
  if (start < 0) return '';
  const chunk: string[] = [];
  for (let i = start; i < lines.length; i++) {
    const s = lines[i];
    if (/^#{1,3}\s/.test(s.trim())) break;
    chunk.push(s);
  }
  return chunk.join('\n');
}

function _itemsFromBlock(body: string, limit: number): string[] {
  const out: string[] = [];
  for (const line of body.split('\n')) {
    const s = line.trim();
    if (!s) continue;
    if (/^#{1,3}\s/.test(s)) break;
    const bullet = s.match(/^[-*•]\s+(.+)$/);
    if (bullet) {
      const t = _cleanItem(bullet[1]);
      if (t) out.push(t);
      if (out.length >= limit) break;
      continue;
    }
    if (s.startsWith('|')) {
      const cells = s
        .replace(/^\|/, '')
        .replace(/\|$/, '')
        .split('|')
        .map((c) => c.trim());
      if (cells.length >= 2 && !/^[-:]+$/.test(cells[0]) && cells[0] !== '#') {
        const q = cells.find((c) => c && !/^(高|中|低|优先级|问题|目的)$/.test(c));
        const t = _cleanItem(q || cells[1] || '');
        if (t && !t.includes('---')) out.push(t);
      }
    }
    if (out.length >= limit) break;
  }
  return out.slice(0, limit);
}

function _cleanItem(s: string): string {
  return String(s || '')
    .replace(/\*\*/g, '')
    .replace(/（待确认）/g, '')
    .replace(/\(待确认\)/g, '')
    .trim();
}

function _linesWithPendingMark(raw: string, limit: number): string[] {
  const out: string[] = [];
  for (const line of raw.split('\n')) {
    const s = line.trim();
    if (!s.includes('待确认')) continue;
    if (s.startsWith('#')) continue;
    const bullet = s.match(/^[-*•\d.、)]+\s*(.+)$/);
    const t = _cleanItem(bullet ? bullet[1] : s);
    if (t.length >= 4 && t.length <= 120) out.push(t);
    if (out.length >= limit) break;
  }
  return out;
}

/** 拼 pageData 用的短摘要（≤ ~400 字）。
 * 为什么：不用中文分号——pageDataToText / 后端按「；」拆字段，会把摘要截成残片。
 */
export function formatDiagnosisPendingSummary(items: string[], maxChars = 400): string {
  if (!items.length) return '';
  const parts = items.map((it, i) => `${i + 1}) ${it}`);
  let s = parts.join(' | ');
  if (s.length > maxChars) s = `${s.slice(0, maxChars - 1)}…`;
  return s;
}
