/**
 * Gate0 进场决策清单 — 挂在①客户工作区（与骨架 fde_tab=customers 对齐），避免只在「交付计划」页才能勾。
 */
import React, { useCallback, useEffect, useState } from 'react';
import { toast } from '../../components/ui';
import {
  PHASE_HOWTO,
  gate0EvidenceLines,
  unwrapPlan,
  type CustomerGateSnapshot,
  type DeliveryPlan,
  type PlanStep,
} from './fdeDeliveryPlanModel';
import { formatGapBadge, gapForPlanPhase } from './fdeCapabilityGaps';

const API = (path: string) => `/api/platform/apps/fde${path}`;

type Props = {
  readonly customerNamespace: string;
  readonly customer?: CustomerGateSnapshot | null;
  readonly pipeline: {
    customer: boolean;
    domain: boolean;
    diagnosis: boolean;
    pocProfile: boolean;
    deployVersion: boolean;
    canaryResult: boolean;
    adopted: boolean;
  };
  readonly onGotoPlanTab: () => void;
};

/**
 * ① 内嵌 Gate0 勾选面板。
 * Args:
 *   customerNamespace: 当前客户 ns
 *   customer: Profile 摘要（部署模式等）
 *   pipeline: 进度刷新快照
 *   onGotoPlanTab: 去交付计划页改诚实锁
 */
export const FdeGate0Panel: React.FC<Props> = ({
  customerNamespace,
  customer,
  pipeline,
  onGotoPlanTab,
}) => {
  const ns = customerNamespace.trim();
  const [plan, setPlan] = useState<DeliveryPlan | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    if (!ns) {
      setPlan(null);
      return;
    }
    setLoading(true);
    try {
      const r = await fetch(API(`/delivery-plan?customer_namespace=${encodeURIComponent(ns)}`));
      const j = await r.json();
      setPlan(unwrapPlan(j));
    } catch (e: any) {
      toast?.error?.(`加载 Gate0 失败: ${(e?.message || String(e)).slice(0, 80)}`);
    } finally {
      setLoading(false);
    }
  }, [ns]);

  useEffect(() => {
    void load();
  }, [load, pipeline.customer]);

  const gate0 = (plan?.phases || []).find((ph) => ph.id === 'gate0');
  const steps = gate0?.steps || [];
  const locks = (plan?.summary?.honesty_locks || []).map(String);
  const openCount = steps.filter((s) => s.status !== 'done' && s.status !== 'skipped').length;

  const toggle = async (step: PlanStep, done: boolean) => {
    if (!ns || !step.id) return;
    try {
      const r = await fetch(API(`/delivery-plan/steps/${encodeURIComponent(step.id)}`), {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          customer_namespace: ns,
          manual_done: done,
          pipeline_snapshot: pipeline,
        }),
      });
      const j = await r.json();
      if (!r.ok) {
        toast?.error?.(j?.detail || `勾选失败 HTTP ${r.status}`);
        return;
      }
      setPlan(unwrapPlan(j));
    } catch (e: any) {
      toast?.error?.(`勾选失败: ${(e?.message || String(e)).slice(0, 80)}`);
    }
  };

  if (!ns) return null;
  if (!plan) {
    return (
      <div className="mb-4 rounded-lg border border-violet-800/40 bg-violet-950/20 px-3 py-2.5 text-[11px] text-violet-100/85 space-y-1">
        <div className="font-medium text-violet-100 text-xs">Gate0 进场决策</div>
        <p>
          {loading ? '加载计划…' : '尚无交付计划。先去「交付计划」生成计划后，再在本页勾选 Gate0。'}
        </p>
        <button type="button" className="text-sky-300 hover:underline" onClick={onGotoPlanTab}>
          打开交付计划 →
        </button>
      </div>
    );
  }
  if (!gate0 || steps.length === 0) return null;

  return (
    <div className="mb-4 rounded-lg border border-violet-800/40 bg-violet-950/20 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-violet-100">Gate0 进场决策 · 本页勾选</h3>
        <span className="text-[10px] text-amber-200/85">
          {formatGapBadge(gapForPlanPhase('gate0'))}
        </span>
        <span className="text-[10px] text-violet-200/70">
          {openCount ? `未完成 ${openCount} 项` : '本阶段已齐'}
        </span>
        <button
          type="button"
          className="ml-auto text-[10px] text-sky-300 hover:underline"
          onClick={onGotoPlanTab}
        >
          编辑诚实锁 / 计划明细
        </button>
      </div>
      <p className="text-[11px] text-violet-100/80 leading-relaxed">{PHASE_HOWTO.gate0}</p>
      <ul className="space-y-2">
        {steps.map((st) => {
          const isDone = st.status === 'done' || st.status === 'skipped';
          const evidence = gate0EvidenceLines(st.id, customer || undefined, locks);
          return (
            <li
              key={st.id}
              className="rounded border border-violet-900/50 bg-gray-950/40 px-2 py-1.5 text-[11px]"
            >
              <label className="flex items-start gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={!!st.manual_done || isDone}
                  disabled={st.status === 'skipped'}
                  onChange={(e) => void toggle(st, e.target.checked)}
                />
                <span className="min-w-0 flex-1">
                  <span className="text-gray-200">{st.title || st.id}</span>
                  {st.pass_when ? (
                    <div className="mt-0.5 text-[10px] text-emerald-200/85">过关：{st.pass_when}</div>
                  ) : null}
                  {evidence.filled.length > 0 ? (
                    <ul className="mt-1 text-[10px] text-emerald-300/80 space-y-0.5">
                      {evidence.filled.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  ) : (
                    <div className="mt-1 text-[10px] text-amber-200/80">{evidence.missingHint}</div>
                  )}
                </span>
              </label>
            </li>
          );
        })}
      </ul>
    </div>
  );
};

export default FdeGate0Panel;
