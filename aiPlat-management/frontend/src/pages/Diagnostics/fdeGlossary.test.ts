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
    expect(blob).toMatch(/业务域/);
    expect(blob).toMatch(/选业务域/);
    expect(blob).toMatch(/建议业务域|已选业务域/);
    expect(blob).toMatch(/不依赖 hasDiagnosis|不必先跑问题重构/);
    expect(blob).toMatch(/Gate0/);
    expect(blob).toMatch(/应用工厂并行/);
    expect(blob).toMatch(/\/diagnostics\/fde/);
    expect(blob).not.toMatch(/没有新建客户/);
    expect(blob).toMatch(/点法以本轮 DOM|DOM 地图/);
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

  it('scopes 出计划 vs 进场 and domain≠customer (no click-howto catalog)', () => {
    const blob = fdeGlossaryPromptText();
    expect(blob).toMatch(/不必先跑问题重构|不依赖 hasDiagnosis/);
    expect(blob).toMatch(/进场确认不算|不要把进场确认算进/);
    expect(blob).toMatch(/域名≠客户|不是客户档案/);
    expect(blob).toMatch(/扫描领域进化/);
    expect(blob).toMatch(/已生成≠做完|deliveryPlanDoneStatus/);
    expect(blob).toMatch(/诚实锁/);
    expect(blob).toMatch(/部署模式|已填\/已写入/);
    expect(blob).toMatch(/不存规格原文|不落盘/);
    expect(blob).toMatch(/Vault.*≠|≠计划规格|≠自动引用/);
    // 点法交给 DOM；glossary 不再堆「打开→点××」目录
    expect(blob).not.toMatch(/打开「交付计划」→「上传文件」点「清除已载入」/);
    expect(blob).not.toMatch(/优先说：选客户、贴需求、生成计划、勾选进场确认/);
  });

  it('进场三问 SSOT is EntryThree (EntryTriad never shipped)', () => {
    const blob = fdeGlossaryPromptText();
    expect(blob).toMatch(/进场三问/);
    expect(blob).toMatch(/EntryThree/);
    expect(blob).toMatch(/EntryTriad.*未合入|未合入.*EntryTriad/);
    const entry = FDE_GLOSSARY.find((e) => e.term === '可编程性与场景Eval');
    expect(entry?.aliases).toEqual(
      expect.arrayContaining(['进场三问', 'EntryThree', 'EntryTriad']),
    );
  });
});

