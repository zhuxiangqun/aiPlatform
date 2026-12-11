/**
 * PocTab — 从 FdeDashboardTabs 拆出，降低巨石体积。
 */
import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, Button } from '../../components/ui';
import {
  Send
} from 'lucide-react';
import type { DomainInfo } from './fdeTypes';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const PocTab: React.FC<{ readonly domain: Readonly<DomainInfo> | null; readonly onProfileSet: (profileKey: string) => void }> = ({ domain, onProfileSet }) => {
  const [profile, setProfile] = useState('');
  const [injectResult, setInjectResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [templates, setTemplates] = useState<any[]>([]);

  useEffect(() => {
    fetch(API('/templates')).then(r => r.json()).then(d => setTemplates(d.items || []));
  }, []);

  const loadTemplate = async (key: string) => {
    setLoading(true);
    try {
      const t = templates.find(tp => tp.key === key);
      await fetch(API(`/switch-profile/${t?.namespace || `poc-${key}`}`), { method: 'POST' });
      setProfile(key);
      onProfileSet?.(key);
    } catch {}
    setLoading(false);
  };

  const quickInject = async () => {
    setLoading(true);
    try {
      const r = await fetch('/api/core/skills/poc_data_inject/execute', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_paths: [] }),
      });
      setInjectResult(await r.json());
    } catch {}
    setLoading(false);
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader><span className="text-sm font-medium">加载行业模板</span></CardHeader>
        <CardContent>
          <div className="grid grid-cols-4 gap-2">
            {templates.map(t => (
              <button key={t.key}
                onClick={() => loadTemplate(t.key)}
                disabled={loading}
                className={`p-3 rounded-md border text-left text-xs transition-colors ${
                  profile === t.key ? 'border-blue-500 bg-blue-500/10' : 'border-gray-700 hover:border-gray-500'
                }`}>
                <div className="text-gray-200 font-medium">{t.key.replace('poc-', '')}</div>
                <div className="text-gray-500">{t.description?.slice(0, 40)}</div>
              </button>
            ))}
          </div>
          {profile && <p className="text-xs text-green-400 mt-2">✓ 当前 Profile: poc-{profile}</p>}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><span className="text-sm font-medium">注入客户数据</span></CardHeader>
        <CardContent className="space-y-2">
          <p className="text-xs text-gray-500">
            支持 PDF、CSV、Excel、TXT、Markdown — 拖入文件后自动解析注入 kb/poc 知识库
          </p>
          <Button variant="default" size="sm" onClick={quickInject} loading={loading}>
            <Send className="w-3.5 h-3.5 mr-1" />执行数据注入
          </Button>
          {injectResult && (
            <div className="text-xs space-y-1 mt-2">
              <p className="text-gray-300">
                状态: {injectResult.status} | 文件: {injectResult.total_files || 0} | 记录: {injectResult.records || 0}
              </p>
              {(injectResult.errors || []).length > 0 && (
                <div className="text-red-400">错误: {(injectResult.errors || []).slice(0, 3).join('; ')}</div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><span className="text-sm font-medium">POC 操作手册</span></CardHeader>
        <CardContent>
          <div className="text-xs text-gray-400 space-y-1">
            <p>1. 加载行业模板 → 系统自动配置 Agent</p>
            <p>2. 注入客户数据 (PDF/Excel/CSV/TXT) → kb/poc 可检索</p>
            <p>3. 打开 Agent 对话 → 问"我们的X数据如何？" → AI 即时回答</p>
            <p>4. 如需离线部署 → Tab 2 "部署管理" → 打包 → 客户现场安装</p>
            <p className="text-gray-600 mt-1">详见 docs/fde/fde-poc-playbook.md</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

// ═══════════════════════════════════════════════════════════
// ⑥ 评测护栏 — 灰度发布 (Canary Release)
// ═══════════════════════════════════════════════════════════
