/**
 * 动作卡安全链状态映射：建议 → 权限 → 审批 → 执行 → 审计。
 * 只消费 /actions/execute 回执字段，不新造权限引擎。
 */

export type ActionSafetyStage =
  | 'suggested'
  | 'permission'
  | 'approval'
  | 'executed'
  | 'audit';

export type ActionSafetyStrip = {
  /** 当前高亮阶段 */
  active: ActionSafetyStage;
  /** 常驻短句（与 toast 并存） */
  label: string;
  /** 是否为拦截/待批等非成功态 */
  tone: 'idle' | 'warn' | 'ok' | 'blocked';
};

const STAGES: ActionSafetyStage[] = [
  'suggested',
  'permission',
  'approval',
  'executed',
  'audit',
];

export function actionSafetyStageLabels(): Record<ActionSafetyStage, string> {
  return {
    suggested: '建议',
    permission: '权限',
    approval: '审批',
    executed: '执行',
    audit: '审计',
  };
}

export function actionSafetyStages(): ActionSafetyStage[] {
  return STAGES.slice();
}

/**
 * 将 execute 回执映射为状态条。
 *
 * Args:
 *   receipt: /actions/execute JSON（含 status / constraint_type / audit_id 等）
 *   hasActions: 当前是否有可列动作（无动作不假装有链）
 */
export function mapExecuteReceiptToSafetyStrip(
  receipt: Record<string, unknown> | null | undefined,
  hasActions: boolean,
): ActionSafetyStrip | null {
  if (!hasActions) return null;
  if (!receipt || typeof receipt !== 'object') {
    return { active: 'suggested', label: '建议：列出可执行动作', tone: 'idle' };
  }
  const status = String(receipt.status || '').trim();
  if (status === 'blocked') {
    const ctype = String(receipt.constraint_type || '').trim() || '规则';
    const reason = String(receipt.reason || '').trim().slice(0, 60);
    return {
      active: 'permission',
      label: reason ? `权限/规则拦截（${ctype}）：${reason}` : `权限/规则拦截（${ctype}）`,
      tone: 'blocked',
    };
  }
  if (status === 'pending_approval') {
    return {
      active: 'approval',
      label: '已提交审批，必要时人工确认后再执行',
      tone: 'warn',
    };
  }
  if (status === 'executed') {
    const auditId = String(
      receipt.audit_id || receipt.auditId || receipt.execution_id || '',
    ).trim();
    if (auditId) {
      return {
        active: 'audit',
        label: `已执行并记回执（审计 ${auditId.slice(0, 24)}）`,
        tone: 'ok',
      };
    }
    return {
      active: 'executed',
      label: '已执行；已记执行回执',
      tone: 'ok',
    };
  }
  if (status === 'throttled') {
    return {
      active: 'approval',
      label: '需复核理由后继续（必要时人工审批）',
      tone: 'warn',
    };
  }
  if (status) {
    const err = String(receipt.error || receipt.reason || status).slice(0, 60);
    return {
      active: 'permission',
      label: `未执行：${err}`,
      tone: 'blocked',
    };
  }
  return { active: 'suggested', label: '建议：列出可执行动作', tone: 'idle' };
}
