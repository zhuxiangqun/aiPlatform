/**
 * 进场三问面板 — 有书面答案再交 Agent；本机草稿，不代执行。
 */
import React, { useEffect, useState } from 'react';
import {
  emptyEntryThreeDraft,
  entryThreeComplete,
  formatEntryThreeBrief,
  loadEntryThreeDraft,
  saveEntryThreeDraft,
  type EntryThreeDraft,
} from './fdeEntryThree';

type Props = {
  readonly customerNamespace: string;
  readonly onBriefChange?: (brief: string) => void;
};

export const FdeEntryThreePanel: React.FC<Props> = ({
  customerNamespace,
  onBriefChange,
}) => {
  const ns = customerNamespace.trim();
  const [draft, setDraft] = useState<EntryThreeDraft>(() => loadEntryThreeDraft(ns));

  useEffect(() => {
    const next = loadEntryThreeDraft(ns);
    setDraft(next);
    onBriefChange?.(ns ? formatEntryThreeBrief(next) : '');
  }, [ns, onBriefChange]);

  if (!ns) return null;

  const persist = (next: EntryThreeDraft) => {
    setDraft(next);
    saveEntryThreeDraft(ns, next);
    onBriefChange?.(formatEntryThreeBrief(next));
  };

  const ok = entryThreeComplete(draft);

  return (
    <div className="mb-4 rounded-lg border border-teal-800/40 bg-teal-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-teal-100">进场三问 · 再交 Agent</h3>
        <span className="text-[10px] text-teal-200/70">{formatEntryThreeBrief(draft)}</span>
        {ok ? (
          <span className="text-[10px] text-emerald-300/80">书面齐</span>
        ) : (
          <span className="text-[10px] text-amber-200/70">未齐·禁空口进场</span>
        )}
      </div>
      <p className="text-[11px] text-teal-100/75 leading-relaxed">
        三问有书面答案，Agent 才进得了场；有一问答不上来，先进来的只会是事故。本机草稿，不代跑。
      </p>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>① 允许知道什么（Context / 数据范围）</span>
        <textarea
          className="w-full min-h-[48px] rounded bg-gray-950/50 border border-teal-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.mayKnow}
          onChange={(e) => persist({ ...draft, mayKnow: e.target.value })}
          placeholder="例：仅本客户排程对象与库存可用性；不含薪资/支付明文"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>② 什么结果算正确</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-teal-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.whatCorrect}
          onChange={(e) => persist({ ...draft, whatCorrect: e.target.value })}
          placeholder="例：主路径 10 单全过；P95&lt;2s；与场景 Eval 用例一致"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>③ 允许错到哪（不可越界）</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-teal-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.mayErrTo}
          onChange={(e) => persist({ ...draft, mayErrTo: e.target.value })}
          placeholder="例：不得改主账；跨厂调拨必须停人；投诉率不得升"
        />
      </label>
      <button
        type="button"
        className="text-[10px] text-gray-500 hover:text-gray-300"
        onClick={() => persist(emptyEntryThreeDraft())}
      >
        清空三问草稿
      </button>
    </div>
  );
};

export default FdeEntryThreePanel;
