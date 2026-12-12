/**
 * 交付计划模型：unwrap + Gate0 证据摘录。
 */
import { describe, expect, it } from 'vitest';
import { gate0EvidenceLines, unwrapPlan } from './fdeDeliveryPlanModel';

describe('fdeDeliveryPlanModel', () => {
  it('unwrapPlan reads nested plan', () => {
    const p = unwrapPlan({
      data: { plan: { plan_id: 'p1', phases: [{ id: 'gate0', title: 'Gate0' }] } },
    });
    expect(p?.plan_id).toBe('p1');
    expect(p?.phases?.[0]?.id).toBe('gate0');
  });

  it('gate0EvidenceLines picks profile deploy mode', () => {
    const { filled } = gate0EvidenceLines(
      'gate0.deploy_mode',
      { deployment_mode: 'hybrid' },
      ['性能 P95 < 2s'],
    );
    expect(filled.some((x) => x.includes('hybrid'))).toBe(true);
  });
});
