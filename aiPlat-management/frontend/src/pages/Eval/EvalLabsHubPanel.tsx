/**
 * 实验与看板入口 — 顶栏不铺齐 P4/G2b/Arena…，从这里点进各面。
 */
import { EVAL_ADVANCED_TABS, type EvalTabId } from './evalTabs';
import { EVAL_TAB_GUIDES } from './evalTabGuides';

type Props = {
  onNavigate?: (tab: EvalTabId) => void;
};

const LAB_TABS = EVAL_ADVANCED_TABS.filter(
  (t) => t.bucket === 'labs' && t.id !== 'labs' && t.inMenu === false,
);

const EXTRA_OPS = EVAL_ADVANCED_TABS.filter(
  (t) =>
    t.bucket === 'ops' &&
    t.inMenu === false &&
    (t.id === 'case-editor' || t.id === 'method-track'),
);

export default function EvalLabsHubPanel({ onNavigate }: Props) {
  return (
    <div className="space-y-4 text-sm" data-testid="eval-labs-hub-panel">
      <p className="text-xs text-gray-400">
        实验/看板与低频治理面集中在此；日常评成果物与验管道请用顶栏主路径。
      </p>
      <section className="space-y-2">
        <h2 className="text-xs uppercase tracking-wide text-gray-500">实验与看板</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {LAB_TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              data-testid={`eval-labs-hub-${t.id}`}
              onClick={() => onNavigate?.(t.id as EvalTabId)}
              className="text-left rounded-lg border border-gray-700 bg-gray-950/50 px-3 py-2.5 hover:bg-gray-800/60"
            >
              <div className="text-gray-100 font-medium text-sm">{t.label}</div>
              <p className="mt-1 text-[11px] text-gray-500 line-clamp-2">
                {EVAL_TAB_GUIDES[t.id]?.what || ''}
              </p>
            </button>
          ))}
        </div>
      </section>
      {EXTRA_OPS.length ? (
        <section className="space-y-2">
          <h2 className="text-xs uppercase tracking-wide text-gray-500">其它治理</h2>
          <div className="flex flex-wrap gap-2">
            {EXTRA_OPS.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => onNavigate?.(t.id as EvalTabId)}
                className="px-2.5 py-1 rounded border border-gray-600 text-xs text-gray-300 hover:bg-gray-800"
              >
                {t.label}
              </button>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
