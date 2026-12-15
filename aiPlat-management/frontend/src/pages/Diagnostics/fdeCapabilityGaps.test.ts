import { describe, expect, it } from 'vitest';
import {
  capabilityRelayNote,
  formatActiveGapSummary,
  gapForPlanPhase,
  gapForTab,
} from './fdeCapabilityGaps';

describe('fdeCapabilityGaps', () => {
  it('maps tabs to gaps', () => {
    expect(gapForTab('assess')?.id).toBe('translation');
    expect(gapForTab('deploy')?.id).toBe('delivery');
    expect(gapForTab('capability')?.id).toBe('wiring');
  });

  it('maps plan phases', () => {
    expect(gapForPlanPhase('gate0')?.id).toBe('translation');
    expect(gapForPlanPhase('fde8')?.id).toBe('delivery');
    expect(gapForPlanPhase('domain_new')?.id).toBe('wiring');
  });

  it('prefers plan phase when in focus cockpit', () => {
    const s = formatActiveGapSummary({
      tab: 'customers',
      planPhaseId: 'fde5',
      preferPlanPhase: true,
    });
    expect(s).toMatch(/交付/);
  });

  it('has relay note', () => {
    expect(capabilityRelayNote()).toMatch(/接力/);
  });
});
