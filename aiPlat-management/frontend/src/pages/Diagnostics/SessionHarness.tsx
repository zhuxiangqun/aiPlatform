/**
 * Q6/Q7 diag-hosts-ui-min：session TTFT（含 host_apm）+ parent→child 边（含 brain_hosts）。
 * 消费 GET /diagnostics/session-ttft 与 /diagnostics/session-edges。
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, RefreshCw } from 'lucide-react';

import { Badge, Button, Card, CardContent, CardHeader, Input, Table, toast } from '../../components/ui';
import { diagnosticsApi } from '../../services';
import { toastGateError } from '../../components/ui';
import { clearPageData, reportPageData } from '../../lib/pageDataBridge';

type TtftMarkers = {
  first_token_at?: number | null;
  first_provision_at?: number | null;
  provision_minus_first_token_s?: number | null;
  backend?: string | null;
  is_remote?: boolean | null;
  host_id?: string | null;
  receipt_path?: string | null;
  apm_path?: string | null;
};

type HostApmRow = {
  host_id?: string;
  apm_path?: string;
  rows?: number;
  _id?: string;
};

type EdgeRow = {
  kind?: string;
  child_session_id?: string;
  shared_session?: boolean;
  q7_eligible?: boolean;
  summary?: string;
  label?: string;
  host_id?: string;
  seq?: number;
  _id?: string;
};

const SessionHarness: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const [sessionId, setSessionId] = useState(() => String(params.get('session_id') || '').trim());
  const [loading, setLoading] = useState(false);
  const [markers, setMarkers] = useState<TtftMarkers | null>(null);
  const [hostApm, setHostApm] = useState<HostApmRow[]>([]);
  const [edges, setEdges] = useState<EdgeRow[]>([]);
  const [brainHosts, setBrainHosts] = useState<string[]>([]);
  const [q7, setQ7] = useState<boolean | null>(null);

  const load = useCallback(async (sid: string) => {
    const id = sid.trim();
    if (!id) {
      toast.error('请填写 session_id');
      return;
    }
    setLoading(true);
    try {
      const [ttft, edgeView] = await Promise.all([
        diagnosticsApi.getSessionTtft({ session_id: id }),
        diagnosticsApi.getSessionEdges({ session_id: id }),
      ]);
      setMarkers((ttft?.markers || null) as TtftMarkers | null);
      const apmList = Array.isArray(ttft?.host_apm) ? ttft.host_apm : [];
      setHostApm(
        apmList.map((r: HostApmRow, i: number) => ({
          ...r,
          _id: `${r.host_id || 'h'}-${i}`,
        })),
      );
      const list = Array.isArray(edgeView?.edges) ? edgeView.edges : [];
      setEdges(list.map((e: EdgeRow, i: number) => ({
        ...e,
        _id: `${e.kind || 'e'}-${e.seq ?? i}-${e.child_session_id || ''}`,
      })));
      const hosts = Array.isArray(edgeView?.brain_hosts) ? edgeView.brain_hosts : [];
      setBrainHosts(hosts.map((h: unknown) => String(h)));
      setQ7(typeof edgeView?.q7_gold_path_satisfied === 'boolean'
        ? edgeView.q7_gold_path_satisfied
        : null);
      setParams({ session_id: id }, { replace: true });
    } catch (e: unknown) {
      setMarkers(null);
      setHostApm([]);
      setEdges([]);
      setBrainHosts([]);
      setQ7(null);
      toastGateError(e, '加载 session harness 诊断失败');
    } finally {
      setLoading(false);
    }
  }, [setParams]);

  useEffect(() => {
    const initial = String(params.get('session_id') || '').trim();
    if (initial) void load(initial);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount once from URL
  }, []);

  useEffect(() => {
    reportPageData('/diagnostics/session-harness', {
      title: 'Session Harness',
      fields: ['session_id', 'ttft', 'host_apm', 'edges', 'brain_hosts', 'q7'],
      total: edges.length,
    });
    return () => clearPageData('/diagnostics/session-harness');
  }, [edges]);

  const markerRows = useMemo(() => {
    if (!markers) return [] as Array<{ key: string; value: string }>;
    return [
      { key: 'backend', value: String(markers.backend ?? '-') },
      { key: 'requested_backend', value: String(markers.requested_backend ?? '-') },
      { key: 'remapped_from_local', value: String(markers.remapped_from_local ?? '-') },
      { key: 'is_remote', value: String(markers.is_remote ?? '-') },
      { key: 'host_id', value: String(markers.host_id ?? '-') },
      { key: 'first_token_at', value: String(markers.first_token_at ?? '-') },
      { key: 'first_provision_at', value: String(markers.first_provision_at ?? '-') },
      {
        key: 'provision_minus_first_token_s',
        value: String(markers.provision_minus_first_token_s ?? '-'),
      },
      { key: 'receipt_path', value: String(markers.receipt_path ?? '-') },
      { key: 'apm_path', value: String(markers.apm_path ?? '-') },
    ];
  }, [markers]);

  return (
    <div className="space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/diagnostics" className="text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="text-xl font-semibold">Session Harness</h1>
        <Badge variant="info">Q6/Q7 diag-hosts-ui-min</Badge>
        {q7 != null && (
          <Badge variant={q7 ? 'success' : 'default'}>
            q7_gold_path={String(q7)}
          </Badge>
        )}
        {brainHosts.map((h) => (
          <Badge key={h} variant="default">
            brain:{h}
          </Badge>
        ))}
      </div>
      <p className="text-sm text-muted-foreground">
        查询 TTFT 标记/按 host APM 与 parent→child 事件边（含 brain_hosts；内部诊断面）。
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

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="py-3 text-sm font-medium">TTFT markers</CardHeader>
          <CardContent>
            <Table
              loading={loading}
              data={markerRows}
              rowKey="key"
              emptyText="无 TTFT 数据"
              columns={[
                { key: 'key', title: 'field', dataIndex: 'key', width: 220 },
                {
                  key: 'value',
                  title: 'value',
                  dataIndex: 'value',
                  ellipsis: true,
                  render: (v: string) => <span className="font-mono text-xs">{v}</span>,
                },
              ]}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="py-3 text-sm font-medium">TTFT host APM</CardHeader>
          <CardContent>
            <Table
              loading={loading}
              data={hostApm as any[]}
              rowKey="_id"
              emptyText="无 host APM"
              columns={[
                { key: 'host_id', title: 'host', dataIndex: 'host_id', width: 120 },
                { key: 'rows', title: 'rows', dataIndex: 'rows', width: 70 },
                {
                  key: 'apm_path',
                  title: 'apm_path',
                  dataIndex: 'apm_path',
                  ellipsis: true,
                  render: (v: string) => <span className="font-mono text-xs">{v || '-'}</span>,
                },
              ]}
            />
          </CardContent>
        </Card>

        <Card className="md:col-span-2">
          <CardHeader className="py-3 text-sm font-medium">session edges</CardHeader>
          <CardContent>
            <Table
              loading={loading}
              data={edges as any[]}
              rowKey="_id"
              emptyText="无边"
              columns={[
                { key: 'kind', title: 'kind', dataIndex: 'kind', width: 90 },
                { key: 'host_id', title: 'host', dataIndex: 'host_id', width: 100 },
                { key: 'child_session_id', title: 'child', dataIndex: 'child_session_id', ellipsis: true },
                {
                  key: 'shared_session',
                  title: 'shared',
                  dataIndex: 'shared_session',
                  width: 80,
                  render: (v: boolean) => String(Boolean(v)),
                },
                {
                  key: 'summary',
                  title: 'summary',
                  dataIndex: 'summary',
                  ellipsis: true,
                  render: (v: string) => v || '-',
                },
              ]}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default SessionHarness;
