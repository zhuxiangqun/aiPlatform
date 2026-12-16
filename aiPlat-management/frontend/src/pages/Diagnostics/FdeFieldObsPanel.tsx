/**
 * 现场观察卡 — 坐旁边看绕开系统；本机草稿，不代执行。
 */
import React, { useEffect, useState } from 'react';
import {
  emptyFieldObsDraft,
  fieldObsHasContent,
  formatFieldObsBrief,
  loadFieldObsDraft,
  saveFieldObsDraft,
  type FieldObsDraft,
} from './fdeFieldObs';

type Props = {
  readonly customerNamespace: string;
  readonly onBriefChange?: (brief: string) => void;
};

export const FdeFieldObsPanel: React.FC<Props> = ({
  customerNamespace,
  onBriefChange,
}) => {
  const ns = customerNamespace.trim();
  const [draft, setDraft] = useState<FieldObsDraft>(() => loadFieldObsDraft(ns));

  useEffect(() => {
    const next = loadFieldObsDraft(ns);
    setDraft(next);
    onBriefChange?.(ns ? formatFieldObsBrief(next) : '');
  }, [ns, onBriefChange]);

  if (!ns) return null;

  const persist = (next: FieldObsDraft) => {
    setDraft(next);
    saveFieldObsDraft(ns, next);
    onBriefChange?.(formatFieldObsBrief(next));
  };

  const has = fieldObsHasContent(draft);

  return (
    <div className="mb-4 rounded-lg border border-lime-800/40 bg-lime-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-lime-100">现场观察 · 坐旁边看</h3>
        <span className="text-[10px] text-lime-200/70">{formatFieldObsBrief(draft)}</span>
        {has ? (
          <span className="text-[10px] text-emerald-300/80">有目击</span>
        ) : (
          <span className="text-[10px] text-amber-200/70">未见·翻译易空转</span>
        )}
      </div>
      <p className="text-[11px] text-lime-100/75 leading-relaxed">
        三道缺口不在书里，在客户旁边。记下谁绕开系统、卡在哪、可写成哪句验收；不代改诊断正文。
      </p>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>目击：谁 / 在哪 / 做什么</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-lime-900/50 px-2 py-1 text-[11px] text-gray-200"
          aria-label="目击：谁 / 在哪 / 做什么"
          value={draft.whoWhereWhat}
          onChange={(e) => persist({ ...draft, whoWhereWhat: e.target.value })}
          placeholder="例：仓管在发货台；调度在排程屏旁"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>绕开系统 / 影子流程</span>
        <textarea
          className="w-full min-h-[48px] rounded bg-gray-950/50 border border-lime-900/50 px-2 py-1 text-[11px] text-gray-200"
          aria-label="绕开系统 / 影子流程"
          value={draft.workaround}
          onChange={(e) => persist({ ...draft, workaround: e.target.value })}
          placeholder="例：Excel 影子库存；微信群口头改单"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>痛点 / 何时卡住</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-lime-900/50 px-2 py-1 text-[11px] text-gray-200"
          aria-label="痛点 / 何时卡住"
          value={draft.painPoint}
          onChange={(e) => persist({ ...draft, painPoint: e.target.value })}
          placeholder="例：缺货要跑三层楼问人；跨厂调拨无入口"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>可写成验收的一句（喂判断席）</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-lime-900/50 px-2 py-1 text-[11px] text-gray-200"
          aria-label="可写成验收的一句（喂判断席）"
          value={draft.acceptHint}
          onChange={(e) => persist({ ...draft, acceptHint: e.target.value })}
          placeholder="例：缺货路径须在屏上停人并给出候补仓，不得只弹 Toast"
        />
      </label>
      <button
        type="button"
        className="text-[10px] text-gray-500 hover:text-gray-300"
        onClick={() => persist(emptyFieldObsDraft())}
      >
        清空观察草稿
      </button>
    </div>
  );
};

export default FdeFieldObsPanel;
