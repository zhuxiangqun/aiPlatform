/**
 * 四轮评审清单面板 — 挂 Gate0 旁；手勾 + 回调供 pageData。
 */
import React, { useEffect, useState } from 'react';
import {
  formatReviewLensesSummary,
  loadReviewLensState,
  reviewLensDefs,
  saveReviewLensState,
  type ReviewLensId,
  type ReviewLensState,
} from './fdeReviewLenses';

type Props = {
  readonly customerNamespace: string;
  /** 勾选变化时上报摘要（父组件写 pageData） */
  readonly onSummaryChange?: (summary: string) => void;
};

export const FdeReviewLensesPanel: React.FC<Props> = ({
  customerNamespace,
  onSummaryChange,
}) => {
  const ns = customerNamespace.trim();
  const [state, setState] = useState<ReviewLensState>(() => loadReviewLensState(ns));

  useEffect(() => {
    const next = loadReviewLensState(ns);
    setState(next);
    onSummaryChange?.(ns ? formatReviewLensesSummary(next) : '');
  }, [ns, onSummaryChange]);

  if (!ns) return null;

  const toggle = (id: ReviewLensId, checked: boolean) => {
    const next = { ...state, [id]: checked };
    setState(next);
    saveReviewLensState(ns, next);
    onSummaryChange?.(formatReviewLensesSummary(next));
  };

  const summary = formatReviewLensesSummary(state);

  return (
    <div className="mb-4 rounded-lg border border-sky-800/40 bg-sky-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-sky-100">四轮评审 · 进场核对</h3>
        <span className="text-[10px] text-sky-200/70">{summary}</span>
      </div>
      <p className="text-[11px] text-sky-100/75 leading-relaxed">
        非主流程阶段：进场/计划会覆盖业务、产品、技术、交付视角。勾选仅存本机，不替代 Gate0。
      </p>
      <ul className="space-y-1.5">
        {reviewLensDefs().map((lens) => (
          <li key={lens.id}>
            <label className="flex items-start gap-2 cursor-pointer text-[11px]">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={!!state[lens.id]}
                onChange={(e) => toggle(lens.id, e.target.checked)}
              />
              <span className="min-w-0">
                <span className="text-sky-100/90 font-medium">{lens.label}</span>
                <span className="text-gray-400"> — {lens.prompt}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default FdeReviewLensesPanel;
