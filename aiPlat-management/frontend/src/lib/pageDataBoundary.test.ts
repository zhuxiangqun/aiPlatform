import { describe, expect, it } from 'vitest';
import {
  assertPageDataBoundary,
  checkPageDataBoundary,
  PAGE_DATA_HOWTO_KEY_ALLOWLIST,
} from './pageDataBoundary';

describe('checkPageDataBoundary', () => {
  it('allows short live facts and guideGlossary', () => {
    expect(
      checkPageDataBoundary({
        hasDomain: false,
        deliveryPlanProgressPct: 27,
        guideGlossary: '规格原文不落盘=服务端只留哈希',
        screen: '计划驾驶舱',
      }),
    ).toEqual([]);
  });

  it('allows canvas HowTo allowlist keys', () => {
    for (const k of PAGE_DATA_HOWTO_KEY_ALLOWLIST) {
      expect(
        checkPageDataBoundary({
          [k]: '把手拖线=新建关联；日常写实例请用「从文档生成」。',
        }),
      ).toEqual([]);
    }
  });

  it('rejects PreferredPath / non-allowlist HowTo keys', () => {
    const f = checkPageDataBoundary({
      domainNewPreferredPathWhenUnbound: '请点用计划规格草稿',
      randomHowTo: '随便',
    });
    expect(f.map((x) => x.key).sort()).toEqual([
      'domainNewPreferredPathWhenUnbound',
      'randomHowTo',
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
