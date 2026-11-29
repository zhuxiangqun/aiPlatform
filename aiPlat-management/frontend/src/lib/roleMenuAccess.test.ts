import { describe, expect, it } from 'vitest';
import { isRouteVisibleForRole, ROLE_MENUS } from './roleMenuAccess';

describe('roleMenuAccess', () => {
  it('viewer cannot see admin/platform routes', () => {
    expect(isRouteVisibleForRole('/infra/models', 'viewer')).toBe(false);
    expect(isRouteVisibleForRole('/diagnostics/evolution-status', 'viewer')).toBe(false);
    expect(isRouteVisibleForRole('/app/factory', 'viewer')).toBe(false);
  });

  it('viewer can see dashboard + help routes', () => {
    expect(isRouteVisibleForRole('/system-overview', 'viewer')).toBe(true);
    expect(isRouteVisibleForRole('/docs', 'viewer')).toBe(true);
    expect(isRouteVisibleForRole('/alerts', 'viewer')).toBe(true);
  });

  it('viewer cannot see org/pilot (L2 roles exclude viewer)', () => {
    expect(isRouteVisibleForRole('/org/pilot', 'viewer')).toBe(false);
  });

  it('admin can see platform routes', () => {
    expect(isRouteVisibleForRole('/infra/models', 'admin')).toBe(true);
    expect(isRouteVisibleForRole('/diagnostics/model-audit', 'admin')).toBe(true);
  });

  it('developer cannot see admin-only model-audit', () => {
    expect(isRouteVisibleForRole('/diagnostics/model-audit', 'developer')).toBe(false);
    expect(ROLE_MENUS.developer.includes('platform')).toBe(false);
  });
});
