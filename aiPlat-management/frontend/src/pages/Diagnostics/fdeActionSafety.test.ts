import { describe, expect, it } from 'vitest';
import { mapExecuteReceiptToSafetyStrip } from './fdeActionSafety';

describe('mapExecuteReceiptToSafetyStrip', () => {
  it('returns null when no actions', () => {
    expect(mapExecuteReceiptToSafetyStrip({ status: 'executed' }, false)).toBeNull();
  });

  it('idle suggested without receipt', () => {
    const s = mapExecuteReceiptToSafetyStrip(null, true);
    expect(s?.active).toBe('suggested');
    expect(s?.tone).toBe('idle');
  });

  it('maps blocked to permission', () => {
    const s = mapExecuteReceiptToSafetyStrip(
      { status: 'blocked', constraint_type: 'permission', reason: '无 scope' },
      true,
    );
    expect(s?.active).toBe('permission');
    expect(s?.tone).toBe('blocked');
    expect(s?.label).toMatch(/权限/);
  });

  it('maps pending_approval', () => {
    const s = mapExecuteReceiptToSafetyStrip({ status: 'pending_approval' }, true);
    expect(s?.active).toBe('approval');
    expect(s?.tone).toBe('warn');
    expect(s?.label).toMatch(/审批/);
  });

  it('maps executed without audit id', () => {
    const s = mapExecuteReceiptToSafetyStrip({ status: 'executed' }, true);
    expect(s?.active).toBe('executed');
    expect(s?.tone).toBe('ok');
    expect(s?.label).toMatch(/回执/);
  });

  it('maps executed with audit_id to audit stage', () => {
    const s = mapExecuteReceiptToSafetyStrip(
      { status: 'executed', audit_id: 'aud-1234567890abcdef' },
      true,
    );
    expect(s?.active).toBe('audit');
    expect(s?.label).toMatch(/aud-123/);
  });
});
