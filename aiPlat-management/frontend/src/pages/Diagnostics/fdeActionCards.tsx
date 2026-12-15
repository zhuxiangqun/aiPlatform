/**
 * FDE ActionCardsSection — 可执行动作卡片。
 * 卡片常驻安全链状态条（建议→权限→审批→执行→审计），映射 /actions/execute 回执。
 */
import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import {
  actionSafetyStageLabels,
  actionSafetyStages,
  mapExecuteReceiptToSafetyStrip,
  type ActionSafetyStrip,
} from './fdeActionSafety';

const API = (path: string) => `/api/platform/apps/fde${path}`;

function SafetyStripView({ strip }: { strip: ActionSafetyStrip }) {
  const labels = actionSafetyStageLabels();
  const stages = actionSafetyStages();
  const toneClass =
    strip.tone === 'ok'
      ? 'text-emerald-300/90'
      : strip.tone === 'blocked'
        ? 'text-red-300/90'
        : strip.tone === 'warn'
          ? 'text-amber-200/90'
          : 'text-gray-400';
  return (
    <div className="mb-3 rounded border border-gray-700/60 bg-gray-950/40 px-2 py-1.5 space-y-1">
      <div className="flex flex-wrap gap-1">
        {stages.map((st, i) => {
          const active = st === strip.active;
          return (
            <span key={st} className="inline-flex items-center gap-1 text-[10px]">
              {i > 0 ? <span className="text-gray-600">→</span> : null}
              <span
                className={
                  active
                    ? 'px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-200'
                    : 'px-1.5 py-0.5 rounded text-gray-500'
                }
              >
                {labels[st]}
              </span>
            </span>
          );
        })}
      </div>
      <div className={`text-[11px] leading-relaxed ${toneClass}`}>{strip.label}</div>
    </div>
  );
}

export const ActionCardsSection: React.FC<{
  readonly specId: string;
  readonly domainId: string;
  readonly className: string;
  readonly state: string;
  readonly onExecuted?: () => void;
  /** Demo defaults merged into execute params (e.g. catalog_id for data-gov). */
  readonly defaultParams?: Record<string, string>;
  /** Role sent to /actions/execute (ABox ACL). Default analyst. */
  readonly actorRole?: string;
}> = ({ specId, domainId, className, state, onExecuted, defaultParams, actorRole }) => {
  const [actions, setActions] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [lastReceipt, setLastReceipt] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    if (!specId || !state) return;
    setLastReceipt(null);
    fetch(API(`/actions?class=${encodeURIComponent(className)}&state=${encodeURIComponent(state)}&domain=${encodeURIComponent(domainId)}`))
      .then(r => r.json()).then(d => setActions(d.actions || []))
      .catch(() => setActions([]));
  }, [specId, className, state, domainId]);

  const handleExecute = async (actionId: string, params: Record<string, string>, schema?: any) => {
    setLoading(true);
    try {
      const merged: Record<string, string> = { ...(defaultParams || {}), ...(params || {}) };
      const props = schema?.properties || {};
      for (const [k, sch] of Object.entries(props) as [string, any][]) {
        if (sch?.const != null && (merged[k] == null || merged[k] === '')) {
          merged[k] = String(sch.const);
        }
      }
      const r = await fetch(API('/actions/execute'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action_id: actionId,
          entity_id: [domainId, specId],
          params: merged,
          actor: 'fde_engineer',
          role: actorRole || 'analyst',
        }),
      });
      const d = await r.json();
      setLastReceipt(d && typeof d === 'object' ? d : { status: 'error', error: 'empty' });
      if (d.status === 'executed') {
        toast?.success?.(`已执行: ${d.effect || d.new_state || '操作成功'}`);
        if (d.compensation) toast?.info?.(`补偿: ${d.compensation}`);
        onExecuted?.();
      } else if (d.status === 'blocked') {
        const color: Record<string, string> = {
          permission: '红色', state: '橙色', class: '橙色', scope: '灰色', abox_acl: '紫色',
        };
        toast?.warning?.(`${color[d.constraint_type] || d.constraint_type}拦截: ${d.reason || ''}`);
      } else if (d.status === 'pending_approval') {
        toast?.info?.('已提交审批');
      } else if (d.status === 'throttled' && d.require_justification) {
        const reason = window.prompt(`${d.reason}\n\n请输入复核理由以继续执行：`);
        if (reason) handleExecute(actionId, { ...merged, __justification: reason }, schema);
      } else if (d.status === 'not_found') {
        toast?.error?.(d.error || '实体不存在，请先创建演示工单');
      } else if (d.status === 'invalid_params' || d.status === 'invalid') {
        const errDetail = Array.isArray(d.errors) ? d.errors.join('; ') : (d.error || d.reason || '');
        toast?.error?.(errDetail || '参数无效');
      } else {
        toast?.error?.(d.error || d.reason || '执行失败');
      }
    } catch (e: any) {
      setLastReceipt({ status: 'error', error: e?.message || '请求失败' });
      toast?.error?.(e?.message || '请求失败');
    }
    finally { setLoading(false); }
  };

  if (!actions.length) {
    return (
      <div className="text-xs text-gray-500 px-1 py-2">
        当前状态「{state || '—'}」下无可用动作（或实体未选）。
      </div>
    );
  }

  const safetyStrip = mapExecuteReceiptToSafetyStrip(lastReceipt, true);

  const fieldDefault = (key: string) => {
    if (defaultParams?.[key]) return defaultParams[key];
    if (key === 'assigned_technician' || key === 'technician_id' || key === 'installed_by') return 'TECH-DEMO-001';
    if (key === 'suspected_root' || key === 'root_entity_id') return 'MW-Redis主';
    if (key === 'path_note') return 'SVC-查询→SVC-动作→MW-Redis主';
    if (key === 'catalog_id') return 'CAT-积分流水';
    return '';
  };

  return (
    <Card>
      <CardHeader><span className="text-sm font-medium">可执行动作 · {state}</span></CardHeader>
      <CardContent>
        {safetyStrip ? <SafetyStripView strip={safetyStrip} /> : null}
        <div className="space-y-3">
          {actions.map(action => (
            <div key={action.action_id} className="p-3 rounded bg-gray-800/50 border border-gray-700/50">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-gray-200">{action.label}</span>
                <div className="flex items-center gap-1">
                  {action.action_kind && action.action_kind !== 'legacy' && (
                    <span className={`text-[10px] px-1.5 py-0.5 rounded ${
                      action.action_kind === 'customer'
                        ? 'bg-cyan-500/20 text-cyan-300'
                        : 'bg-violet-500/20 text-violet-300'
                    }`}>{action.action_kind === 'customer' ? '客户运营' : '平台诊断'}</span>
                  )}
                  <span className={`text-[10px] px-1.5 py-0.5 rounded ${
                  action.risk_level === 'critical' ? 'bg-red-500/20 text-red-400' :
                  action.risk_level === 'high' ? 'bg-orange-500/20 text-orange-400' :
                  action.risk_level === 'medium' ? 'bg-yellow-500/20 text-yellow-400' :
                  'bg-green-500/20 text-green-400'
                }`}>{action.risk_level}</span>
                </div>
              </div>
              <div className="text-xs text-gray-400 mb-2">{action.effect_semantics}</div>
              {action.compensation && (
                <div className="text-[11px] text-orange-400/80 mb-2">补偿: {action.compensation}</div>
              )}
              {action.input_schema?.properties && (
                <div className="mb-2 space-y-1">
                  {Object.entries(action.input_schema.properties as Record<string, any>).map(([key, schema]: [string, any]) => (
                    schema?.const != null ? (
                      <div key={key} className="text-[10px] text-gray-500">{key}= {String(schema.const)}</div>
                    ) : (
                    <input key={key}
                      className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
                      placeholder={schema.description || key}
                      defaultValue={fieldDefault(key)}
                      onChange={e => { action._params = action._params || {}; action._params[key] = e.target.value; }} />
                    )
                  ))}
                </div>
              )}
              <Button variant="default" size="sm" loading={loading}
                onClick={() => {
                  const base = { ...(defaultParams || {}), ...(action._params || {}) };
                  const props = action.input_schema?.properties || {};
                  for (const key of Object.keys(props)) {
                    if (props[key]?.const != null) continue;
                    if (!base[key]) {
                      const d = fieldDefault(key);
                      if (d) base[key] = d;
                    }
                  }
                  handleExecute(action.action_id, base, action.input_schema);
                }}>执行</Button>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
};
