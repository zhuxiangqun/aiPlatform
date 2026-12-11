/**
 * FDE 交付计划 Tab — 粘贴需求生成实施计划，并与 pipeline 联动检查进度。
 * 完成度仅反映本计划 checklist，≠ ⑦签收 / ≠ 顶部八步全部完成。
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Button, toast } from '../../components/ui';
import { ChevronDown, ChevronRight, ClipboardList, ExternalLink, FileUp, RefreshCw, Trash2, Upload } from 'lucide-react';
import { patchPageData } from '../../lib/pageDataBridge';

const API = (path: string) => `/api/platform/apps/fde${path}`;

/** 浏览器可直接按文本读取的需求文件后缀（不落服务端原文）。 */
const TEXT_REQ_EXTS = new Set([
  '.md', '.markdown', '.txt', '.text', '.rst', '.csv', '.tsv',
  '.json', '.yaml', '.yml', '.html', '.htm', '.xml', '.log',
]);
const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;
/** 切 Tab 会卸载本组件；需求草稿进 session，避免「文件名没了但计划还在」的错觉。 */
const DRAFT_KEY_PREFIX = 'aiplat.fde.delivery_plan_draft.v1:';
const MAX_DRAFT_CHARS = 200_000;

type InputMode = 'paste' | 'upload';

/** 阶段怎么做（骨架/LLM 的 ops 常过短；画面用此补说明）。 */
const PHASE_HOWTO: Record<string, string> = {
  gate0:
    '进场前人工决策，不在八步编号内。① 客户 Profile 目前只有「部署模式」等档案字段；性能口径/合规授权/一期范围看本页顶栏诚实锁与下列「已写入」摘要，不在 Profile 独立栏。核对后在本页手勾四项（无 auto）；要改部署模式去①编辑 Profile。未锁死勿承诺生产验收。',
  fde1: '①：新建或「切换至此」当前客户；自动步 auto:customer 在选中后变 ✓。',
  domain_new:
    '仅「新建域交付」需要：在知识→业务说明书建域 YAML 并注入脱敏种子；标准交付整段 skipped。',
  fde2: '②：在评估域点选本客户的业务域；auto:domain 选中后变 ✓。域名≠客户名。',
  fde3: '③：跑问题重构/诊断并人工审核；auto:diagnosis。',
  factory:
    '与③④可并行：打开应用工厂建/推进项目，接线最小可演示路径。本步需手勾；不会代点部署/审批。FDE④验证价值仍要回到工作台做 POC。',
  fde4: '④：POC 与黄金路径演示；auto:pocProfile 等。',
  fde5: '⑤：按部署模式打包，记录版本；auto:deployVersion。',
  fde6: '⑥：灰度/质量门通过才进签收；auto:canaryResult。',
  fde7: '⑦：对照签收清单完成客户签收；auto:adopted。≠ /org/pilot。',
  fde8: '⑧：按客户 namespace 看运营指标与护航；多为手勾。',
};

type RequirementDraft = {
  title: string;
  requirementText: string;
  uploadedName: string | null;
  inputMode: InputMode;
};

function draftKey(ns: string): string {
  return `${DRAFT_KEY_PREFIX}${ns}`;
}

function loadDraft(ns: string): RequirementDraft | null {
  if (!ns || typeof sessionStorage === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(draftKey(ns));
    if (!raw) return null;
    const d = JSON.parse(raw) as Partial<RequirementDraft>;
    if (typeof d.requirementText !== 'string') return null;
    return {
      title: typeof d.title === 'string' ? d.title : '',
      requirementText: d.requirementText.slice(0, MAX_DRAFT_CHARS),
      uploadedName: typeof d.uploadedName === 'string' ? d.uploadedName : null,
      inputMode: d.inputMode === 'upload' ? 'upload' : 'paste',
    };
  } catch {
    return null;
  }
}

function saveDraft(ns: string, draft: RequirementDraft): void {
  if (!ns || typeof sessionStorage === 'undefined') return;
  try {
    const payload: RequirementDraft = {
      ...draft,
      requirementText: draft.requirementText.slice(0, MAX_DRAFT_CHARS),
    };
    if (!payload.requirementText.trim() && !payload.uploadedName && !payload.title.trim()) {
      sessionStorage.removeItem(draftKey(ns));
      return;
    }
    sessionStorage.setItem(draftKey(ns), JSON.stringify(payload));
  } catch {
    /* quota / private mode — ignore */
  }
}

function fileExt(name: string): string {
  const i = name.lastIndexOf('.');
  return i >= 0 ? name.slice(i).toLowerCase() : '';
}

export type DeliveryPlanTabKey =
  | 'customers'
  | 'capability'
  | 'assess'
  | 'poc'
  | 'deploy'
  | 'canary'
  | 'accept'
  | 'evolution'
  | string;

export type PipelineSnapshot = {
  customer: boolean;
  domain: boolean;
  diagnosis: boolean;
  pocProfile: boolean;
  deployVersion: boolean;
  canaryResult: boolean;
  adopted: boolean;
};

type PlanStep = {
  id: string;
  title: string;
  ops?: string[];
  auto_check?: string | null;
  manual_done?: boolean;
  status?: string;
};

type PlanPhase = {
  id: string;
  title: string;
  fde_tab?: string;
  steps?: PlanStep[];
};

type DeliveryPlan = {
  plan_id?: string;
  customer_namespace?: string;
  source?: {
    kind?: string;
    title?: string;
    filename?: string;
    text_sha256?: string;
    created_at?: string;
  };
  summary?: {
    delivery_type?: string;
    phase0_days?: number;
    honesty_locks?: string[];
    summary_note?: string;
  };
  phases?: PlanPhase[];
  progress?: { done?: number; total?: number; pct?: number; updated_at?: string };
  llm_ok?: boolean;
  llm_error?: string;
  plan?: null;
};

function unwrapPlan(payload: any): DeliveryPlan | null {
  const d = payload?.data ?? payload;
  if (!d || d.plan === null) return null;
  if (d.phases || d.plan_id) return d as DeliveryPlan;
  if (d.plan && (d.plan.phases || d.plan.plan_id)) return d.plan as DeliveryPlan;
  return null;
}

type CustomerGateSnapshot = {
  deployment_mode?: string;
  description?: string;
  industry?: string;
};

/** Gate0 旁展示：Profile 已填 + 诚实锁相关摘录，便于勾选或去改。 */
const GATE0_EVIDENCE_KEYS: Record<string, { profile?: keyof CustomerGateSnapshot; lockHints: string[] }> = {
  'gate0.deploy_mode': { profile: 'deployment_mode', lockHints: ['部署', 'online', 'hybrid', 'airgap', '离线'] },
  'gate0.latency': { lockHints: ['延迟', 'P95', '并发', '性能', '2s', '5s', '响应'] },
  'gate0.compliance': { lockHints: ['授权', '合规', '留存', '录像', '脱敏'] },
  'gate0.scope': { lockHints: ['随到随面', 'walkin', '一期', 'In', 'Out', '范围', '不可宣称', '待确认'] },
};

function gate0EvidenceLines(
  stepId: string,
  customer: CustomerGateSnapshot | undefined,
  locks: string[],
): { filled: string[]; missingHint: string } {
  const conf = GATE0_EVIDENCE_KEYS[stepId];
  const filled: string[] = [];
  if (conf?.profile && customer) {
    const v = String(customer[conf.profile] || '').trim();
    if (v) {
      const label = conf.profile === 'deployment_mode' ? 'Profile·部署模式' : `Profile·${conf.profile}`;
      filled.push(`${label}：${v}`);
    }
  }
  const hints = conf?.lockHints || [];
  for (const lock of locks) {
    if (hints.some((h) => lock.toLowerCase().includes(h.toLowerCase()))) {
      filled.push(`诚实锁：${lock.length > 120 ? `${lock.slice(0, 120)}…` : lock}`);
    }
  }
  const missingHint = conf?.profile
    ? filled.some((x) => x.startsWith('Profile'))
      ? '已有 Profile 值时可勾选确认；要改去①编辑客户 Profile。'
      : 'Profile 尚未填部署模式 → 去①补全后再勾。'
    : filled.length
      ? '以上摘自本页诚实锁（Profile 无此独立字段）。核对无误可勾选；不对可在顶栏「编辑诚实锁」改完再勾。'
      : 'Profile 无此字段；本页诚实锁也未匹配到相关句 → 先在顶栏编辑诚实锁补条文，或对照需求后再勾。';
  return { filled, missingHint };
}

type Props = {
  customerNamespace: string | null;
  customerName?: string;
  customer?: CustomerGateSnapshot | null;
  pipeline: PipelineSnapshot;
  onGotoTab: (tab: DeliveryPlanTabKey) => void;
};

const FdeDeliveryPlanTab: React.FC<Props> = ({
  customerNamespace,
  customerName,
  customer,
  pipeline,
  onGotoTab,
}) => {
  const ns = (customerNamespace || '').trim();
  const draftHydrating = useRef(true);

  const [title, setTitle] = useState('');
  const [requirementText, setRequirementText] = useState('');
  const [inputMode, setInputMode] = useState<InputMode>('paste');
  const [uploadedName, setUploadedName] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [plan, setPlan] = useState<DeliveryPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [reqReview, setReqReview] = useState<{
    summary: string;
    doc_kind: string;
    readiness: string;
    score: number;
    strengths: string[];
    gaps: Array<{ id: string; severity: string; title: string; detail: string; suggestion: string }>;
    checklist: Array<{ id: string; label: string; status: string; note: string }>;
    block_without_ack?: boolean;
  } | null>(null);
  const [reqReviewSha, setReqReviewSha] = useState('');
  const [reqReviewText, setReqReviewText] = useState('');
  const [reqReviewAcked, setReqReviewAcked] = useState(false);
  const [reqReviewMode, setReqReviewMode] = useState('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [editingLocks, setEditingLocks] = useState(false);
  const [locksDraft, setLocksDraft] = useState('');
  const [savingLocks, setSavingLocks] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadPlan = useCallback(async () => {
    if (!ns) {
      setPlan(null);
      return;
    }
    setLoading(true);
    try {
      const r = await fetch(API(`/delivery-plan?customer_namespace=${encodeURIComponent(ns)}`));
      const j = await r.json();
      setPlan(unwrapPlan(j));
    } catch (e: any) {
      toast?.error?.(`加载计划失败: ${(e?.message || String(e)).slice(0, 80)}`);
    } finally {
      setLoading(false);
    }
  }, [ns]);

  useEffect(() => {
    void loadPlan();
  }, [loadPlan]);

  // 切 Tab 卸载后再进 / 换客户：按 namespace 恢复草稿（含上传文件名）
  useEffect(() => {
    draftHydrating.current = true;
    const d = ns ? loadDraft(ns) : null;
    setTitle(d?.title || (customerName ? `${customerName} 交付计划` : ''));
    setRequirementText(d?.requirementText || '');
    setUploadedName(d?.uploadedName ?? null);
    setInputMode(d?.inputMode || (d?.uploadedName ? 'upload' : 'paste'));
  }, [ns, customerName]);

  // 草稿丢失时，仍从已生成计划的 source 回填文件名（原文按设计不落盘）
  useEffect(() => {
    if (!plan?.source) return;
    const fn = (plan.source.filename || '').trim();
    const fromUpload = plan.source.kind === 'upload' || !!fn;
    if (!fromUpload) return;
    setUploadedName((prev) => prev || fn || null);
    setInputMode((prev) => (prev === 'paste' && !requirementText.trim() ? 'upload' : prev));
    if (plan.source.title) {
      setTitle((prev) => prev || plan.source!.title || '');
    }
  }, [plan]);

  useEffect(() => {
    if (!ns) return;
    if (draftHydrating.current) {
      draftHydrating.current = false;
      return;
    }
    saveDraft(ns, { title, requirementText, uploadedName, inputMode });
  }, [ns, title, requirementText, uploadedName, inputMode]);

  // Layer A：计划实况 + Gate0/工厂插段说明（勿因「八步 glossary」假装本页无此概念）
  useEffect(() => {
    const chars = requirementText.trim().length;
    const ready = Boolean(ns) && chars >= 20;
    const hasPlan = Boolean(plan?.plan_id || plan?.phases?.length);
    const pct = plan?.progress?.pct ?? 0;
    const done = plan?.progress?.done ?? 0;
    const total = plan?.progress?.total ?? 0;
    // 已生成 ≠ 清单做完 ≠ ⑦签收；问「做完了吗」必须跟这条实况，禁止说「做完了」仅因有 plan。
    const doneStatus = !hasPlan
      ? '尚未生成交付计划（没有 plan，谈不上做完）'
      : pct >= 100
        ? `本页实施清单已勾完（${done}/${total}，${pct}%）；仍 ≠ ⑦签收 / ≠ 顶部八步全部完成`
        : `已生成计划，但未做完：本页完成度 ${pct}%（${done}/${total}）。已生成≠做完；勿把「有计划」说成「做完了」`;
    const locks = (plan?.summary?.honesty_locks || []).map((x) => String(x).trim()).filter(Boolean);
    const phaseOutline = hasPlan
      ? (plan?.phases || [])
          .map((ph) => {
            const steps = (ph.steps || []).map((s) => s.title || s.id || '').filter(Boolean);
            return `${ph.title || ph.id}${steps.length ? `〔${steps.join('、')}〕` : ''}`;
          })
          .join('｜')
      : '';
    patchPageData('/diagnostics/fde', {
      deliveryPlanTab: true,
      deliveryPlanHasCustomer: Boolean(ns),
      deliveryPlanRequirementChars: chars,
      deliveryPlanUploadedName: uploadedName || plan?.source?.filename || undefined,
      deliveryPlanReadyToGenerate: ready,
      deliveryPlanHasExisting: hasPlan,
      deliveryPlanProgressPct: hasPlan ? pct : undefined,
      deliveryPlanDoneStatus: doneStatus,
      deliveryPlanHonestyLocks: locks.length ? locks.join('；') : undefined,
      deliveryPlanPhaseOutline: phaseOutline || undefined,
      deliveryPlanSourceKind: plan?.source?.kind || undefined,
      deliveryPlanClearUploadHowTo:
        '画面删除/清除已载入需求：打开「交付计划」→「上传文件」区点「清除已载入」（已用文件生成计划时，绿框旁也有同按钮）。只清本页草稿与文件名，已生成的交付计划仍保留；改需求后需再点「生成计划」。原文不落服务端，无服务端文件删除。',
      deliveryPlanWhereToLookHowTo:
        '阶段/交付物/验收在哪看：仍在「交付计划」页签。展开阶段看步骤与 ops；宣称边界看页顶诚实锁（可点「编辑诚实锁」改并保存，不必整份重生成）。需求原文看上方已载入文件名。阶段步骤本身仍无独立「验收」编辑栏。',
      deliveryPlanClaimCheckHowTo:
        '宣称边界落点核对：只认阶段大纲与诚实锁里实际出现的字。④ GP 是演示项；贴文没有宣称关键字就说本阶段无落点。诚实锁不对→顶栏编辑保存；禁止脑补进 GP1–3。',
      deliveryPlanHonestyEditHowTo:
        '诚实锁可改：交付计划顶栏点「编辑诚实锁」→改条文→保存；走 PUT /delivery-plan/honesty-locks，不重跑生成。也可清空后保存。',
      deliveryPlanGate0HowTo: PHASE_HOWTO.gate0,
      deliveryPlanFactoryHowTo: PHASE_HOWTO.factory,
      deliveryPlanInsertPhases:
        'Gate0与应用工厂并行是交付计划骨架插段（非①–⑧编号）；展开阶段看怎么做；无auto手勾，有auto去对应Tab后刷新进度',
      deliveryPlanNextStep: !ns
        ? '先在①业务认知选用客户'
        : !hasPlan && !ready
          ? '在本页粘贴或上传需求(≥20字)→点「审阅需求」→ready 或勾选确认后点「生成计划」'
          : hasPlan
            ? '已有计划：先在计划区核对阶段/交付物/验收口径（宣称边界写进阶段验收，勿整段塞客户 Profile）；再展开 Gate0 按说明填 Profile 并勾进场，或「刷新进度」'
            : '点「审阅需求」后再点「生成计划」（不需要先跑问题重构/诊断）',
    });
  }, [ns, requirementText, uploadedName, plan]);

  const pct = plan?.progress?.pct ?? 0;
  const progressLabel = useMemo(() => {
    const d = plan?.progress?.done ?? 0;
    const t = plan?.progress?.total ?? 0;
    return `实施计划完成度 ${pct}%（${d}/${t}）— ≠ ⑦签收 / ≠ 顶部八步全部完成`;
  }, [plan, pct]);

  const clearLoadedRequirement = useCallback(() => {
    setRequirementText('');
    setUploadedName(null);
    setReqReview(null);
    setReqReviewSha('');
    setReqReviewText('');
    setReqReviewAcked(false);
    setReqReviewMode('');
    if (fileInputRef.current) fileInputRef.current.value = '';
    toast?.success?.('已清除本页载入的需求（已生成的交付计划仍保留）');
  }, []);

  const ingestRequirementFile = useCallback((file: File | null) => {
    if (!file) return;
    if (file.size > MAX_UPLOAD_BYTES) {
      toast?.error?.('文件过大（上限 2MB）');
      return;
    }
    const name = file.name || 'requirement.txt';
    const ext = fileExt(name);
    if (!TEXT_REQ_EXTS.has(ext) && !/^text\//i.test(file.type || '') && file.type !== 'application/json') {
      toast?.error?.('仅支持文本类需求文件（.md / .txt / .json / .yaml 等）');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const text = String(reader.result || '');
      if (text.trim().length < 20) {
        toast?.error?.('文件内容过短（至少 20 字）');
        return;
      }
      // 粗检：大量空字节/替换符通常是二进制
      const sample = text.slice(0, 4000);
      const bad = (sample.match(/\u0000|\uFFFD/g) || []).length;
      if (bad > 5) {
        toast?.error?.('无法读取为纯文本，请另存为 .md / .txt 后再上传');
        return;
      }
      setRequirementText(text);
      setUploadedName(name);
      setInputMode('upload');
      setTitle((prev) => prev || name.replace(/\.[^.]+$/, ''));
      setReqReview(null);
      setReqReviewSha('');
      setReqReviewText('');
      setReqReviewAcked(false);
      setReqReviewMode('');
      toast?.success?.(`已载入：${name}。请先「审阅需求」再生成计划`);
    };
    reader.onerror = () => toast?.error?.('读取文件失败');
    reader.readAsText(file);
  }, []);

  const reviewFresh =
    !!reqReview
    && reqReviewText === requirementText.trim()
    && requirementText.trim().length >= 20;
  const canGenerateAfterReview =
    reviewFresh
    && (reqReview?.readiness === 'ready' || reqReviewAcked);

  const reviewRequirement = async (depth: 'standard' | 'deep' = 'standard') => {
    if (!ns) return;
    const text = requirementText.trim();
    if (text.length < 20) {
      toast?.error?.(inputMode === 'upload' ? '请先上传有效需求文件' : '需求文本至少 20 字');
      return;
    }
    setReviewing(true);
    setReqReviewAcked(false);
    try {
      // 为什么：勿前端截断 14k——长 SRS 的 FR/开放问题/附录 F 在后半段，截断会造成假「抽样未见」
      const r = await fetch(API('/delivery-plan/review-requirement'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          customer_namespace: ns,
          title: title.trim() || uploadedName || '',
          requirement_text: text,
          depth,
        }),
      });
      const j = await r.json();
      if (!r.ok) {
        toast?.error?.(j?.detail || `审阅失败 HTTP ${r.status}`);
        return;
      }
      const data = (j?.data && typeof j.data === 'object') ? j.data : j;
      const review = data?.review && typeof data.review === 'object' ? data.review : null;
      if (!review) {
        toast?.error?.('审阅未返回结果');
        return;
      }
      setReqReview(review);
      setReqReviewSha(String(data?.text_sha256 || ''));
      setReqReviewText(text);
      setReqReviewMode(
        `${String(data?.mode || '')}${data?.depth === 'deep' ? '·deep' : ''}`,
      );
      const rd = String(review.readiness || '');
      toast?.success?.(
        depth === 'deep'
          ? (rd === 'ready'
            ? '重点章重评完成：资料可作为基准'
            : '重点章重评完成：请核对剩余实质缺口')
          : rd === 'ready'
            ? '审阅完成：资料可作为基准，可生成计划'
            : rd === 'insufficient'
              ? '审阅完成：资料不足，请先补文档或确认风险后继续'
              : '审阅完成：有缺口，请核对后勾选确认再生成',
      );
    } catch (e: any) {
      toast?.error?.(`审阅失败: ${(e?.message || String(e)).slice(0, 100)}`);
    } finally {
      setReviewing(false);
    }
  };

  const generate = async () => {
    if (!ns) return;
    if (requirementText.trim().length < 20) {
      toast?.error?.(inputMode === 'upload' ? '请先上传有效需求文件' : '需求文本至少 20 字');
      return;
    }
    if (!reviewFresh) {
      toast?.info?.('请先「审阅需求」，确认资料可作为交付基准后再生成计划');
      return;
    }
    if (!canGenerateAfterReview) {
      toast?.info?.('审阅有缺口：请勾选「已审阅缺口，仍用本文生成计划」后再生成');
      return;
    }
    setGenerating(true);
    try {
      const r = await fetch(API('/delivery-plan/generate'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          customer_namespace: ns,
          title: title.trim() || '未命名交付计划',
          requirement_text: requirementText,
          source_kind: uploadedName ? 'upload' : 'paste',
          source_filename: uploadedName || '',
          pipeline_snapshot: pipeline,
          requirement_review_acked: reqReviewAcked || reqReview?.readiness === 'ready',
          requirement_review_sha256: reqReviewSha,
        }),
      });
      const j = await r.json();
      if (!r.ok) {
        toast?.error?.(j?.detail || `生成失败 HTTP ${r.status}`);
        return;
      }
      const p = unwrapPlan(j);
      setPlan(p);
      if (p?.llm_ok === false) {
        toast?.error?.(p.llm_error ? `已返回骨架（LLM 未填空）: ${p.llm_error}` : '已返回骨架（LLM 未填空）');
      } else {
        toast?.success?.('交付计划已生成');
      }
      const open: Record<string, boolean> = {};
      (p?.phases || []).forEach((ph, i) => {
        open[ph.id] = i < 2;
      });
      setExpanded(open);
    } catch (e: any) {
      toast?.error?.(`生成失败: ${(e?.message || String(e)).slice(0, 100)}`);
    } finally {
      setGenerating(false);
    }
  };

  const refresh = async () => {
    if (!ns) return;
    setLoading(true);
    try {
      const r = await fetch(API('/delivery-plan/refresh'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ customer_namespace: ns, pipeline_snapshot: pipeline }),
      });
      const j = await r.json();
      if (!r.ok) {
        toast?.error?.(j?.detail || `刷新失败 HTTP ${r.status}`);
        return;
      }
      setPlan(unwrapPlan(j));
    } catch (e: any) {
      toast?.error?.(`刷新失败: ${(e?.message || String(e)).slice(0, 80)}`);
    } finally {
      setLoading(false);
    }
  };

  const toggleManual = async (step: PlanStep, done: boolean) => {
    if (!ns || step.auto_check) return;
    try {
      const r = await fetch(API(`/delivery-plan/steps/${encodeURIComponent(step.id)}`), {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          customer_namespace: ns,
          manual_done: done,
          pipeline_snapshot: pipeline,
        }),
      });
      const j = await r.json();
      if (!r.ok) {
        toast?.error?.(j?.detail || `勾选失败 HTTP ${r.status}`);
        return;
      }
      setPlan(unwrapPlan(j));
    } catch (e: any) {
      toast?.error?.(`勾选失败: ${(e?.message || String(e)).slice(0, 80)}`);
    }
  };

  const beginEditLocks = () => {
    const lines = (plan?.summary?.honesty_locks || []).map((x) => String(x));
    setLocksDraft(lines.join('\n'));
    setEditingLocks(true);
  };

  const saveHonestyLocks = async () => {
    if (!ns) return;
    const locks = locksDraft
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean);
    setSavingLocks(true);
    try {
      const r = await fetch(API('/delivery-plan/honesty-locks'), {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ customer_namespace: ns, honesty_locks: locks }),
      });
      const j = await r.json();
      if (!r.ok) {
        toast?.error?.(j?.detail || `保存诚实锁失败 HTTP ${r.status}`);
        return;
      }
      setPlan(unwrapPlan(j));
      setEditingLocks(false);
      toast?.success?.(`诚实锁已保存（${locks.length} 条）`);
    } catch (e: any) {
      toast?.error?.(`保存诚实锁失败: ${(e?.message || String(e)).slice(0, 80)}`);
    } finally {
      setSavingLocks(false);
    }
  };

  if (!ns) {
    return (
      <div className="rounded-lg border border-gray-700/60 bg-gray-900/40 p-6 text-sm text-gray-400">
        请先在①业务认知中选择或创建客户，再生成交付计划。
        <div className="mt-3">
          <Button size="sm" variant="default" onClick={() => onGotoTab('customers')}>
            前往①业务认知
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-gray-700/60 bg-gray-900/40 p-4 space-y-3">
        <div className="flex items-center gap-2 text-sm text-gray-200 font-medium">
          <ClipboardList className="w-4 h-4 text-blue-400" />
          交付计划 — 需求 → 实施步骤与进度
        </div>
        <p className="text-xs text-gray-500">
          客户：{customerName || ns}（{ns}）。骨架固定为 FDE 八步+新建域插段；LLM 仅填空。不落盘需求原文。
        </p>
        <label className="text-xs text-gray-400 block">
          计划标题
          <input
            className="mt-1 w-full rounded border border-gray-700 bg-gray-800 px-2 py-1.5 text-sm text-gray-100"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="例如：AI面试官 PoC"
          />
        </label>

        {(uploadedName || plan?.source?.filename) && (
          <div className="rounded border border-emerald-800/40 bg-emerald-950/20 px-3 py-2 text-xs text-emerald-100/90 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <FileUp className="w-3.5 h-3.5 shrink-0" />
              <span className="font-medium">已用文件生成计划：</span>
              <span className="text-emerald-50">
                {uploadedName || plan?.source?.filename}
              </span>
              {requirementText.trim().length > 0 ? (
                <span className="text-gray-500">（本页草稿 {requirementText.length} 字）</span>
              ) : (
                <span className="text-amber-200/90">
                  （需求原文不落盘；上方输入区为空属正常，下方计划即该文件产物）
                </span>
              )}
            </div>
            <div className="flex flex-wrap gap-2 pl-5 pt-1">
              <Button size="sm" variant="outline" onClick={clearLoadedRequirement}>
                <Trash2 className="w-3.5 h-3.5 mr-1" />
                清除已载入
              </Button>
              <span className="text-[11px] text-gray-500 self-center">
                只清本页草稿/文件名；下方已生成的交付计划仍保留。改需求后请再点「生成计划」。
              </span>
            </div>
          </div>
        )}

        <div className="flex gap-1 rounded-md border border-gray-700/60 p-0.5 w-fit">
          <button
            type="button"
            className={`px-3 py-1.5 text-xs rounded ${
              inputMode === 'paste' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
            onClick={() => setInputMode('paste')}
          >
            粘贴需求
          </button>
          <button
            type="button"
            className={`px-3 py-1.5 text-xs rounded inline-flex items-center gap-1 ${
              inputMode === 'upload' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
            onClick={() => setInputMode('upload')}
          >
            <FileUp className="w-3.5 h-3.5" />
            上传文件
          </button>
        </div>

        {inputMode === 'paste' ? (
          <label className="text-xs text-gray-400 block">
            粘贴 SRS / 访谈纪要 / 需求摘要（至少 20 字）
            <textarea
              className="mt-1 w-full h-36 rounded border border-gray-700 bg-gray-800 p-2 text-xs text-gray-200 font-mono resize-y"
              value={requirementText}
              onChange={(e) => {
                setRequirementText(e.target.value);
                setUploadedName(null);
                // 正文变了 → 旧审阅作废，须重审后再生成
                setReqReviewAcked(false);
              }}
              placeholder="直接粘贴客户需求规格…"
            />
          </label>
        ) : (
          <div
            className={`rounded border border-dashed px-4 py-6 text-center transition-colors ${
              dragOver ? 'border-blue-400 bg-blue-950/30' : 'border-gray-600 bg-gray-800/40'
            }`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              ingestRequirementFile(e.dataTransfer.files?.[0] || null);
            }}
          >
            <Upload className="w-6 h-6 mx-auto text-gray-400 mb-2" />
            <p className="text-sm text-gray-300">拖放需求文件到此处，或点击选择</p>
            <p className="text-xs text-gray-500 mt-1">
              支持 .md / .txt / .markdown / .json / .yaml 等纯文本（≤2MB；不落盘原文）
            </p>
            {uploadedName && (
              <p className="text-xs text-green-400 mt-2">已载入：{uploadedName}（{requirementText.length} 字）</p>
            )}
            <div className="mt-3 flex flex-wrap gap-2 justify-center">
              <Button size="sm" variant="outline" onClick={() => fileInputRef.current?.click()}>
                选择文件
              </Button>
              {(uploadedName || requirementText.trim()) && (
                <Button size="sm" variant="outline" onClick={clearLoadedRequirement}>
                  <Trash2 className="w-3.5 h-3.5 mr-1" />
                  清除已载入
                </Button>
              )}
              <input
                ref={fileInputRef}
                type="file"
                accept=".md,.markdown,.txt,.text,.rst,.csv,.tsv,.json,.html,.htm,.xml,.log,.yml,.yaml,text/*,application/json"
                className="hidden"
                onChange={(e) => {
                  ingestRequirementFile(e.target.files?.[0] || null);
                  e.target.value = '';
                }}
              />
            </div>
            {requirementText.trim().length >= 20 && (
              <details className="mt-3 text-left">
                <summary className="text-xs text-gray-500 cursor-pointer">预览已载入文本</summary>
                <pre className="mt-1 max-h-40 overflow-auto rounded bg-gray-900/80 p-2 text-[11px] text-gray-400 whitespace-pre-wrap">
                  {requirementText.slice(0, 4000)}
                  {requirementText.length > 4000 ? '\n…' : ''}
                </pre>
              </details>
            )}
          </div>
        )}

        <div className="flex flex-wrap gap-2 items-center">
          <Button
            id="fde-delivery-plan-review"
            size="sm"
            variant="outline"
            disabled={reviewing || generating}
            onClick={() => void reviewRequirement('standard')}
          >
            {reviewing ? '审阅中…' : '审阅需求'}
          </Button>
          <Button
            id="fde-delivery-plan-review-deep"
            size="sm"
            variant="outline"
            disabled={reviewing || generating || requirementText.trim().length < 20}
            title="优先覆盖第 6 章 FR、第 14 章开放问题、附录 F 交付计划"
            onClick={() => void reviewRequirement('deep')}
          >
            {reviewing ? '重评中…' : '重点章重评'}
          </Button>
          <Button
            id="fde-delivery-plan-generate"
            size="sm"
            variant="default"
            disabled={generating || reviewing || !canGenerateAfterReview}
            onClick={() => void generate()}
          >
            {generating ? '生成中…' : plan ? '重新生成计划' : '生成计划'}
          </Button>
          <Button size="sm" variant="outline" disabled={loading || !plan} onClick={() => void refresh()}>
            <RefreshCw className={`w-3.5 h-3.5 mr-1 ${loading ? 'animate-spin' : ''}`} />
            刷新进度
          </Button>
          {uploadedName && (
            <span className="text-xs text-gray-500">来源：上传 {uploadedName}</span>
          )}
          {!uploadedName && requirementText.trim() && (
            <span className="text-xs text-gray-500">来源：粘贴</span>
          )}
        </div>
        {!reviewFresh && requirementText.trim().length >= 20 && (
          <p className="text-[11px] text-amber-200/90">
            生成计划前请先「审阅需求」（检查是否像正式需求、有无关键缺失）。改过正文后需重新审阅。
          </p>
        )}
        {reqReview && (
          <div
            className={`rounded border px-3 py-2 space-y-2 text-xs ${
              !reviewFresh
                ? 'border-gray-600 bg-gray-900/40 opacity-70'
                : reqReview.readiness === 'ready'
                  ? 'border-emerald-800/50 bg-emerald-950/30'
                  : reqReview.readiness === 'insufficient'
                    ? 'border-red-800/50 bg-red-950/20'
                    : 'border-amber-800/50 bg-amber-950/20'
            }`}
          >
            <div className="flex flex-wrap items-center gap-2 text-gray-200">
              <span className="font-medium">需求审阅</span>
              <span className="text-[10px] px-1.5 py-0.5 rounded border border-gray-600 text-gray-400">
                {reqReview.readiness}
              </span>
              <span className="text-[10px] px-1.5 py-0.5 rounded border border-gray-600 text-gray-400">
                {reqReview.doc_kind}
              </span>
              <span className="text-gray-500">分 {reqReview.score}</span>
              {reqReviewMode.includes('heuristic') && (
                <span className="text-amber-300">启发式降级</span>
              )}
              {reqReviewMode.includes('deep') && (
                <span className="text-blue-300">重点章</span>
              )}
              {!reviewFresh && <span className="text-amber-300">正文已变，结果过期</span>}
            </div>
            {reqReview.summary ? <p className="text-gray-300">{reqReview.summary}</p> : null}
            {(reqReview.checklist || []).length > 0 && (
              <div className="flex flex-wrap gap-1">
                {reqReview.checklist.map((c) => (
                  <span
                    key={c.id}
                    className={`text-[10px] px-1.5 py-0.5 rounded border ${
                      c.status === 'present'
                        ? 'border-emerald-700/40 text-emerald-300'
                        : c.status === 'weak'
                          ? 'border-amber-700/40 text-amber-200'
                          : 'border-red-700/40 text-red-300'
                    }`}
                    title={c.note || c.label}
                  >
                    {c.label}:{c.status}
                  </span>
                ))}
              </div>
            )}
            {(reqReview.gaps || []).length > 0 && (
              <ul className="space-y-1 max-h-40 overflow-y-auto">
                {reqReview.gaps.map((g) => (
                  <li key={g.id} className="text-gray-300">
                    <span className="text-amber-200/90">[{g.severity}]</span> {g.title}
                    {g.suggestion ? <span className="text-gray-500"> — {g.suggestion}</span> : null}
                  </li>
                ))}
              </ul>
            )}
            {reviewFresh && reqReview.readiness !== 'ready' && (
              <label className="flex items-start gap-2 text-gray-300 cursor-pointer">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={reqReviewAcked}
                  onChange={(e) => setReqReviewAcked(e.target.checked)}
                />
                <span>
                  我已审阅上述缺口，仍以当前正文作为基准生成交付计划
                  {reqReview.readiness === 'insufficient' ? '（资料偏弱，建议先补文档）' : ''}
                </span>
              </label>
            )}
          </div>
        )}
      </div>

      {plan && (
        <div className="rounded-lg border border-gray-700/60 bg-gray-900/40 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-sm text-gray-200">
              {plan.source?.title || '交付计划'}
              <span className="ml-2 text-xs text-gray-500">
                {plan.summary?.delivery_type === 'new_domain' ? '新建域交付' : '标准交付'}
                {typeof plan.summary?.phase0_days === 'number' ? ` · 建议 ${plan.summary.phase0_days} 人日` : ''}
                {plan.source?.kind === 'upload'
                  ? ` · 上传${plan.source?.filename ? ` ${plan.source.filename}` : ''}`
                  : ' · 粘贴'}
                {plan.llm_ok === false ? ' · 骨架模式' : plan.llm_ok ? ' · LLM 已填空' : ''}
              </span>
            </div>
            <div className="text-xs text-amber-300/90">{progressLabel}</div>
          </div>
          <div className="h-2 rounded bg-gray-800 overflow-hidden">
            <div className="h-full bg-blue-500 transition-all" style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
          </div>
          <p className="text-[11px] text-gray-500 leading-relaxed">
            ①–⑧是 FDE 主路径。Gate0（进场决策）与「应用工厂并行」（在 /app/factory 做产品）是插段：前者先锁口径再承诺，后者可与诊断/POC 并行，不替代④–⑦。
            展开阶段看「怎么做」；无 auto 的项谈定后手勾，有 auto 的项去对应 Tab 做完再「刷新进度」。
          </p>
          {plan.summary?.summary_note && (
            <p className="text-xs text-gray-400">{plan.summary.summary_note}</p>
          )}
          <div className="rounded border border-amber-700/40 bg-amber-950/20 px-3 py-2 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="text-xs font-medium text-amber-200/90">诚实锁（宣称边界）</div>
              {!editingLocks ? (
                <button
                  type="button"
                  className="text-[11px] text-blue-400 hover:underline"
                  onClick={beginEditLocks}
                >
                  编辑诚实锁
                </button>
              ) : (
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="text-[11px] text-gray-400 hover:underline"
                    disabled={savingLocks}
                    onClick={() => setEditingLocks(false)}
                  >
                    取消
                  </button>
                  <button
                    type="button"
                    className="text-[11px] text-blue-400 hover:underline disabled:opacity-50"
                    disabled={savingLocks}
                    onClick={() => void saveHonestyLocks()}
                  >
                    {savingLocks ? '保存中…' : '保存'}
                  </button>
                </div>
              )}
            </div>
            {editingLocks ? (
              <>
                <textarea
                  className="w-full min-h-[120px] rounded bg-gray-900/80 border border-amber-800/50 px-2 py-1.5 text-xs text-amber-50 leading-relaxed"
                  value={locksDraft}
                  onChange={(e) => setLocksDraft(e.target.value)}
                  placeholder="每行一条诚实锁；可清空后保存"
                />
                <p className="text-[10px] text-amber-200/60">每行一条；保存后立即落盘，无需重新「生成计划」。</p>
              </>
            ) : (plan.summary?.honesty_locks || []).length > 0 ? (
              <ul className="text-xs text-amber-200/80 list-disc pl-5 space-y-0.5">
                {plan.summary!.honesty_locks!.map((x, i) => (
                  <li key={i}>{x}</li>
                ))}
              </ul>
            ) : (
              <p className="text-[11px] text-amber-200/60">暂无诚实锁。可点「编辑诚实锁」添加，或重新生成计划由模型填入。</p>
            )}
          </div>

          <div className="space-y-2">
            {(plan.phases || []).map((ph) => {
              const open = expanded[ph.id] ?? false;
              const steps = ph.steps || [];
              const doneCount = steps.filter((s) => s.status === 'done').length;
              const skipped = steps.every((s) => s.status === 'skipped');
              return (
                <div key={ph.id} className={`rounded border border-gray-700/50 ${skipped ? 'opacity-50' : ''}`}>
                  <button
                    type="button"
                    className="w-full flex items-center gap-2 px-3 py-2 text-left text-sm text-gray-200 hover:bg-gray-800/50"
                    onClick={() => setExpanded((m) => ({ ...m, [ph.id]: !open }))}
                  >
                    {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                    <span className="flex-1">{ph.title}</span>
                    <span className="text-xs text-gray-500">
                      {skipped ? 'skipped' : `${doneCount}/${steps.length}`}
                    </span>
                    {ph.fde_tab && (
                      <span
                        className="text-xs text-blue-400 hover:underline"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (ph.id === 'factory') {
                            window.open('/app/factory', '_blank');
                            return;
                          }
                          onGotoTab(ph.fde_tab as DeliveryPlanTabKey);
                        }}
                      >
                        前往
                      </span>
                    )}
                  </button>
                  {open && (
                    <div className="border-t border-gray-700/40 px-3 py-2 space-y-2">
                      {PHASE_HOWTO[ph.id] && (
                        <p className="text-[11px] text-sky-200/80 leading-relaxed px-1">
                          {PHASE_HOWTO[ph.id]}
                        </p>
                      )}
                      {steps.map((st) => {
                        const isAuto = !!st.auto_check;
                        const isDone = st.status === 'done';
                        const isSkipped = st.status === 'skipped';
                        const locks = (plan.summary?.honesty_locks || []).map(String);
                        const evidence =
                          ph.id === 'gate0' ? gate0EvidenceLines(st.id, customer || undefined, locks) : null;
                        return (
                          <div key={st.id} className="rounded bg-gray-800/40 px-2 py-1.5">
                            <div className="flex items-start gap-2 text-xs">
                              {isAuto || isSkipped ? (
                                <span className={`mt-0.5 ${isDone ? 'text-green-400' : 'text-gray-500'}`}>
                                  {isSkipped ? '—' : isDone ? '✓' : '○'}
                                </span>
                              ) : (
                                <input
                                  type="checkbox"
                                  className="mt-0.5"
                                  checked={!!st.manual_done || isDone}
                                  onChange={(e) => void toggleManual(st, e.target.checked)}
                                />
                              )}
                              <div className="flex-1">
                                <div className="text-gray-200">
                                  {st.title}
                                  {isAuto && (
                                    <span className="ml-1 text-gray-500">auto:{st.auto_check}</span>
                                  )}
                                </div>
                                {(st.ops || []).length > 0 && (
                                  <ul className="mt-1 text-gray-500 list-disc pl-4 space-y-0.5">
                                    {st.ops!.map((op, i) => (
                                      <li key={i}>{op}</li>
                                    ))}
                                  </ul>
                                )}
                                {evidence && (
                                  <div className="mt-1.5 rounded border border-amber-700/40 bg-amber-950/30 px-2 py-1.5 space-y-1">
                                    <div className="text-[10px] uppercase tracking-wide text-amber-200/70">
                                      已填 / 已写入（供勾选或去改）
                                    </div>
                                    {evidence.filled.length > 0 ? (
                                      <ul className="text-[11px] text-amber-100/90 list-disc pl-4 space-y-0.5">
                                        {evidence.filled.slice(0, 4).map((line, i) => (
                                          <li key={i}>{line}</li>
                                        ))}
                                      </ul>
                                    ) : null}
                                    <p className="text-[11px] text-amber-200/70 leading-relaxed">
                                      {evidence.missingHint}
                                    </p>
                                    {st.id === 'gate0.deploy_mode' && (
                                      <button
                                        type="button"
                                        className="text-[11px] text-blue-400 hover:underline"
                                        onClick={() => onGotoTab('customers')}
                                      >
                                        去①编辑客户 Profile（改部署模式）
                                      </button>
                                    )}
                                  </div>
                                )}
                                {ph.id === 'factory' && (
                                  <a
                                    href="/app/factory"
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex items-center gap-1 mt-1 text-blue-400 hover:underline"
                                  >
                                    打开应用工厂 <ExternalLink className="w-3 h-3" />
                                  </a>
                                )}
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {!plan && !loading && (
        <div className="text-xs text-gray-500 px-1">尚未生成计划。粘贴需求后点击「生成计划」。</div>
      )}
    </div>
  );
};

export default FdeDeliveryPlanTab;
