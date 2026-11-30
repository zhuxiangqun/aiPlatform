/**
 * G-panel-ui-min：按 session 聚合失败域（hand/brain/session）。
 * 消费 GET /diagnostics/failure-domains。
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, RefreshCw } from 'lucide-react';

import { Badge, Button, Card, CardContent, CardHeader, Input, Table, toast } from '../../components/ui';
import { diagnosticsApi } from '../../services';
import { toastGateError } from '../../components/ui';
import { clearPageData, reportPageData } from '../../lib/pageDataBridge';

type Agg = {
  session_id?: string;
  total?: number;
  by_stall?: Record<string, number>;
  by_layer?: Record<string, number>;
  samples?: Array<{
    seq?: number;
    event_type?: string;
    stall_domain?: string;
    layer?: string;
    trace_id?: string;
  }>;
};

type CountRow = { key: string; count: number };

const FailureDomains: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const [sessionId, setSessionId] = useState(() => String(params.get('session_id') || '').trim());
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<Agg | null>(null);

  const load = useCallback(async (sid: string) => {
    const id = sid.trim();
    if (!id) {
      toast.error('请填写 session_id');
      return;
    }
    setLoading(true);
    try {
      const res = await diagnosticsApi.getFailureDomains({ session_id: id, limit: 200 });
      setData(res as Agg);
      setParams({ session_id: id }, { replace: true });
    } catch (e: unknown) {
      setData(null);
      toastGateError(e, '加载失败域失败');
    } finally {
      setLoading(false);
    }
  }, [setParams]);

  useEffect(() => {
    const initial = String(params.get('session_id') || '').trim();
    if (initial) {
      void load(initial);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount once from URL
  }, []);

  useEffect(() => {
    reportPageData('/diagnostics/failure-domains', {
      title: '失败域',
      fields: ['session_id', 'by_stall', 'by_layer', 'samples'],
      total: data?.total ?? 0,
    });
    return () => clearPageData('/diagnostics/failure-domains');
  }, [data]);

  const layerRows: CountRow[] = useMemo(() => {
    const by = data?.by_layer || {};
    return Object.entries(by)
      .map(([key, count]) => ({ key, count }))
      .sort((a, b) => b.count - a.count);
  }, [data]);

  const stallRows: CountRow[] = useMemo(() => {
    const by = data?.by_stall || {};
    return Object.entries(by)
      .map(([key, count]) => ({ key, count }))
      .sort((a, b) => b.count - a.count);
  }, [data]);

  const samples = useMemo(
    () => (Array.isArray(data?.samples) ? data!.samples! : []).map((s, i) => ({
      ...s,
      _id: `${s.seq ?? i}-${s.event_type ?? ''}-${s.trace_id ?? ''}`,
    })),
    [data],
  );

  return (
    <div className="space-y-4 p-4">
      <div className="flex items-center gap-3">
        <Link to="/diagnostics" className="text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="text-xl font-semibold">失败域聚合</h1>
        <Badge variant="info">G-panel-ui-min</Badge>
      </div>
      <p className="text-sm text-muted-foreground">
        按 session 查看 stall_domain / cattle layer（hand ≠ brain）。数据来自 session 事件归因，非跨 session 看板。
      </p>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-2 py-3">
          <span className="text-sm font-medium">查询</span>
          <Button
            size="sm"
            variant="secondary"
            disabled={loading}
            onClick={() => void load(sessionId)}
          >
            <RefreshCw className={`mr-1 h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            查询
          </Button>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-2">
          <Input
            className="max-w-md"
            placeholder="session_id / project_id"
            value={sessionId}
            onChange={(e) => setSessionId(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void load(sessionId);
            }}
          />
        </CardContent>
      </Card>

      {data && (
        <>
          <div className="flex flex-wrap gap-3 text-sm">
            <span>
              session: <code>{data.session_id || sessionId}</code>
            </span>
            <span>
              total: <strong>{data.total ?? 0}</strong>
            </span>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader className="py-3 text-sm font-medium">by_layer</CardHeader>
              <CardContent>
                <Table
                  loading={loading}
                  data={layerRows}
                  rowKey="key"
                  emptyText="无数据"
                  columns={[
                    {
                      key: 'key',
                      title: 'layer',
                      dataIndex: 'key',
                      render: (v: string) => (
                        <Badge variant={v === 'hand' ? 'error' : 'default'}>{v}</Badge>
                      ),
                    },
                    { key: 'count', title: 'count', dataIndex: 'count', width: 100 },
                  ]}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="py-3 text-sm font-medium">by_stall</CardHeader>
              <CardContent>
                <Table
                  loading={loading}
                  data={stallRows}
                  rowKey="key"
                  emptyText="无数据"
                  columns={[
                    {
                      key: 'key',
                      title: 'stall_domain',
                      dataIndex: 'key',
                      render: (v: string) => <code>{v}</code>,
                    },
                    { key: 'count', title: 'count', dataIndex: 'count', width: 100 },
                  ]}
                />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="py-3 text-sm font-medium">samples（最多 10）</CardHeader>
            <CardContent>
              <Table
                loading={loading}
                data={samples as any[]}
                rowKey="_id"
                emptyText="无样本"
                columns={[
                  { key: 'seq', title: 'seq', dataIndex: 'seq', width: 80 },
                  { key: 'event_type', title: 'event', dataIndex: 'event_type' },
                  { key: 'layer', title: 'layer', dataIndex: 'layer', width: 100 },
                  { key: 'stall_domain', title: 'stall', dataIndex: 'stall_domain' },
                  {
                    key: 'trace_id',
                    title: 'trace',
                    dataIndex: 'trace_id',
                    ellipsis: true,
                    render: (v: string) => (
                      <span className="font-mono text-xs">{v || '-'}</span>
                    ),
                  },
                ]}
              />
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
};

export default FailureDomains;
