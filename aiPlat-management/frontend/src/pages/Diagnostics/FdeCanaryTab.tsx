/**
 * CanaryTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button } from '../../components/ui';
import {
  AlertTriangle, RefreshCw
} from 'lucide-react';
import type { CanaryResult } from './fdeTypes';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const CanaryTab: React.FC<{ readonly deployVersion: string | null; readonly onResult: (result: CanaryResult) => void }> = ({ deployVersion, onResult }) => {
  const [status, setStatus] = useState<any>(null);
  const [rollbackSpec, setRollbackSpec] = useState('');
  const [rollbackResult, setRollbackResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    const r = await fetch(API('/canary/status'));
    const data = await r.json();
    setStatus(data);
    if (data?.passed !== undefined) {
      onResult({ passed: !!data.passed, qualityScore: data.quality_score ?? data.score ?? 0 });
    }
  };
  useEffect(() => { load(); }, []);

  const doRollback = async () => {
    if (!rollbackSpec) return;
    setLoading(true);
    try {
      const r = await fetch(API('/canary/rollback'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec_id: rollbackSpec }) });
      setRollbackResult(await r.json());
      await load();
    } catch {} finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      {deployVersion && <div className="text-xs text-blue-400 mb-1">部署版本: {deployVersion} — 可用作回滚目标</div>}
      <Card><CardHeader><div className="flex items-center justify-between"><span className="text-sm font-medium">灰度发布状态</span><Button variant="ghost" size="sm" onClick={load}><RefreshCw className="w-3 h-3" /></Button></div></CardHeader>
        <CardContent>
          {!status ? <div className="text-gray-500 text-sm">加载中…</div> : (
            <div className="space-y-3">
              <div className="grid grid-cols-3 gap-3">
                <Card><CardContent className="p-3 text-center"><div className="text-xl font-bold text-blue-400">{status.total_skills ?? 0}</div><div className="text-xs text-gray-500">灰度 Skill 数</div></CardContent></Card>
                <Card><CardContent className="p-3 text-center"><div className="text-xl font-bold text-yellow-400">{status.active_ab_tests ?? 0}</div><div className="text-xs text-gray-500">活跃 A/B 测试</div></CardContent></Card>
                <Card><CardContent className="p-3 text-center"><div className="text-xl font-bold text-red-400">{status.rollout?.filter((s: any) => s.needs_rollback).length ?? 0}</div><div className="text-xs text-gray-500">待回滚</div></CardContent></Card>
              </div>
              {status.rollout?.length > 0 && (<div className="space-y-1 max-h-48 overflow-y-auto">{status.rollout.map((s: any, i: number) => (<div key={i} className="flex items-center justify-between text-xs py-1.5 px-2 bg-gray-800/50 rounded"><span className="text-gray-300">{s.skill_name}</span><span className={s.needs_rollback ? 'text-red-400' : 'text-green-400'}>{s.needs_rollback ? '需回滚' : `v${s.current_version || '?'} → v${s.target_version || '?'}`}</span></div>))}</div>)}
            </div>)}
        </CardContent>
      </Card>
      <Card><CardHeader><span className="text-sm font-medium">一键回滚</span></CardHeader>
        <CardContent className="space-y-2">
          <div className="flex gap-2">
            <input className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-200" placeholder="Spec ID / Skill 名称" value={rollbackSpec} onChange={e => setRollbackSpec(e.target.value)} />
            <Button variant="default" size="sm" onClick={doRollback} loading={loading} disabled={!rollbackSpec}><AlertTriangle className="w-3.5 h-3.5 mr-1" />执行回滚</Button>
          </div>
          {rollbackResult && <pre className="text-xs text-gray-300 bg-gray-800 p-2 rounded max-h-32 overflow-y-auto">{JSON.stringify(rollbackResult, null, 2)}</pre>}
        </CardContent>
      </Card>
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑦ 验收移交 — 验证验收 + 移交 + 归档
// ═══════════════════════════════════════════════════════════
