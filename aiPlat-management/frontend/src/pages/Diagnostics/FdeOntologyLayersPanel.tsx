/**
 * AI-Native 三层运行时探针面板 — 语义/控制/服务真证据，禁止空勾「已建模」。
 */
import React, { useMemo } from 'react';
import {
  formatOntologyLayersBrief,
  ontologyLayerHelp,
  ontologyLayersClosed,
  probeOntologyLayers,
  type OntologyLayersInput,
} from './fdeOntologyLayers';

type Props = {
  readonly input: OntologyLayersInput;
};

export const FdeOntologyLayersPanel: React.FC<Props> = ({ input }) => {
  const probes = useMemo(() => probeOntologyLayers(input), [input]);
  const brief = formatOntologyLayersBrief(probes);
  const closed = ontologyLayersClosed(probes);

  return (
    <div className="mb-4 rounded-lg border border-sky-800/40 bg-sky-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-sky-100">AI-Native 三层运行时</h3>
        <span className="text-[10px] text-sky-200/70">{brief}</span>
        {closed ? (
          <span className="text-[10px] text-emerald-300/80">可讨论认词→规则→动作</span>
        ) : (
          <span className="text-[10px] text-amber-200/70">未齐·禁空勾已建模</span>
        )}
      </div>
      <p className="text-[11px] text-sky-100/75 leading-relaxed">
        本体不只是清单：语义认对象、控制判停点、服务可触发受控动作。证据来自本台实况。
      </p>
      <ul className="space-y-1.5">
        {probes.map((p) => (
          <li
            key={p.id}
            className="rounded border border-sky-900/40 bg-gray-950/30 px-2 py-1.5 text-[11px]"
          >
            <div className="flex items-start gap-2">
              <span className={p.ok ? 'text-emerald-400' : 'text-amber-400'}>
                {p.ok ? '●' : '○'}
              </span>
              <span className="min-w-0 flex-1">
                <span className="text-sky-100/90 font-medium">{p.label}</span>
                <span className="text-gray-500"> · {ontologyLayerHelp(p.id)}</span>
                <span className="block text-gray-400 mt-0.5">{p.evidence}</span>
              </span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default FdeOntologyLayersPanel;
