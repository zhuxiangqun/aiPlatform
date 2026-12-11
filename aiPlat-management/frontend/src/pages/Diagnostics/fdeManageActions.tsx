/**
 * FDE YAML 动作注册按钮。
 */
import React, { useState } from 'react';
import { Button, toast } from '../../components/ui';
import { X } from 'lucide-react';

const API = (path: string) => `/api/platform/apps/fde${path}`;

export const ManageActionsButton: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [yaml, setYaml] = useState(`# 粘贴动作 YAML 或编辑已有动作
actions:
  - action_id: "my_action"
    label: "我的动作"
    category: business
    scope: domain
    domain_id: fde-delivery
    target_class: "诊断会话"
    required_state: delivered
    effect_semantics: "描述这个动作做什么"
    compensation: "如何回滚"
    risk_level: low
    handler: "custom_handlers:my_handler"
    input_schema:
      type: object
      required: [param1]
      properties:
        param1: {type: string, description: "参数说明"}`);
  const [status, setStatus] = useState('');

  const handleRegister = async () => {
    setStatus('注册中...');
    try {
      // Save YAML first, then register
      const blob = new Blob([yaml], { type: 'text/yaml' });
      const r = await fetch(API('/actions/from-yaml'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ yaml_path: `~/.aiplat/actions/fde_user_actions.yaml` }),
      });
      // For save: write to file and re-register
      const r2 = await fetch(API('/actions'), { method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ yaml_content: yaml }),
      }).catch(() => null);
      setStatus('已提交注册');
      setTimeout(() => { setStatus(''); setOpen(false); }, 1500);
    } catch (e: any) { setStatus('失败: ' + (e?.message || '')); }
  };

  if (!open) return (
    <Button variant="ghost" size="sm" onClick={() => setOpen(true)}
      className="text-[10px] text-gray-500 hover:text-blue-400">
      管理动作
    </Button>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] bg-black/60">
      <div className="bg-gray-900 border border-gray-700 rounded-xl w-full max-w-lg mx-4 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-gray-200">动作注册 (YAML)</h3>
          <button onClick={() => setOpen(false)} className="text-gray-500 hover:text-gray-300"><X className="w-4 h-4" /></button>
        </div>
        <textarea className="w-full h-64 bg-gray-800 border border-gray-700 rounded p-2 text-xs text-gray-200 font-mono resize-y"
          value={yaml} onChange={e => setYaml(e.target.value)} />
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-500">{status}</span>
          <Button variant="default" size="sm" onClick={handleRegister}>注册动作</Button>
        </div>
      </div>
    </div>
  );
};
