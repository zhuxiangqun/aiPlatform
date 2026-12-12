/**
 * AcceptTab 专家扩展区：Action 竖切 / 三柱 / 案例学习 / 治理 / 周报。
 * 签收主路径留在 FdeAcceptTab，降低单文件体积。
 */
import React, { useCallback, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import WeeklyReport from './WeeklyReport';
import GovernanceLoopPanel from '../Knowledge/GovernanceLoopPanel';
import OrgL5Panel from '../Knowledge/OrgL5Panel';
import { ActionCardsSection } from './fdeActionCards';

const API = (path: string) => `/api/platform/apps/fde${path}`;

type Props = {
  readonly specId: string;
  readonly canaryPassed: boolean;
};

/**
 * Args:
 *   specId: 当前签收 Spec
 *   canaryPassed: 灰度通过后才露 fde-delivery Action 卡
 */
export const FdeAcceptExtras: React.FC<Props> = ({ specId, canaryPassed }) => {
  const [orderEntityId, setOrderEntityId] = useState('');
  const [orderState, setOrderState] = useState('pending');
  const [orderList, setOrderList] = useState<{ entity_id: string; name: string; state: string }[]>([]);
  const [orderBusy, setOrderBusy] = useState(false);
  const [alertEntityId, setAlertEntityId] = useState('');
  const [alertState, setAlertState] = useState('open');
  const [alertList, setAlertList] = useState<{ entity_id: string; name: string; state: string }[]>([]);
  const [alertBusy, setAlertBusy] = useState(false);
  const [govAssetId, setGovAssetId] = useState('DA-积分流水');
  const [govAssetState, setGovAssetState] = useState('meta_ready');
  const [govTableId, setGovTableId] = useState('TBL-tmp_export');
  const [govTableState, setGovTableState] = useState('raw');
  const [govCatalogId, setGovCatalogId] = useState('CAT-积分流水');
  const [govBusy, setGovBusy] = useState(false);
  const [govAclNote, setGovAclNote] = useState('');
  const [govFieldNote, setGovFieldNote] = useState('');
  const [metricHandover, setMetricHandover] = useState<any>(null);
  const [handoverBusy, setHandoverBusy] = useState(false);

  const [pillars, setPillars] = useState<any>(null);
  const [pillarsBusy, setPillarsBusy] = useState(false);

  const [caseDomain, setCaseDomain] = useState('it-ops');
  const [caseQuery, setCaseQuery] = useState('ServiceEndpoint triage');
  const [caseHits, setCaseHits] = useState<any[]>([]);
  const [caseBusy, setCaseBusy] = useState(false);
  const [caseNote, setCaseNote] = useState('');
  const [caseSelected, setCaseSelected] = useState('');
  const [caseMeta, setCaseMeta] = useState<any>(null);
  const [caseFactoryHref, setCaseFactoryHref] = useState('');

  const refreshOrders = useCallback(async (selectId?: string) => {
    try {
      const r = await fetch(API('/graph/entities?domain=lock-service&class=' + encodeURIComponent('安装工单')));
      const d = await r.json();
      const ents = d.entities || [];
      setOrderList(ents);
      const pick = selectId || orderEntityId;
      const cur = ents.find((e: any) => e.entity_id === pick) || ents[0];
      if (cur) {
        setOrderEntityId(cur.entity_id);
        setOrderState(cur.state || 'pending');
      } else if (!ents.length) {
        setOrderEntityId('');
        setOrderState('pending');
      }
    } catch {
      /* ignore */
    }
  }, [orderEntityId]);

  const refreshAlerts = useCallback(async (selectId?: string) => {
    try {
      const r = await fetch(API('/graph/entities?domain=it-ops&class=' + encodeURIComponent('告警')));
      const d = await r.json();
      const ents = d.entities || [];
      setAlertList(ents);
      const pick = selectId || alertEntityId;
      const cur = ents.find((e: any) => e.entity_id === pick) || ents[0];
      if (cur) {
        setAlertEntityId(cur.entity_id);
        setAlertState(cur.state || 'open');
      } else if (!ents.length) {
        setAlertEntityId('');
        setAlertState('open');
      }
    } catch {
      /* ignore */
    }
  }, [alertEntityId]);

  const refreshGovAssets = useCallback(async () => {
    try {
      const [ra, rt, rAcl, rViewerAsset, rAdminAsset] = await Promise.all([
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('数据资产'))),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('物理表'))),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('物理表') + '&actor_role=viewer')),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('数据资产') + '&actor_role=viewer')),
        fetch(API('/graph/entities?domain=data-gov&class=' + encodeURIComponent('数据资产') + '&actor_role=admin')),
      ]);
      const da = await ra.json();
      const dt = await rt.json();
      const dAcl = await rAcl.json();
      const dViewerA = await rViewerAsset.json();
      const dAdminA = await rAdminAsset.json();
      const assets = da.entities || [];
      const tables = dt.entities || [];
      const main = assets.find((e: any) => e.entity_id === 'DA-积分流水') || assets[0];
      if (main) {
        setGovAssetId(main.entity_id);
        setGovAssetState(main.state || 'meta_ready');
      }
      const ghost = tables.find((e: any) => e.entity_id === 'TBL-tmp_export') || tables[0];
      if (ghost) {
        setGovTableId(ghost.entity_id);
        setGovTableState(ghost.state || 'raw');
      }
      const viewerCount = (dAcl.entities || []).length;
      setGovAclNote(
        `viewer 可见物理表 ${viewerCount}/${tables.length}（幽灵表对 viewer 应隐藏）`,
      );
      const vMain = (dViewerA.entities || []).find((e: any) => e.entity_id === 'DA-积分流水');
      const aMain = (dAdminA.entities || []).find((e: any) => e.entity_id === 'DA-积分流水');
      const vContact = vMain?.metadata?.owner_contact ?? vMain?.owner_contact ?? '—';
      const aContact = aMain?.metadata?.owner_contact ?? aMain?.owner_contact ?? '—';
      setGovFieldNote(`owner_contact：viewer=${vContact} / admin=${aContact}`);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => { refreshOrders(); refreshAlerts(); refreshGovAssets(); }, []);

  const createDemoOrder = async () => {
    setOrderBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: 'lock-service',
          class_name: '安装工单',
          state: 'pending',
          with_technician: true,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(`已创建工单 ${d.entity_id}`);
      await refreshOrders(d.entity_id);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建演示工单失败');
    } finally {
      setOrderBusy(false);
    }
  };

  const createDemoAlert = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'it-ops-alert' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(`已创建告警 ${d.entity_id}（拓扑含 ${d.default_root || 'MW-REDIS-1'}）`);
      await refreshAlerts(d.entity_id);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建演示告警失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const createComplexDemoAlert = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'it-ops-alert-complex' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(
        `已创建教学复杂拓扑 ${d.entity_id}（${(d.alerts || []).length} 告警，根因候选 ${d.default_root || 'MW-Redis主'}）`,
      );
      await refreshAlerts(d.entity_id);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建教学复杂拓扑失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const importSampleAlerts = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/import'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain_id: 'it-ops', use_sample: true }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '导入失败');
      const primary = d.primary_alert_id || '';
      toast?.success?.(
        `已导入样例告警（路径B）：实体 ${(d.created_entities || []).length}，跳过 ${(d.skipped || []).length}；主告警 ${primary || '—'}`,
      );
      await refreshAlerts(primary || undefined);
    } catch (e: any) {
      toast?.error?.(e?.message || '导入样例告警失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const importTableMapSample = async () => {
    setAlertBusy(true);
    try {
      const r = await fetch(API('/graph/import'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain_id: 'it-ops', source_type: 'table_map', use_sample: true }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '表映射导入失败');
      const primary = d.primary_alert_id || d.primary_id || '';
      toast?.success?.(
        `已导入表/CSV样例（路径B table_map）：实体 ${(d.created_entities || []).length}；主告警 ${primary || '—'}`,
      );
      await refreshAlerts(primary || undefined);
    } catch (e: any) {
      toast?.error?.(e?.message || '表映射导入失败');
    } finally {
      setAlertBusy(false);
    }
  };

  const loadPillars = async (did = 'it-ops') => {
    setPillarsBusy(true);
    try {
      const r = await fetch(API(`/ontology/pillars/${encodeURIComponent(did)}`));
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '加载三柱失败');
      setPillars(d);
    } catch (e: any) {
      toast?.error?.(e?.message || '加载三柱失败');
    } finally {
      setPillarsBusy(false);
    }
  };

  const loadCaseMeta = async (did?: string) => {
    try {
      const d0 = encodeURIComponent(did || caseDomain || '');
      const r = await fetch(API(`/ontology/cases/meta?domain_id=${d0}`));
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '加载学习状态失败');
      setCaseMeta(d);
    } catch (e: any) {
      toast?.error?.(e?.message || '加载学习状态失败');
    }
  };

  const seedOntologyCase = async () => {
    setCaseBusy(true);
    try {
      const r = await fetch(API('/ontology/cases'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: caseDomain || 'it-ops',
          title: '演示：高回报分诊案例',
          summary: 'alert triage 实体 ServiceEndpoint 根因定位成功；缺口提示 缺失实体 NewObservabilitySignal',
          outcome: 'success',
          reward: 0.85,
          action_id: 'customer_action:it-ops:triage_alert',
          tags: ['demo', 'triage'],
          metadata: { gap_hint: '实体 NewObservabilitySignal' },
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '写入案例失败');
      setCaseSelected(d.case_id || '');
      setCaseNote(`已写入案例 ${d.case_id || '—'}（不改 live YAML）`);
      toast?.success?.('案例已写入');
      await searchOntologyCases(d.case_id);
      await loadCaseMeta();
    } catch (e: any) {
      toast?.error?.(e?.message || '写入案例失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const searchOntologyCases = async (preferId?: string) => {
    setCaseBusy(true);
    try {
      const q = encodeURIComponent(caseQuery || '');
      const did = encodeURIComponent(caseDomain || 'it-ops');
      const r = await fetch(API(`/ontology/cases/search?domain_id=${did}&q=${q}&top_k=8`));
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '检索失败');
      const hits = d.cases || d.hits || d.results || (Array.isArray(d) ? d : []);
      setCaseHits(hits);
      if (preferId) setCaseSelected(preferId);
      else if (hits[0]?.case_id) setCaseSelected(hits[0].case_id);
      setCaseNote(`检索到 ${hits.length} 条（奖励加权/UCB；非 RL）`);
      await loadCaseMeta();
    } catch (e: any) {
      toast?.error?.(e?.message || '检索失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const feedbackOntologyCase = async () => {
    if (!caseSelected) {
      toast?.error?.('请先写入或检索并选中案例');
      return;
    }
    setCaseBusy(true);
    try {
      const r = await fetch(API(`/ontology/cases/${encodeURIComponent(caseSelected)}/feedback`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          rating: 0.95,
          note: 'AcceptTab demo useful',
          actor: 'fde-demo',
          auto_enqueue: true,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '反馈失败');
      const prop = d.evolve?.proposal_id || '';
      setCaseNote(
        `反馈 ok · reward_ema=${d.feedback?.reward_ema ?? '—'} · evolve=${d.evolve?.status || 'skipped'} · proposal=${prop || '—'} · auto_apply=${String(d.auto_apply ?? false)}`,
      );
      if (prop && !String(prop).startsWith('draft_local_')) {
        toast?.success?.('反馈已写回；可去业务本体工厂批准提案');
        setCaseFactoryHref(
          `/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}&proposal=${encodeURIComponent(prop)}`,
        );
      } else {
        toast?.success?.('反馈已写回（高回报可入提案草稿）');
      }
      await searchOntologyCases(caseSelected);
    } catch (e: any) {
      toast?.error?.(e?.message || '反馈失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const evolveOntologyCase = async () => {
    if (!caseSelected) {
      toast?.error?.('请先选中案例');
      return;
    }
    setCaseBusy(true);
    try {
      const r = await fetch(API(`/ontology/cases/${encodeURIComponent(caseSelected)}/evolve`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ force: true, author: 'fde-demo' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '进化提案失败');
      setCaseNote(
        `evolve=${d.status} · class=${d.suggested_class || '—'} · proposal=${d.proposal_id || '—'} · auto_apply=${String(d.auto_apply)}` +
          (d.auto_apply
            ? '（edge 自动 apply，可回滚）'
            : '（须业务本体工厂批准→apply；EDGE_AUTO_APPLY 默认关）'),
      );
      if (d.proposal_id && !String(d.proposal_id).startsWith('draft_local_') && !d.auto_apply) {
        const href = `/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}&proposal=${encodeURIComponent(d.proposal_id)}`;
        setCaseFactoryHref(href);
        toast?.success?.('已入队本体提案草稿 — 点下方链到业务本体工厂批准');
      } else {
        toast?.success?.(d.auto_apply ? 'edge 已自动 apply（可回滚）' : '已入队本体提案草稿');
      }
    } catch (e: any) {
      toast?.error?.(e?.message || '进化提案失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const rollbackOntologyCase = async () => {
    if (!caseSelected) {
      toast?.error?.('请先选中案例');
      return;
    }
    setCaseBusy(true);
    try {
      const r = await fetch(API(`/ontology/cases/${encodeURIComponent(caseSelected)}/rollback`), {
        method: 'POST',
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '回滚失败');
      if (!d.ok) throw new Error(d.reason || '回滚未执行');
      setCaseNote(`已回滚 proposal=${d.proposal_id || '—'} → v${d.restored_version ?? '—'}`);
      toast?.success?.('已回滚 live YAML');
    } catch (e: any) {
      toast?.error?.(e?.message || '回滚失败');
    } finally {
      setCaseBusy(false);
    }
  };

  const createGovDemoAssets = async () => {
    setGovBusy(true);
    try {
      const r = await fetch(API('/graph/entities'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'data-gov-assets' }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || '创建失败');
      toast?.success?.(
        `已创建治理教学图 ${d.entity_id}（幽灵 ${d.ghost_id}；目录 ${d.catalog_id || 'CAT-积分流水'}；ACL=${d.acl_seeded ? '已种' : '无'}）`,
      );
      if (d.catalog_id) setGovCatalogId(d.catalog_id);
      await refreshGovAssets();
    } catch (e: any) {
      toast?.error?.(e?.message || '创建治理教学图失败');
    } finally {
      setGovBusy(false);
    }
  };

  const demoViewerDiscardBlocked = async () => {
    if (!govTableId) {
      toast?.error?.('请先创建治理教学图');
      return;
    }
    setGovBusy(true);
    try {
      const r = await fetch(API('/actions/execute'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action_id: 'customer_action:data-gov:discard_ghost',
          entity_id: ['data-gov', govTableId],
          params: { new_state: 'discarded' },
          actor: 'demo_viewer',
          role: 'viewer',
        }),
      });
      const d = await r.json();
      if (d.status === 'blocked' && d.constraint_type === 'abox_acl') {
        toast?.warning?.(`ACL 拦截（预期）：${d.reason || 'viewer 不可 state_change'}`);
      } else if (d.status === 'executed') {
        toast?.error?.('未拦截：viewer 不应能丢弃幽灵表');
        await refreshGovAssets();
      } else {
        toast?.info?.(`${d.status}: ${d.reason || d.error || ''}`);
      }
    } catch (e: any) {
      toast?.error?.(e?.message || 'ACL 演示失败');
    } finally {
      setGovBusy(false);
    }
  };


  return (
    <>
      {/* v3: 平台诊断 Action（fde-delivery） */}
      {canaryPassed && specId && (
        <ActionCardsSection specId={specId} domainId="fde-delivery" className="诊断会话" state="delivered" />
      )}
      {/* Phase 2: 客户运营 Action — lock-service InstallOrder L1 闭环 */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">客户运营 Action（lock-service）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            创建演示工单后按 live state 链式执行：接单 → 派单 → 开工 → 完工（ActionRegistry 硬门，非直写库）。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={orderBusy} onClick={createDemoOrder}>
              创建演示工单
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshOrders()}>刷新</Button>
            <span className="text-[11px] text-gray-500">当前状态: {orderState || '—'}</span>
          </div>
          <select
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            value={orderEntityId}
            onChange={e => {
              const id = e.target.value;
              setOrderEntityId(id);
              const hit = orderList.find(x => x.entity_id === id);
              setOrderState(hit?.state || 'pending');
            }}
          >
            {!orderList.length && <option value="">（无工单 — 请先创建）</option>}
            {orderList.map(o => (
              <option key={o.entity_id} value={o.entity_id}>
                {o.entity_id} · {o.state || '?'} · {o.name}
              </option>
            ))}
          </select>
          {orderEntityId && (
            <ActionCardsSection
              specId={orderEntityId}
              domainId="lock-service"
              className="安装工单"
              state={orderState || 'pending'}
              onExecuted={() => refreshOrders(orderEntityId)}
            />
          )}
        </CardContent>
      </Card>
      {/* it-ops alert triage — PPT 故障诊断竖切（与 lock-service 同构） */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">故障诊断 Action（it-ops）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            路径 C：按已有 it-ops 说明书写入真实层（模板种子，非本体「长出」实例）。
            直线演示或教学复杂拓扑后：分诊 → 挂疑似 → 落根因（L1 硬门）。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={alertBusy} onClick={createDemoAlert}>
              创建演示告警
            </Button>
            <Button variant="secondary" size="sm" loading={alertBusy} onClick={createComplexDemoAlert}>
              创建教学复杂拓扑
            </Button>
            <Button variant="secondary" size="sm" loading={alertBusy} onClick={importSampleAlerts}>
              导入样例告警JSON
            </Button>
            <Button variant="secondary" size="sm" loading={alertBusy} onClick={importTableMapSample}>
              导入表/CSV样例
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshAlerts()}>刷新</Button>
            <span className="text-[11px] text-gray-500">当前状态: {alertState || '—'}</span>
          </div>
          <select
            className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300"
            value={alertEntityId}
            onChange={e => {
              const id = e.target.value;
              setAlertEntityId(id);
              const hit = alertList.find(x => x.entity_id === id);
              setAlertState(hit?.state || 'open');
            }}
          >
            {!alertList.length && <option value="">（无告警 — 请先创建）</option>}
            {alertList.map(o => (
              <option key={o.entity_id} value={o.entity_id}>
                {o.entity_id} · {o.state || '?'} · {o.name}
              </option>
            ))}
          </select>
          {alertEntityId && (
            <ActionCardsSection
              specId={alertEntityId}
              domainId="it-ops"
              className="告警"
              state={alertState || 'open'}
              defaultParams={{
                suspected_root: 'MW-Redis主',
                root_entity_id: 'MW-Redis主',
                path_note: 'SVC-查询→SVC-动作→MW-Redis主',
              }}
              onExecuted={() => refreshAlerts(alertEntityId)}
            />
          )}
        </CardContent>
      </Card>
      {/* 三柱速览 — 数据 / 逻辑 / 行动（只读聚合） */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">本体三柱速览</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            数据=图实体；逻辑=公理/推理规则（软约束）；行动=customer_action（硬门）。建议≠权威。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={pillarsBusy} onClick={() => loadPillars('it-ops')}>
              加载 it-ops 三柱
            </Button>
            <Button variant="ghost" size="sm" loading={pillarsBusy} onClick={() => loadPillars('lock-service')}>
              lock-service
            </Button>
            <Button variant="ghost" size="sm" loading={pillarsBusy} onClick={() => loadPillars('data-gov')}>
              data-gov
            </Button>
          </div>
          {pillars && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-[11px] text-gray-300">
              <div className="border border-gray-700 rounded p-2">
                <div className="font-medium text-gray-200 mb-1">数据</div>
                <div>实体 {pillars.data?.entity_count ?? 0} · 边 {pillars.data?.relation_count ?? 0}</div>
                <div className="text-gray-500 mt-1 truncate">
                  {Object.entries(pillars.data?.by_class || {})
                    .slice(0, 6)
                    .map(([k, v]) => `${k}:${v}`)
                    .join(' · ') || '—'}
                </div>
              </div>
              <div className="border border-gray-700 rounded p-2">
                <div className="font-medium text-gray-200 mb-1">逻辑（软）</div>
                <div>公理 {pillars.logic?.axiom_count ?? 0} · 规则 {pillars.logic?.rule_count ?? 0}</div>
                <div className="text-gray-500 mt-1">
                  {(pillars.logic?.axioms || []).slice(0, 2).map((a: any) => a.id || a.description).join(' · ') || '—'}
                </div>
              </div>
              <div className="border border-gray-700 rounded p-2">
                <div className="font-medium text-gray-200 mb-1">行动（硬）</div>
                <div>Action {pillars.action?.action_count ?? 0}</div>
                <div className="text-gray-500 mt-1 truncate">
                  {(pillars.action?.actions || []).slice(0, 3).map((a: any) => a.label || a.action_id).join(' · ') || '—'}
                </div>
              </div>
            </div>
          )}
          {pillars?.authority_note && (
            <div className="text-[10px] text-amber-500/80">{pillars.authority_note}</div>
          )}
        </CardContent>
      </Card>
      {/* 在线学习 / 受控进化 — P0 案例库 + P1 提案草稿（禁自动 apply） */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">本体在线学习（案例库 · 受控进化）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            P0：案例 + 奖励/UCB 检索。P1：高回报→提案草稿。P2：仅当 env
            AIPLAT_ONTOLOGY_EDGE_AUTO_APPLY=true 时 edge 可自动 apply，并可回滚；禁升格 logic/core。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <input
              className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-[11px] w-28"
              value={caseDomain}
              onChange={(e) => setCaseDomain(e.target.value)}
              placeholder="domain_id"
            />
            <input
              className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-[11px] flex-1 min-w-[160px]"
              value={caseQuery}
              onChange={(e) => setCaseQuery(e.target.value)}
              placeholder="检索词"
            />
            <Button variant="default" size="sm" loading={caseBusy} onClick={seedOntologyCase}>
              写入演示案例
            </Button>
            <Button variant="ghost" size="sm" loading={caseBusy} onClick={() => searchOntologyCases()}>
              加权检索
            </Button>
            <Button variant="secondary" size="sm" loading={caseBusy} onClick={feedbackOntologyCase}>
              高分反馈
            </Button>
            <Button variant="ghost" size="sm" loading={caseBusy} onClick={evolveOntologyCase}>
              强制入队提案
            </Button>
            <Button variant="ghost" size="sm" loading={caseBusy} onClick={rollbackOntologyCase}>
              回滚提案
            </Button>
            <Button variant="ghost" size="sm" onClick={() => loadCaseMeta()}>
              刷新学习状态
            </Button>
            <a
              href={`/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}&focus=schema`}
              className="text-[11px] text-cyan-400/90 self-center hover:underline"
            >
              表头→提案（工厂①b）
            </a>
          </div>
          {caseMeta && (
            <div className="text-[10px] text-gray-500 flex flex-wrap gap-x-3 gap-y-1">
              <span>cases={caseMeta.case_count ?? '—'}</span>
              <span>serves={caseMeta.total_serves ?? '—'}</span>
              <span>feedback={caseMeta.total_feedback ?? '—'}</span>
              <span>UCB={String(caseMeta.ucb_enabled)}</span>
              <span className={caseMeta.edge_auto_apply_enabled ? 'text-amber-400' : ''}>
                EDGE_AUTO={String(caseMeta.edge_auto_apply_enabled)}
              </span>
            </div>
          )}
          <div className="text-[11px] text-gray-400">{caseNote || '—'}</div>
          {caseFactoryHref && (
            <a
              href={caseFactoryHref}
              className="inline-block text-[11px] text-sky-400 hover:underline"
            >
              打开业务本体工厂批准此提案 →
            </a>
          )}
          {!caseFactoryHref && (
            <a
              href={`/knowledge/business?tab=factory&domain=${encodeURIComponent(caseDomain || 'it-ops')}`}
              className="inline-block text-[11px] text-gray-500 hover:text-sky-400 hover:underline"
            >
              去业务本体工厂看提案列表
            </a>
          )}
          {caseHits.length > 0 && (
            <div className="space-y-1 max-h-40 overflow-y-auto">
              {caseHits.map((h: any) => (
                <button
                  key={h.case_id}
                  type="button"
                  className={`w-full text-left text-[11px] px-2 py-1 rounded border ${
                    caseSelected === h.case_id
                      ? 'border-sky-600 bg-sky-950/40 text-sky-100'
                      : 'border-gray-700 text-gray-400 hover:border-gray-500'
                  }`}
                  onClick={() => setCaseSelected(h.case_id)}
                >
                  <span className="font-mono text-gray-500">{(h.case_id || '').slice(0, 12)}</span>
                  {' · '}
                  {h.title || h.summary?.slice?.(0, 40) || '—'}
                  {' · '}
                  score={typeof h.score === 'number' ? h.score.toFixed(2) : h.score ?? '—'}
                  {' · '}
                  ema={typeof h.reward_ema === 'number' ? h.reward_ema.toFixed(2) : h.reward_ema ?? '—'}
                  {h.serve_count != null ? ` · serves=${h.serve_count}` : ''}
                  {h.ucb_bonus != null ? ` · ucb=${Number(h.ucb_bonus).toFixed(2)}` : ''}
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
      <GovernanceLoopPanel compact />
      <OrgL5Panel compact />
      {/* data-gov — B4 治理洪水筛选 / 闸2 竖切 */}
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">数据治理 Action（data-gov）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            B4 教学真实层：丢幽灵表 + 主线资产挂目录（闸2 写 ABox）。实例/属性 ACL：viewer 读不到幽灵表。
          </p>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2 items-center">
            <Button variant="default" size="sm" loading={govBusy} onClick={createGovDemoAssets}>
              创建治理教学图
            </Button>
            <Button variant="secondary" size="sm" loading={govBusy} onClick={demoViewerDiscardBlocked}>
              viewer试丢弃（应拦截）
            </Button>
            <Button variant="ghost" size="sm" onClick={() => refreshGovAssets()}>刷新</Button>
          </div>
          <div className="text-[11px] text-gray-500">{govAclNote || '—'}</div>
          <div className="text-[11px] text-gray-500">{govFieldNote || '—'}</div>
          <div className="text-[11px] text-gray-400">
            主线资产 {govAssetId} · {govAssetState} · 幽灵表 {govTableId} · {govTableState}
          </div>
          {govAssetId && (
            <ActionCardsSection
              specId={govAssetId}
              domainId="data-gov"
              className="数据资产"
              state={govAssetState || 'meta_ready'}
              defaultParams={{ catalog_id: govCatalogId || 'CAT-积分流水' }}
              onExecuted={() => refreshGovAssets()}
            />
          )}
          {govTableId && (
            <ActionCardsSection
              specId={govTableId}
              domainId="data-gov"
              className="物理表"
              state={govTableState || 'raw'}
              onExecuted={() => refreshGovAssets()}
            />
          )}
        </CardContent>
      </Card>
      {/* ═══════════ 本周 FDE 周报（AI 生成 → FDE 审核 → 交付客户） ═══════ */}
      <WeeklyReport />

    </>
  );
};

export default FdeAcceptExtras;
