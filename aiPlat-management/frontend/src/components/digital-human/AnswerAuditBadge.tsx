import React, { useState } from 'react';

/** 依据审计三态（与后端 AuditVerdict.status 对齐）。 */
export type AuditStatus = 'trusted' | 'partial' | 'untrusted';

export type AnswerAuditPayload = {
  status?: AuditStatus | string;
  reason?: string;
  refetch_excerpts?: Array<{ source_id?: string; excerpt?: string }>;
  checks?: Array<{ id?: string; ok?: boolean; detail?: string }>;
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

/**
 * 小朱答旁「依据审计」条：展示三态 + 理由；可展开重查摘要。
 * 禁止「AI 判定正确」类措辞。
 */
export default function AnswerAuditBadge({ audit }: { audit?: AnswerAuditPayload | null }) {
  const [open, setOpen] = useState(false);
  if (!audit || !audit.status) return null;
  const st = String(audit.status);
  const colors = STATUS_COLOR[st] || STATUS_COLOR.partial;
  const label = STATUS_LABEL[st] || st;
  const excerpts = Array.isArray(audit.refetch_excerpts) ? audit.refetch_excerpts : [];

  return (
    <div style={{ marginTop: 6 }}>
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
        title="依据审计：对照闭集权威源重查后的背书，不是「正确答案」宣告"
        data-testid="answer-audit-badge"
      >
        依据审计 · {label}
        {open ? ' ▲' : ' ▼'}
      </button>
      {audit.reason ? (
        <div style={{ marginTop: 4, fontSize: 11, color: '#9CA3AF', lineHeight: 1.4 }}>
          {audit.reason}
        </div>
      ) : null}
      {open && excerpts.length > 0 ? (
        <div
          style={{
            marginTop: 6,
            padding: 8,
            borderRadius: 6,
            background: 'rgba(0,0,0,0.25)',
            border: '1px solid rgba(75,85,99,0.5)',
            maxHeight: 140,
            overflowY: 'auto',
            fontSize: 11,
            color: '#D1D5DB',
            whiteSpace: 'pre-wrap',
          }}
        >
          {excerpts.map((row, i) => (
            <div key={`${row.source_id || i}-${i}`} style={{ marginBottom: 6 }}>
              <div style={{ color: '#93C5FD', marginBottom: 2 }}>{row.source_id || '源'}</div>
              <div>{row.excerpt || '（空）'}</div>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
