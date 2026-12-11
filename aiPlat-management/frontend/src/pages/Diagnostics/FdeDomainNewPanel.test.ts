/**
 * FdeDomainNewPanel：计划草稿预填在内嵌向导中可用（不依赖说明书页）。
 */
import { describe, expect, it } from 'vitest';
import { suggestDomainMetaFromPlanDraft } from './fdeDeliveryPlanDraft';

describe('FdeDomainNewPanel draft prefill', () => {
  it('suggests id/name from plan draft for inline create', () => {
    const sug = suggestDomainMetaFromPlanDraft({
      ns: 'jiangsu-suoan',
      draft: {
        title: 'MTW 交付计划',
        requirementText: '建设 MTW 业务平台，覆盖工单与设备。',
        uploadedName: 'mtw-srs.md',
        inputMode: 'upload',
      },
      existingIds: ['lock-service'],
    });
    expect(sug.id).toBeTruthy();
    expect(sug.id).not.toBe('lock-service');
    expect(sug.name.length).toBeGreaterThan(1);
    expect(sug.description.length).toBeGreaterThan(0);
  });
});
