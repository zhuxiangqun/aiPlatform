/**
 * FDE「新建域」插段内嵌向导：优先绑已有域；否则按本机计划草稿预填并创建空白域；
 * 创建后可本页灌规格（复用 KnowledgeExtractionPanel）。Vault/画类/提案演进仍走进阶深链。
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Button, toast } from '../../components/ui';
import KnowledgeExtractionPanel from '../KnowledgeFactory/KnowledgeExtractionPanel';
import {
  loadFdeDeliveryPlanDraft,
  suggestDomainMetaFromPlanDraft,
} from './fdeDeliveryPlanDraft';
import { filterBusinessDomainRecs } from './fdeTypes';

const WIKI_API = '/api/core/wiki/ontology';

export type DomainBindTarget = {
  id: string;
  maturity: string;
  skillsAvailable: number;
};

type Rec = {
  domain_id?: string;
  level?: string;
  skills_available?: number;
  maturity_score?: number;
  recommendation?: string;
};

type Props = {
  readonly customerNamespace: string;
  readonly recommendations?: readonly Rec[];
  /** 规格理解 create_new 时的 LLM 建议（优先于纯启发式） */
  readonly llmCreateMeta?: { id?: string; name?: string; description?: string } | null;
  readonly onBind: (d: DomainBindTarget) => void;
};

/**
 * 内嵌建域/绑域面板。
 * Args:
 *   customerNamespace: 当前客户 ns（读计划草稿）
 *   recommendations: 场景推荐域（可一键绑定）
 *   llmCreateMeta: 规格本体裁决建议的新建元数据
 *   onBind: 绑定成功后写回 FDE 会话
 */
export const FdeDomainNewPanel: React.FC<Props> = ({
  customerNamespace,
  recommendations = [],
  llmCreateMeta = null,
  onBind,
}) => {
  const ns = customerNamespace.trim();
  const draft = useMemo(() => (ns ? loadFdeDeliveryPlanDraft(ns) : null), [ns]);
  const draftChars = (draft?.requirementText || '').trim().length;

  const [existingIds, setExistingIds] = useState<string[]>([]);
  const [domainId, setDomainId] = useState('');
  const [domainName, setDomainName] = useState('');
  const [domainDesc, setDomainDesc] = useState('');
  const [basis, setBasis] = useState<string>('');
  const [creating, setCreating] = useState(false);
  const [createdId, setCreatedId] = useState<string | null>(null);

  const applySuggestion = useCallback(
    (ids: Iterable<string>) => {
      const sug = suggestDomainMetaFromPlanDraft({
        ns,
        draft,
        existingIds: ids,
      });
      const llmId = String(llmCreateMeta?.id || '').trim();
      const llmName = String(llmCreateMeta?.name || '').trim();
      const llmDesc = String(llmCreateMeta?.description || '').trim();
      // 规格 LLM create_meta 优先；id 冲突时回退启发式 slug
      const idSet = new Set(
        [...ids].map((x) => String(x || '').trim().toLowerCase()).filter(Boolean),
      );
      setDomainId(llmId && !idSet.has(llmId.toLowerCase()) ? llmId : sug.id);
      setDomainName(llmName || sug.name);
      setDomainDesc(llmDesc || sug.description);
      setBasis(llmName || llmId ? 'spec_llm' : sug.basis);
    },
    [ns, draft, llmCreateMeta],
  );

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const r = await fetch(`${WIKI_API}/domains`);
        const d = await r.json().catch(() => ({}));
        const list: any[] = Array.isArray(d?.domains) ? d.domains : [];
        const ids = list
          .map((x) => String(x?.id || '').trim())
          .filter(Boolean);
        if (!cancelled) {
          setExistingIds(ids);
          applySuggestion(ids);
        }
      } catch {
        if (!cancelled) applySuggestion([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [applySuggestion]);

  const bindExisting = (rec: Rec) => {
    const id = String(rec.domain_id || '').trim();
    if (!id) return;
    onBind({
      id,
      maturity: String(rec.level || 'growing'),
      skillsAvailable: Number(rec.skills_available || 0),
    });
    toast?.success?.(`已绑定评估域 ${id}；点顶栏刷新可跳过新建域插段`);
  };

  const createBlank = async () => {
    const id = domainId.trim();
    const name = domainName.trim();
    if (!id || !name) {
      toast?.error?.('请填写英文标识和中文名称');
      return;
    }
    if (!/^[a-z][a-z0-9-]{1,47}$/.test(id)) {
      toast?.error?.('标识须小写字母开头，仅含 a-z / 0-9 / -');
      return;
    }
    setCreating(true);
    try {
      const r = await fetch(`${WIKI_API}/domains`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id,
          name,
          description: domainDesc.trim(),
        }),
      });
      const body = await r.json().catch(() => ({}));
      if (!r.ok) {
        const detail = body?.detail || body?.message || `HTTP ${r.status}`;
        throw new Error(typeof detail === 'string' ? detail : 'create failed');
      }
      onBind({ id, maturity: 'seeding', skillsAvailable: 0 });
      setCreatedId(id);
      toast?.success?.(`已创建并绑定 ${id}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '创建域失败');
    } finally {
      setCreating(false);
    }
  };

  const factoryHref = createdId
    ? `/knowledge/business?tab=factory&domain=${encodeURIComponent(createdId)}&from=plan_draft${
        ns ? `&ns=${encodeURIComponent(ns)}` : ''
      }&returnTo=fde&step=domain_new`
    : '';

  const topRecs = filterBusinessDomainRecs(recommendations).slice(0, 5);

  return (
    <div className="mb-4 rounded-lg border border-amber-800/50 bg-amber-950/25 px-3 py-3 space-y-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-sm font-medium text-amber-100">新建域插段 · 本页完成</h3>
        <span className="text-[11px] text-amber-100/70">
          优先绑已有域；没有再按计划草稿建空白域。Vault/画类仍用下方进阶深链。
        </span>
      </div>

      {topRecs.length > 0 ? (
        <div className="space-y-1.5">
          <div className="text-[11px] text-gray-400">一键绑定已有域（可跳过本插段）</div>
          <div className="flex flex-wrap gap-2">
            {topRecs.map((r, i) => (
              <button
                key={`${r.domain_id}-${i}`}
                type="button"
                onClick={() => bindExisting(r)}
                className={`px-2 py-1 rounded text-[11px] border border-gray-700 hover:ring-1 hover:ring-sky-500/40 ${
                  r.recommendation === 'build_first'
                    ? 'bg-green-900/40 text-green-300'
                    : r.recommendation === 'plan_second'
                      ? 'bg-blue-900/40 text-blue-300'
                      : 'bg-gray-800/50 text-gray-300'
                }`}
              >
                {r.domain_id}
                {r.maturity_score != null ? ` · ${r.maturity_score}分` : ''}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      <div className="border-t border-amber-900/40 pt-3 space-y-2">
        <div className="text-[11px] text-gray-400 flex flex-wrap gap-x-3 gap-y-1">
          <span>
            本机计划草稿：
            {draftChars > 0 ? (
              <span className="text-emerald-300/90 ml-1">{draftChars} 字</span>
            ) : (
              <span className="text-amber-200/80 ml-1">无正文（仍可手工填标识/名称）</span>
            )}
          </span>
          {basis ? <span className="text-gray-500">预填依据：{basis}</span> : null}
          <button
            type="button"
            className="text-sky-300 hover:text-sky-200 underline"
            onClick={() => applySuggestion(existingIds)}
          >
            按草稿重新预填
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <label className="block text-[11px] text-gray-400 space-y-1">
            <span>英文标识</span>
            <input
              value={domainId}
              onChange={(e) => setDomainId(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-100 text-xs font-mono"
              placeholder="mtw-delivery"
            />
          </label>
          <label className="block text-[11px] text-gray-400 space-y-1">
            <span>中文名称</span>
            <input
              value={domainName}
              onChange={(e) => setDomainName(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-100 text-xs"
              placeholder="某某业务域"
            />
          </label>
          <label className="block text-[11px] text-gray-400 space-y-1 sm:col-span-1">
            <span>描述</span>
            <input
              value={domainDesc}
              onChange={(e) => setDomainDesc(e.target.value)}
              className="w-full px-2 py-1.5 rounded bg-gray-950 border border-gray-700 text-gray-100 text-xs"
              placeholder="覆盖核心实体与流程"
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            loading={creating}
            onClick={() => void createBlank()}
            className="text-xs"
          >
            创建空白域并绑定
          </Button>
          {draftChars > 0 && !createdId ? (
            <button
              type="button"
              className="text-[11px] text-sky-300 hover:text-sky-200 underline"
              onClick={async () => {
                const text = draft?.requirementText || '';
                try {
                  await navigator.clipboard.writeText(text);
                  toast?.success?.(`已复制计划草稿 ${text.trim().length} 字`);
                } catch {
                  toast?.error?.('复制失败，请手动从交付计划页复制');
                }
              }}
            >
              复制本机规格草稿
            </button>
          ) : null}
          {factoryHref ? (
            <a
              href={factoryHref}
              className="text-[11px] text-gray-400 hover:text-sky-200 underline"
            >
              进阶：完整工厂（提案/演进）→
            </a>
          ) : (
            <span className="text-[10px] text-gray-600">
              创建后可在本页灌规格；服务端仍不落原文。
            </span>
          )}
        </div>
      </div>

      {createdId && draftChars > 0 ? (
        <div className="border-t border-amber-900/40 pt-3 space-y-2">
          <div className="text-[11px] text-amber-100/90">
            本页灌规格 · 域 <span className="font-mono text-amber-50">{createdId}</span>
            <span className="text-gray-500 ml-2">正文来自本机计划草稿，不落服务端</span>
          </div>
          <KnowledgeExtractionPanel
            domainId={createdId}
            initialText={(draft?.requirementText || '').trim()}
            initialHint={
              draft?.uploadedName
                ? `已预填交付计划草稿（原文件名 ${draft.uploadedName}）。核对后点「开始分析」。`
                : '已预填交付计划草稿。核对后点「开始分析」。'
            }
          />
        </div>
      ) : null}
    </div>
  );
};

export default FdeDomainNewPanel;
