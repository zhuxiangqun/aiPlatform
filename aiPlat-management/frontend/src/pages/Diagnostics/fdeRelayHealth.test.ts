import { describe, expect, it } from 'vitest';
import {
  formatAdoptionBrief,
  formatAdoptionGoLiveGate,
  formatRelayHealth,
  hasAdoptionEvidence,
} from './fdeRelayHealth';

describe('fdeRelayHealth', () => {
  it('reports breaks', () => {
    const s = formatRelayHealth({
      squadSummary: '拼组未齐：缺工程席',
      lensesSummary: '四轮评审已齐（业务/产品/技术/交付）',
      passWhen: '过关句',
      hasPlanFocus: true,
      adoptionBrief: '未见采用证据（未选业务域）',
    });
    expect(s).toMatch(/断在/);
    expect(s).toMatch(/拼组/);
    expect(s).toMatch(/采用/);
  });

  it('complete when no breaks', () => {
    expect(
      formatRelayHealth({
        squadSummary: '拼组已齐（判断席+工程席）',
        lensesSummary: '四轮评审已齐（业务/产品/技术/交付）',
        passWhen: 'x',
        hasPlanFocus: true,
        adoptionBrief: '采用信号：日活2',
      }),
    ).toMatch(/接力完整/);
  });

  it('adoption brief honest when empty', () => {
    expect(formatAdoptionBrief({})).toMatch(/未见采用/);
    expect(formatAdoptionBrief({ domainId: 'd', usage: null })).toMatch(/未见采用/);
    expect(
      formatAdoptionBrief({
        domainId: 'd',
        usage: { dau_today: 2, calls_today: 5, success_rate_today: 0.9, active_days_30d: 3 },
      }),
    ).toMatch(/日活2/);
  });

  it('go-live gate at delivery end', () => {
    expect(formatAdoptionGoLiveGate('未见采用证据（未选业务域）', false)).toBe('');
    expect(formatAdoptionGoLiveGate('未见采用证据（未选业务域）', true)).toMatch(/禁宣称已上线/);
    expect(hasAdoptionEvidence('采用信号：日活2')).toBe(true);
    expect(formatAdoptionGoLiveGate('采用信号：日活2 · 调用5', true)).toMatch(/采用过关/);
  });
});
