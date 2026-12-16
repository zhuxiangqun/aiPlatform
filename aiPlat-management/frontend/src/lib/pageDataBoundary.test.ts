import { describe, expect, it } from 'vitest';
import {
  assertPageDataBoundary,
  checkPageDataBoundary,
  PAGE_DATA_HOWTO_KEY_ALLOWLIST,
  sanitizePageDataBoundary,
} from './pageDataBoundary';

describe('checkPageDataBoundary', () => {
  it('allows short live facts without glossary', () => {
    expect(
      checkPageDataBoundary({
        hasDomain: false,
        deliveryPlanProgressPct: 27,
        screen: '计划驾驶舱',
      }),
    ).toEqual([]);
  });

  it('rejects guideGlossary (retired; terms via knowledge layer)', () => {
    const f = checkPageDataBoundary({
      guideGlossary: '规格原文不落盘=服务端只留哈希',
    });
    expect(f.map((x) => x.key)).toEqual(['guideGlossary']);
  });

  it('allows guideCatalog even when value mentions 先/点 (directory key)', () => {
    const longCatalog =
      '概览、验管道、Case Bank、小朱 Regression：先选 Tab 再点 Run；请勿把 catalog 当操作说明书。'.repeat(
        8,
      );
    expect(longCatalog.length).toBeGreaterThan(240);
    expect(
      checkPageDataBoundary({
        guideCatalog: longCatalog,
      }),
    ).toEqual([]);
  });

  it('rejects all *HowTo keys (canvas SSOT retired)', () => {
    expect(PAGE_DATA_HOWTO_KEY_ALLOWLIST.size).toBe(0);
    const f = checkPageDataBoundary({
      structureHowTo: '把手拖线=新建关联',
      plotHowTo: '点保存情节',
      reasoningPathHowTo: '点下一跳',
      fillRelationHowTo: '先去结构补关系',
    });
    expect(f.map((x) => x.key).sort()).toEqual([
      'fillRelationHowTo',
      'plotHowTo',
      'reasoningPathHowTo',
      'structureHowTo',
    ]);
  });

  it('rejects PreferredPath / HowTo keys', () => {
    const f = checkPageDataBoundary({
      domainNewPreferredPathWhenUnbound: '请点用计划规格草稿',
      randomHowTo: '随便',
    });
    expect(f.map((x) => x.key).sort()).toEqual([
      'domainNewPreferredPathWhenUnbound',
      'randomHowTo',
    ]);
  });

  it('rejects what/can/why/not dump keys (UI/Layer B only)', () => {
    const f = checkPageDataBoundary({
      what: '本页做什么说明',
      can: '点这里跑',
      why: '因为要解释',
      not: '别误会成准确率',
      purpose: '评测中心 · 验管道',
    });
    expect(f.map((x) => x.key).sort()).toEqual(['can', 'not', 'what', 'why']);
  });

  it('sanitize strips dump keys but keeps purpose', () => {
    const { cleaned, findings } = sanitizePageDataBoundary({
      what: '说明书',
      can: '点按钮',
      purpose: '评测中心 · 验管道',
      pending: 3,
    });
    expect(findings.map((x) => x.key).sort()).toEqual(['can', 'what']);
    expect(cleaned).toEqual({ purpose: '评测中心 · 验管道', pending: 3 });
  });

  it('assert throws when throwOnViolation', () => {
    expect(() =>
      assertPageDataBoundary(
        { can: '请点 Run' },
        { throwOnViolation: true, route: '/eval' },
      ),
    ).toThrow(/pageData boundary/);
  });

  it('rejects *WriteGuide/*ButtonGuide dumps (knowledge ≠ pageData)', () => {
    const f = checkPageDataBoundary({
      fdeFieldObsWriteGuide: '四格怎么写…',
      fdeClarifyButtonGuide: '智能澄清做什么…',
    });
    expect(f.map((x) => x.key).sort()).toEqual([
      'fdeClarifyButtonGuide',
      'fdeFieldObsWriteGuide',
    ]);
  });

  it('rejects long howto string values on fact-like keys', () => {
    const f = checkPageDataBoundary({
      deliveryPlanRequirementStorage:
        '服务端不落规格原文（只留哈希/文件名）。请点「用计划规格草稿：先建空白域」——本浏览器若还有 session 草稿，建域后会带到从文档生成。',
    });
    expect(f.length).toBeGreaterThan(0);
    expect(f[0].key).toBe('deliveryPlanRequirementStorage');
  });

  it('assertPageDataBoundary can throw', () => {
    expect(() =>
      assertPageDataBoundary(
        { clickHowTo: '请点这里完成' },
        { throwOnViolation: true, route: '/diagnostics/fde' },
      ),
    ).toThrow(/pageData boundary/);
  });
});
