import React, { useState } from 'react';

/** 依据审计三态（与后端 AuditVerdict.status 对齐）。 */
export type AuditStatus = 'trusted' | 'partial' | 'untrusted';

export type CurationSuitable = 'recommend' | 'caution' | 'avoid';

export type AnswerAuditPayload = {
  status?: AuditStatus | string;
  reason?: string;
  refetch_excerpts?: Array<{ source_id?: string; title?: string; excerpt?: string }>;
  checks?: Array<{ id?: string; ok?: boolean; detail?: string }>;
  primary_concern?: string;
  concern_label?: string;
  passable_noul?: number;
  risk_score?: number;
  /** 把握 0–1（≠通过率） */
  confidence?: number;
  /** 低把握弱裁决，勿当硬不可背书 */
  soft_advisory?: boolean;
  /** 进化素材旁证；人点「有用」才入库 */
  curation_suitable?: CurationSuitable | string;
  curation_hint?: string;
};

export type CitationPayload = {
  source_id?: string;
  title?: string;
  excerpt?: string;
  skill?: string;
};

const STATUS_LABEL: Record<string, string> = {
  trusted: '可采信',
  partial: '部分可采信',
  untrusted: '不可背书',
};

const STATUS_COLOR: Record<string, { bg: string; border: string; fg: string }> = {
  trusted: { bg: 'rgba(52,211,153,0.15)', border: 'rgba(52,211,153,0.4)', fg: '#6EE7B7' },
  partial: { bg: 'rgba(251,191,36,0.12)', border: 'rgba(251,191,36,0.35)', fg: '#FCD34D' },
  untrusted: { bg: 'rgba(248,113,113,0.12)', border: 'rgba(248,113,113,0.35)', fg: '#FCA5A5' },
};

const CURATION_COLOR: Record<string, string> = {
  recommend: '#6EE7B7',
  caution: '#FCD34D',
  avoid: '#FCA5A5',
};

const CHECK_LABEL: Record<string, string> = {
  citation_exists: '依据声明',
  citation_ids: '源标识',
  citation_closed_set: '源闭集',
  refetch_nonempty: '重查非空',
  independent_judge: '独立裁决',
  judge_analysis: '裁决分析',
  primary_concern: '主因',
  passable_noul: '可采信概率',
  review_risk: '操作风险',
  menu_nav_needs_brief: '菜单题须简报',
  audit_error: '审计异常',
  audit_skipped: '审计跳过',
};

const SOURCE_TITLE: Record<string, string> = {
  page_dom: '页面 DOM / 控件地图',
  page_data: '本页 pageData',
  brief: '平台状态简报',
  domain_yaml: '业务域本体 YAML',
  capabilities: 'CAPABILITIES / registry',
  wiki_controlled: '受控 Wiki',
  capability_graph: '能力影响图',
  code_graph: '代码图现行实现',
};

function sourceLabel(row: { source_id?: string; title?: string }): string {
  const title = (row.title || '').trim();
  if (title) return title;
  const sid = (row.source_id || '').trim();
  return SOURCE_TITLE[sid] || sid || '源';
}

/**
 * 小朱答旁「依据审计」条：三态 + 策展旁证；对照摘单独一节。
 * 禁止「AI 判定正确」类措辞；不自动入库。
 */
export default function AnswerAuditBadge({
  audit,
  citations,
}: {
  audit?: AnswerAuditPayload | null;
  citations?: CitationPayload[] | null;
}) {
  const [open, setOpen] = useState(false);
  const hasAudit = Boolean(audit && audit.status);
  if (!hasAudit && !(citations && citations.length)) return null;
  const st = String(audit?.status || '');
  const soft = Boolean(audit?.soft_advisory);
  const displayStatus = soft && st === 'untrusted' ? 'partial' : st;
  const colors = STATUS_COLOR[displayStatus] || STATUS_COLOR.partial;
  const label = soft
    ? '参考（低把握）'
    : STATUS_LABEL[displayStatus] || displayStatus;
  const excerpts = Array.isArray(audit?.refetch_excerpts) ? audit.refetch_excerpts : [];
  const checks = Array.isArray(audit?.checks) ? audit.checks : [];
  const provenance = (Array.isArray(citations) && citations.length > 0 ? citations : excerpts)
    .map((row) => sourceLabel(row))
    .filter((t, i, arr) => t && arr.indexOf(t) === i)
    .slice(0, 4);
  const curation = String(audit?.curation_suitable || '').trim() || 'caution';
  const curationHint =
    (audit?.curation_hint || '').trim()
    || (curation === 'recommend'
      ? '建议可策展：依据可背书；点「有用」才入库'
      : curation === 'avoid'
        ? '不建议入库：依据不足或硬冲突；勿直接点「有用」'
        : '谨慎策展：仅部分可采信或低把握；确认后再点「有用」');

  return (
    <div style={{ marginTop: 6 }}>
      {provenance.length > 0 ? (
        <div
          style={{ marginBottom: 4, fontSize: 11, color: '#93C5FD', lineHeight: 1.4 }}
          data-testid="answer-provenance"
        >
          溯源：{provenance.join('、')}
        </div>
      ) : null}
      {hasAudit ? (
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          fontSize: 11,
          padding: '2px 8px',
          borderRadius: 6,
          border: `1px solid ${colors.border}`,
          background: colors.bg,
          color: colors.fg,
          cursor: 'pointer',
        }}
        title="依据审计：对照已接线权威源重查后的背书，不是「正确答案」宣告；策展须人点「有用」"
        data-testid="answer-audit-badge"
      >
        依据审计 · {label}
        {open ? ' ▲' : ' ▼'}
      </button>
      ) : null}
      {hasAudit ? (
        <div
          style={{
            marginTop: 4,
            fontSize: 11,
            color: CURATION_COLOR[curation] || CURATION_COLOR.caution,
            lineHeight: 1.45,
          }}
          data-testid="answer-curation-hint"
        >
          进化素材：{curationHint}
        </div>
      ) : null}
      {hasAudit && audit?.reason ? (
        <div
          style={{ marginTop: 4, fontSize: 11, color: '#D1D5DB', lineHeight: 1.5 }}
          data-testid="answer-audit-reason"
        >
          {audit.reason}
        </div>
      ) : null}
      {hasAudit && open ? (
        <div
          style={{
            marginTop: 6,
            padding: 8,
            borderRadius: 6,
            background: 'rgba(0,0,0,0.25)',
            border: '1px solid rgba(75,85,99,0.5)',
            maxHeight: 240,
            overflowY: 'auto',
            fontSize: 11,
            color: '#D1D5DB',
          }}
        >
          <div style={{ color: '#9CA3AF', marginBottom: 6 }}>
            审计结果 · {label}
            {typeof audit?.confidence === 'number'
              ? ` · 把握 ${Math.round(Math.max(0, Math.min(1, audit.confidence)) * 100)}%（非通过率）`
              : ''}
          </div>
          {audit?.concern_label || audit?.primary_concern ? (
            <div style={{ marginBottom: 6, color: '#FCD34D' }}>
              主因：{audit.concern_label || audit.primary_concern}
              {typeof audit.passable_noul === 'number'
                ? ` · 可采信 ${audit.passable_noul.toFixed(2)}`
                : ''}
              {typeof audit.risk_score === 'number'
                ? ` · 风险 ${audit.risk_score.toFixed(2)}`
                : ''}
            </div>
          ) : null}
          {checks.length > 0 ? (
            <ul style={{ margin: '0 0 8px 0', paddingLeft: 16, lineHeight: 1.5 }}>
              {checks.map((c, i) => (
                <li key={`${c.id || i}-${i}`} style={{ marginBottom: 2 }}>
                  <span style={{ color: c.ok ? '#6EE7B7' : '#FCA5A5' }}>
                    {c.ok ? '通过' : '未过'}
                  </span>
                  {' · '}
                  {CHECK_LABEL[String(c.id || '')] || c.id || '检查'}
                  {c.detail ? `：${c.detail}` : ''}
                </li>
              ))}
            </ul>
          ) : (
            <div style={{ marginBottom: 8, color: '#9CA3AF' }}>无结构化检查项</div>
          )}
          <div style={{ color: '#9CA3AF', marginBottom: 4 }}>
            对照样条（重查短摘，故意截断；不是页面全文，也不是结论）
          </div>
          <div style={{ color: '#6B7280', marginBottom: 6, fontSize: 10, lineHeight: 1.4 }}>
            每条约 400 字，仅供核对答文是否落在已接线源上；完整字段请看当前页面。
          </div>
          {excerpts.length > 0 ? (
            excerpts.map((row, i) => (
              <div key={`${row.source_id || i}-${i}`} style={{ marginBottom: 6, whiteSpace: 'pre-wrap' }}>
                <div style={{ color: '#93C5FD', marginBottom: 2 }}>{sourceLabel(row)}</div>
                <div>{row.excerpt || '（空）'}</div>
              </div>
            ))
          ) : (
            <div style={{ color: '#9CA3AF' }}>无重查样条</div>
          )}
        </div>
      ) : null}
    </div>
  );
}
