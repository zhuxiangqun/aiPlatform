import { describe, expect, it } from 'vitest';
import { FDE_GLOSSARY, fdeGlossaryPromptText } from './fdeGlossary';
import { FDE_STEP_DEFS, fdeStepsSpeakChain } from './fdeSteps';

describe('fdeGlossary', () => {
  it('covers 新建客户 and FDE workbench terms', () => {
    expect(FDE_GLOSSARY.length).toBeGreaterThan(5);
    const blob = fdeGlossaryPromptText();
    expect(blob).toMatch(/新建客户/);
    expect(blob).toMatch(/业务认知/);
    expect(blob).toMatch(/交付计划/);
    expect(blob).toMatch(/不依赖 hasDiagnosis|不必先跑问题重构/);
    expect(blob).toMatch(/Gate0/);
    expect(blob).toMatch(/应用工厂并行/);
    expect(blob).toMatch(/\/diagnostics\/fde/);
    expect(blob).not.toMatch(/没有新建客户/);
    expect(blob.endsWith('…')).toBe(false);
  });

  it('step names come from fdeSteps SSOT (no parallel 诊断/试点/部署 chain)', () => {
    const blob = fdeGlossaryPromptText();
    const chain = fdeStepsSpeakChain(' → ');
    expect(blob).toContain(chain);
    for (const s of FDE_STEP_DEFS) {
      expect(blob).toContain(s.plain);
    }
    expect(blob).toMatch(/问题重构/);
    expect(blob).toMatch(/验证价值/);
    expect(blob).toMatch(/平台离线包/);
    expect(blob).toMatch(/评测护栏/);
    expect(blob).toMatch(/验收移交/);
    // 旧平行简称不得作为步骤链主体
    expect(blob).not.toMatch(/再评估域、诊断、试点、部署/);
    expect(blob).not.toMatch(/③诊断.*④试点.*⑤部署/);
  });
});
