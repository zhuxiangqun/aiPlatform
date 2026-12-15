/**
 * CRM/ERP 旁路边界契约 — 配置驱动，禁叙事「替代主系统」。
 */
import React, { useMemo } from 'react';
import { formatLegacyBoundaryBrief, loadLegacyBoundary } from './fdeLegacyBoundary';

export const FdeLegacyBoundaryPanel: React.FC = () => {
  const def = useMemo(() => loadLegacyBoundary(), []);
  const brief = formatLegacyBoundaryBrief(def);

  return (
    <div className="mb-4 rounded-lg border border-slate-600/40 bg-slate-950/30 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-slate-100">旁路边界 · CRM/ERP</h3>
        <span className="text-[10px] text-slate-300/70">{brief}</span>
      </div>
      <p className="text-[11px] text-slate-200/75 leading-relaxed">{def.stance}</p>
      <div className="grid gap-2 sm:grid-cols-2">
        <div className="rounded border border-slate-700/50 bg-gray-950/40 px-2 py-1.5">
          <div className="text-[10px] text-emerald-200/80 mb-1">AI-Native 先吃</div>
          <ul className="space-y-0.5 text-[10px] text-gray-300 list-disc pl-3">
            {def.aiNativeOwns.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </div>
        <div className="rounded border border-slate-700/50 bg-gray-950/40 px-2 py-1.5">
          <div className="text-[10px] text-slate-300/80 mb-1">主系统仍保留</div>
          <ul className="space-y-0.5 text-[10px] text-gray-300 list-disc pl-3">
            {def.legacyKeeps.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </div>
      </div>
      <div className="rounded border border-rose-900/40 bg-rose-950/20 px-2 py-1.5">
        <div className="text-[10px] text-rose-200/80 mb-1">禁止宣称</div>
        <ul className="space-y-0.5 text-[10px] text-rose-100/70 list-disc pl-3">
          {def.neverClaim.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default FdeLegacyBoundaryPanel;
