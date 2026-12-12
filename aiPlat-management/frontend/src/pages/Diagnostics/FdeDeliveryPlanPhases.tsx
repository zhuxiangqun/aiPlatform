/**
 * 交付计划已生成后的进度 / 诚实锁 / 阶段清单（从 FdeDeliveryPlanTab 拆出）。
 */
import React from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import {
  PHASE_HOWTO,
  gate0EvidenceLines,
  type CustomerGateSnapshot,
  type DeliveryPlan,
  type DeliveryPlanTabKey,
  type PlanStep,
} from './fdeDeliveryPlanModel';

type Props = {
  readonly plan: DeliveryPlan;
  readonly customer?: CustomerGateSnapshot | null;
  readonly progressLabel: string;
  readonly pct: number;
  readonly expanded: Record<string, boolean>;
  readonly setExpanded: React.Dispatch<React.SetStateAction<Record<string, boolean>>>;
  readonly editingLocks: boolean;
  readonly setEditingLocks: (v: boolean) => void;
  readonly locksDraft: string;
  readonly setLocksDraft: (v: string) => void;
  readonly savingLocks: boolean;
  readonly beginEditLocks: () => void;
  readonly saveHonestyLocks: () => void;
  readonly toggleManual: (step: PlanStep, done: boolean) => void;
  readonly onGotoTab: (tab: DeliveryPlanTabKey) => void;
};

/**
 * 计划进度面板（父组件持有 fetch / 状态）。
 *
 * Args:
 *   plan / customer / progressLabel / pct: 计划与进度展示
 *   expanded / setExpanded: 阶段折叠
 *   editingLocks / locksDraft / savingLocks + 回调: 诚实锁编辑
 *   toggleManual / onGotoTab: 手勾与跳转
 */
export const FdeDeliveryPlanPhases: React.FC<Props> = ({
  plan,
  customer,
  progressLabel,
  pct,
  expanded,
  setExpanded,
  editingLocks,
  setEditingLocks,
  locksDraft,
  setLocksDraft,
  savingLocks,
  beginEditLocks,
  saveHonestyLocks,
  toggleManual,
  onGotoTab,
}) => (
  <div className="rounded-lg border border-gray-700/60 bg-gray-900/40 p-4 space-y-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="text-sm text-gray-200">
        {plan.source?.title || '交付计划'}
        <span className="ml-2 text-xs text-gray-500">
          {plan.summary?.delivery_type === 'new_domain' ? '新建域交付' : '标准交付'}
          {typeof plan.summary?.phase0_days === 'number' ? ` · 建议 ${plan.summary.phase0_days} 人日` : ''}
          {plan.source?.kind === 'upload'
            ? ` · 上传${plan.source?.filename ? ` ${plan.source.filename}` : ''}`
            : ' · 粘贴'}
          {plan.llm_ok === false ? ' · 骨架模式' : plan.llm_ok ? ' · LLM 已填空' : ''}
        </span>
      </div>
      <div className="text-xs text-amber-300/90">{progressLabel}</div>
    </div>
    <div className="h-2 rounded bg-gray-800 overflow-hidden">
      <div className="h-full bg-blue-500 transition-all" style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
    </div>
    <p className="text-[11px] text-gray-500 leading-relaxed">
      ①–⑧是 FDE 主路径。Gate0（进场决策）勾选只在①客户工作区；本页仅展示进度与诚实锁。应用工厂可并行，不替代④–⑦。
      展开阶段看「怎么做」；无 auto 的项谈定后手勾，有 auto 的项去对应 Tab 做完再「刷新进度」。
    </p>
    {plan.summary?.summary_note && (
      <p className="text-xs text-gray-400">{plan.summary.summary_note}</p>
    )}
    <div className="rounded border border-amber-700/40 bg-amber-950/20 px-3 py-2 space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="text-xs font-medium text-amber-200/90">诚实锁（宣称边界）</div>
        {!editingLocks ? (
          <button
            type="button"
            className="text-[11px] text-blue-400 hover:underline"
            onClick={beginEditLocks}
          >
            编辑诚实锁
          </button>
        ) : (
          <div className="flex gap-2">
            <button
              type="button"
              className="text-[11px] text-gray-400 hover:underline"
              disabled={savingLocks}
              onClick={() => setEditingLocks(false)}
            >
              取消
            </button>
            <button
              type="button"
              className="text-[11px] text-blue-400 hover:underline disabled:opacity-50"
              disabled={savingLocks}
              onClick={() => saveHonestyLocks()}
            >
              {savingLocks ? '保存中…' : '保存'}
            </button>
          </div>
        )}
      </div>
      {editingLocks ? (
        <>
          <textarea
            className="w-full min-h-[120px] rounded bg-gray-900/80 border border-amber-800/50 px-2 py-1.5 text-xs text-amber-50 leading-relaxed"
            value={locksDraft}
            onChange={(e) => setLocksDraft(e.target.value)}
            placeholder="每行一条诚实锁；可清空后保存"
          />
          <p className="text-[10px] text-amber-200/60">每行一条；保存后立即落盘，无需重新「生成计划」。</p>
        </>
      ) : (plan.summary?.honesty_locks || []).length > 0 ? (
        <ul className="text-xs text-amber-200/80 list-disc pl-5 space-y-0.5">
          {plan.summary!.honesty_locks!.map((x, i) => (
            <li key={i}>{x}</li>
          ))}
        </ul>
      ) : (
        <p className="text-[11px] text-amber-200/60">暂无诚实锁。可点「编辑诚实锁」添加，或重新生成计划由模型填入。</p>
      )}
    </div>

    <div className="space-y-2">
      {(plan.phases || []).map((ph) => {
        const open = expanded[ph.id] ?? false;
        const steps = ph.steps || [];
        const doneCount = steps.filter((s) => s.status === 'done').length;
        const skipped = steps.every((s) => s.status === 'skipped');
        return (
          <div key={ph.id} className={`rounded border border-gray-700/50 ${skipped ? 'opacity-50' : ''}`}>
            <button
              type="button"
              className="w-full flex items-center gap-2 px-3 py-2 text-left text-sm text-gray-200 hover:bg-gray-800/50"
              onClick={() => setExpanded((m) => ({ ...m, [ph.id]: !open }))}
            >
              {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
              <span className="flex-1">{ph.title}</span>
              <span className="text-xs text-gray-500">
                {skipped ? 'skipped' : `${doneCount}/${steps.length}`}
              </span>
              {ph.fde_tab && (
                <span
                  className="text-xs text-blue-400 hover:underline"
                  onClick={(e) => {
                    e.stopPropagation();
                    if (ph.id === 'factory') {
                      // 同页打开，避免第二套驾驶舱；returnTo 供工厂页回 FDE
                      window.location.assign('/app/factory?returnTo=fde&step=plan');
                      return;
                    }
                    onGotoTab(ph.fde_tab as DeliveryPlanTabKey);
                  }}
                >
                  前往
                </span>
              )}
            </button>
            {open && (
              <div className="border-t border-gray-700/40 px-3 py-2 space-y-2">
                {PHASE_HOWTO[ph.id] && (
                  <p className="text-[11px] text-sky-200/80 leading-relaxed px-1">
                    {PHASE_HOWTO[ph.id]}
                  </p>
                )}
                {ph.id === 'gate0' ? (
                  <div className="rounded border border-violet-800/40 bg-violet-950/20 px-2 py-2 space-y-2">
                    <p className="text-[11px] text-violet-100/90 leading-relaxed">
                      Gate0 勾选已收敛到①客户工作区（避免双入口）。本页只读进度；改部署模式/诚实锁后去①勾选，再回本页「刷新进度」。
                    </p>
                    <ul className="space-y-1.5">
                      {steps.map((st) => {
                        const isDone = st.status === 'done' || st.status === 'skipped';
                        const locks = (plan.summary?.honesty_locks || []).map(String);
                        const evidence = gate0EvidenceLines(
                          st.id,
                          customer || undefined,
                          locks,
                        );
                        return (
                          <li
                            key={st.id}
                            className="rounded bg-gray-800/40 px-2 py-1.5 text-xs text-gray-300"
                          >
                            <span className={isDone ? 'text-green-400' : 'text-amber-300'}>
                              {isDone ? '✓' : '○'}
                            </span>{' '}
                            {st.title}
                            {evidence.filled.length > 0 ? (
                              <ul className="mt-1 text-[10px] text-emerald-300/80 list-disc pl-4">
                                {evidence.filled.slice(0, 2).map((line, i) => (
                                  <li key={i}>{line}</li>
                                ))}
                              </ul>
                            ) : null}
                          </li>
                        );
                      })}
                    </ul>
                    <button
                      type="button"
                      className="text-[11px] text-sky-300 hover:underline"
                      onClick={() => onGotoTab('customers')}
                    >
                      去①勾选 Gate0 →
                    </button>
                  </div>
                ) : (
                  steps.map((st) => {
                    const isAuto = !!st.auto_check;
                    const isDone = st.status === 'done';
                    const isSkipped = st.status === 'skipped';
                    return (
                      <div key={st.id} className="rounded bg-gray-800/40 px-2 py-1.5">
                        <div className="flex items-start gap-2 text-xs">
                          {isAuto || isSkipped ? (
                            <span className={`mt-0.5 ${isDone ? 'text-green-400' : 'text-gray-500'}`}>
                              {isSkipped ? '—' : isDone ? '✓' : '○'}
                            </span>
                          ) : (
                            <input
                              type="checkbox"
                              className="mt-0.5"
                              checked={!!st.manual_done || isDone}
                              onChange={(e) => toggleManual(st, e.target.checked)}
                            />
                          )}
                          <div className="flex-1">
                            <div className="text-gray-200">
                              {st.title}
                              {isAuto && (
                                <span className="ml-1 text-gray-500">auto:{st.auto_check}</span>
                              )}
                            </div>
                            {(st.ops || []).length > 0 && (
                              <ul className="mt-1 text-gray-500 list-disc pl-4 space-y-0.5">
                                {st.ops!.map((op, i) => (
                                  <li key={i}>{op}</li>
                                ))}
                              </ul>
                            )}
                            {ph.id === 'factory' && (
                              <a
                                href="/app/factory?returnTo=fde&step=plan"
                                className="inline-flex items-center gap-1 mt-1 text-blue-400 hover:underline"
                              >
                                打开应用工厂（同页）
                              </a>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  </div>
);

export default FdeDeliveryPlanPhases;
