import React from 'react';

type Variant = 'detail' | 'factory';

/**
 * 工厂交付三档对照——用户动手处可见，避免「部署=全套 Core」误解。
 */
export const DeliveryTiersHint: React.FC<{ variant?: Variant; className?: string }> = ({
  variant = 'detail',
  className = '',
}) => {
  const compact = variant === 'factory';
  return (
    <details
      className={`rounded-lg border border-dark-border/70 bg-dark-card/50 px-3 py-2 text-xs text-gray-400 ${className}`}
      open={!compact}
    >
      <summary className="cursor-pointer select-none text-gray-300 hover:text-gray-100 font-medium">
        {compact
          ? '厂外怎么跑？三种交付（点开对照）'
          : '交付怎么选？独立 App · Pi-only · Pi + 混合回连'}
      </summary>
      <div className="mt-2 space-y-2 text-gray-500 leading-relaxed">
        <p>
          工厂产出与工作区数字员工都可按档位带走。
          <span className="text-gray-400"> 部署≠自带 Core</span>
          ；企业记忆/门禁/知识在平台侧，不搬进客户包。
        </p>
        <ul className="list-disc pl-4 space-y-1.5">
          <li>
            <span className="text-green-300/90">独立 App</span>
            （项目「部署到 App」+「启动」）：FastAPI/页面业务壳；
            智能需调 Agent/平台 API，直连模型无 Envelope。
          </li>
          <li>
            <span className="text-violet-300/90">Pi-only</span>
            ：项目详情「导出 Pi」，或工作区 Agent 详情「导出 Pi 包」；
            客户不装全栈也能跑 SOP/skills；无企业治理厚度。
          </li>
          <li>
            <span className="text-amber-300/90">Pi + 混合回连</span>
            ：同一 Pi 壳 + 平台 URL/企业开关；权限/记忆/知识/审计回连 aiPlat。
          </li>
        </ul>
        {!compact && (
          <p className="text-[11px] text-gray-600">
            平台内跑数字员工 = 完整 Core；交给用户请用上方 Pi 导出（非交管理端）。
            详规：packages/aiplat-pi-runtime/docs/HYBRID_ENTERPRISE.md
          </p>
        )}
        {compact && (
          <p className="text-[11px] text-gray-600">
            项目：详情里「部署 / 导出 Pi / 启动」。工作区 Agent：打开详情 →「导出 Pi 包」。
          </p>
        )}
      </div>
    </details>
  );
};

export default DeliveryTiersHint;
