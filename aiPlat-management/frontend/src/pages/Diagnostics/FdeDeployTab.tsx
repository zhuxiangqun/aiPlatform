/**
 * DeployTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import {
  Download, Package, RefreshCw
} from 'lucide-react';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const DeployTab: React.FC<{
  readonly profile: string | null;
  readonly onDeployed: (taskId: string) => void;
  readonly customerName?: string;
  readonly domainId?: string;
}> = ({ profile, onDeployed, customerName = '', domainId = '' }) => {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [delivery, setDelivery] = useState<any>(null);
  const [deliveryLoading, setDeliveryLoading] = useState(false);
  const [approveLoading, setApproveLoading] = useState(false);
  const [builderProjectId, setBuilderProjectId] = useState('');
  const [builderBusy, setBuilderBusy] = useState(false);

  const poll = useCallback(async (id: string) => {
    const r = await fetch(API(`/package/${id}`));
    const s = await r.json();
    setStatus(s);
    if (s.status === 'running') setTimeout(() => poll(id), 2000);
  }, []);

  const pollDelivery = useCallback(async (id: string) => {
    const r = await fetch(API(`/delivery-pipeline/${id}`));
    if (!r.ok) return;
    const s = await r.json();
    setDelivery(s);
  }, []);

  const startPackage = async () => {
    setLoading(true);
    setStatus(null);
    try {
      const r = await fetch(API('/package'), { method: 'POST' });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const { task_id } = await r.json();
      setTaskId(task_id);
      onDeployed(task_id);
      poll(task_id);
    } catch (e: any) {
      setStatus({ status: 'error', progress: 0, detail: `启动失败: ${e.message || '未知错误'}`, log: [{ icon: 'error', msg: '无法连接到打包服务，请重试' }] });
    } finally {
      setLoading(false);
    }
  };

  const startDelivery = async () => {
    setDeliveryLoading(true);
    try {
      const r = await fetch(API('/delivery-pipeline/start'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          template_id: 'fde_delivery_v1',
          customer_name: customerName || 'demo-customer',
          domain_id: domainId || '',
          actor: 'fde_engineer',
          builder_project_id: builderProjectId.trim() || '',
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
      toast?.success?.(`交付 session 已启动: ${data.session_id}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '启动交付 Pipeline 失败');
    } finally {
      setDeliveryLoading(false);
    }
  };

  const approveDelivery = async () => {
    if (!delivery?.session_id) return;
    setApproveLoading(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/approve`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feedback: 'workbench approve' }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
      if (data.phase === 'eval_blocked') {
        toast?.error?.(`Eval 门未过: ${(data.eval_gate?.reasons || []).join(', ') || 'builder observation required'}`);
      }
    } catch (e: any) {
      toast?.error?.(e?.message || '审批失败');
    } finally {
      setApproveLoading(false);
    }
  };

  const linkBuilder = async () => {
    if (!delivery?.session_id || !builderProjectId.trim()) {
      toast?.error?.('需要 session 与 Builder project_id');
      return;
    }
    setBuilderBusy(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/link-builder`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ builder_project_id: builderProjectId.trim() }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
      toast?.success?.(`已链接 Builder: ${builderProjectId.trim()}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '链接 Builder 失败');
    } finally {
      setBuilderBusy(false);
    }
  };

  const observeBuilder = async () => {
    if (!delivery?.session_id) return;
    setBuilderBusy(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/observe-builder`), { method: 'POST' });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      setDelivery(data);
    } catch (e: any) {
      toast?.error?.(e?.message || '观测 Builder 失败');
    } finally {
      setBuilderBusy(false);
    }
  };

  const startBuilder = async () => {
    if (!delivery?.session_id) return;
    setBuilderBusy(true);
    try {
      const r = await fetch(API(`/delivery-pipeline/${delivery.session_id}/start-builder`), { method: 'POST' });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
      await pollDelivery(delivery.session_id);
      toast?.success?.(data.message || '已请求 Builder start_pipeline');
    } catch (e: any) {
      toast?.error?.(e?.message || '启动 Builder 失败（需已确认 PRD 的工厂项目）');
    } finally {
      setBuilderBusy(false);
    }
  };

  useEffect(() => {
    if (!delivery?.session_id || delivery.phase === 'done') return;
    const t = setInterval(() => pollDelivery(delivery.session_id), 3000);
    return () => clearInterval(t);
  }, [delivery?.session_id, delivery?.phase, pollDelivery]);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">平台离线包</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">打包平台运行时离线包，不等于客户应用已构建完成。</p>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="default" size="sm" onClick={startPackage} loading={loading}>
              <Package className="w-3.5 h-3.5 mr-1" />打包平台离线包
            </Button>
          </div>
          {status && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <div className="bg-gray-700 rounded-full h-2 flex-1">
                  <div className={`h-2 rounded-full ${status.status === 'error' ? 'bg-red-500' : 'bg-blue-500'}`} style={{ width: `${status.progress || 0}%` }} />
                </div>
                <span className="text-gray-400 text-xs">{status.progress || 0}%</span>
              </div>
              <p className={`text-xs ${status.status === 'error' ? 'text-red-400' : 'text-gray-400'}`}>{status.detail}</p>
              {status.log && status.log.length > 0 && (
                <div className="space-y-0.5 mt-1">
                  {status.log.map((entry: any, i: number) => {
                    const icons: Record<string, { icon: string; color: string }> = { check: { icon: '✓', color: 'text-green-400' }, warn: { icon: '⚠', color: 'text-yellow-400' }, error: { icon: '✗', color: 'text-red-400' }, skip: { icon: '—', color: 'text-gray-500' }, info: { icon: 'ℹ', color: 'text-blue-400' } };
                    const ic = icons[entry.icon] || icons.info;
                    return (<div key={i} className={`text-[11px] ${ic.color}`}><span className="w-4 inline-block">{ic.icon}</span> {entry.msg}</div>);
                  })}
                </div>
              )}
              {status.download_url && (
                <a href={API(`/package/${taskId}/download`)} className="inline-flex items-center gap-1 text-blue-400 text-xs hover:underline">
                  <Download className="w-3 h-3" />下载 ({status.size_display || `${status.size_mb || 0} MB`})
                </a>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <span className="text-sm font-medium">启动交付 Pipeline</span>
          <p className="text-[11px] text-amber-200/80 mt-1 font-normal">
            服务端 stage cursor（fde_delivery_v1）。Phase 3：可选链接 Builder project_id，工作台只启动/观测/验收工厂产物，不平行构建。
          </p>
        </CardHeader>
        <CardContent className="space-y-3">
          <input
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            placeholder="Builder project_id（可选，Phase 3）"
            value={builderProjectId}
            onChange={e => setBuilderProjectId(e.target.value)}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="default" size="sm" onClick={startDelivery} loading={deliveryLoading}>
              <Play className="w-3.5 h-3.5 mr-1" />启动交付 Pipeline
            </Button>
            {delivery?.session_id && (
              <Button variant="ghost" size="sm" onClick={linkBuilder} loading={builderBusy} disabled={!builderProjectId.trim()}>
                链接 Builder
              </Button>
            )}
            {delivery?.builder_project_id && (
              <>
                <Button variant="ghost" size="sm" onClick={observeBuilder} loading={builderBusy}>
                  <RefreshCw className="w-3.5 h-3.5 mr-1" />观测 Builder
                </Button>
                <Button variant="ghost" size="sm" onClick={startBuilder} loading={builderBusy}>
                  启动工厂 Pipeline
                </Button>
              </>
            )}
            {(delivery?.phase === 'paused' || delivery?.phase === 'eval_blocked') && (
              <Button variant="ghost" size="sm" onClick={approveDelivery} loading={approveLoading}>
                {delivery.phase === 'eval_blocked' ? '重试 Eval / 验收' : `批准 HITL（${delivery.hitl_phase || delivery.current_stage_id}）`}
              </Button>
            )}
            {delivery?.session_id && (
              <Button variant="ghost" size="sm" onClick={() => pollDelivery(delivery.session_id)}>
                <RefreshCw className="w-3.5 h-3.5 mr-1" />刷新
              </Button>
            )}
          </div>
          {delivery && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <div className="bg-gray-700 rounded-full h-2 flex-1">
                  <div className={`h-2 rounded-full ${delivery.phase === 'eval_blocked' ? 'bg-amber-500' : 'bg-green-500'}`} style={{ width: `${delivery.progress_pct || 0}%` }} />
                </div>
                <span className="text-gray-400 text-xs">{delivery.progress_pct || 0}%</span>
              </div>
              <p className="text-xs text-gray-400">
                session={delivery.session_id} · phase={delivery.phase} · stage={delivery.current_stage_id}
                {delivery.builder_project_id ? ` · builder=${delivery.builder_project_id}` : ''}
                {delivery.honesty?.note ? ` · ${delivery.honesty.note}` : ''}
              </p>
              {delivery.builder_observation && (
                <p className="text-[11px] text-cyan-300/90">
                  Builder 观测: phase={delivery.builder_observation.phase || '—'}
                  {delivery.builder_observation.detail ? ` · ${delivery.builder_observation.detail}` : ''}
                </p>
              )}
              {(delivery.artifact_links || []).length > 0 && (
                <div className="space-y-0.5">
                  <p className="text-[11px] text-gray-500">产物链接（工厂）</p>
                  {(delivery.artifact_links || []).slice(0, 8).map((a: any, i: number) => (
                    <div key={i} className="text-[11px] text-blue-300/90 truncate">
                      [{a.kind || 'artifact'}] {a.id || a.url}
                      {a.url ? ` → ${a.url}` : ''}
                    </div>
                  ))}
                </div>
              )}
              {delivery.eval_gate && (
                <p className={`text-[11px] ${delivery.eval_gate.passed ? 'text-green-400' : 'text-amber-300'}`}>
                  Eval {delivery.eval_gate.gate_id}: {delivery.eval_gate.passed ? 'pass' : 'blocked'}
                  {(delivery.eval_gate.reasons || []).length ? ` (${delivery.eval_gate.reasons.join(', ')})` : ''}
                </p>
              )}
              <div className="space-y-0.5">
                {(delivery.stages || []).map((s: any) => (
                  <div key={s.id} className="text-[11px] text-gray-400">
                    <span className="w-16 inline-block text-gray-500">{s.status}</span>
                    {s.agent_name || s.id}{s.hitl ? ' (HITL)' : ''}
                  </div>
                ))}
              </div>
              {(delivery.hitl_events || []).length > 0 && (
                <p className="text-[11px] text-gray-500">HITL 事件: {delivery.hitl_events.length}</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
// ═══════════════════════════════════════════════════════════
// ③ 问题重构 — 客户诊断
// ═══════════════════════════════════════════════════════════
