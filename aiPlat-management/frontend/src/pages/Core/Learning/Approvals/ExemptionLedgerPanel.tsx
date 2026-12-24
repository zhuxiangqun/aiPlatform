import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Plus, RefreshCw, ShieldOff } from 'lucide-react';

import { approvalsApi, type ApprovalExemptionItem } from '../../../../services';
import { Badge, Button, Card, CardContent, CardHeader, Input, Table, toast, toastGateError } from '../../../../components/ui';

function defaultExpiresLocal(): string {
  const d = new Date(Date.now() + 30 * 24 * 60 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function localToIso(local: string): string {
  const ms = Date.parse(local);
  if (!Number.isFinite(ms)) return local;
  return new Date(ms).toISOString();
}

const ExemptionLedgerPanel: React.FC = () => {
  const [items, setItems] = useState<ApprovalExemptionItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeOnly, setActiveOnly] = useState(false);
  const [pattern, setPattern] = useState('');
  const [rationale, setRationale] = useState('');
  const [expiresLocal, setExpiresLocal] = useState(defaultExpiresLocal);
  const [saving, setSaving] = useState(false);
  const [revoking, setRevoking] = useState<string | null>(null);

  const fetchList = useCallback(async () => {
    setLoading(true);
    try {
      const res = await approvalsApi.listExemptions({ active_only: activeOnly });
      setItems(res.items || []);
    } catch (e: unknown) {
      toastGateError(e as Error, '加载豁免台账失败');
    } finally {
      setLoading(false);
    }
  }, [activeOnly]);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  const upsert = async () => {
    const tool_pattern = pattern.trim();
    if (!tool_pattern) {
      toast.error('请填写 tool_pattern（如 email 或 notifier*）');
      return;
    }
    if (!rationale.trim()) {
      toast.error('豁免必须写理由');
      return;
    }
    const expires_at = localToIso(expiresLocal);
    if (!expires_at) {
      toast.error('到期日无效');
      return;
    }
    setSaving(true);
    try {
      await approvalsApi.upsertExemption({
        tool_pattern,
        expires_at,
        rationale: rationale.trim(),
      });
      toast.success('已写入豁免（签批人取当前登录身份）');
      setPattern('');
      setRationale('');
      setExpiresLocal(defaultExpiresLocal());
      await fetchList();
    } catch (e: unknown) {
      toastGateError(e as Error, '写入豁免失败');
    } finally {
      setSaving(false);
    }
  };

  const revoke = useCallback(async (id: string) => {
    if (!window.confirm(`收回豁免 ${id}？到期未复核也会自动失效。`)) return;
    setRevoking(id);
    try {
      await approvalsApi.revokeExemption(id);
      toast.success('已收回豁免');
      await fetchList();
    } catch (e: unknown) {
      toastGateError(e as Error, '收回失败');
    } finally {
      setRevoking(null);
    }
  }, [fetchList]);

  const columns = useMemo(
    () => [
      {
        title: 'id',
        dataIndex: 'exemption_id',
        key: 'exemption_id',
        render: (v: string) => <code className="text-xs bg-dark-hover px-1.5 py-0.5 rounded">{v}</code>,
      },
      { title: 'tool_pattern', dataIndex: 'tool_pattern', key: 'tool_pattern' },
      { title: 'approved_by', dataIndex: 'approved_by', key: 'approved_by' },
      {
        title: 'expires_at',
        key: 'expires_at',
        render: (_: unknown, r: ApprovalExemptionItem) => {
          const ms = Date.parse(String(r.expires_at || ''));
          const expired = Number.isFinite(ms) && ms <= Date.now();
          return (
            <span className={`text-xs ${expired ? 'text-red-400' : 'text-gray-300'}`}>
              {String(r.expires_at || '').replace('T', ' ').slice(0, 19)}
              {expired ? '（已到期）' : ''}
            </span>
          );
        },
      },
      {
        title: 'state',
        key: 'state',
        render: (_: unknown, r: ApprovalExemptionItem) => {
          const ms = Date.parse(String(r.expires_at || ''));
          const expired = Number.isFinite(ms) && ms <= Date.now();
          if (r.revoked) return <Badge variant="default">revoked</Badge>;
          if (expired) return <Badge variant="warning">expired</Badge>;
          return <Badge variant="success">active</Badge>;
        },
      },
      {
        title: 'rationale',
        dataIndex: 'rationale',
        key: 'rationale',
        render: (v: string) => <span className="text-xs text-gray-400">{v || '-'}</span>,
      },
      {
        title: 'actions',
        key: 'actions',
        render: (_: unknown, r: ApprovalExemptionItem) =>
          r.revoked ? (
            <span className="text-xs text-gray-600">—</span>
          ) : (
            <Button
              variant="ghost"
              icon={<ShieldOff size={14} />}
              loading={revoking === r.exemption_id}
              onClick={() => revoke(r.exemption_id)}
            >
              收回
            </Button>
          ),
      },
    ],
    [revoking, revoke],
  );

  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="text-sm font-semibold text-gray-200">P0-G 审批豁免台账</div>
            <div className="text-xs text-gray-500 mt-1">
              具名审批人 + 到期日；禁止永久豁免。签批人由服务端会话决定，页面不传 approved_by。hard floor 不可豁免。
            </div>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-xs text-gray-400 flex items-center gap-1">
              <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} />
              仅有效
            </label>
            <Button variant="secondary" icon={<RefreshCw size={14} />} onClick={fetchList} loading={loading}>
              刷新
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-2 mb-3">
          <Input placeholder="tool_pattern（email / notifier*）" value={pattern} onChange={(e) => setPattern(e.target.value)} />
          <Input type="datetime-local" value={expiresLocal} onChange={(e) => setExpiresLocal(e.target.value)} />
          <Input placeholder="理由（必填）" value={rationale} onChange={(e) => setRationale(e.target.value)} />
          <Button variant="secondary" icon={<Plus size={14} />} onClick={upsert} loading={saving}>
            新增豁免
          </Button>
        </div>
        <Table columns={columns as any} data={items} rowKey={(r: ApprovalExemptionItem) => r.exemption_id} />
      </CardContent>
    </Card>
  );
};

export default ExemptionLedgerPanel;
