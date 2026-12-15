import { describe, expect, it } from 'vitest';
import {
  aiNativeMayClaimClosed,
  formatAiNativeHonestyGate,
} from './fdeAiNativeHonesty';

const greenBase = {
  outcomeOwnerClaimed: true,
  hasScenarioEval: true,
  ontologyLayersClosed: true,
  agentWithoutEval: false,
  legacyBoundaryBrief: '旁路不替代：与 CRM/ERP 长期并存',
  adoptionBrief: '采用信号：日活2 · 调用10 · 成功率90% · 活跃5/30',
};

describe('fdeAiNativeHonesty', () => {
  it('blocks without outcome owner', () => {
    const s = formatAiNativeHonestyGate({
      ...greenBase,
      outcomeOwnerClaimed: false,
    });
    expect(s).toMatch(/禁宣称/);
    expect(s).toMatch(/结果签收/);
  });

  it('blocks without legacy boundary', () => {
    const s = formatAiNativeHonestyGate({
      ...greenBase,
      legacyBoundaryBrief: '',
    });
    expect(s).toMatch(/禁宣称/);
    expect(s).toMatch(/旁路边界/);
  });

  it('blocks without adoption', () => {
    const s = formatAiNativeHonestyGate({
      ...greenBase,
      adoptionBrief: '未见采用证据（未选业务域）',
    });
    expect(s).toMatch(/禁宣称/);
    expect(s).toMatch(/采用证据/);
  });

  it('allows when all green', () => {
    expect(aiNativeMayClaimClosed(greenBase)).toBe(true);
    expect(formatAiNativeHonestyGate(greenBase)).toMatch(/可讨论受控闭环/);
  });
});
