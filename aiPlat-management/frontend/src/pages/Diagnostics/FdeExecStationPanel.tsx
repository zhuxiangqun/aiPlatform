/**
 * 交付段「执行工位」可见卡 — 不新造执行引擎；指路动作卡/⑧提案 + 治理边界。
 */
import React from 'react';
import type { ProgrammabilityMode } from './fdeProgrammability';

type Props = {
  readonly mode: ProgrammabilityMode | null;
  readonly hasEval: boolean;
  readonly onGotoCanary?: () => void;
  readonly onGotoEvolution?: () => void;
  readonly onGotoAccept?: () => void;
};

export const FdeExecStationPanel: React.FC<Props> = ({
  mode,
  hasEval,
  onGotoCanary,
  onGotoEvolution,
  onGotoAccept,
}) => {
  if (!mode || mode.id === 'human_judgment') return null;

  return (
    <div className="mb-4 rounded-lg border border-cyan-800/40 bg-cyan-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-cyan-100">执行工位 · 分支内建议</h3>
        <span className="text-[10px] text-cyan-200/75">可编程：{mode.label}</span>
      </div>
      <p className="text-[11px] text-cyan-100/80 leading-relaxed">
        能交 Agent 的是有工具·有状态·有反馈·可验证的执行链。默认在分支/提案里改，经审批进评审；
        沿用你的权限，无超级账号。小朱与工位只指路，不代执行生产写入。
      </p>
      {!hasEval ? (
        <p className="text-[11px] text-amber-200/90">
          未见场景 Eval：先写「什么叫变好」，再谈自动改配置 / Evolve。
        </p>
      ) : (
        <p className="text-[11px] text-emerald-200/80">已有场景 Eval 草稿 — 可作为提案验证依据。</p>
      )}
      <ul className="text-[11px] text-gray-400 list-disc pl-4 space-y-0.5">
        <li>动作卡：建议→权限→审批→执行→审计（见验收/诊断动作区）</li>
        <li>⑥ 评测护栏：灰度与回滚预案</li>
        <li>⑧ 进化提案：人审通过才 apply；可 rollback</li>
      </ul>
      <div className="flex flex-wrap gap-2">
        {onGotoCanary ? (
          <button
            type="button"
            className="text-[10px] px-2 py-1 rounded border border-cyan-800/60 text-cyan-200 hover:bg-cyan-950/40"
            onClick={onGotoCanary}
          >
            去⑥评测护栏
          </button>
        ) : null}
        {onGotoEvolution ? (
          <button
            type="button"
            className="text-[10px] px-2 py-1 rounded border border-cyan-800/60 text-cyan-200 hover:bg-cyan-950/40"
            onClick={onGotoEvolution}
          >
            去⑧进化提案
          </button>
        ) : null}
        {onGotoAccept ? (
          <button
            type="button"
            className="text-[10px] px-2 py-1 rounded border border-cyan-800/60 text-cyan-200 hover:bg-cyan-950/40"
            onClick={onGotoAccept}
          >
            去⑦验收（人审）
          </button>
        ) : null}
      </div>
    </div>
  );
};

export default FdeExecStationPanel;
