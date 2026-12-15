import { beforeEach, describe, expect, it } from 'vitest';
import {
  emptySquadRolesState,
  formatSquadRolesSummary,
  loadSquadRolesState,
  outcomeOwnerClaimed,
  saveSquadRolesState,
} from './fdeSquadRoles';

describe('fdeSquadRoles', () => {
  const mem = new Map<string, string>();

  beforeEach(() => {
    mem.clear();
    (globalThis as any).localStorage = {
      getItem: (k: string) => mem.get(k) ?? null,
      setItem: (k: string, v: string) => {
        mem.set(k, v);
      },
      removeItem: (k: string) => {
        mem.delete(k);
      },
    };
  });

  it('summary all open', () => {
    expect(formatSquadRolesSummary(emptySquadRolesState())).toMatch(/拼组未齐/);
    expect(formatSquadRolesSummary(emptySquadRolesState())).toMatch(/结果签收/);
  });

  it('summary all claimed includes outcome', () => {
    const s = emptySquadRolesState();
    s.judgment.claimed = true;
    s.build.claimed = true;
    s.outcome.claimed = true;
    expect(formatSquadRolesSummary(s)).toMatch(/拼组已齐/);
    expect(outcomeOwnerClaimed(s)).toBe(true);
  });

  it('persists outcome seat', () => {
    const ns = 'cust-squad';
    const s = emptySquadRolesState();
    s.outcome = { claimed: true, name: '厂长' };
    saveSquadRolesState(ns, s);
    const loaded = loadSquadRolesState(ns);
    expect(loaded.outcome.claimed).toBe(true);
    expect(loaded.outcome.name).toBe('厂长');
    expect(formatSquadRolesSummary(loaded)).toMatch(/缺判断|缺工程/);
  });
});
