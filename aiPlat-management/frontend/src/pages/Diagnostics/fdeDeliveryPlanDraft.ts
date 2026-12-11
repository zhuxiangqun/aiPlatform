/**
 * 交付计划需求草稿（仅本浏览器 sessionStorage）。
 * 服务端 generate 只落 text_sha256 / 文件名，不存规格原文——故「新建域」不能默认认为服务端还能再读到那份文件。
 */

export const FDE_DELIVERY_PLAN_DRAFT_PREFIX = 'aiplat.fde.delivery_plan_draft.v1:';
export const FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS = 200_000;

export type FdeDeliveryPlanDraft = {
  title: string;
  requirementText: string;
  uploadedName: string | null;
  inputMode: 'paste' | 'upload';
};

export function fdeDeliveryPlanDraftKey(ns: string): string {
  return `${FDE_DELIVERY_PLAN_DRAFT_PREFIX}${ns}`;
}

/** 读取当前客户命名空间下的计划需求草稿；无则 null。 */
export function loadFdeDeliveryPlanDraft(ns: string): FdeDeliveryPlanDraft | null {
  if (!ns || typeof sessionStorage === 'undefined') return null;
  try {
    const raw = sessionStorage.getItem(fdeDeliveryPlanDraftKey(ns));
    if (!raw) return null;
    const d = JSON.parse(raw) as Partial<FdeDeliveryPlanDraft>;
    if (typeof d.requirementText !== 'string') return null;
    return {
      title: typeof d.title === 'string' ? d.title : '',
      requirementText: d.requirementText.slice(0, FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS),
      uploadedName: typeof d.uploadedName === 'string' ? d.uploadedName : null,
      inputMode: d.inputMode === 'upload' ? 'upload' : 'paste',
    };
  } catch {
    return null;
  }
}

/** 写入或清空（全空则 remove）计划需求草稿。 */
export function saveFdeDeliveryPlanDraft(ns: string, draft: FdeDeliveryPlanDraft): void {
  if (!ns || typeof sessionStorage === 'undefined') return;
  try {
    const payload: FdeDeliveryPlanDraft = {
      ...draft,
      requirementText: draft.requirementText.slice(0, FDE_DELIVERY_PLAN_DRAFT_MAX_CHARS),
    };
    if (!payload.requirementText.trim() && !payload.uploadedName && !payload.title.trim()) {
      sessionStorage.removeItem(fdeDeliveryPlanDraftKey(ns));
      return;
    }
    sessionStorage.setItem(fdeDeliveryPlanDraftKey(ns), JSON.stringify(payload));
  } catch {
    /* quota / private mode */
  }
}
