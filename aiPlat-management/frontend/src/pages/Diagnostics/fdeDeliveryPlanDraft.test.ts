import { beforeEach, describe, expect, it } from 'vitest';
import {
  fdeDeliveryPlanDraftKey,
  loadFdeDeliveryPlanDraft,
  saveFdeDeliveryPlanDraft,
  suggestDomainMetaFromPlanDraft,
} from './fdeDeliveryPlanDraft';

describe('delivery plan draft storage', () => {
  const ns = 'mtw-syu';
  const localMem = new Map<string, string>();
  const sessionMem = new Map<string, string>();

  function stubStore(mem: Map<string, string>) {
    return {
      getItem: (k: string) => mem.get(k) ?? null,
      setItem: (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: (k: string) => {
        mem.delete(k);
      },
    };
  }

  beforeEach(() => {
    localMem.clear();
    sessionMem.clear();
    (globalThis as any).localStorage = stubStore(localMem);
    (globalThis as any).sessionStorage = stubStore(sessionMem);
  });

  it('load drops uploadedName when body empty (no fake 0-字 loaded)', () => {
    localMem.set(
      fdeDeliveryPlanDraftKey(ns),
      JSON.stringify({
        title: 't',
        requirementText: '',
        uploadedName: 'AI面试官系统-需求规格说明书-正式版.md',
        inputMode: 'upload',
      }),
    );
    const d = loadFdeDeliveryPlanDraft(ns);
    expect(d?.uploadedName).toBeNull();
    expect(d?.requirementText).toBe('');
  });

  it('save clears uploadedName when body empty', () => {
    expect(
      saveFdeDeliveryPlanDraft(ns, {
        title: 't',
        requirementText: '',
        uploadedName: 'x.md',
        inputMode: 'upload',
      }),
    ).toBe(true);
    const raw = localMem.get(fdeDeliveryPlanDraftKey(ns));
    if (raw) {
      const d = JSON.parse(raw);
      expect(d.uploadedName).toBeNull();
    }
  });

  it('migrates legacy sessionStorage draft into localStorage for new windows', () => {
    const key = fdeDeliveryPlanDraftKey(ns);
    sessionMem.set(
      key,
      JSON.stringify({
        title: 't',
        requirementText: '足够长的规格正文用来灌建域和生成计划草稿迁移',
        uploadedName: 'srs.md',
        inputMode: 'upload',
      }),
    );
    const d = loadFdeDeliveryPlanDraft(ns);
    expect(d?.requirementText.length).toBeGreaterThan(20);
    expect(localMem.get(key)).toBeTruthy();
    expect(sessionMem.get(key)).toBeUndefined();
  });
});


describe('suggestDomainMetaFromPlanDraft', () => {
  it('prefers Chinese product name + customer ns for id', () => {
    const sug = suggestDomainMetaFromPlanDraft({
      ns: 'MTW-syu',
      draft: {
        title: 'MTW 随到随面交付计划',
        requirementText: '建设随到随面业务平台，覆盖预约、叫号与签到。',
        uploadedName: null,
        inputMode: 'paste',
      },
      existingIds: ['ai-knowledge'],
    });
    expect(sug.name).toMatch(/随到随面|MTW/);
    expect(sug.id).toMatch(/^[a-z][a-z0-9-]*$/);
    expect(sug.id).not.toBe('ai-knowledge');
    expect(sug.description).toMatch(/计划草稿/);
  });

  it('uses uploaded latin filename stem when present', () => {
    const sug = suggestDomainMetaFromPlanDraft({
      ns: 'acme',
      draft: {
        title: '',
        requirementText: '一期范围待确认。',
        uploadedName: 'LockService_SRS_v2.docx',
        inputMode: 'upload',
      },
    });
    expect(sug.id).toContain('lockservice');
  });

  it('avoids colliding with existing ids', () => {
    const sug = suggestDomainMetaFromPlanDraft({
      ns: 'mtw-syu',
      draft: {
        title: 'x',
        requirementText: 'enough text here for snippet',
        uploadedName: null,
        inputMode: 'paste',
      },
      existingIds: ['mtw-syu'],
    });
    expect(sug.id).not.toBe('mtw-syu');
    expect(sug.id).toMatch(/mtw-syu-\d+/);
  });
});
