/**
 * 交付计划类型 / Gate0 证据 / 阶段 howto（从 FdeDeliveryPlanTab 拆出，降体积）。
 */

/** 浏览器可直接按文本读取的需求文件后缀（不落服务端原文）。 */
export const TEXT_REQ_EXTS = new Set([
  '.md', '.markdown', '.txt', '.text', '.rst', '.csv', '.tsv',
  '.json', '.yaml', '.yml', '.html', '.htm', '.xml', '.log',
]);
export const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;

export type InputMode = 'paste' | 'upload';

/** 阶段怎么做（骨架/LLM 的 ops 常过短；画面用此补说明）。 */
export const PHASE_HOWTO: Record<string, string> = {
  gate0:
    '进场前人工决策：勾选只在①客户工作区。阶段清单在左侧；诚实锁在「交付计划」页编辑。未锁死勿承诺生产验收。主练翻译：症状→可验收口径。三道缺口接力，断一环前面白干。',
  fde1: '①：新建或「切换至此」当前客户；自动步 auto:customer 在选中后变 ✓。主练翻译（客户与痛点书面化）。',
  domain_new:
    '仅「新建域交付」需要：先建域，再用本浏览器里的交付计划规格草稿「从文档生成」灌入；标准交付整段 skipped。服务端不落规格原文。主练接线：判断→域/本体输入。',
  fde2: '②：在「选业务域」点选本客户的业务域；auto:domain 选中后变 ✓。域名≠客户名。主练接线。',
  fde3: '③：跑问题重构/诊断并人工审核；auto:diagnosis。主练翻译：表层需求→深层问题与方案。',
  factory:
    '与③④可并行：打开应用工厂建/推进项目，接线最小可演示路径。本步需手勾；不会代点部署/审批。FDE④验证价值仍要回到工作台做 POC。主练交付。',
  fde4: '④：POC 与黄金路径演示；auto:pocProfile 等。主练交付。',
  fde5: '⑤：按部署模式打包，记录版本；auto:deployVersion。主练交付。',
  fde6: '⑥：灰度/质量门通过才进签收；auto:canaryResult。主练交付。',
  fde7: '⑦：对照签收清单完成客户签收；auto:adopted。≠ /org/pilot。主练交付。',
  fde8: '⑧：按客户 namespace 看运营指标与护航；多为手勾。发现问题走「回流」回③或改计划，不口头跳步。主练交付（采用信号）。三道缺口接力，断一环前面白干。',
};

export function fileExt(name: string): string {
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

export type PlanStep = {
  id: string;
  title: string;
  ops?: string[];
  auto_check?: string | null;
  /** 过关证据一句话（骨架固定；LLM 不得改删） */
  pass_when?: string;
  manual_done?: boolean;
  status?: string;
};

export type PlanPhase = {
  id: string;
  title: string;
  fde_tab?: string;
  steps?: PlanStep[];
};

export type DeliveryPlan = {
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

export function unwrapPlan(payload: any): DeliveryPlan | null {
  const d = payload?.data ?? payload;
  if (!d || d.plan === null) return null;
  if (d.phases || d.plan_id) return d as DeliveryPlan;
  if (d.plan && (d.plan.phases || d.plan.plan_id)) return d.plan as DeliveryPlan;
  return null;
}

export type CustomerGateSnapshot = {
  deployment_mode?: string;
  description?: string;
  industry?: string;
};

/** Gate0 旁展示：Profile 已填 + 诚实锁相关摘录，便于勾选或去改。 */
export const GATE0_EVIDENCE_KEYS: Record<string, { profile?: keyof CustomerGateSnapshot; lockHints: string[] }> = {
  'gate0.deploy_mode': { profile: 'deployment_mode', lockHints: ['部署', 'online', 'hybrid', 'airgap', '离线'] },
  'gate0.latency': { lockHints: ['延迟', 'P95', '并发', '性能', '2s', '5s', '响应'] },
  'gate0.compliance': { lockHints: ['授权', '合规', '留存', '录像', '脱敏'] },
  'gate0.scope': { lockHints: ['随到随面', 'walkin', '一期', 'In', 'Out', '范围', '不可宣称', '待确认'] },
};

export function gate0EvidenceLines(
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
      ? '以上摘自交付计划诚实锁（Profile 无此独立字段）。核对无误后去①勾选；不对可在交付计划页编辑诚实锁。'
      : 'Profile 无此字段；诚实锁也未匹配到相关句 → 先在交付计划页补诚实锁，再到①勾选。';
  return { filled, missingHint };
}

