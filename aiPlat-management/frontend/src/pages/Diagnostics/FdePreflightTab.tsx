/**
 * PreflightTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button, toast } from '../../components/ui';
import {
  RefreshCw, Shield
} from 'lucide-react';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const PreflightTab: React.FC = () => {
  const [phaseC, setPhaseC] = useState(false);
  const [maxPaths, setMaxPaths] = useState(20);
  const [force, setForce] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [latest, setLatest] = useState<any>(null);

  const loadLatest = useCallback(async () => {
    try {
      const r = await fetch(API('/security-preflight/latest'));
      const d = await r.json().catch(() => ({}));
      if (r.ok) setLatest(d.run || null);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => { loadLatest(); }, [loadLatest]);

  const runPreflight = async () => {
    setLoading(true);
    try {
      const r = await fetch(API('/security-preflight/run'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          force,
          max_paths: maxPaths,
          phase_c_enabled: phaseC,
          actor: 'fde_engineer',
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
      setResult(d);
      setLatest(d.run || null);
      toast?.success?.(`上线前检查完成 · Phase ${d.dry_run_phase || d.run?.summary?.phase || 'B'}`);
    } catch (e: any) {
      toast?.error?.(e?.message || '安全预检失败');
    } finally {
      setLoading(false);
    }
  };

  const summary = result?.run?.summary || latest?.summary;
  const findings = summary?.findings || [];

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <span className="text-sm font-medium">上线前检查（FDE 4A = security B/C）</span>
          <p className="text-[11px] text-gray-500 mt-1 font-normal">
            经 CoreFacade.run_security_review_dry；默认 Phase B。Phase C（regression_evidence）需显式开关。Evidence 只读，不改 severity。
          </p>
        </CardHeader>
        <CardContent className="space-y-3">
          <label className="flex items-center gap-2 text-xs text-gray-300">
            <input type="checkbox" checked={phaseC} onChange={e => setPhaseC(e.target.checked)} />
            启用 Phase C（默认关闭）
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-300">
            <input type="checkbox" checked={force} onChange={e => setForce(e.target.checked)} />
            force 重新扫描
          </label>
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <span>max_paths</span>
            <input
              type="number"
              min={1}
              max={100}
              className="w-20 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-gray-200"
              value={maxPaths}
              onChange={e => setMaxPaths(Math.max(1, Math.min(100, Number(e.target.value) || 20)))}
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="default" size="sm" onClick={runPreflight} loading={loading}>
              <Shield className="w-3.5 h-3.5 mr-1" />运行安全预检
            </Button>
            <Button variant="ghost" size="sm" onClick={loadLatest}>
              <RefreshCw className="w-3.5 h-3.5 mr-1" />刷新最近结果
            </Button>
          </div>
        </CardContent>
      </Card>

      {(result || latest) && (
        <Card>
          <CardHeader>
            <span className="text-sm font-medium">预检结果（只读 Evidence）</span>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-gray-300">
            <p>
              run={result?.run?.run_id || latest?.run_id || '—'}
              {' · '}phase={summary?.phase || result?.dry_run_phase || '—'}
              {' · '}status={summary?.status || result?.dry_run_status || '—'}
              {' · '}findings={summary?.finding_count ?? findings.length}
              {summary?.evidence_enabled ? ' · evidence=on' : ' · evidence=off'}
            </p>
            {summary?.evidence_ref ? (
              <p className="text-cyan-300/80 truncate">evidence_ref: {summary.evidence_ref}</p>
            ) : null}
            <div className="space-y-1 max-h-64 overflow-y-auto">
              {findings.length === 0 && <p className="text-gray-500">无 findings（或上游未返回）</p>}
              {findings.map((f: any, i: number) => (
                <div key={f.id || i} className="border-b border-gray-800/60 py-1">
                  <span className="text-amber-200/90">{String(f.severity || '—')}</span>
                  {' · '}
                  <span>{f.title || f.id || 'finding'}</span>
                  {f.status ? <span className="text-gray-500"> · {f.status}</span> : null}
                  {f.evidence_ref ? <div className="text-gray-500 truncate">{f.evidence_ref}</div> : null}
                </div>
              ))}
            </div>
            <p className="text-[11px] text-gray-500">
              存储：`$AIPLAT_HOME/fde_security_preflight/`（摘要指针；Phase C 产物落 cache/tmp，不在工作台改写）
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑧ 运营监控 — 系统进化 (原 workbench FDE Dashboard) + 4B Evolve
// ═══════════════════════════════════════════════════════════
const UsageTrendSparkline: React.FC<{
  readonly points: Array<{ day?: string; calls?: number; success_rate?: number | null }>;
  readonly baselineCalls?: number | null;
}> = ({ points, baselineCalls }) => {
  const W = 560;
  const H = 88;
  const PAD = 8;
  const maxCalls = Math.max(...points.map(p => Number(p.calls) || 0), 1);
  const step = (W - PAD * 2) / Math.max(points.length - 1, 1);
  const callsPath = points.map((p, i) => {
    const x = PAD + i * step;
    const y = H - PAD - ((Number(p.calls) || 0) / maxCalls) * (H - PAD * 2);
    return `${i === 0 ? 'M' : 'L'} ${x} ${y}`;
  }).join(' ');
  const ratePath = points.map((p, i) => {
    const x = PAD + i * step;
    const y = H - PAD - (Number(p.success_rate) || 0) * (H - PAD * 2);
    return `${i === 0 ? 'M' : 'L'} ${x} ${y}`;
  }).join(' ');
  const baseY = baselineCalls != null && baselineCalls > 0
    ? H - PAD - (Number(baselineCalls) / maxCalls) * (H - PAD * 2)
    : null;
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} className="text-gray-600">
        <path d={callsPath} fill="none" stroke="#38bdf8" strokeWidth={2} />
        <path d={ratePath} fill="none" stroke="#4ade80" strokeWidth={1.5} strokeDasharray="4 3" />
        {baseY != null && (
          <line x1={PAD} x2={W - PAD} y1={baseY} y2={baseY} stroke="#9ca3af" strokeDasharray="2 4" />
        )}
      </svg>
      <div className="flex gap-3 text-[10px] text-gray-500 mt-1">
        <span className="text-sky-400">— 调用量</span>
        <span className="text-green-400">┄ 成功率</span>
        {baseY != null && <span>┄ 基线</span>}
      </div>
    </div>
  );
};
