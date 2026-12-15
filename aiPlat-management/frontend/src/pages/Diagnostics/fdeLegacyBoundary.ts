/**
 * CRM/ERP 旁路边界契约 — 配置外置，禁止叙事成「替代主系统」。
 */
import boundaryJson from './fdeLegacyBoundary.json';

export type LegacyBoundaryDef = {
  stance: string;
  aiNativeOwns: string[];
  legacyKeeps: string[];
  neverClaim: string[];
};

export function loadLegacyBoundary(): LegacyBoundaryDef {
  return {
    stance: String(boundaryJson.stance || '').trim(),
    aiNativeOwns: Array.isArray(boundaryJson.aiNativeOwns)
      ? boundaryJson.aiNativeOwns.map(String)
      : [],
    legacyKeeps: Array.isArray(boundaryJson.legacyKeeps)
      ? boundaryJson.legacyKeeps.map(String)
      : [],
    neverClaim: Array.isArray(boundaryJson.neverClaim)
      ? boundaryJson.neverClaim.map(String)
      : [],
  };
}

/** pageData 短摘要 ≤100 字。 */
export function formatLegacyBoundaryBrief(def?: LegacyBoundaryDef): string {
  const d = def || loadLegacyBoundary();
  return (d.stance || '旁路不替代 CRM/ERP').slice(0, 100);
}
