/**
 * Gate0 单入口：howto 文案声明勾选只在①。
 */
import { describe, expect, it } from 'vitest';
import { PHASE_HOWTO } from './fdeDeliveryPlanModel';

describe('Gate0 single entry copy', () => {
  it('PHASE_HOWTO.gate0 points checkboxes to ① only', () => {
    expect(PHASE_HOWTO.gate0).toMatch(/①/);
    expect(PHASE_HOWTO.gate0).toMatch(/只在①|勾选只在①/);
    expect(PHASE_HOWTO.gate0).toMatch(/只读|交付计划/);
  });
});
