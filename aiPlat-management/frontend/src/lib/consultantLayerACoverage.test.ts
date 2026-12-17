/**
 * Layer A 加深路由必须接线 reportPageData — 防止小朱假阴性（如「没有新建客户」）。
 * 不要求名词表文件；词义走知识层。
 */
import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { LAYER_A_DEEP_ROUTES } from './consultantLayerARoutes';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SRC_ROOT = path.resolve(HERE, '..');

function listSourceFiles(dir: string, out: string[] = []): string[] {
  for (const name of fs.readdirSync(dir)) {
    if (name === 'node_modules' || name === 'dist' || name.startsWith('.')) continue;
    const p = path.join(dir, name);
    const st = fs.statSync(p);
    if (st.isDirectory()) listSourceFiles(p, out);
    else if (/\.(tsx?|jsx?)$/.test(name) && !name.endsWith('.test.ts') && !name.endsWith('.test.tsx')) {
      out.push(p);
    }
  }
  return out;
}

function corpus(): string {
  return listSourceFiles(SRC_ROOT)
    .map((f) => fs.readFileSync(f, 'utf8'))
    .join('\n');
}

describe('consultant Layer A deep-route coverage', () => {
  it('every LAYER_A_DEEP_ROUTES route has reportPageData(route) in frontend src', () => {
    const text = corpus();
    const missing: string[] = [];
    for (const { route, label } of LAYER_A_DEEP_ROUTES) {
      const re = new RegExp(
        `reportPageData\\(\\s*['"]${route.replace(/\//g, '\\/')}['"]`,
      );
      if (!re.test(text)) missing.push(`${route} (${label})`);
    }
    expect(missing, `missing reportPageData for:\n${missing.join('\n')}`).toEqual([]);
  });

  it('FDE step names SSOT lives in fdeSteps.ts', () => {
    const steps = path.join(SRC_ROOT, 'pages/Diagnostics/fdeSteps.ts');
    const body = fs.readFileSync(steps, 'utf8');
    expect(body).toMatch(/问题重构/);
    expect(body).toMatch(/验证价值/);
    expect(body).toMatch(/平台离线包/);
    expect(body).toMatch(/评测护栏/);
    expect(body).toMatch(/验收移交/);
  });
});
