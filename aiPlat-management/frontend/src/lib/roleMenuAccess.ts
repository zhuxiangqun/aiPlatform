/**
 * Role → sidebar visibility (L1 groups + L2 item.roles).
 * Shared by AppLayout and FloatingDigitalHuman ACTION guards.
 * Keep in sync with backend ROLE_MENU_GROUPS in platform_status_brief.py.
 */
import { menuItems, type MenuGroup, type MenuItem } from '../pageManifest';

/** Group keys visible per login role (mirrors AppLayout ROLE_MENUS). */
export const ROLE_MENUS: Record<string, string[]> = {
  admin: ['dashboard', 'knowledge', 'eval', 'build', 'diagnostics', 'platform', 'help'],
  developer: ['dashboard', 'knowledge', 'eval', 'build', 'diagnostics', 'help'],
  operator: ['dashboard', 'eval', 'diagnostics', 'platform', 'help'],
  business: ['dashboard', 'help'],
  user: ['dashboard', 'help'],
  approver: ['dashboard', 'diagnostics', 'help'],
  fde: ['dashboard', 'knowledge', 'eval', 'build', 'diagnostics', 'help'],
  viewer: ['dashboard', 'help'],
};

export function getUiRole(): string {
  if (typeof localStorage === 'undefined') return 'developer';
  return localStorage.getItem('aiplat_role') || 'developer';
}

/** L2 item filter (same rules as AppLayout.filterItemsByRole, without subLabel cleanup). */
function itemVisibleForRole(item: MenuItem, role: string): boolean {
  if (item.subLabel) return false;
  if (item.roles) return item.roles.includes(role);
  return true;
}

/**
 * Whether a path is in the current role's visible menu.
 * Uses longest menu-key prefix match so `/diagnostics/model-audit` is judged
 * by that item's roles/group, not by the parent `/diagnostics` entry.
 * Unknown routes (not in menu) → false (do not offer navigate CTA).
 */
export function isRouteVisibleForRole(route: string, role: string = getUiRole()): boolean {
  const path = (route || '').split('?')[0].trim();
  if (!path.startsWith('/')) return false;
  const groups = ROLE_MENUS[role];
  if (!groups) return false;

  let bestKey = '';
  let bestVisible = false;
  for (const entry of menuItems) {
    if (!('group' in entry)) continue;
    const g = entry as MenuGroup;
    const groupOk = groups.includes(g.group);
    for (const item of g.items) {
      if (item.subLabel) continue;
      const key = item.key.split('?')[0];
      if (!(path === key || path.startsWith(key + '/'))) continue;
      if (key.length < bestKey.length) continue;
      bestKey = key;
      bestVisible = groupOk && itemVisibleForRole(item, role);
    }
  }
  return Boolean(bestKey) && bestVisible;
}
