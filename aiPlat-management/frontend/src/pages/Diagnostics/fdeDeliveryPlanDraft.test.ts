import { beforeEach, describe, expect, it } from 'vitest';
import {
  extractAssessFieldsFromDraft,
  fdeDeliveryPlanDraftKey,
  joinComplianceRequirements,
  loadFdeDeliveryPlanDraft,
  mergeAssessFieldsFillEmpty,
  saveFdeDeliveryPlanDraft,
  splitComplianceRequirements,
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

describe('extractAssessFieldsFromDraft', () => {
  it('does not keyword-fill any assess field (understand-spec only)', () => {
    const fields = extractAssessFieldsFromDraft({
      title: '锁安智能派单系统需求规格说明书',
      requirementText: `
企业名称：江苏锁安科技有限公司
行业：安装服务
团队规模：80人
技术栈：Python, PostgreSQL
合规要求：等保二级
`,
      uploadedName: 'srs.md',
      inputMode: 'upload',
    });
    expect(fields.company_name).toBe('');
    expect(fields.industry).toBe('');
    expect(fields.pain_points).toBe('');
    expect(fields.existing_tech_stack).toBe('');
    expect(fields.compliance_requirements).toBe('');
    expect(fields.team_size).toBe('');
  });

  it('mergeAssessFieldsFillEmpty does not overwrite user edits', () => {
    const merged = mergeAssessFieldsFillEmpty(
      { company_name: '用户已改', pain_points: '' },
      { company_name: '规格公司', pain_points: '痛点A' },
    );
    expect(merged.company_name).toBe('用户已改');
    expect(merged.pain_points).toBe('痛点A');
  });
});

describe('compliance requirements split/join', () => {
  it('splits preset literals vs other phrases', () => {
    const raw = '等保二级, 偏见审计, 数据不出境, 双授权';
    const { presets, other } = splitComplianceRequirements(raw);
    expect(presets).toEqual(['等保二级', '数据不出境']);
    expect(other).toContain('偏见审计');
    expect(other).toContain('双授权');
    const joined = joinComplianceRequirements(presets, other);
    expect(joined).toContain('等保二级');
    expect(joined).toContain('偏见审计');
    expect(joined).toContain('数据不出境');
  });

  it('keeps non-preset phrases in other (no code alias map)', () => {
    const { presets, other } = splitComplianceRequirements(
      '数据不出海, 偏见审计, 数据不出境',
    );
    // 前端不做「不出海→不出境」；未归一的进 other，字面预设可勾选
    expect(presets).toEqual(['数据不出境']);
    expect(other).toContain('数据不出海');
    expect(other).toContain('偏见审计');
  });
});
