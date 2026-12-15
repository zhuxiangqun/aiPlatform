/**
 * FDE 拼组认领（判断席 / 工程席 / 结果签收席）— 本机 localStorage。
 */
import rolesJson from './fdeSquadRoles.json';

export type SquadRoleId = 'judgment' | 'build' | 'outcome';

export type SquadRoleDef = {
  id: SquadRoleId;
  label: string;
  gapHint: string;
  prompt: string;
};

export type SquadSeatState = {
  claimed: boolean;
  /** 可选短名，≤20 */
  name: string;
};

export type SquadRolesState = Record<SquadRoleId, SquadSeatState>;

const STORAGE_PREFIX = 'aiplat.fde.squad.v2:';

const DEFS: SquadRoleDef[] = (rolesJson.roles || []).map((r) => ({
  id: r.id as SquadRoleId,
  label: String(r.label || ''),
  gapHint: String(r.gapHint || ''),
  prompt: String(r.prompt || ''),
}));

export function squadRoleDefs(): SquadRoleDef[] {
  return DEFS.slice();
}

export function emptySquadRolesState(): SquadRolesState {
  return {
    judgment: { claimed: false, name: '' },
    build: { claimed: false, name: '' },
    outcome: { claimed: false, name: '' },
  };
}

function storageKey(ns: string): string {
  return `${STORAGE_PREFIX}${ns.trim()}`;
}

function normalizeSeat(raw: unknown): SquadSeatState {
  if (!raw || typeof raw !== 'object') return { claimed: false, name: '' };
  const o = raw as Record<string, unknown>;
  return {
    claimed: Boolean(o.claimed),
    name: String(o.name || '').trim().slice(0, 20),
  };
}

/** 读取客户 ns 下拼组认领。 */
export function loadSquadRolesState(ns: string): SquadRolesState {
  const base = emptySquadRolesState();
  if (!ns || typeof localStorage === 'undefined') return base;
  try {
    const raw = localStorage.getItem(storageKey(ns));
    if (!raw) return base;
    const parsed = JSON.parse(raw) as Partial<Record<SquadRoleId, unknown>>;
    for (const d of DEFS) {
      base[d.id] = normalizeSeat(parsed[d.id]);
    }
    return base;
  } catch {
    return base;
  }
}

/** 持久化拼组认领。 */
export function saveSquadRolesState(ns: string, state: SquadRolesState): boolean {
  if (!ns || typeof localStorage === 'undefined') return false;
  try {
    const out: SquadRolesState = emptySquadRolesState();
    for (const d of DEFS) {
      out[d.id] = {
        claimed: Boolean(state[d.id]?.claimed),
        name: String(state[d.id]?.name || '')
          .trim()
          .slice(0, 20),
      };
    }
    localStorage.setItem(storageKey(ns), JSON.stringify(out));
    return true;
  } catch {
    return false;
  }
}

/** 结果签收席是否已认领（Delta 对业务结果负责）。 */
export function outcomeOwnerClaimed(state: SquadRolesState): boolean {
  return Boolean(state.outcome?.claimed);
}

/** pageData 短摘要（≤90 字）。 */
export function formatSquadRolesSummary(state: SquadRolesState): string {
  const defs = squadRoleDefs();
  const open = defs.filter((d) => !state[d.id]?.claimed);
  if (open.length === 0) return '拼组已齐（判断+工程+结果签收）';
  if (open.length === defs.length) return '拼组未齐：判断、工程、结果签收均未认领';
  return `拼组未齐：缺${open.map((d) => d.label).join('、')}`.slice(0, 90);
}
