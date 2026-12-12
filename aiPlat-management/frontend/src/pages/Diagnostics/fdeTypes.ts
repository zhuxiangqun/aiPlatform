/**
 * FDE 工作台共享类型与域推断（从 FdeDashboard 拆出）。
 */
export interface CustomerInfo {
  name: string;
  namespace: string;
  industry?: string;
  description?: string;
  deployment_mode?: string;
  primary_domain?: string;
  domain_id?: string;
}
export interface DomainInfo {
  id: string;
  maturity: string;
  skillsAvailable: number;
  // v2.7: computed maturity from domain_maturity.py
  maturityScore?: number;
  maturityDimensions?: Record<string, any>;
  gapCostHours?: number;
  scenarios?: any[];
  industryMatchScore?: number;
  ruleVersions?: number;
}
export interface DiagnosisInfo {
  deepProblem: string;
  recommendedDomain: string;
  reportText: string;
  reasoningTrace?: any[];  // v2.8: reasoning trace from ontology_agent
}
export interface CanaryResult {
  passed: boolean;
  qualityScore: number;
}

// ── 行业 → 域推荐映射（共享常量，CapabilityBoundary 也使用）──
export const INDUSTRY_DOMAIN_MAP: Record<string, string[]> = {
  'manufacturing': ['supply-chain', 'ship-design', 'it-ops'],
  'finance': ['finance', 'procurement-mvo'],
  'retail': ['supply-chain', 'procurement-mvo'],
  'installation': ['lock-service', 'it-ops'],
  '安装服务': ['lock-service', 'it-ops'],
  // 无规格时的次级提示；禁止把平台占位域当作交付默认
  'general': [],
};

/** 平台/系统占位域：规格选域不得静默绑定 */
export const FDE_PLATFORM_PLACEHOLDER_DOMAINS = new Set([
  'ai-knowledge',
  'default',
  'fde-delivery',
  'ai-solution',
  'aiplat-system',
  'enterprise-terms',
  'knowledge-atom',
]);

/** 规格理解 API 返回的域裁决（② 高亮 / 预选） */
export type SpecDomainRecommendation = {
  decision: 'bind_existing' | 'create_new' | string;
  domain_id: string;
  confidence: number;
  reason: string;
  create_meta?: { id?: string; name?: string; description?: string };
  runner_up?: unknown;
};

/** 域 id → 中文短名（客户列表旁注等） */
export const DOMAIN_LABELS: Record<string, string> = {
  'lock-service': '智能锁安装维保',
  'it-ops': 'IT运维',
  'supply-chain': '供应链',
  'service-domain': '售后服务',
  'procurement-mvo': '采购管理',
  'ai-knowledge': 'AI知识',
  'fde-delivery': 'FDE交付',
};

/** 客户 → 建议业务域（Profile 无 domain 字段时的可见推断，供画面展示） */
export function resolveCustomerOntologies(c: {
  name?: string;
  description?: string;
  industry?: string;
  primary_domain?: string;
  domain_id?: string;
}): { primary: string; candidates: string[]; reason: string } {
  const explicit = (c.primary_domain || c.domain_id || '').trim();
  if (explicit) {
    return { primary: explicit, candidates: [explicit], reason: '客户 Profile 已指定' };
  }
  const blob = `${c.name || ''} ${c.description || ''} ${c.industry || ''}`;
  if (/锁安|智能锁|安装维保|lock[\s-]?service/i.test(blob)) {
    return {
      primary: 'lock-service',
      candidates: ['lock-service', 'service-domain'],
      reason: '按客户名/业务描述推断（安装维保）',
    };
  }
  const ind = (c.industry || '').trim();
  const fromMap = INDUSTRY_DOMAIN_MAP[ind] || INDUSTRY_DOMAIN_MAP[ind.toLowerCase()] || [];
  if (fromMap.length) {
    return { primary: fromMap[0], candidates: fromMap, reason: `按行业「${ind}」推荐` };
  }
  // 为什么：勿写「未绑定」——易与②会话已选域混淆（档案建议≠会话选域）
  return {
    primary: '',
    candidates: [],
    reason: '客户档案未指定建议业务域（与②已选业务域独立）',
  };
}

export function domainDisplayName(id: string): string {
  if (!id) return '—';
  return DOMAIN_LABELS[id] ? `${DOMAIN_LABELS[id]}（${id}）` : id;
}

/** 成熟度/场景推荐列表：去掉平台占位域，避免「推荐」把 ai-knowledge 顶到第一 */
export function filterBusinessDomainRecs<T extends { domain_id?: string }>(
  recs: readonly T[] | null | undefined,
): T[] {
  if (!recs?.length) return [];
  return recs.filter((r) => {
    const id = String(r.domain_id || '').trim();
    return Boolean(id) && !FDE_PLATFORM_PLACEHOLDER_DOMAINS.has(id);
  });
}
