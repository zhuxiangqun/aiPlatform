/**
 * 场景 Eval 草稿面板 — 「什么叫变好」写清楚；本机持久化。
 */
import React, { useEffect, useState } from 'react';
import {
  emptyScenarioEvalDraft,
  formatScenarioEvalBrief,
  loadScenarioEvalDraft,
  saveScenarioEvalDraft,
  type ScenarioEvalDraft,
} from './fdeScenarioEval';

type Props = {
  readonly customerNamespace: string;
  /** 绑焦点计划 phase，或 global */
  readonly stepKey: string;
  readonly stepLabel?: string;
  readonly onBriefChange?: (brief: string) => void;
};

export const FdeScenarioEvalPanel: React.FC<Props> = ({
  customerNamespace,
  stepKey,
  stepLabel,
  onBriefChange,
}) => {
  const ns = customerNamespace.trim();
  const key = String(stepKey || 'global').trim() || 'global';
  const [draft, setDraft] = useState<ScenarioEvalDraft>(() =>
    loadScenarioEvalDraft(ns, key),
  );

  useEffect(() => {
    const next = loadScenarioEvalDraft(ns, key);
    setDraft(next);
    onBriefChange?.(ns ? formatScenarioEvalBrief(next, stepLabel || key) : '');
  }, [ns, key, stepLabel, onBriefChange]);

  if (!ns) return null;

  const persist = (next: ScenarioEvalDraft) => {
    setDraft(next);
    saveScenarioEvalDraft(ns, key, next);
    onBriefChange?.(formatScenarioEvalBrief(next, stepLabel || key));
  };

  return (
    <div className="mb-4 rounded-lg border border-fuchsia-800/40 bg-fuchsia-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-fuchsia-100">场景 Eval · 什么叫变好</h3>
        <span className="text-[10px] text-fuchsia-200/70">
          {formatScenarioEvalBrief(draft, stepLabel || key)}
        </span>
      </div>
      <p className="text-[11px] text-fuchsia-100/75 leading-relaxed">
        无 Eval 就上自动化等于没刹车。先写用例/指标/边界（本机草稿）；不代跑评测引擎。
        {stepLabel ? ` 当前绑「${stepLabel}」。` : ''}
      </p>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>测试用例（每行一条）</span>
        <textarea
          className="w-full min-h-[64px] rounded bg-gray-950/50 border border-fuchsia-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.casesText}
          onChange={(e) => persist({ ...draft, casesText: e.target.value })}
          placeholder="例：主路径 10 单全过；缺货边界不抛未捕获异常"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>指标与阈值</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-fuchsia-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.metricsText}
          onChange={(e) => persist({ ...draft, metricsText: e.target.value })}
          placeholder="例：P95&lt;2s；Compute Cost 降且用例不回归"
        />
      </label>
      <label className="block text-[10px] text-gray-400 space-y-0.5">
        <span>可接受边界（不可回归）</span>
        <input
          className="w-full rounded bg-gray-950/50 border border-fuchsia-900/50 px-2 py-1 text-[11px] text-gray-200"
          value={draft.boundsText}
          onChange={(e) => persist({ ...draft, boundsText: e.target.value })}
          placeholder="例：不得关掉合规检查；投诉率不得升"
        />
      </label>
      <button
        type="button"
        className="text-[10px] text-gray-500 hover:text-gray-300"
        onClick={() => persist(emptyScenarioEvalDraft())}
      >
        清空本步草稿
      </button>
    </div>
  );
};

export default FdeScenarioEvalPanel;
