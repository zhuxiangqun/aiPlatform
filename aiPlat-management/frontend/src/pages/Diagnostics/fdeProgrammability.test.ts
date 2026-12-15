import { describe, expect, it } from 'vitest';
import {
  agentWithoutEvalWarning,
  formatProgrammabilitySummary,
  programmabilityForPlanPhase,
  programmabilityForTab,
} from './fdeProgrammability';

describe('fdeProgrammability', () => {
  it('maps judgment vs agent phases', () => {
    expect(programmabilityForPlanPhase('gate0')?.id).toBe('human_judgment');
    expect(programmabilityForPlanPhase('fde5')?.id).toBe('agent_executable');
    expect(programmabilityForPlanPhase('fde8')?.id).toBe('hybrid');
  });

  it('maps tabs', () => {
    expect(programmabilityForTab('assess')?.id).toBe('human_judgment');
    expect(programmabilityForTab('deploy')?.id).toBe('agent_executable');
  });

  it('summary prefers plan phase', () => {
    const s = formatProgrammabilitySummary({
      tab: 'customers',
      planPhaseId: 'fde6',
      preferPlanPhase: true,
    });
    expect(s).toMatch(/可交 Agent/);
  });

  it('warns agent without eval', () => {
    const m = programmabilityForPlanPhase('fde5');
    expect(agentWithoutEvalWarning(m, false)).toMatch(/未见场景 Eval/);
    expect(agentWithoutEvalWarning(m, true)).toBe('');
  });
});
