import { describe, expect, it } from 'vitest';
import { formatLegacyBoundaryBrief, loadLegacyBoundary } from './fdeLegacyBoundary';

describe('fdeLegacyBoundary', () => {
  it('loads stance and never-claim', () => {
    const d = loadLegacyBoundary();
    expect(d.stance).toMatch(/旁路/);
    expect(d.aiNativeOwns.length).toBeGreaterThan(0);
    expect(d.legacyKeeps.length).toBeGreaterThan(0);
    expect(d.neverClaim.some((x) => x.includes('替代'))).toBe(true);
  });

  it('brief ≤100', () => {
    const s = formatLegacyBoundaryBrief();
    expect(s.length).toBeGreaterThan(0);
    expect(s.length).toBeLessThanOrEqual(100);
  });
});
