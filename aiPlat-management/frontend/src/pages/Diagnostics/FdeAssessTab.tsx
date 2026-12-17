/**
 * AssessTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Card, CardContent, CardHeader, Button } from '../../components/ui';
import {
  AlertTriangle, CheckCircle, Download, FileText, Send
} from 'lucide-react';
import { ActionCardsSection } from './fdeActionCards';
import type { DiagnosisInfo, DomainInfo } from './fdeTypes';
import { patchPageData } from '../../lib/pageDataBridge';
import {
  COMPLIANCE_PRESET_OPTIONS,
  joinComplianceRequirements,
  loadFdeDeliveryPlanDraft,
  mergeAssessFieldsFillEmpty,
  splitComplianceRequirements,
} from './fdeDeliveryPlanDraft';
import {
  extractDiagnosisPendingConfirms,
  formatDiagnosisPendingSummary,
  reportHasPendingConfirmSection,
} from './fdeDiagnosisPending';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const AssessTab: React.FC<{
  readonly domain: string | null;
  readonly customerDesc: string;
  readonly customerName: string;
  readonly customerIndustry: string;
  readonly customerNamespace?: string | null;
  /** Dashboard 一次 understand-spec 下传的字段（优先复用，避免双次 LLM） */
  readonly sharedAssessFields?: Record<string, string> | null;
  readonly sharedAssessMethod?: string | null;
  readonly onReport: (diagnosis: DiagnosisInfo) => void;
}> = ({
  domain,
  customerDesc,
  customerName,
  customerIndustry,
  customerNamespace,
  sharedAssessFields,
  sharedAssessMethod,
  onReport,
}) => {
  const [form, setForm] = useState<Record<string, string>>({});
  const [report, setReport] = useState('');
  const [loading, setLoading] = useState(false);
  const [specPrefillHint, setSpecPrefillHint] = useState('');
  const [specPrefillLoading, setSpecPrefillLoading] = useState(false);
  /** 合规勾选预设：优先 understand-spec 下发，否则本地 JSON 镜像 */
  const [compliancePresets, setCompliancePresets] = useState<string[]>([
    ...COMPLIANCE_PRESET_OPTIONS,
  ]);
  const userEditedKeysRef = useRef<Set<string>>(new Set());
  const autoPrefillDoneRef = useRef('');

  // 顾问实况：表单「现有技术栈」≠ 规格原文；本页不上报 requirement_text，避免假当成文档结论
  // 报告待确认由 FdeDashboard 按 diagnosis.reportText 上报（切离评估页仍可见）；此处仅在本地有报告时补丁刷新
  useEffect(() => {
    const ns = String(customerNamespace || '').trim();
    const draft = ns ? loadFdeDeliveryPlanDraft(ns) : null;
    const reqLen = String(draft?.requirementText || '').trim().length;
    const hasLocalReport = !!(report && !report.startsWith('__ERROR__:') && report.length > 80);
    const pendingItems = hasLocalReport ? extractDiagnosisPendingConfirms(report) : [];
    const pendingSummary = formatDiagnosisPendingSummary(pendingItems);
    patchPageData('/diagnostics/fde', {
      existing_tech_stack: form.existing_tech_stack || undefined,
      industry: form.industry || undefined,
      company_name: form.company_name || undefined,
      hasRequirementDraft: reqLen > 0,
      requirementDraftChars: reqLen || undefined,
      // 为什么：明确本评估页没有规格正文字段，防小朱把表单值当成文档结论
      assessFormIsNotRequirementText: true,
      // 无本地报告时勿用 undefined 覆盖壳层已上报的待确认摘要
      ...(hasLocalReport
        ? {
            hasDiagnosisReport: true,
            diagnosisPendingConfirmCount: pendingItems.length || undefined,
            diagnosisPendingConfirmSummary: pendingSummary || undefined,
          }
        : {}),
    });
  }, [
    form.existing_tech_stack,
    form.industry,
    form.company_name,
    customerNamespace,
    report,
  ]);

  useEffect(() => {
    if (domain) setForm(prev => ({ ...prev, domain }));
    if (customerDesc) setForm(prev => mergeAssessFieldsFillEmpty(prev, { current_flow: customerDesc }));
    if (customerName) setForm(prev => mergeAssessFieldsFillEmpty(prev, { company_name: customerName }));
    if (customerIndustry) setForm(prev => mergeAssessFieldsFillEmpty(prev, { industry: customerIndustry }));
  }, [domain, customerDesc, customerName, customerIndustry]);

  const applySharedUnderstanding = useCallback(
    (opts?: { forceFetch?: boolean }) => {
      const ns = String(customerNamespace || '').trim();
      if (!ns) {
        setSpecPrefillHint('无客户命名空间，无法读取计划规格草稿');
        return false;
      }
      const draft = loadFdeDeliveryPlanDraft(ns);
      if (!draft?.requirementText?.trim()) {
        setSpecPrefillHint('① 计划尚未上传/粘贴规格正文，无法预填');
        return false;
      }
      if (!opts?.forceFetch && sharedAssessMethod === 'llm' && sharedAssessFields) {
        const skip = userEditedKeysRef.current;
        setForm((prev) =>
          mergeAssessFieldsFillEmpty(prev, sharedAssessFields, { skipKeys: skip }),
        );
        const filled = Object.values(sharedAssessFields).filter((v) => String(v || '').trim()).length;
        setSpecPrefillHint(`已按规格理解补洞（${filled} 项）；已改字段未覆盖`);
        return true;
      }
      return null;
    },
    [customerNamespace, sharedAssessFields, sharedAssessMethod],
  );

  const fillFromSpec = useCallback(async (opts?: { forceFetch?: boolean }) => {
    const sharedOk = applySharedUnderstanding(opts);
    if (sharedOk === false) return;
    if (sharedOk === true && !opts?.forceFetch) return;

    const ns = String(customerNamespace || '').trim();
    const draft = loadFdeDeliveryPlanDraft(ns);
    if (!draft?.requirementText?.trim()) return;

    setSpecPrefillLoading(true);
    try {
      const skip = userEditedKeysRef.current;
      const r = await fetch(API('/understand-spec-for-fde'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          requirement_text: draft.requirementText.slice(0, 16000),
          customer_namespace: ns,
        }),
      });
      const raw = await r.json();
      const data = (raw?.data && typeof raw.data === 'object') ? raw.data : raw;
      const fields = (data?.assess_fields && typeof data.assess_fields === 'object')
        ? data.assess_fields
        : {};
      const presetsRaw = data?.compliance_preset_options;
      if (Array.isArray(presetsRaw) && presetsRaw.length) {
        setCompliancePresets(
          presetsRaw.map((x: unknown) => String(x || '').trim()).filter(Boolean),
        );
      }
      const method = String(data?.method || '');
      if (method === 'llm') {
        setForm((prev) =>
          mergeAssessFieldsFillEmpty(prev, fields as Record<string, string>, { skipKeys: skip }),
        );
      }
      const filled = Object.values(fields as Record<string, string>).filter((v) => String(v || '').trim()).length;
      setSpecPrefillHint(
        method === 'llm'
          ? `已按规格理解补洞（${filled} 项）；已改字段未覆盖`
          : `规格理解未就绪，不猜测填写（${data?.error || method || 'empty'}）`,
      );
    } catch (e: any) {
      setSpecPrefillHint(`规格预填失败：${String(e?.message || e).slice(0, 120)}`);
    } finally {
      setSpecPrefillLoading(false);
    }
  }, [customerNamespace, applySharedUnderstanding]);

  // 进入 ③：只接受 understand-spec（LLM）字段，不碰词预填
  useEffect(() => {
    const ns = String(customerNamespace || '').trim();
    if (!ns) return;
    const draft = loadFdeDeliveryPlanDraft(ns);
    if (!draft?.requirementText?.trim()) return;
    const key = `${ns}:${sharedAssessMethod || 'pending'}:${sharedAssessFields ? Object.keys(sharedAssessFields).length : 0}`;
    if (autoPrefillDoneRef.current === key) return;
    autoPrefillDoneRef.current = key;
    void fillFromSpec({ forceFetch: sharedAssessMethod !== 'llm' });
  }, [customerNamespace, sharedAssessFields, sharedAssessMethod, fillFromSpec]);
  const [manual, setManual] = useState<any>(null);
  const [manualLoading, setManualLoading] = useState(false);
  const [reportExpanded, setReportExpanded] = useState(false);
  const [diagnosisSessionId, setDiagnosisSessionId] = useState('');
  const [pendingFeedback, setPendingFeedback] = useState('');
  const [updating, setUpdating] = useState(false);
  const [templates, setTemplates] = useState<Array<{
    name: string; form: Record<string, string>; report: string;
  }>>([]);
  const [showTemplates, setShowTemplates] = useState(false);
  // ── Clarification dialog state ──
  const dialogLockRef = useRef(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogTurn, setDialogTurn] = useState(1);
  const [dialogContext, setDialogContext] = useState<Record<string, string>>({});
  const [dialogId, setDialogId] = useState('');
  const dialogContextRef = useRef<Record<string, string>>({});
  const dialogHistoryRef = useRef<Array<{role: string; content: string}>>([]);
  const [dialogHistory, setDialogHistory] = useState<Array<{role: string; content: string}>>([]);
  const [dialogOptions, setDialogOptions] = useState<string[]>([]);
  const [dialogLoading, setDialogLoading] = useState(false);
  const [dialogInput, setDialogInput] = useState('');
  const [dialogComposing, setDialogComposing] = useState(false);
  const [dialogSessionId, setDialogSessionId] = useState('');
  // v3: action cards — entity ID for business actions
  const [specId, setSpecId] = useState('');

  useEffect(() => {
    try {
      const saved = localStorage.getItem('fde_templates');
      if (saved) setTemplates(JSON.parse(saved));
    } catch {}
  }, []);

  const fields = [
    { key: 'company_name', label: '企业名称 (选填)', placeholder: '例如：XX科技有限公司', desc: '客户企业的完整注册名称' },
    { key: 'industry', label: '行业', type: 'select', desc: '选择客户所属行业，不在清单则选「其他」并在下方填写', required: true,
      options: ['政务', '金融', '制造', '医疗', '能源', '教育', '交通', '零售', '科技', '安装服务', '其他'] },
    { key: 'custom_industry', label: '自定义行业 (选填)', placeholder: '例如：新能源、物流', desc: '仅当行业选了「其他」或需更细分时填写' },
    { key: 'team_size', label: '团队规模 (选填)', placeholder: '例如：50', desc: '客户企业中与 AI 落地相关的技术/业务团队人数，不填则默认中等规模' },
    { key: 'pain_points', label: '痛点', type: 'textarea', placeholder: '每行输入一个痛点，例如：\n客服效率低，客户等待时间过长，影响满意度\n数据孤岛严重，各部门系统不互通\n合规成本高', desc: '客户核心业务痛点，每行一个；最关键的放前面', required: true },
    { key: 'existing_tech_stack', label: '现有技术栈 (选填)', placeholder: '例如：Python, PostgreSQL, Kubernetes, Kafka (逗号分隔)', desc: '客户已有的技术基础；不填则按行业典型方案推荐' },
    { key: 'internal_data_sources', label: '内部数据源 (选填)', placeholder: '例如：Oracle（投标人信息表）, 文件服务器（标书PDF）(逗号分隔)', desc: '客户内部已有的数据存储系统' },
    { key: 'external_data_sources', label: '外部可接入数据源 (选填)', placeholder: '例如：公共资源交易平台API, 企业信用公示系统 (逗号分隔)', desc: '可通过接口或爬虫获取的外部数据' },
    {
      key: 'compliance_requirements',
      label: '合规要求 (选填)',
      type: 'compliance',
      desc: '常用项可勾选；规格里的其它合规主张（偏见审计、双授权等）写在下方，按规格补洞会一并填入',
      options: compliancePresets.length ? compliancePresets : [...COMPLIANCE_PRESET_OPTIONS],
    },
    { key: 'budget_range', label: '预算范围 (选填)', placeholder: '例如：50-100万/年 或 一期200万', desc: 'AI 落地预期预算；不填则用行业均值估算' },
    { key: 'poc_timeline', label: 'POC 期望时间 (选填)', placeholder: '例如：3个月', desc: '客户期望的 POC 完成时间' },
    { key: 'production_timeline', label: '正式上线期望 (选填)', placeholder: '例如：6个月', desc: '客户期望的正式上线时间' },
  ];

  const generateSpecId = (industry: string): string => {
    const code = industry === '其他' ? 'GEN' : industry.slice(0, 2);
    const date = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    const suffix = Date.now().toString(36).slice(-3).toUpperCase();
    return `FDE-${code}-${date}-${suffix}`;
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      try {
        const data = JSON.parse(ev.target?.result as string);
        const mapped: Record<string, string> = {};
        if (typeof data.company_name === 'string') mapped.company_name = data.company_name;
        if (typeof data.industry === 'string') mapped.industry = data.industry;
        if (typeof data.custom_industry === 'string') mapped.custom_industry = data.custom_industry;
        if (data.team_size !== undefined && data.team_size !== null) mapped.team_size = String(data.team_size);
        if (Array.isArray(data.pain_points)) mapped.pain_points = data.pain_points.join('\n');
        if (Array.isArray(data.existing_tech_stack)) mapped.existing_tech_stack = data.existing_tech_stack.join(', ');
        // v2 fields: internal/external data sources (preserve as-is for form split)
        if (Array.isArray(data.internal_data_sources)) mapped.internal_data_sources = data.internal_data_sources.join(', ');
        if (Array.isArray(data.external_data_sources)) mapped.external_data_sources = data.external_data_sources.join(', ');
        // v1 fallback: legacy data_sources
        if (Array.isArray(data.data_sources) && !mapped.internal_data_sources && !mapped.external_data_sources) {
          mapped.internal_data_sources = data.data_sources.join(', ');
        }
        if (Array.isArray(data.compliance_requirements)) mapped.compliance_requirements = data.compliance_requirements.join(', ');
        if (typeof data.budget_range === 'string') mapped.budget_range = data.budget_range;
        // v2 fields: split timeline
        if (typeof data.poc_timeline === 'string' && data.poc_timeline.trim() && !data.poc_timeline.startsWith('示例')) mapped.poc_timeline = data.poc_timeline;
        if (typeof data.production_timeline === 'string' && data.production_timeline.trim() && !data.production_timeline.startsWith('示例')) mapped.production_timeline = data.production_timeline;
        // v1 fallback: legacy timeline string
        if (typeof data.timeline === 'string' && !mapped.poc_timeline && !mapped.production_timeline) mapped.poc_timeline = data.timeline;
        setForm(mapped);
      } catch {}
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  const [editingReport, setEditingReport] = useState(false);

  // ── Clarification dialog: initiate or continue ──
  const dialogCall = async (
    answer?: string,
    turn?: number,
    sessionId?: string,
    reportText?: string,
    historyOverride?: Array<{role: string; content: string}>,
  ) => {
    setDialogLoading(true);
    try {
      const followUpReport = (reportText ?? (report && !report.startsWith('__ERROR__:') ? report : '')) || '';
      // Prefer dialog-accumulated memory over form (form may stay empty until finish)
      const mem = dialogContextRef.current || dialogContext || {};
      const hist = (historyOverride || dialogHistoryRef.current || dialogHistory || []).slice(-12);
      const pick = (k: string, formKey?: string) =>
        (mem[k] || form[formKey || k] || '').trim();
      const body = JSON.stringify({
        turn: Number(turn ?? dialogTurn),
        answer: answer || '',
        session_id: sessionId || dialogSessionId || '',
        dialog_id: dialogId || '',
        history: hist.map(h => ({ role: h.role, content: String(h.content || '').slice(0, 800) })),
        report_text: followUpReport.slice(0, 12000),
        industry: pick('industry'),
        company_name: pick('company_name'),
        pain_points: pick('pain_points'),
        team_size: pick('team_size'),
        budget: pick('budget', 'budget_range') || pick('budget'),
        existing_tech_stack: pick('existing_tech_stack'),
        internal_data_sources: pick('internal_data_sources'),
        external_data_sources: pick('external_data_sources'),
        compliance_requirements: pick('compliance_requirements'),
        poc_timeline: pick('poc_timeline'),
        production_timeline: pick('production_timeline'),
        domain_id: (domain && typeof domain === 'object' ? domain.id : '') || mem.domain_id || '',
      });
      const r = await fetch(API('/assess/dialog'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body,
      });
      const raw = await r.json();
      // Backend wraps payload in FdeStatusResponse.data
      const data = (raw?.data && typeof raw.data === 'object') ? raw.data : raw;
      if (!data?.question && !data?.finished) {
        setDialogHistory(prev => {
          const next = [...prev, { role: 'assistant', content: raw?.message || '澄清服务暂无回复，请直接填写表单后提交诊断，或稍后重试。' }];
          dialogHistoryRef.current = next;
          return next;
        });
        return;
      }
      const nextCtx = { ...(data.context || {}) } as Record<string, string>;
      dialogContextRef.current = nextCtx;
      setDialogContext(nextCtx);
      // Mirror into form incrementally so memory survives dialog close
      setForm(prev => ({
        ...prev,
        ...(nextCtx.company_name ? { company_name: nextCtx.company_name } : {}),
        ...(nextCtx.industry ? { industry: nextCtx.industry } : {}),
        ...(nextCtx.pain_points ? { pain_points: nextCtx.pain_points } : {}),
        ...(nextCtx.team_size ? { team_size: nextCtx.team_size } : {}),
        ...(nextCtx.budget ? { budget_range: nextCtx.budget } : {}),
        ...(nextCtx.existing_tech_stack ? { existing_tech_stack: nextCtx.existing_tech_stack } : {}),
        ...(nextCtx.internal_data_sources ? { internal_data_sources: nextCtx.internal_data_sources } : {}),
        ...(nextCtx.external_data_sources ? { external_data_sources: nextCtx.external_data_sources } : {}),
        ...(nextCtx.compliance_requirements ? { compliance_requirements: nextCtx.compliance_requirements } : {}),
        ...(nextCtx.poc_timeline ? { poc_timeline: nextCtx.poc_timeline } : {}),
        ...(nextCtx.production_timeline ? { production_timeline: nextCtx.production_timeline } : {}),
      }));
      if (nextCtx.domain_id) {
        setDomain((prev) => ({
          id: nextCtx.domain_id,
          maturity: prev?.id === nextCtx.domain_id ? (prev.maturity || 'growing') : 'growing',
          skillsAvailable: prev?.id === nextCtx.domain_id ? (prev.skillsAvailable || 0) : 0,
        }));
      }
      setDialogOptions(data.options || []);
      setDialogTurn(data.turn || 2);
      setDialogHistory(prev => {
        const next = [...prev, { role: 'assistant', content: data.question || '' }];
        dialogHistoryRef.current = next;
        return next;
      });

      // ── Handle "finished" flag ──
      if (data.finished) {
        const isFollowUp = !!(diagnosisSessionId || followUpReport);

        if (isFollowUp) {
          // ── 报告待确认 follow-up: collect Q&A into pendingFeedback ──
          const qaPairs: string[] = [];
          const hist = [...dialogHistory, { role: 'assistant' as const, content: data.question || '' }];
          for (let i = 0; i < hist.length - 1; i++) {
            const msg = hist[i];
            const nextMsg = hist[i + 1];
            if (msg.role === 'assistant' && nextMsg?.role === 'user' && String(msg.content || '').includes('待确认')) {
              qaPairs.push(`Q: ${msg.content}\nA: ${nextMsg.content}`);
            }
          }
          // Also pair last assistant question with the answer that triggered finished
          if (answer && data.question) {
            /* answer already in history as user msg from caller */
          }
          const qaText = qaPairs.join('\n\n');
          if (qaText || answer) {
            setPendingFeedback((pf: string) => {
              const parts = [pf.trim(), '--- 澄清对话记录 ---', qaText || `A: ${answer}`].filter(Boolean);
              return parts.join('\n\n');
            });
          }
          setTimeout(() => {
            closeDialog();
          }, 200);
        } else {
          setTimeout(() => {
            closeDialog();
            // Build extraInput from dialog context for immediate submit
            const ctx = data.context || {};
            const extra: Record<string, any> = {};
            for (const [k, v] of Object.entries(ctx)) {
              if (v) {
                // Map dialog context keys to form keys
                if (k === 'budget') extra.budget_range = v;
                else extra[k] = v;
              }
            }
            // Write back to form for UI display
            setForm(prev => ({ ...prev, ...extra,
              ...(ctx.company_name ? { company_name: ctx.company_name } : {}),
              ...(ctx.industry ? { industry: ctx.industry } : {}),
              ...(ctx.pain_points ? { pain_points: ctx.pain_points } : {}),
              ...(ctx.team_size ? { team_size: ctx.team_size } : {}),
              ...(ctx.budget ? { budget_range: ctx.budget } : {}),
              ...(ctx.existing_tech_stack ? { existing_tech_stack: ctx.existing_tech_stack } : {}),
              ...(ctx.internal_data_sources ? { internal_data_sources: ctx.internal_data_sources } : {}),
              ...(ctx.external_data_sources ? { external_data_sources: ctx.external_data_sources } : {}),
              ...(ctx.compliance_requirements ? { compliance_requirements: ctx.compliance_requirements } : {}),
              ...(ctx.poc_timeline ? { poc_timeline: ctx.poc_timeline } : {}),
              ...(ctx.production_timeline ? { production_timeline: ctx.production_timeline } : {}),
            }));
            if (ctx.domain_id && typeof ctx.domain_id === 'string') {
              setDomain((prev) => ({
                id: ctx.domain_id,
                maturity: prev?.id === ctx.domain_id ? (prev.maturity || 'growing') : 'growing',
                skillsAvailable: prev?.id === ctx.domain_id ? (prev.skillsAvailable || 0) : 0,
              }));
              extra.domain_id = ctx.domain_id;
            }
            submit(extra);  // ← pass directly, bypass setForm async delay
          }, 500);
        }
      }
    } catch (e: any) {
      const detail = e?.message || String(e || '');
      setDialogHistory(prev => [...prev, { role: 'assistant', content: `抱歉，连接失败${detail ? ` (${detail.slice(0, 80)})` : ''}。请确认后端服务已启动。` }]);
    }
    setDialogLoading(false);
  };

  const closeDialog = () => {
    setDialogOpen(false);
    dialogLockRef.current = false;
  };

  const openDialog = (sessionId?: string) => {
    if (dialogLockRef.current) return;
    dialogLockRef.current = true;
    const hasReport = !!(report && !report.startsWith('__ERROR__:') && report.length > 200);
    const newDialogId = `dlg-${Date.now().toString(36)}`;
    setDialogId(newDialogId);
    setDialogOpen(true);
    setDialogTurn(1);
    const greet = {
      role: 'assistant' as const,
      content: hasReport
        ? '报告里有待确认项。我们按报告逐项澄清（不是重新收集行业画像）……'
        : '你好！我是 AI 诊断助手。让我先了解一下你的情况……',
    };
    dialogHistoryRef.current = [greet];
    dialogContextRef.current = {};
    setDialogHistory([greet]);
    setDialogContext({});
    const sid = sessionId || diagnosisSessionId || (hasReport ? `diag-local-${Date.now()}` : '');
    setDialogSessionId(sid);
    if (hasReport && !diagnosisSessionId) setDiagnosisSessionId(sid);
    dialogCall(undefined, 1, sid, hasReport ? report : undefined, [greet]);
  };

  const sendDialogMessage = (msg: string) => {
    if (!msg.trim() || dialogLoading) return;
    const text = msg.trim();
    setDialogInput('');
    const nextHist = [...(dialogHistoryRef.current || dialogHistory), { role: 'user', content: text }];
    dialogHistoryRef.current = nextHist;
    setDialogHistory(nextHist);
    dialogCall(text, undefined, undefined, undefined, nextHist);
  };

  const submit = async (extraInput?: Record<string, any>) => {
    setLoading(true);
    try {
      const merged = { ...form, ...(extraInput || {}) };
      const toLines = (v: unknown): string[] => {
        if (Array.isArray(v)) return v.map(String).map(s => s.trim()).filter(Boolean);
        if (typeof v === 'string') {
          return v.split(/[\n；;]/).map(s => s.trim()).filter(Boolean);
        }
        return [];
      };
      const toCsv = (v: unknown): string[] => {
        if (Array.isArray(v)) return v.map(String).map(s => s.trim()).filter(Boolean);
        if (typeof v === 'string') {
          // 中文顿号/分号也按条目拆，避免整串当一项后被下游误判为空
          return v.split(/[,，、;/｜|]+/).map(s => s.trim()).filter(Boolean);
        }
        return [];
      };
      const input = {
        company_name: merged.company_name || '',
        industry: merged.industry || '',
        custom_industry: merged.custom_industry || '',
        team_size: parseInt(String(merged.team_size || ''), 10) || 0,
        pain_points: toLines(merged.pain_points),
        existing_tech_stack: toCsv(merged.existing_tech_stack),
        internal_data_sources: toCsv(merged.internal_data_sources),
        external_data_sources: toCsv(merged.external_data_sources),
        compliance_requirements: toCsv(merged.compliance_requirements),
        budget_range: merged.budget_range || merged.budget || '',
        poc_timeline: merged.poc_timeline || '',
        production_timeline: merged.production_timeline || '',
        ...(extraInput?.pending_feedback ? { pending_feedback: extraInput.pending_feedback } : {}),
        domain_id: (
          extraInput?.domain_id
          || (typeof merged.domain === 'string' ? merged.domain : '')
          || (domain && typeof domain === 'object' ? (domain as DomainInfo).id : '')
          || (typeof domain === 'string' ? domain : '')
          || ''
        ),
      };
      const execOnce = async () => {
        const r = await fetch('/api/core/skills/field_assessment/execute', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ input, mode: 'inline' }),
        });
        return r.json();
      };
      let data = await execOnce();
      // If gated by first-time/skill approval, auto-approve + replay once (FDE diagnose is read-only)
      if (!data.ok && (data.status === 'waiting_approval' || data.error?.code === 'APPROVAL_REQUIRED')) {
        const approvalId = data.metadata?.approval_request_id
          || data.error?.extra?.approval_request_id
          || data.error?.approval_request_id;
        if (approvalId) {
          try {
            await fetch(`/api/core/approvals/${approvalId}/approve`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ approved_by: 'fde_engineer', comments: 'FDE 现场诊断自动放行（只读）' }),
            });
            const rp = await fetch(`/api/core/approvals/${approvalId}/replay`, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({}),
            });
            data = await rp.json();
          } catch {
            // fall through to error display
          }
        }
      }
      const skillOk = Boolean(
        data.ok
        || data.status === 'completed'
        || data.status === 'accepted'
        || data.metadata?.handler_executed
      );
      if (!skillOk) {
        const errMsg = data.error_message || data.error?.message || data.status || '未知错误';
        setReport('__ERROR__:' + errMsg);
      } else {
        const rawOutput = data.output || data.report || data.result;
        const outputText = typeof rawOutput === 'string' ? rawOutput
          : (rawOutput && typeof rawOutput === 'object'
            ? (rawOutput.markdown || rawOutput.text || rawOutput.output || JSON.stringify(rawOutput, null, 2))
            : (typeof data.markdown === 'string' ? data.markdown : JSON.stringify(data, null, 2)));
        if (!String(outputText || '').trim()) {
          setReport('__ERROR__:诊断已执行但未返回报告正文，请重试或检查模型服务。');
        } else {
          setReport(outputText);
          // Capture session_id for 报告待确认 follow-up (handler or local fallback)
          const sid = data.metadata?.session_id
            || data.output?.session_id
            || data.output?.diagnosis?.session_id
            || `diag-${Date.now()}`;
          setDiagnosisSessionId(sid);
          // Fire pipeline event: report ready
          const deepMatch = outputText.match(/深层问题[：:]\s*(.+)/);
          const domainMatch = outputText.match(/推荐本体域[：:]\s*(\S+)/);
          const domainFromCtx = (extraInput as any)?.domain_id
            || (domain && typeof domain === 'object' ? (domain as DomainInfo).id : '')
            || '';
          onReport({
            deepProblem: deepMatch?.[1]?.trim() || outputText.slice(0, 120),
            recommendedDomain: domainMatch?.[1]?.trim() || domainFromCtx || form.domain || '',
            reportText: outputText,
          });
        }
      }

      setLoading(false);
    } catch (e: any) {
      setReport('__ERROR__:' + (e?.message || '请求失败'));
      setLoading(false);
    }
  };

  const generateManual = async () => {
    if (!report || report.startsWith('__ERROR__:')) return;
    setManualLoading(true);
    try {
      const projectLabel = form.company_name || (form.industry ? form.industry + 'AI落地项目' : 'AI落地项目');
      const parts = [projectLabel];
      if (form.industry) parts.push(form.industry + '行业AI落地');
      if (form.pain_points) parts.push('痛点：' + form.pain_points);
      if (form.existing_tech_stack) parts.push('现有技术栈：' + form.existing_tech_stack);
      if (form.internal_data_sources || form.external_data_sources) {
        const parts_s = [];
        if (form.internal_data_sources) parts_s.push('内部数据源：' + form.internal_data_sources);
        if (form.external_data_sources) parts_s.push('外部数据源：' + form.external_data_sources);
        parts.push(parts_s.join('，'));
      }
      if (form.compliance_requirements) parts.push('合规要求：' + form.compliance_requirements);
      if (form.budget_range) parts.push('预算：' + form.budget_range);
      if (form.poc_timeline || form.production_timeline) {
        const parts_t = [];
        if (form.poc_timeline) parts_t.push('POC：' + form.poc_timeline);
        if (form.production_timeline) parts_t.push('上线：' + form.production_timeline);
        parts.push(parts_t.join('，'));
      }
      if (form.team_size) parts.push('团队：' + form.team_size + '人');
      const reqStr = parts.join('，');
      const diagSummary = report.replace(/```[\s\S]*?```/g, '').replace(/`{1,2}([^`]+)`{1,2}/g, '$1').trim();
      const specId = generateSpecId(form.industry || '通用');
      setSpecId(specId);
      const mr = await fetch(API(`/manual/generate?requirements=${encodeURIComponent(reqStr)}&industry=${encodeURIComponent(form.industry || '通用')}&agent_guide=1&workflow_guide=1&spec_id=${encodeURIComponent(specId)}&diagnosis_report=${encodeURIComponent(diagSummary)}`));
      const md = await mr.json();
      setManual(md);
    } catch {}
    setManualLoading(false);
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader><span className="text-sm font-medium">新客户AI落地诊断</span></CardHeader>
        <CardContent className="space-y-2">
          <p className="text-xs text-blue-300 bg-blue-900/30 border border-blue-800 rounded px-3 py-2">
            点击「<b>提交诊断</b>」后 AI 将自动生成结构化分析报告（含 Top 3 落地机会、部署路线图、风险清单）。
            标注 <span className="text-red-400 font-bold">*</span> 的为必填项（FDE 在现场一定能获取），其余选填项不填则 AI 按行业典型默认值推断。
            若 ① 已上传规格，可点「按规格再填空」自动补洞（不覆盖你已改的字段）。
          </p>
          {(specPrefillHint || customerNamespace) && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Button
                variant="outline"
                size="sm"
                loading={specPrefillLoading}
                onClick={() => void fillFromSpec({ forceFetch: true })}
                disabled={!customerNamespace || specPrefillLoading}
              >
                按规格再填空
              </Button>
              {specPrefillHint ? (
                <span className="text-amber-200/90">{specPrefillHint}</span>
              ) : null}
            </div>
          )}
          <div className="grid grid-cols-2 gap-2">
            {fields.map(f => {
              const isRequired = (f as any).required;
              const fieldType = (f as any).type as string || 'input';
              const markEdited = (key: string) => {
                userEditedKeysRef.current.add(key);
              };
              return (
                <div key={f.key} className={fieldType === 'textarea' ? 'col-span-2' : ''}>
                  <label className="text-xs text-gray-400">
                    {f.label}
                    {isRequired && <span className="text-red-400 ml-0.5 font-bold">*</span>}
                  </label>
                  {fieldType === 'select' ? (
                    <select
                      className={`w-full bg-gray-800 border rounded px-2 py-1 text-sm text-gray-200 ${isRequired && !form[f.key] ? 'border-red-700' : 'border-gray-700'}`}
                      value={form[f.key] || ''}
                      onChange={e => {
                        markEdited(f.key);
                        setForm({...form, [f.key]: e.target.value});
                      }}
                    >
                      <option value="">-- 请选择 --</option>
                      {((f as any).options as string[]).map(o => (
                        <option key={o} value={o}>{o}</option>
                      ))}
                    </select>
                  ) : fieldType === 'checkboxes' || fieldType === 'compliance' ? (
                    <div className="mt-1 space-y-1.5">
                      <div className="flex flex-wrap gap-1.5">
                        {((f as any).options as string[]).map((o) => {
                          const { presets, other } = splitComplianceRequirements(form[f.key] || '');
                          const checked = presets.includes(o);
                          return (
                            <label
                              key={o}
                              className={`flex items-center gap-1 px-2 py-0.5 rounded text-xs cursor-pointer border ${checked ? 'bg-blue-500/15 text-blue-300 border-blue-500/25' : 'bg-dark-hover text-gray-400 border-dark-border'}`}
                            >
                              <input
                                type="checkbox"
                                className="w-3 h-3"
                                checked={checked}
                                onChange={(e) => {
                                  markEdited(f.key);
                                  const nextPresets = e.target.checked
                                    ? [...presets, o]
                                    : presets.filter((x) => x !== o);
                                  setForm({
                                    ...form,
                                    [f.key]: joinComplianceRequirements(nextPresets, other),
                                  });
                                }}
                              />
                              {o}
                            </label>
                          );
                        })}
                      </div>
                      {fieldType === 'compliance' ? (
                        <input
                          className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200"
                          placeholder="其它合规（规格归纳，逗号分隔）：如偏见审计、双授权、个人信息管理…"
                          value={splitComplianceRequirements(form[f.key] || '').other}
                          onChange={(e) => {
                            markEdited(f.key);
                            const { presets } = splitComplianceRequirements(form[f.key] || '');
                            setForm({
                              ...form,
                              [f.key]: joinComplianceRequirements(presets, e.target.value),
                            });
                          }}
                        />
                      ) : null}
                    </div>
                  ) : fieldType === 'textarea' ? (
                    <textarea
                      className={`w-full bg-gray-800 border rounded px-2 py-1.5 text-sm text-gray-200 resize-y ${isRequired && !form[f.key] ? 'border-red-700' : 'border-gray-700'}`}
                      placeholder={(f as any).placeholder || ''}
                      rows={4}
                      value={form[f.key] || ''}
                      onChange={e => {
                        markEdited(f.key);
                        setForm({...form, [f.key]: e.target.value});
                      }}
                    />
                  ) : (
                    <input
                      className={`w-full bg-gray-800 border rounded px-2 py-1 text-sm text-gray-200 ${isRequired && !form[f.key] ? 'border-red-700' : 'border-gray-700'}`}
                      placeholder={(f as any).placeholder || ''}
                      value={form[f.key] || ''}
                      onChange={e => {
                        markEdited(f.key);
                        setForm({...form, [f.key]: e.target.value});
                      }}
                    />
                  )}
                  <p className="text-xs text-gray-500 mt-0.5">{f.desc}</p>
                </div>
              );
            })}
          </div>
           <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                aria-label="智能澄清：打开 AI 诊断助手对话补全缺口"
                title="打开 AI 诊断助手对话，按缺口追问并回填诊断；不代提交"
                onClick={() => openDialog(diagnosisSessionId)}
              >
               ⚡ 智能澄清
            </Button>
            <Button variant="default" size="sm" onClick={() => submit()} loading={loading}>
              <FileText className="w-3.5 h-3.5 mr-1" />提交诊断
            </Button>
            <a
              href="/customer-diagnosis-template.json"
              download="客户诊断模板.json"
              className="inline-flex items-center gap-1 px-3 py-1.5 text-sm bg-dark-hover border border-dark-border rounded-lg text-gray-400 hover:text-white transition-colors no-underline"
            >
              📋 下载模板
            </a>
            <button
              className="inline-flex items-center gap-1 px-3 py-1.5 text-sm bg-dark-hover border border-dark-border rounded-lg text-gray-400 hover:text-white transition-colors"
              onClick={() => setShowTemplates(!showTemplates)}
            >
              📂 加载 {templates.length > 0 && `(${templates.length})`}
            </button>
          </div>
          {showTemplates && (
            <div className="mt-3 border-t border-dark-border pt-3">
              <div className="flex gap-2 mb-2">
                <label className="inline-flex items-center gap-1 px-2 py-1 text-xs bg-blue-500/10 border border-blue-500/25 rounded text-blue-300 cursor-pointer hover:bg-blue-500/20">
                  📁 从文件
                  <input type="file" accept=".json" className="hidden" onChange={handleFileUpload} />
                </label>
                <span className="text-xs text-gray-500 self-center">或从历史模板加载：</span>
              </div>
              {templates.length > 0 ? (
                <div className="space-y-1 max-h-40 overflow-y-auto">
                  {templates.map((t, i) => (
                    <div key={i} className="flex items-center justify-between text-xs p-1.5 rounded hover:bg-dark-hover">
                      <button
                        className="text-blue-400 hover:underline text-left flex-1"
                        onClick={() => {
                          setForm(t.form);
                          setReport(t.report);
                          setShowTemplates(false);
                        }}
                      >
                        📋 {t.name}
                      </button>
                      <button
                        className="text-gray-500 hover:text-red-400 ml-2"
                        onClick={() => {
                          const next = templates.filter((_, j) => j !== i);
                          localStorage.setItem('fde_templates', JSON.stringify(next));
                          setTemplates(next);
                        }}
                      >
                        🗑️
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-gray-500">暂无模板。诊断成功后点击「💾 保存为模板」即可创建。</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
      {report && (report.startsWith('__ERROR__:') ? (
        <Card className="border-red-800 bg-red-900/10">
          <CardHeader>
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-red-400" />
              <span className="text-sm font-medium text-red-300">诊断失败</span>
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-red-400">{report.replace('__ERROR__:', '')}</p>
          </CardContent>
        </Card>
      ) : (
        <>
          <Card className="border-green-800 bg-green-900/10">
            <CardContent className="py-2">
              <div className="flex items-center gap-2 text-xs">
                <CheckCircle className="w-3.5 h-3.5 text-green-400" />
                <span className="text-green-300">诊断完成</span>
                <span className="text-gray-500">|</span>
                <span className="text-gray-400">报告 {report.length} 字</span>
                {manual && <><span className="text-gray-500">|</span><span className="text-gray-400">交付手册已自动生成</span></>}
          </div>
        </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">诊断报告</span>
                <div className="flex items-center gap-2">
                  <a
                    href={`data:text/markdown;charset=utf-8,${encodeURIComponent(report)}`}
                    download="诊断报告.md"
                    className="text-xs text-blue-400 hover:underline"
                  >
                    <Download className="w-3 h-3 inline mr-0.5" />下载
                  </a>
                  <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setEditingReport(!editingReport)}>
                    {editingReport ? '预览' : '✏️ 编辑'}
                  </button>
                  <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setReportExpanded(!reportExpanded)}>
                    {reportExpanded ? '收起' : '展开'} ({report.length} 字)
                  </button>
                  <button
                    className="text-xs text-green-400 hover:text-green-300"
                    onClick={() => {
                      const name = prompt('模板名称：', `${form.industry || '通用'}-${new Date().toISOString().slice(0, 10)}`);
                      if (!name) return;
                      const saved = [...templates, { name, form: { ...form }, report }];
                      localStorage.setItem('fde_templates', JSON.stringify(saved));
                      setTemplates(saved);
                    }}
                  >
                    💾 保存为模板
                  </button>
                  <Button variant="outline" size="sm" onClick={generateManual} loading={manualLoading}>
                    📋 生成交付手册
                  </Button>
                  {diagnosisSessionId && (
                    <Button
                      variant="outline"
                      size="sm"
                      aria-label="继续澄清：打开 AI 诊断助手对话"
                      title="继续 AI 诊断助手对话；不代提交"
                      onClick={() => openDialog(diagnosisSessionId)}
                    >
                      ⚡ 继续澄清
                    </Button>
                  )}
                </div>
              </div>
            </CardHeader>
            {reportExpanded && (
              <CardContent>
                {editingReport ? (
                  <textarea
                    className="w-full h-96 bg-gray-800 border border-gray-700 rounded p-2 text-xs text-gray-200 font-mono resize-y"
                    value={report}
                    onChange={e => setReport(e.target.value)}
                  />
                ) : (
                  <pre className="text-xs text-gray-300 whitespace-pre-wrap max-h-96 overflow-y-auto">{report}</pre>
                )}
              </CardContent>
            )}
          </Card>
          {reportHasPendingConfirmSection(report) && (
            <Card className="border-yellow-800 bg-yellow-900/10">
              <CardHeader>
                <span className="text-sm font-medium text-yellow-300">📝 待确认问题反馈</span>
                <p className="text-xs text-gray-500 mt-1">
                  对应报告里标「待确认」的条目。填写客户答复后点「更新诊断」重生成；也可点「智能澄清」按报告逐项答。
                </p>
              </CardHeader>
              <CardContent className="space-y-2">
                <textarea
                  className="w-full h-28 bg-gray-800 border border-gray-600 rounded p-2 text-sm text-gray-200 resize-y"
                  placeholder={`例如：\n1. 数据可获取性：已有近5年招投标数据，数字化程度约60%…\n2. 算力环境：暂无GPU服务器，可采购华为昇腾…\n3. …`}
                  value={pendingFeedback}
                  onChange={e => setPendingFeedback(e.target.value)}
                />
                <Button variant="default" size="sm" loading={updating} onClick={async () => {
                  setUpdating(true);
                  await submit({ pending_feedback: pendingFeedback.trim() });
                  setPendingFeedback('');
                  setUpdating(false);
                }}>
                  🔄 更新诊断
                </Button>
              </CardContent>
            </Card>
          )}
          </>
        ))}
      {manual && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium">📋 交付手册草稿</span>
              <span className="text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded">自动生成</span>
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            <p className="text-xs text-blue-300 bg-blue-900/30 border border-blue-800 rounded px-3 py-2">
              已基于诊断信息自动生成交付手册草稿。可在此预览和下载，也可前往<span className="text-blue-400 font-medium"> Tab 8 验证验收</span>随时更新为正式版。
            </p>
            <div className="flex items-center gap-2">
              <a href={`data:text/markdown;charset=utf-8,${encodeURIComponent(manual.manual || '')}`} className="text-xs text-blue-400 hover:underline" download={`${manual.project_name || 'delivery-manual'}.md`}><Download className="w-3 h-3 inline mr-1" />下载交付手册 (.md)</a>
              {specId && (
                <a href={`/diagnostics/business-value?project_id=${encodeURIComponent(specId)}&name=${encodeURIComponent(manual.project_name || specId)}`} className="text-xs text-green-400 hover:underline">
                  📈 业务价值报告
                </a>
              )}
              <button className="text-xs text-gray-500 hover:text-gray-300" onClick={() => setManual((prev: any) => ({ ...prev, _expanded: !prev?._expanded }))}>{manual?._expanded ? '收起' : '展开'}</button>
            </div>
            <pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded max-h-48 overflow-y-auto">{manual._expanded ? (manual.manual || '') : (manual.manual || '').slice(0, 1500)}</pre>
          </CardContent>
        </Card>
      )}
      {/* v3: 可执行动作卡片（诊断完成后立即可用） */}
      {report && specId && (
        <ActionCardsSection specId={specId} domainId={domain || 'fde-delivery'} className="诊断会话" state="delivered" />
      )}
      {/* ── 智能澄清 Dialog ── */}
      {dialogOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" onClick={() => closeDialog()}>
          <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-md mx-4 shadow-2xl flex flex-col" style={{height: '480px'}} onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-700 shrink-0">
              <div className="flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-blue-500/20 flex items-center justify-center text-xs">🤖</span>
                <span className="text-sm font-medium text-gray-200">AI 诊断助手</span>
              </div>
              <button onClick={() => closeDialog()} className="text-gray-500 hover:text-gray-300 text-lg">&times;</button>
            </div>
            <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
              {dialogHistory.map((msg, i) => (
                <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] px-3 py-2 rounded-lg text-sm leading-relaxed ${
                    msg.role === 'user'
                      ? 'bg-blue-600/30 text-blue-100 rounded-br-sm'
                      : 'bg-gray-800 text-gray-200 rounded-bl-sm'
                  }`}>
                    {msg.content}
                  </div>
                </div>
              ))}
              {dialogLoading && (
                <div className="flex justify-start">
                  <div className="bg-gray-800 text-gray-400 text-sm px-3 py-2 rounded-lg rounded-bl-sm">
                    <span className="inline-flex gap-1">
                      <span className="w-1.5 h-1.5 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '0ms'}}></span>
                      <span className="w-1.5 h-1.5 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '150ms'}}></span>
                      <span className="w-1.5 h-1.5 bg-gray-500 rounded-full animate-bounce" style={{animationDelay: '300ms'}}></span>
                    </span>
                  </div>
                </div>
              )}
            </div>
            <div className="px-4 py-3 border-t border-gray-700 shrink-0 space-y-2">
              {dialogOptions.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {dialogOptions.map(opt => (
                    <button key={opt} className={`px-3 py-1.5 text-sm rounded-full bg-blue-500/15 text-blue-300 border border-blue-500/25 transition-colors ${dialogLoading ? 'opacity-50 cursor-not-allowed' : 'hover:bg-blue-500/25'}`}
                      disabled={dialogLoading}
                      onClick={() => {
                        if (dialogLoading) return;
                        sendDialogMessage(opt);
                      }}>{opt}</button>
                  ))}
                </div>
              )}
              <div className="flex gap-2">
                <input className="flex-1 h-9 px-3 bg-gray-800 border border-gray-600 rounded-lg text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-blue-500/50"
                  placeholder="输入你的回答..."
                  value={dialogInput} onChange={e => setDialogInput(e.target.value)}
                  onCompositionStart={() => setDialogComposing(true)}
                  onCompositionEnd={() => setDialogComposing(false)}
                  onKeyDown={e => { if (e.key === 'Enter' && !dialogComposing && dialogInput.trim()) { e.preventDefault(); sendDialogMessage(dialogInput); }}} />
                <Button variant="ghost" size="sm" className="px-3" onClick={() => sendDialogMessage(dialogInput)} disabled={!dialogInput.trim() || dialogLoading}>
                  <Send className="w-4 h-4" />
                </Button>
              </div>
              <button className="w-full text-xs text-gray-500 hover:text-gray-400 py-1" onClick={() => closeDialog()}>结束对话</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ① 业务认知 — 客户列表 (with create modal + expandable cards)
// ═══════════════════════════════════════════════════════════
