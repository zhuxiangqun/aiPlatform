/**
 * CustomersTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useEffect, useRef, useState } from 'react';
import { Card, Button, toast } from '../../components/ui';
import {
  ArrowRightLeft, ChevronDown, ChevronRight, Pencil, Plus, RefreshCw, Trash2, X,
} from 'lucide-react';
import ReasoningTracePanel from './ReasoningTracePanel';
import type { CustomerInfo, DiagnosisInfo } from './fdeTypes';
import { DOMAIN_LABELS, domainDisplayName, resolveCustomerOntologies } from './fdeTypes';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const CustomersTab: React.FC<{
  readonly onSelect: (c: CustomerInfo) => void;
  readonly diagnosis: Readonly<DiagnosisInfo> | null;
  readonly selectedName?: string | null;
  /** 列表变化时上报给父级（小朱 Layer A）；raw=接口原样，items=去重后展示 */
  readonly onListChange?: (items: any[], raw?: any[]) => void;
  /** 计划交接态：勿把业务说明书旁路当成「下一步」 */
  readonly planIsHandoff?: boolean;
  readonly planNextTitle?: string | null;
}> = ({ onSelect, diagnosis, selectedName, onListChange, planIsHandoff, planNextTitle }) => {
  const [customers, setCustomers] = useState<any[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState('');
  const [expanded, setExpanded] = useState<string[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState<Record<string, string>>({});
  const [createLoading, setCreateLoading] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [editForm, setEditForm] = useState<Record<string, string>>({});
  const [editId, setEditId] = useState('');
  const [editLoading, setEditLoading] = useState(false);
  const didAutoSelect = React.useRef(false);

  const toCustomerInfo = (c: any): CustomerInfo => ({
    name: c.name,
    namespace: c.namespace,
    industry: c.industry,
    description: c.description,
    deployment_mode: c.deployment_mode,
    primary_domain: c.primary_domain || c.domain_id,
    domain_id: c.domain_id || c.primary_domain,
  });

  const load = (opts?: { silent?: boolean; attempt?: number }) => {
    const attempt = opts?.attempt ?? 1;
    if (!opts?.silent) {
      setListLoading(true);
      setListError('');
    }
    // Profile 列表本身毫秒级；转圈过久几乎都是 platform:8003 挂死/未就绪。
    const ac = new AbortController();
    const timer = window.setTimeout(() => ac.abort(), 12_000);
    return fetch(API('/customers'), { signal: ac.signal })
      .then(async (r) => {
        if (!r.ok) throw new Error(`加载失败 (${r.status})`);
        return r.json();
      })
      .then((d) => {
        const raw = d.items || [];
        // 按 namespace 去重（防御 ProfileManager 历史双键；同客户只显示一张卡）
        const seen = new Set<string>();
        const items = raw.filter((c: any) => {
          const id = String(c.namespace || c.name || '');
          if (!id || seen.has(id)) return false;
          seen.add(id);
          return true;
        });
        setCustomers(items);
        setListError('');
        onListChange?.(items, raw);
        // 仅有 1 个 / 有默认 Profile 且当前未选 → 自动选用（刷新后也靠 session 恢复）
        if (!didAutoSelect.current && !selectedName && items.length > 0) {
          const pick = items.find((c: any) => c.default) || (items.length === 1 ? items[0] : null);
          if (pick) {
            didAutoSelect.current = true;
            onSelect(toCustomerInfo(pick));
          }
        }
      })
      .catch(async (e: any) => {
        // One quiet retry after brief wait — covers platform worker recycle.
        if (attempt < 2 && (e?.name === 'AbortError' || /Failed to fetch|NetworkError/i.test(String(e?.message || '')))) {
          await new Promise((r) => setTimeout(r, 800));
          return load({ silent: opts?.silent, attempt: attempt + 1 });
        }
        const msg =
          e?.name === 'AbortError'
            ? '超时：platform(8003) 无响应。请点重试；仍失败则 ./restart.sh 或看 ~/.aiplat/logs/platform.log'
            : e?.message || '客户列表加载失败';
        setListError(msg);
        setCustomers([]);
        onListChange?.([]);
      })
      .finally(() => {
        window.clearTimeout(timer);
        setListLoading(false);
      });
  };
  useEffect(() => { load(); }, []);

  const switchProfile = async (c: any) => {
    await fetch(API(`/switch-profile/${c.name}`), { method: 'POST' });
    onSelect(toCustomerInfo(c));
    toast?.success?.('已选用 ' + c.name) || console.log('已选用', c.name);
    load({ silent: true });
  };

  const deleteProfile = async (namespace: string) => {
    await fetch(API(`/customers/${namespace}`), { method: 'DELETE' });
    setExpanded(prev => prev.filter(x => x !== namespace));
    load();
  };

  const startEdit = (c: any) => {
    const id = displayId(c);
    setEditId(id);
    setEditForm({ name: c.name || '', namespace: c.namespace || '', description: c.description || '', deployment_mode: c.deployment_mode || 'online', industry: c.industry || '' });
    setShowEdit(true);
  };

  const handleEdit = async () => {
    if (!editForm.name?.trim()) return;
    setEditLoading(true);
    try {
      await fetch(API(`/customers/${editId}`), {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editForm),
      });
      setShowEdit(false);
      load();
    } catch {}
    setEditLoading(false);
  };

  const toggleExpand = async (id: string) => {
    setExpanded(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  const handleCreate = async () => {
    if (!createForm.name?.trim()) return;
    setCreateLoading(true);
    try {
      await fetch(API('/customers'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(createForm),
      });
      setShowCreate(false);
      setCreateForm({});
      load();
    } catch {}
    setCreateLoading(false);
  };

  // Deduplicate by namespace (prefer namespace as key)
  const displayId = (c: any) => c.namespace || c.name;
  const labelText = (c: any) => c.namespace && c.namespace !== c.name ? `${c.name} @ ${c.namespace}` : c.name;

  return (
    <div className="space-y-4">
      {/* 客户列表置顶：加载慢时也先看到状态，避免被说明文案挡住像「没有客户」 */}
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2 text-xs">
          <span className="text-gray-200 font-medium">客户 Profile</span>
          {listLoading ? (
            <span className="text-sky-300 animate-pulse">正在加载…</span>
          ) : listError ? (
            <span className="text-red-400">{listError}</span>
          ) : (
            <span className="text-gray-500">共 {customers.length} 个</span>
          )}
          {!listLoading && !selectedName && customers.length > 0 && (
            <span className="text-amber-300">点卡片或「选用」进入进度</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => load()} disabled={listLoading}>
            <RefreshCw className={`w-3 h-3 ${listLoading ? 'animate-spin' : ''}`} />
          </Button>
          <Button variant="default" size="sm" onClick={() => { setShowCreate(true); setCreateForm({}); }}>
            <Plus className="w-3 h-3 mr-1" />新建
          </Button>
        </div>
      </div>

      {listLoading && (
        <div className="rounded-lg border border-sky-800/40 bg-sky-950/20 px-4 py-8 flex flex-col items-center gap-3">
          <div className="w-7 h-7 border-2 border-sky-400/30 border-t-sky-400 rounded-full animate-spin" />
          <div className="text-sm text-sky-100">正在拉取客户列表…</div>
          <div className="text-[11px] text-gray-500">接口稍慢时请稍候，不是没有客户</div>
        </div>
      )}

      {!listLoading && listError && (
        <div className="rounded-lg border border-red-800/40 bg-red-950/20 px-4 py-6 text-center space-y-2">
          <div className="text-sm text-red-300">客户列表加载失败</div>
          <div className="text-[11px] text-gray-500">{listError}</div>
          <Button variant="secondary" size="sm" onClick={() => load()}>重试</Button>
        </div>
      )}

      {!listLoading && !listError && customers.length === 0 && (
        <div className="rounded-lg border border-amber-800/40 bg-amber-950/15 px-4 py-6 text-center space-y-2">
          <div className="text-sm text-amber-100">还没有客户 Profile</div>
          <div className="text-[11px] text-gray-500">点右上角「新建」创建第一个客户档案（域名如「江苏锁安」≠客户）</div>
          <Button variant="default" size="sm" onClick={() => { setShowCreate(true); setCreateForm({}); }}>
            <Plus className="w-3 h-3 mr-1" />新建客户
          </Button>
        </div>
      )}

      {!listLoading && customers.length > 0 && (
      <div className="grid grid-cols-3 gap-3">
        {customers.map(c => {
          const id = displayId(c);
          const isExpanded = expanded.includes(id);
          const isSelected = !!selectedName && selectedName === c.name;
          return (
            <Card key={id} className={`transition-colors ${
              isSelected ? 'border-emerald-500/60 bg-emerald-950/20' : 'border-gray-700/50 hover:border-gray-600'
            }`}>
              <div className="p-3 cursor-pointer" onClick={() => { toggleExpand(id); onSelect(toCustomerInfo(c)); }}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5">
                    {isExpanded ? <ChevronDown className="w-3 h-3 text-gray-500" /> : <ChevronRight className="w-3 h-3 text-gray-500" />}
                    <span className="text-sm font-medium text-gray-200">{labelText(c)}</span>
                    {isSelected && <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-1 rounded">已选用</span>}
                    {c.default && <span className="text-[10px] bg-blue-500/20 text-blue-300 px-1 rounded">默认</span>}
                  </div>
                  <button onClick={e => { e.stopPropagation(); switchProfile(c); }}
                    className="text-[10px] text-gray-500 hover:text-blue-400 flex items-center gap-0.5"
                    title="选用此客户并写入进度">
                    <ArrowRightLeft className="w-3 h-3" />选用
                  </button>
                </div>
                <div className="text-[11px] text-gray-500 mt-0.5">
                  {c.description || c.namespace || ''}
                </div>
                {(() => {
                  const onto = resolveCustomerOntologies(c);
                  if (!onto.primary) return null;
                  return (
                    <div className="mt-1.5 flex items-center gap-1.5 flex-wrap">
                      <span className="text-[10px] text-gray-500">建议业务域</span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-sky-950/50 border border-sky-800/40 text-sky-300 font-mono">
                        {onto.primary}
                      </span>
                      <span className="text-[10px] text-gray-500 truncate max-w-[10rem]">
                        {DOMAIN_LABELS[onto.primary] || ''}
                      </span>
                    </div>
                  );
                })()}
              </div>
              {isExpanded && (
                <div className="px-3 pb-3 border-t border-gray-700/50 space-y-2 pt-2">
                  <div className="text-xs text-gray-500">
                    {c.description || c.namespace || ''}
                  </div>
                  {(() => {
                    const onto = resolveCustomerOntologies(c);
                    return (
                      <div className="text-xs text-gray-400">
                        建议业务域：{' '}
                        {onto.primary ? (
                          <a
                            className="text-sky-400 hover:underline"
                            href={`/knowledge/business?tab=domains&domain=${encodeURIComponent(onto.primary)}`}
                            onClick={(e) => e.stopPropagation()}
                          >
                            {domainDisplayName(onto.primary)}
                          </a>
                        ) : (
                          <span className="text-amber-300">未绑定（去 ② 选业务域）</span>
                        )}
                        <span className="text-gray-600 ml-1">（{onto.reason}）</span>
                      </div>
                    );
                  })()}
                  {diagnosis && (
                    <div className="text-xs p-2 rounded bg-blue-500/10 border border-blue-500/20">
                      <div className="text-blue-400 font-medium">最近诊断</div>
                      <div className="text-blue-300 mt-0.5">{diagnosis.deepProblem.slice(0, 100)}</div>
                      {diagnosis.recommendedDomain && <div className="text-blue-500 mt-0.5">推荐域：{diagnosis.recommendedDomain}</div>}
                      {diagnosis.reasoningTrace && diagnosis.reasoningTrace.length > 0 && (
                        <ReasoningTracePanel trace={diagnosis.reasoningTrace} totalMs={
                          diagnosis.reasoningTrace.reduce((s: number, t: any) => s + (t.duration_ms || 0), 0)
                        } />
                      )}
                    </div>
                  )}
                  <div className="flex gap-2">
                    <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); switchProfile(c); }}>
                      <ArrowRightLeft className="w-3 h-3 mr-1" />选用此客户
                    </Button>
                    <Button variant="ghost" size="sm" className="text-red-400 hover:text-red-300"
                      onClick={e => { e.stopPropagation(); if (confirm(`确认删除客户 "${labelText(c)}"?`)) deleteProfile(id); }}>
                      <Trash2 className="w-3 h-3 mr-1" />删除
                    </Button>
                    <Button variant="ghost" size="sm"
                      onClick={e => { e.stopPropagation(); startEdit(c); }}>
                      <Pencil className="w-3 h-3 mr-1" />编辑
                    </Button>
                  </div>
                </div>
              )}
            </Card>
          );
        })}
      </div>
      )}

      <details className="rounded border border-gray-800/80 bg-gray-950/40">
        <summary className="cursor-pointer select-none px-3 py-2 text-[11px] text-gray-500 hover:text-gray-300">
          可选旁路：业务说明书（补本体 / 从文档生成）· 不是计划「下一步」
        </summary>
        <div className="px-3 pb-2.5 space-y-1.5 border-t border-gray-800/80 pt-2 text-[11px] text-gray-500 leading-relaxed">
          {planIsHandoff && planNextTitle ? (
            <p className="text-amber-200/80">
              当前主线是计划下一步「{planNextTitle}」——请用顶栏「继续」或交接卡「去下一步」。下列入口只用于补说明书结构，勿当主路径。
            </p>
          ) : (
            <p>需要补对象/关系或从文档抽实体时再用；有交付计划时仍以左栏清单 / 顶栏继续为准。</p>
          )}
          <a
            href="/knowledge/business?tab=factory"
            className="inline-flex items-center gap-1.5 text-gray-400 hover:text-sky-300 transition-colors"
          >
            <span aria-hidden>🧠</span>
            打开业务说明书 · 从文档生成
            <span className="text-gray-600">（补图旁路）</span>
          </a>
        </div>
      </details>

      <details className="rounded border border-gray-700/50 bg-gray-900/30">
        <summary className="cursor-pointer select-none px-3 py-2 text-[11px] text-gray-500 hover:text-gray-300">
          进阶说明（Phase 5 建域手册）· 可跳过
        </summary>
        <div className="px-3 pb-2 text-[11px] text-gray-500 leading-relaxed border-t border-gray-800/80 pt-2">
          新客户 = Ontology Editor 建域 + DomainRouter 注册 + Action YAML（customer_action），不改 harness。
          手册：docs/contracts/FDE_ONTOLOGY_AGENT_OPS_MANUAL.md（勿与本页「POC 操作手册」混淆）。
          样例：customer_action:service-domain:assign_technician。详见 FDE_PHASE5_CUSTOMER_ONBOARDING.md。
        </div>
      </details>

      {/* Create modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] bg-black/60">
          <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-sm mx-4 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-200">新建客户 Profile</h3>
              <button onClick={() => setShowCreate(false)} className="text-gray-500 hover:text-gray-300"><X className="w-4 h-4" /></button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-400">客户名称 *</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.name || ''} onChange={e => setCreateForm({ ...createForm, name: e.target.value })}
                  placeholder="例如：某省政务云中心" />
              </div>
              <div>
                <label className="text-xs text-gray-400">命名空间</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.namespace || ''} onChange={e => setCreateForm({ ...createForm, namespace: e.target.value })}
                  placeholder="默认根据名称生成" />
              </div>
              <div>
                <label className="text-xs text-gray-400">行业</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.industry || ''}
                  onChange={e => setCreateForm({ ...createForm, industry: e.target.value })}>
                  <option value="">-- 请选择 --</option>
                  <option value="政务">政务</option>
                  <option value="金融">金融</option>
                  <option value="制造">制造</option>
                  <option value="医疗">医疗</option>
                  <option value="能源">能源</option>
                  <option value="教育">教育</option>
                  <option value="交通">交通</option>
                  <option value="零售">零售</option>
                  <option value="科技">科技</option>
                  <option value="安装服务">安装服务</option>
                  <option value="其他">其他</option>
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-400">描述</label>
                <textarea className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200 h-16 resize-none"
                  value={createForm.description || ''} onChange={e => setCreateForm({ ...createForm, description: e.target.value })}
                  placeholder="客户业务模式、行业、关键需求等" />
              </div>
              <div>
                <label className="text-xs text-gray-400">部署模式</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={createForm.deployment_mode || 'online'}
                  onChange={e => setCreateForm({ ...createForm, deployment_mode: e.target.value })}>
                  <option value="online">online</option>
                  <option value="airgap">airgap（离线）</option>
                  <option value="hybrid">hybrid（混合）</option>
                </select>
              </div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => setShowCreate(false)} className="flex-1 px-3 py-1.5 text-sm rounded-lg border border-gray-700 text-gray-400 hover:text-white">取消</button>
              <button onClick={handleCreate} disabled={createLoading || !createForm.name?.trim()}
                className="flex-1 px-3 py-1.5 text-sm rounded-lg bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50">
                {createLoading ? '创建中…' : '创建'}
              </button>
            </div>
          </div>
        </div>
      )}

      {showEdit && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] bg-black/60">
          <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-sm mx-4 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-200">编辑客户 Profile</h3>
              <button onClick={() => setShowEdit(false)} className="text-gray-500 hover:text-gray-300"><X className="w-4 h-4" /></button>
            </div>
            <div className="space-y-3">
              <div>
                <label className="text-xs text-gray-400">客户名称 *</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.name || ''} onChange={e => setEditForm({ ...editForm, name: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-gray-400">命名空间</label>
                <input className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.namespace || ''} onChange={e => setEditForm({ ...editForm, namespace: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-gray-400">行业</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.industry || ''}
                  onChange={e => setEditForm({ ...editForm, industry: e.target.value })}>
                  <option value="">-- 请选择 --</option>
                  <option value="政务">政务</option>
                  <option value="金融">金融</option>
                  <option value="制造">制造</option>
                  <option value="医疗">医疗</option>
                  <option value="能源">能源</option>
                  <option value="教育">教育</option>
                  <option value="交通">交通</option>
                  <option value="零售">零售</option>
                  <option value="科技">科技</option>
                  <option value="安装服务">安装服务</option>
                  <option value="其他">其他</option>
                </select>
              </div>
              <div>
                <label className="text-xs text-gray-400">描述</label>
                <textarea className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200 h-16 resize-none"
                  value={editForm.description || ''} onChange={e => setEditForm({ ...editForm, description: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-gray-400">部署模式</label>
                <select className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-sm text-gray-200"
                  value={editForm.deployment_mode || 'online'}
                  onChange={e => setEditForm({ ...editForm, deployment_mode: e.target.value })}>
                  <option value="online">online</option>
                  <option value="airgap">airgap（离线）</option>
                  <option value="hybrid">hybrid（混合）</option>
                </select>
              </div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => setShowEdit(false)} className="flex-1 px-3 py-1.5 text-sm rounded-lg border border-gray-700 text-gray-400 hover:text-white">取消</button>
              <button onClick={handleEdit} disabled={editLoading || !editForm.name?.trim()}
                className="flex-1 px-3 py-1.5 text-sm rounded-lg bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50">
                {editLoading ? '保存中…' : '保存'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════

// Tab 6: POC 工具箱
// ═══════════════════════════════════════════════════════════
