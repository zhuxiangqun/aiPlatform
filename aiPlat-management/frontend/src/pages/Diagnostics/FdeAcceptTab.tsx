/**
 * AcceptTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import {
  Activity, BookOpen, CheckCircle, Download, UserCheck, Users
} from 'lucide-react';
import WeeklyReport from './WeeklyReport';
import GrillPanel from '../../components/grilling/GrillPanel';
import GovernanceLoopPanel from '../Knowledge/GovernanceLoopPanel';
import OrgL5Panel from '../Knowledge/OrgL5Panel';
import { ActionCardsSection } from './fdeActionCards';
import type { CanaryResult } from './fdeTypes';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const AcceptTab: React.FC<{
  readonly canaryResult: Readonly<CanaryResult> | null;
  readonly diagnosisReport: string;
  readonly onAdopted: () => void;
  readonly domainId?: string;
  readonly customerName?: string;
}> = ({ canaryResult, diagnosisReport, onAdopted, domainId, customerName = '' }) => {
  const [specId, setSpecId] = useState('');
  const [requirements, setRequirements] = useState('');
  const [showGrill, setShowGrill] = useState(false);
  const [needAgent, setNeedAgent] = useState(true);
  const [needWorkflow, setNeedWorkflow] = useState(false);
  const [checklist, setChecklist] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [signoffResult, setSignoffResult] = useState<any>(null);
  const [signoffError, setSignoffError] = useState<string>('');
  const [manualDraft, setManualDraft] = useState<any>(null);
  const [manualDraftDate, setManualDraftDate] = useState('');
  const [fdeName, setFdeName] = useState(localStorage.getItem('aiplat_role') || 'fde');
  const [clientAdmin, setClientAdmin] = useState('');
  const [handoverResult, setHandoverResult] = useState<any>(null);
  const [summary, setSummary] = useState('');
  const [closeResult, setCloseResult] = useState<any>(null);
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

  useEffect(() => {
    if (!domainId) {
      setMetricHandover(null);
      return;
    }
    fetch(API(`/metric-handover?domain_id=${encodeURIComponent(domainId)}`))
      .then(r => r.json())
      .then(d => setMetricHandover(d?.data ?? d))
      .catch(() => setMetricHandover(null));
  }, [domainId]);

  const saveMetricHandover = async (patch: Record<string, unknown>, refreshUsage = false) => {
    if (!domainId) return;
    setHandoverBusy(true);
    try {
      const r = await fetch(API('/metric-handover'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          domain_id: domainId,
          actor: fdeName || 'fde_engineer',
          patch: { customer_name: customerName, ...patch },
          refresh_usage: refreshUsage,
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setMetricHandover(d?.data ?? d);
      toast?.success?.('交接单已保存');
    } catch (e: any) {
      toast?.error?.(e?.message || '交接单保存失败');
    } finally {
      setHandoverBusy(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      const r = requirements.toLowerCase();
      setNeedWorkflow(['流程', '步骤', '审批', '审核', '多轮', '分支', '判断', '协同', '编排'].some(kw => r.includes(kw)));
    }, 300);
    return () => clearTimeout(timer);
  }, [requirements]);

  useEffect(() => {
    if (diagnosisReport && !requirements) {
      setRequirements(diagnosisReport);
    }
  }, [diagnosisReport]);

  const loadChecklist = async () => { setLoading(true); setSignoffError(''); try { const q = specId ? `?spec_id=${encodeURIComponent(specId)}` : ''; const r = await fetch(API(`/acceptance/checklist${q}`)); setChecklist(await r.json()); } catch {} finally { setLoading(false); } };
  const doSignoff = async () => {
    setLoading(true);
    setSignoffError('');
    try {
      const r = await fetch(API('/acceptance/signoff'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          spec_id: specId,
          signed_by: fdeName,
          // 后端仍会从 header/default 兜底；显式字段便于多租户审计
          tenant_id: (typeof localStorage !== 'undefined' && localStorage.getItem('aiplat_tenant_id')) || undefined,
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) {
        const detail = d?.detail;
        const msg = typeof detail === 'string'
          ? detail
          : (detail?.detail || detail?.reason || d?.error || `签收被拒 (${r.status})`);
        setSignoffError(String(msg));
        setSignoffResult(null);
        await loadChecklist();
        return;
      }
      setSignoffResult(d);
    } catch (e: any) {
      setSignoffError(e?.message || '签收请求失败');
    } finally {
      setLoading(false);
    }
  };
  const doTransfer = async () => { if (!clientAdmin) return; setLoading(true); try { const r = await fetch(API('/handover/transfer'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, client_admin: clientAdmin }) }); setHandoverResult(await r.json()); } catch {} finally { setLoading(false); } };
  const doClose = async () => { setLoading(true); try { const r = await fetch(API('/handover/close'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, summary, fde_name: fdeName }) }); setCloseResult(await r.json()); } catch {} finally { setLoading(false); } };
  const sb = (s: string) => { const m: Record<string, string> = { pass: 'bg-green-500/20 text-green-400', fail: 'bg-red-500/20 text-red-400', pending: 'bg-yellow-500/20 text-yellow-400' }; return <span className={`text-[10px] px-1.5 py-0.5 rounded ${m[s] || 'bg-gray-500/20 text-gray-400'}`}>{s === 'pass' ? '✓' : s === 'fail' ? '✗' : '…'}</span>; };

  const generateManual = async () => {
    const params = new URLSearchParams();
    if (specId) params.set('spec_id', specId);
    params.set('requirements', requirements);
    params.set('agent_guide', needAgent ? '1' : '0');
    params.set('workflow_guide', needWorkflow ? '1' : '0');
    params.set('fde_name', fdeName);
    const r = await fetch(API(`/manual/generate?${params}`));
    const d = await r.json();
    if (d.draft) {
      setManualDraft(d);
      setManualDraftDate(d.generated_at);
    } else {
      setSignoffResult((prev: any) => ({ ...prev, manual: d.manual, agentGuide: d.agent_creation_guide, workflowGuide: d.workflow_creation_guide, manualProjectName: d.project_name }));
    }
  };

  const displayManualData = signoffResult?.manual ? signoffResult : manualDraft;
  const isDraft = !!manualDraft && !signoffResult?.manual;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="Spec ID" value={specId} onChange={e => setSpecId(e.target.value)} />
        <Button variant="default" size="sm" onClick={loadChecklist} loading={loading}><CheckCircle className="w-3.5 h-3.5 mr-1" />检查验收</Button>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">项目交付手册</span>
            {isDraft && <span className="text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded">草稿 — Phase 0 生成</span>}
            {signoffResult?.manual && !isDraft && <span className="text-xs text-green-400 bg-green-400/10 px-2 py-0.5 rounded">正式版</span>}
          </div>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-blue-300 bg-blue-900/30 border border-blue-800 rounded px-3 py-2 mb-3">
            Phase 0 出发前生成草稿 → 每个阶段实施后回来更新 → Phase 4 验收时定稿。不确定的字段留空，系统自动填入占位符提示下一步需补充什么。
          </p>
          <div className="space-y-2">
            <label className="text-xs text-gray-400">客户需求描述（用于自动生成/更新交付手册）</label>
            <div className="flex gap-2">
              <input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="描述客户需求，系统自动生成项目交付手册" value={requirements} onChange={e => setRequirements(e.target.value)} />
              <Button variant="ghost" size="sm" onClick={() => setShowGrill(true)} disabled={!requirements.trim()}>
                <BookOpen className="w-3.5 h-3.5 mr-1" />需求澄清
              </Button>
              <Button variant="ghost" size="sm" onClick={generateManual}>
                <BookOpen className="w-3.5 h-3.5 mr-1" />{displayManualData ? '更新交付手册' : '生成交付手册'}
              </Button>
            </div>
            <div className="flex gap-4">
              <label className="flex items-center gap-1 text-xs text-gray-400 cursor-pointer"><input type="checkbox" checked={needAgent} onChange={e => setNeedAgent(e.target.checked)} />Agent 创建指南 {needAgent && <span className="text-blue-400">(推荐)</span>}</label>
              <label className="flex items-center gap-1 text-xs text-gray-400 cursor-pointer"><input type="checkbox" checked={needWorkflow} onChange={e => setNeedWorkflow(e.target.checked)} />Workflow 创建指南 {needWorkflow && <span className="text-blue-400">(推荐)</span>}</label>
            </div>
          </div>
          {displayManualData && (
            <div className="mt-3 pt-3 border-t border-gray-700/50">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <a href={`data:text/markdown;charset=utf-8,${encodeURIComponent(displayManualData.manual || '')}`} className="text-xs text-blue-400 hover:underline" download={`${displayManualData.manualProjectName || displayManualData.project_name || 'delivery-manual'}.md`}><Download className="w-3 h-3 inline mr-1" />下载交付手册 (.md)</a>
                  <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _editingManual: !prev?._editingManual })) : setSignoffResult((prev: any) => ({ ...prev, _editingManual: !prev?._editingManual }))}>{displayManualData?._editingManual ? '预览' : '编辑'}</button>
                </div>
                <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _expandedManual: !prev?._expandedManual })) : setSignoffResult((prev: any) => ({ ...prev, _expandedManual: !prev?._expandedManual }))}>{displayManualData?._expandedManual ? '收起' : '展开'}</button>
              </div>
              {displayManualData?._editingManual ? (
                <textarea className="w-full bg-gray-800 border border-gray-700 rounded p-2 mt-1 text-xs text-gray-200 font-mono h-64 resize-y" value={displayManualData.manual || ''} onChange={e => isDraft ? setManualDraft((prev: any) => ({ ...prev, manual: e.target.value })) : setSignoffResult((prev: any) => ({ ...prev, manual: e.target.value }))} />
              ) : (
                <pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded mt-1 max-h-48 overflow-y-auto">{displayManualData._expandedManual ? (displayManualData.manual || '') : (displayManualData.manual || '').slice(0, 2000)}</pre>
              )}
            </div>
          )}
          {displayManualData?.agentGuide && (
            <div className="pt-2 border-t border-gray-700/50"><div className="flex items-center justify-between"><span className="text-xs text-gray-400 font-medium">Agent 创建指南</span><button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _expandedAgentGuide: !prev?._expandedAgentGuide })) : setSignoffResult((prev: any) => ({ ...prev, _expandedAgentGuide: !prev?._expandedAgentGuide }))}>{displayManualData?._expandedAgentGuide ? '收起' : '展开'}</button></div><pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded mt-1 max-h-48 overflow-y-auto">{displayManualData._expandedAgentGuide ? displayManualData.agentGuide : displayManualData.agentGuide.slice(0, 2000)}</pre></div>
          )}
          {displayManualData?.workflowGuide && (
            <div className="pt-2 border-t border-gray-700/50"><div className="flex items-center justify-between"><span className="text-xs text-gray-400 font-medium">Workflow 创建指南</span><button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => isDraft ? setManualDraft((prev: any) => ({ ...prev, _expandedWorkflowGuide: !prev?._expandedWorkflowGuide })) : setSignoffResult((prev: any) => ({ ...prev, _expandedWorkflowGuide: !prev?._expandedWorkflowGuide }))}>{displayManualData?._expandedWorkflowGuide ? '收起' : '展开'}</button></div><pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded mt-1 max-h-48 overflow-y-auto">{displayManualData._expandedWorkflowGuide ? displayManualData.workflowGuide : displayManualData.workflowGuide.slice(0, 2000)}</pre></div>
          )}
        </CardContent>
      </Card>

      {checklist && (
        <Card><CardHeader><div className="flex items-center justify-between"><span className="text-sm font-medium">验收 Checklist</span><span className="text-xs text-gray-500">{checklist.passed}/{checklist.total} 通过</span></div></CardHeader>
          <CardContent className="space-y-1">
            <p className="text-[11px] text-amber-200/80 bg-amber-950/30 border border-amber-800/40 rounded px-2 py-1.5 mb-2">
              硬门：⑥b 安全预检必须通过；缺失或 high/critical finding → 签收 409（preflight_gate_blocked）。
            </p>
            {checklist.checklist?.map((c: any) => (
              <div
                key={c.id}
                className={`flex items-center justify-between text-xs py-1.5 px-2 rounded ${
                  c.id === 'security_preflight' && c.status === 'fail'
                    ? 'bg-red-950/40 border border-red-800/50'
                    : 'bg-gray-800/50'
                }`}
              >
                <div>
                  <span className="text-gray-300">{c.label}</span>
                  <span className="text-gray-600 ml-2">{c.detail}</span>
                </div>
                {sb(c.status)}
              </div>
            ))}
            {checklist.ready_for_signoff ? (<div className="flex items-center gap-2 pt-3"><input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="FDE 姓名" value={fdeName} onChange={e => setFdeName(e.target.value)} /><Button variant="default" size="sm" onClick={doSignoff} loading={loading}><CheckCircle className="w-3.5 h-3.5 mr-1" />签收验收</Button></div>) : (<p className="text-xs text-gray-600 pt-2">请解决 fail 项后签收（含⑥b 预检）</p>)}
            {signoffError && <div className="text-xs text-red-400 mt-1">✗ {signoffError}</div>}
            {signoffResult && <div className="text-xs text-green-400 mt-1">✓ 已签收 — {signoffResult.record_id}</div>}
          </CardContent>
        </Card>
      )}
      {domainId && (
        <Card>
          <CardHeader>
            <span className="text-sm font-medium">业务指标交接单（≠ ROI）</span>
            <p className="text-[11px] text-gray-500 mt-1 font-normal">
              交付质量门之后的客户成功交接物：记录平台可观测基线与责任划分。域：{domainId}
              {metricHandover?.status ? ` · 状态 ${metricHandover.status}` : ''}
            </p>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="grid grid-cols-2 gap-2">
              <input
                className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                placeholder="FDE 负责人"
                value={metricHandover?.fde_owner || ''}
                onChange={e => setMetricHandover((p: any) => ({ ...(p || {}), fde_owner: e.target.value }))}
              />
              <input
                className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                placeholder="客户联系人"
                value={metricHandover?.customer_contact || ''}
                onChange={e => setMetricHandover((p: any) => ({ ...(p || {}), customer_contact: e.target.value }))}
              />
            </div>
            <div className="text-[11px] text-gray-400 space-y-0.5">
              <div>P1 日调用：{metricHandover?.platform_baselines?.action_calls_per_day ?? '—'}</div>
              <div>P1 成功率：{metricHandover?.platform_baselines?.action_success_rate != null
                ? `${(Number(metricHandover.platform_baselines.action_success_rate) * 100).toFixed(0)}%`
                : '—'}</div>
              <div>P1 质量分：{metricHandover?.platform_baselines?.quality_score ?? '—'}</div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" size="sm" loading={handoverBusy} onClick={() => saveMetricHandover({
                fde_owner: metricHandover?.fde_owner || fdeName,
                customer_contact: metricHandover?.customer_contact || '',
                status: 'draft',
              }, true)}>拉取使用信号并保存草稿</Button>
              <Button variant="ghost" size="sm" loading={handoverBusy} onClick={() => saveMetricHandover({
                fde_owner: metricHandover?.fde_owner || fdeName,
                customer_contact: metricHandover?.customer_contact || '',
                confirmations: {
                  ...(metricHandover?.confirmations || {}),
                  baseline_checked: true,
                  owners_clear: true,
                },
                status: 'confirmed',
              })}>确认基线</Button>
              <Button variant="default" size="sm" loading={handoverBusy} onClick={() => saveMetricHandover({
                fde_owner: metricHandover?.fde_owner || fdeName,
                customer_contact: metricHandover?.customer_contact || '',
                handover_date: new Date().toISOString().slice(0, 10),
                status: 'signed',
              })}>签署交接单</Button>
            </div>
          </CardContent>
        </Card>
      )}
      {!domainId && (
        <div className="text-xs text-amber-200/80 rounded border border-amber-800/40 bg-amber-950/20 px-3 py-2">
          请先在壳层选择评估域，再填写业务指标交接单。
        </div>
      )}
      {handoverResult && (<Card><CardHeader><span className="text-sm font-medium">移交管理员</span></CardHeader><CardContent className="space-y-2"><div className="flex items-center gap-2"><UserCheck className="w-4 h-4 text-blue-400" /><span className="text-xs text-gray-400">将项目所有权转移给客户方管理员</span></div><div className="flex gap-2"><input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="客户管理员用户名" value={clientAdmin} onChange={e => setClientAdmin(e.target.value)} /><Button variant="default" size="sm" onClick={doTransfer} loading={loading} disabled={!clientAdmin}>执行移交</Button></div><pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded max-h-32 overflow-y-auto">{JSON.stringify(handoverResult, null, 2)}</pre></CardContent></Card>)}
      {handoverResult && (<Card><CardHeader><span className="text-sm font-medium">项目归档</span></CardHeader><CardContent className="space-y-2"><textarea className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200 h-16" placeholder="项目交付总结..." value={summary} onChange={e => setSummary(e.target.value)} /><Button variant="default" size="sm" onClick={doClose} loading={loading}>关闭项目并归档</Button>{closeResult && <div className="text-xs text-green-400 mt-1">✓ 项目已归档 — {closeResult.archive_id}</div>}</CardContent></Card>)}
      {closeResult && (<Card><CardHeader><span className="text-sm font-medium">首月护航</span></CardHeader><CardContent className="space-y-3"><div className="space-y-2"><div className="flex items-center gap-2"><Activity className="w-4 h-4 text-green-400" /><span className="text-xs text-gray-400">安排 30 天后自动健康检查</span></div><div className="flex gap-2"><input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="通知邮箱 (可选)" onChange={e => (window as any).__health_email = e.target.value} /><Button variant="ghost" size="sm" onClick={async () => { const r = await fetch(API('/handover/schedule-health'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, notify_email: (window as any).__health_email || '' }) }); const d = await r.json(); setCloseResult((prev: any) => ({ ...prev, health: d })); }}>安排健康检查</Button></div>{closeResult?.health && <div className="text-xs text-green-400">✓ 已安排 — 将于 {closeResult.health.due_at?.slice(0,10)} 执行</div>}</div><div className="space-y-2 pt-2 border-t border-gray-700/50"><div className="flex items-center gap-2"><Users className="w-4 h-4 text-blue-400" /><span className="text-xs text-gray-400">创建培训沙盒环境</span></div><div className="flex gap-2"><select className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" onChange={e => (window as any).__sandbox_count = parseInt(e.target.value)} defaultValue="5">{[1,3,5,10,20,50].map(n => <option key={n} value={n}>{n} 人</option>)}</select><Button variant="ghost" size="sm" onClick={async () => { const count = (window as any).__sandbox_count || 5; const r = await fetch(API('/training/sandbox'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: specId, trainee_count: count }) }); const d = await r.json(); setCloseResult((prev: any) => ({ ...prev, sandbox: d })); }}>创建培训沙盒</Button></div>{closeResult?.sandbox && <div className="text-xs text-green-400">✓ 沙盒已创建 | {closeResult.sandbox.trainee_count} 人 | 有效期: {closeResult.sandbox.access?.expires_in}</div>}</div></CardContent></Card>      )}
      {/* v3: 平台诊断 Action（fde-delivery） */}
      {canaryResult?.passed && specId && (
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

      {/* v2.9: GrillingBridge — FDE Builder requirements clarification */}
      {showGrill && (
        <GrillPanel
          mode="modal"
          entryPoint="fde_builder"
          domainId="fde-delivery"
          title="FDE 需求澄清"
          onComplete={(output) => {
            const flat = output.answers as Record<string, string>;
            if (Object.keys(flat).length > 0) {
              const merged = [requirements, '', '---', '[已澄清需求]'].concat(
                Object.entries(flat).map(([k, v]) => `- ${k}: ${v}`)
              ).join('\n');
              setRequirements(merged);
            }
            setShowGrill(false);
            toast.success('需求已澄清');
          }}
          onClose={() => setShowGrill(false)}
        />
      )}
    </div>
  );
};
