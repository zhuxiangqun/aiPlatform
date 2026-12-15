/**
 * 拼组认领面板 — 挂 Gate0/四轮旁；判断席+工程席手勾+短名。
 */
import React, { useEffect, useState } from 'react';
import {
  formatSquadRolesSummary,
  loadSquadRolesState,
  saveSquadRolesState,
  squadRoleDefs,
  type SquadRoleId,
  type SquadRolesState,
} from './fdeSquadRoles';

type Props = {
  readonly customerNamespace: string;
  readonly onSummaryChange?: (summary: string) => void;
};

export const FdeSquadRolesPanel: React.FC<Props> = ({
  customerNamespace,
  onSummaryChange,
}) => {
  const ns = customerNamespace.trim();
  const [state, setState] = useState<SquadRolesState>(() => loadSquadRolesState(ns));

  useEffect(() => {
    const next = loadSquadRolesState(ns);
    setState(next);
    onSummaryChange?.(ns ? formatSquadRolesSummary(next) : '');
  }, [ns, onSummaryChange]);

  if (!ns) return null;

  const persist = (next: SquadRolesState) => {
    setState(next);
    saveSquadRolesState(ns, next);
    onSummaryChange?.(formatSquadRolesSummary(next));
  };

  const toggle = (id: SquadRoleId, checked: boolean) => {
    persist({
      ...state,
      [id]: { ...state[id], claimed: checked },
    });
  };

  const setName = (id: SquadRoleId, name: string) => {
    persist({
      ...state,
      [id]: { ...state[id], name: name.slice(0, 20) },
    });
  };

  const summary = formatSquadRolesSummary(state);

  return (
    <div className="mb-4 rounded-lg border border-emerald-800/40 bg-emerald-950/15 px-3 py-2.5 space-y-2">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-xs font-medium text-emerald-100">拼组认领 · 半人拼整组</h3>
        <span className="text-[10px] text-emerald-200/70">{summary}</span>
      </div>
      <p className="text-[11px] text-emerald-100/75 leading-relaxed">
        非登录角色：判断席写验收/接线口径，工程席做翻译与交付，结果签收席对客户线程业务结果负责（Delta）。勾选仅存本机，不代执行。
      </p>
      <ul className="space-y-2">
        {squadRoleDefs().map((role) => (
          <li key={role.id} className="rounded border border-emerald-900/40 bg-gray-950/30 px-2 py-1.5">
            <label className="flex items-start gap-2 cursor-pointer text-[11px]">
              <input
                type="checkbox"
                className="mt-0.5"
                checked={!!state[role.id]?.claimed}
                onChange={(e) => toggle(role.id, e.target.checked)}
              />
              <span className="min-w-0 flex-1">
                <span className="text-emerald-100/90 font-medium">{role.label}</span>
                <span className="text-gray-500"> · {role.gapHint}</span>
                <span className="block text-gray-400 mt-0.5">{role.prompt}</span>
                <input
                  type="text"
                  className="mt-1 w-full max-w-xs rounded bg-gray-900/80 border border-emerald-900/50 px-2 py-0.5 text-[10px] text-gray-200"
                  placeholder="可选短名"
                  value={state[role.id]?.name || ''}
                  maxLength={20}
                  onChange={(e) => setName(role.id, e.target.value)}
                />
              </span>
            </label>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default FdeSquadRolesPanel;
