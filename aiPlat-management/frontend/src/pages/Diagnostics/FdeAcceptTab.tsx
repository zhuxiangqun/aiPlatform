/**
 * AcceptTab — ⑦签收主路径（手册/清单/指标交接/移交）。
 * Action 竖切/案例/治理等专家区见 FdeAcceptExtras。
 */
import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import {
  Activity, CheckCircle, Download, UserCheck, Users
} from 'lucide-react';
import GrillPanel from '../../components/grilling/GrillPanel';
import FdeAcceptExtras from './FdeAcceptExtras';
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
      <FdeAcceptExtras specId={specId} canaryPassed={Boolean(canaryResult?.passed)} />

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
