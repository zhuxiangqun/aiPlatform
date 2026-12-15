/**
 * 现场回灌轨迹卡 — Context / Tool / 停人 / 可进生产；本机草稿。
 */
import React, { useEffect, useState } from 'react';
import {
  emptyBackpropDraft,
  formatBackpropBrief,
  loadBackpropDraft,
  saveBackpropDraft,
  type BackpropDraft,
} from './fdeBackprop';

type Props = {
  readonly customerNamespace: string;
  readonly onBriefChange?: (brief: string) => void;
};

export const FdeBackpropPanel: React.FC<Props> = ({
  customerNamespace,
  onBriefChange,
}) => {
  const ns = customerNamespace.trim();
  const [draft, setDraft] = useState<BackpropDraft>(() => loadBackpropDraft(ns));

  useEffect(() => {
    const next = loadBackpropDraft(ns);
    setDraft(next);
    onBriefChange?.(ns ? formatBackpropBrief(next) : '');
  }, [ns, onBriefChange]);

  if (!ns) return null;

  const persist = (next: BackpropDraft) => {
    setDraft(next);
    saveBackpropDraft(ns, next);
    onBriefChange?.(formatBackpropBrief(next));
  };

  return (
    <div className="mb-4 rounded-lg border border-orange-800/40 bg-orange-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-orange-100">现场回灌 · Delta→产品</h3>
        <span className="text-[10px] text-orange-200/70">{formatBackpropBrief(draft)}</span>
      </div>
      <p className="text-[11px] text-orange-100/75 leading-relaxed">
        签收席要把现场经验写回：缺什么上下文、用了什么工具、何时必须停人、何时可进生产。不代改代码。
      </p>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>需要的 Context</span>
        <textarea
          className="w-full min-h-[48px] rounded bg-gray-950/50 border border-orange-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.contextNeeded}
          onChange={(e) => persist({ ...draft, contextNeeded: e.target.value })}
          placeholder="例：排程对象字段、库存可用性、客户承诺窗口"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>用过的 Tool / 动作</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-orange-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.toolsUsed}
          onChange={(e) => persist({ ...draft, toolsUsed: e.target.value })}
          placeholder="例：lookup_inventory；create_workorder（经审批）"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>何时必须停人</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-orange-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.stopForHuman}
          onChange={(e) => persist({ ...draft, stopForHuman: e.target.value })}
          placeholder="例：缺货超阈值；跨厂调拨；客户合同例外"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>可进生产条件</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-orange-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.prodReadyWhen}
          onChange={(e) => persist({ ...draft, prodReadyWhen: e.target.value })}
          placeholder="例：场景Eval绿 + 结果签收席认领 + 旁路不碰主账"
        />
      </label>
      <button
        type="button"
        className="text-[10px] text-gray-500 hover:text-gray-300"
        onClick={() => persist(emptyBackpropDraft())}
      >
        清空回灌草稿
      </button>
    </div>
  );
};

export default FdeBackpropPanel;
