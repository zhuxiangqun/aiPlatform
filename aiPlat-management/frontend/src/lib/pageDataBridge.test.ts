import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import {
  clearAssetAuditPageFields,
  clearPageData,
  clearSmokeEvalPageFields,
  consultantPagePayload,
  formatAuditIssueForPage,
  getPageData,
  pageDataToText,
  patchPageData,
  reportAssetAuditToPage,
  reportPageData,
} from './pageDataBridge';
import { fdeGlossaryPromptText } from '../pages/Diagnostics/fdeGlossary';

describe('formatAuditIssueForPage', () => {
  it('uses Chinese suggestion instead of truncated English message', () => {
    const line = formatAuditIssueForPage({
      severity: 'error',
      category: 'unrealized_side_effect',
      message:
        "SIDE_EFFECT_UNREALIZED: skill declares mutating effects/permissions ['inferred:upload'] but execution_type=prompt has no handler.py, registered tools or MCP",
      suggestion:
        '真上传：点「去安装 Tool」或「去安装 MCP」，装好后回本页勾选并保存。不真传：点「改成只出文案」。一键不会编 handler.py 或假 play_url。',
      create_brief: { must_have: '名称含 oss/upload' },
    });
    expect(line).toContain('error/unrealized_side_effect');
    expect(line).toContain('去安装 Tool');
    expect(line).toContain('应具备:名称含 oss/upload');
    expect(line).not.toMatch(/registe/);
    expect(line).not.toContain('SIDE_EFFECT_UNREALIZED');
  });
});

describe('reportAssetAuditToPage', () => {
  const route = '/workspace/skills';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('writes issue0 + skillId and preserves guideGlossary across list refresh', () => {
    reportPageData(route, { guideGlossary: 'Skill=可复用动作', totalSkills: 3 });
    reportAssetAuditToPage({
      route,
      kind: 'skill',
      id: 'demo_skill',
      name: 'demo',
      result: {
        summary: { errors: 1, warnings: 0, info: 0, total: 1, health: 'warn' },
        issues: [
          {
            severity: 'error',
            category: 'unrealized_side_effect',
            suggestion: '点「改成只出文案」',
          },
        ],
      },
    });
    const mid = getPageData(route)!;
    expect(mid.skillId).toBe('demo_skill');
    expect(String(mid.issue0)).toMatch(/改成只出文案/);
    expect(mid.guideGlossary).toBe('Skill=可复用动作');

    reportPageData(route, { guideGlossary: 'Skill=可复用动作', totalSkills: 4 });
    const after = getPageData(route)!;
    expect(after.totalSkills).toBe(4);
    expect(after.skillId).toBe('demo_skill');
    expect(after.issue0).toBeTruthy();

    clearAssetAuditPageFields(route);
    const cleared = getPageData(route)!;
    expect(cleared.issue0).toBeUndefined();
    expect(cleared.guideGlossary).toBe('Skill=可复用动作');
    expect(pageDataToText(cleared)).toMatch(/本页名词解释|guideGlossary/);
  });
});

describe('FDE guideGlossary reaches 小朱 payload', () => {
  const route = '/diagnostics/fde';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('keeps Gate0 and 应用工厂并行 inside consultantPagePayload', () => {
    const gloss = fdeGlossaryPromptText(2800);
    reportPageData(route, {
      activeTab: 'plan',
      guideGlossary: gloss,
      deliveryPlanGate0HowTo: '进场前锁定部署模式后手勾',
      deliveryPlanFactoryHowTo: '打开 /app/factory 并行建项目',
    });
    const text = pageDataToText(getPageData(route), 3200);
    expect(text).toMatch(/Gate0/);
    expect(text).toMatch(/应用工厂并行/);
    const payload = consultantPagePayload(route, 4000);
    expect(payload).toMatch(/Gate0/);
    expect(payload).toMatch(/应用工厂并行|\/app\/factory/);
  });

  it('keeps planPrimaryAction with consultantGuides under payload budget', () => {
    const guides = [
      {
        id: 'where_to_go',
        when: ['去哪里', '为好'],
        about: ['去向'],
        require_any: ['为好'],
        answer_from: ['本屏首选去向'],
        append: '只推本屏首选去向。',
      },
    ];
    reportPageData(route, {
      activeTab: 'plan',
      consultantGuides: guides,
      guideGlossary: fdeGlossaryPromptText(2800),
      planHandoff: true,
      planPrimaryAction: '首选：点「去下一步」进入「评估域」。打开交付计划只是回看。',
      planNextPhase: '评估域',
      screen: '你在 FDE 计划驾驶舱。' + 'x'.repeat(200),
    });
    const payload = consultantPagePayload(route);
    expect(payload).toMatch(/页面答法包|consultantGuides|where_to_go/);
    expect(payload).toMatch(/本屏首选去向|去下一步/);
    expect(payload).toMatch(/评估域/);
  });
});

describe('deliveryPlan tab patch preservation', () => {
  const route = '/diagnostics/fde';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('keeps deliveryPlan* after parent reportPageData refresh', () => {
    reportPageData(route, {
      activeTab: 'plan',
      hasDiagnosis: false,
      deliveryPlanNeedsDiagnosis: false,
    });
    patchPageData(route, {
      deliveryPlanReadyToGenerate: true,
      deliveryPlanRequirementChars: 120,
      deliveryPlanNextStep: '点本页「生成计划」按钮（不需要先跑问题重构/诊断）',
    });
    reportPageData(route, {
      activeTab: 'plan',
      hasDiagnosis: false,
      deliveryPlanNeedsDiagnosis: false,
    });
    const after = getPageData(route)!;
    expect(after.deliveryPlanReadyToGenerate).toBe(true);
    expect(after.deliveryPlanRequirementChars).toBe(120);
    expect(String(after.deliveryPlanNextStep)).toMatch(/生成计划/);
    expect(after.deliveryPlanNeedsDiagnosis).toBe(false);
  });
});

describe('eval smoke page fields', () => {
  const route = '/eval';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('preserves smokeIssue* across EvalCenter reportPageData refresh', () => {
    reportPageData(route, { selectedTab: 'agents', pending: 10 });
    patchPageData(route, {
      smokeSummary: 'fail=1,warn=2',
      smokeIssue0: 'fail|task_result|任务结果|原因:未完成|对策:去单卷|卷:default/normal',
      smokeHint: '按 smokeIssue* 答',
    });
    reportPageData(route, { selectedTab: 'agents', pending: 11 });
    const after = getPageData(route)!;
    expect(after.pending).toBe(11);
    expect(after.smokeIssue0).toMatch(/task_result/);
    expect(pageDataToText(after)).toMatch(/smokeIssue0/);

    clearSmokeEvalPageFields(route);
    const cleared = getPageData(route)!;
    expect(cleared.smokeIssue0).toBeUndefined();
    expect(cleared.selectedTab).toBe('agents');
  });
});

describe('canvas howto SSOT survives shell reportPageData', () => {
  const route = '/knowledge/business';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('keeps fillRelationHowTo in pageDataToText under full business pack budget', () => {
    reportPageData(route, {
      screen: '业务说明书壳',
      guideGlossary: '结构=…'.repeat(200),
      consultantGuides: [{ id: 'paths_fill_relation', hard: true, when: ['补关系'], answer_from: ['补关系怎么做'], append: '短纠偏' }],
    });
    patchPageData(route, {
      structureHowTo: '把手拖线=新建关系',
      plotHowTo: '点保存情节',
      reasoningPathHowTo: '点下一跳',
      fillRelationHowTo: '先去结构补关系=从链尾把手拖到目标类',
    });
    const text = pageDataToText(getPageData(route)!, 5600);
    expect(text).toMatch(/补关系怎么做/);
    expect(text).toContain('先去结构补关系=从链尾把手拖到目标类');
    expect(text).toMatch(/推理路径怎么改/);
    expect(text).toMatch(/结构怎么改/);
  });

  it('keeps domainRequiredFieldsHint ahead of long glossary for doc-gen field questions', () => {
    // 字段题不再 hard 答法包；hint 仍作为 pageData 线索供 Agent/Skill 使用
    const fieldsHint =
      '面试会话：session_id、candidate_id、position | 求职者：seeker_id、name、desired_position';
    reportPageData(route, {
      screen: '从文档生成',
      guideGlossary: '从文档生成=对象清单与关系…'.repeat(180),
      consultantGuides: [],
    });
    patchPageData(route, {
      domainRequiredFieldsHint: fieldsHint,
      docGenSampleHeaders: 'class,name,session_id,candidate_id,position',
    });
    const text = pageDataToText(getPageData(route)!, 5600);
    expect(text).toMatch(/本域必填字段/);
    expect(text).toContain('session_id');
    expect(text).toContain('candidate_id');
    expect(text).toMatch(/从文档表示例表头/);
  });

  it('keeps structureHowTo/plotHowTo/reasoningPathHowTo/fillRelationHowTo after parent refresh', () => {
    reportPageData(route, {
      screen: '业务说明书壳',
      guideGlossary: '结构=…',
      consultantGuides: [],
    });
    patchPageData(route, {
      structureHowTo: '把手拖线=新建关系',
      plotHowTo: '点保存情节',
      reasoningPathHowTo: '点下一跳',
      fillRelationHowTo: '先去结构补关系=…',
      domainClassNames: 'JobSeeker',
    });
    reportPageData(route, {
      screen: '业务说明书壳刷新',
      guideGlossary: '结构=…',
      consultantGuides: [],
    });
    const after = getPageData(route)!;
    expect(after.screen).toBe('业务说明书壳刷新');
    expect(after.structureHowTo).toBe('把手拖线=新建关系');
    expect(after.plotHowTo).toBe('点保存情节');
    expect(after.reasoningPathHowTo).toBe('点下一跳');
    expect(after.fillRelationHowTo).toBe('先去结构补关系=…');
    expect(after.domainClassNames).toBe('JobSeeker');
    const text = pageDataToText(after, 4000);
    expect(text).toMatch(/结构怎么改/);
    expect(text).toMatch(/情节怎么改/);
    expect(text).toMatch(/推理路径怎么改/);
    expect(text).toMatch(/补关系怎么做/);
  });
});
