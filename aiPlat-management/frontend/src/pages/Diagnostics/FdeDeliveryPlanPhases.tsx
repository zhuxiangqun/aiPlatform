/**
 * 交付计划已生成后的进度摘要 + 诚实锁（阶段清单已收敛到左侧 FdePlanShell，本页不再重复）。
 */
import React from 'react';
import type { DeliveryPlan } from './fdeDeliveryPlanModel';

type Props = {
  readonly plan: DeliveryPlan;
  readonly progressLabel: string;
  readonly pct: number;
  readonly editingLocks: boolean;
  readonly setEditingLocks: (v: boolean) => void;
  readonly locksDraft: string;
  readonly setLocksDraft: (v: string) => void;
  readonly savingLocks: boolean;
  readonly beginEditLocks: () => void;
  readonly saveHonestyLocks: () => void;
};

/**
 * 计划摘要与诚实锁面板（父组件持有 fetch / 状态）。
 *
 * Args:
 *   plan / progressLabel / pct: 计划与进度展示
 *   editingLocks / locksDraft / savingLocks + 回调: 诚实锁编辑
 */
export const FdeDeliveryPlanPhases: React.FC<Props> = ({
  plan,
  progressLabel,
  pct,
  editingLocks,
  setEditingLocks,
  locksDraft,
  setLocksDraft,
  savingLocks,
  beginEditLocks,
  saveHonestyLocks,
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
      ①–⑧阶段清单与手勾在左侧「交付计划清单」；Gate0 勾选只在①客户工作区。本页保留进度摘要与诚实锁编辑。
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
  </div>
);

export default FdeDeliveryPlanPhases;
