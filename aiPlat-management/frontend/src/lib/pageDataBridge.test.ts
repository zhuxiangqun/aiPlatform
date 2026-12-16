import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import {
  clearAssetAuditPageFields,
  clearPageData,
  clearSmokeEvalPageFields,
  consultantPageBundle,
  consultantPagePayload,
  fitPageMapJsonBlock,
  formatAuditIssueForPage,
  getPageData,
  pageDataToText,
  patchPageData,
  reportAssetAuditToPage,
  reportPageData,
  trimDomPageMap,
} from './pageDataBridge';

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

describe('reportPageData boundary', () => {
  const route = '/eval-boundary-test';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('throws in DEV when what/can dumped, but store keeps cleaned facts', () => {
    expect(() =>
      reportPageData(route, {
        what: '本页说明书',
        can: '请点这里',
        purpose: '评测中心',
      }),
    ).toThrow(/pageData boundary/);
    // 先剥键写入再 throw：顾问永不吃说明书键
    expect(getPageData(route)).toEqual({ purpose: '评测中心' });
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

  it('writes issue0 + skillId and preserves live facts across list refresh', () => {
    reportPageData(route, { totalSkills: 3, screen: '列表页' });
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

    reportPageData(route, { totalSkills: 4, screen: '列表页' });
    const after = getPageData(route)!;
    expect(after.totalSkills).toBe(4);
    expect(after.skillId).toBe('demo_skill');
    expect(after.issue0).toBeTruthy();

    clearAssetAuditPageFields(route);
    const cleared = getPageData(route)!;
    expect(cleared.issue0).toBeUndefined();
    expect(cleared.totalSkills).toBe(4);
  });
});

describe('consultantPageBundle DOM channel', () => {
  const route = '/diagnostics/fde';

  beforeEach(() => {
    (globalThis as any).window = (globalThis as any).window || {};
    (globalThis as any).window.__AIPLAT_PAGE_DATA__ = {};
  });

  afterEach(() => {
    clearPageData(route);
  });

  it('keeps live facts in pageData and DOM as structured sibling', () => {
    reportPageData(route, {
      activeTab: 'plan',
      deliveryPlanDoneStatus: '已生成计划，但未做完：本页完成度 12%',
      deliveryPlanNextStep: '已有计划：先核对阶段/诚实锁',
      planPrimaryAction: '首选：点「去下一步」进入「选业务域」。',
    });
    const bundle = consultantPageBundle(route, 4000);
    expect(bundle.pageData).toMatch(/交付计划下一步|先核对/);
    expect(bundle.pageData).not.toMatch(/本页名词解释/);
    expect(bundle.pageData).not.toMatch(/页面地图JSON:/);
    expect(bundle.dom).toBeTruthy();
    expect(bundle.dom?.route || route).toContain('/diagnostics/fde');
  });

  it('trimDomPageMap never emits invalid structure', () => {
    const map = {
      route: '/diagnostics/fde',
      headings: ['应用工厂', '审批'],
      buttons: Array.from({ length: 40 }, (_, i) => ({
        label: i < 3 ? ['审批', '部署', '智能澄清'][i] : `按钮${i}`,
        zone: i < 3 ? 'toolbar' : 'main',
      })),
      fields: Array.from({ length: 20 }, (_, i) => ({ label: `字段${i}`, value: 'x'.repeat(40) })),
      tabs: [{ label: '计划' }, { label: '诊断' }],
      dialogs: [{ title: '确认' }],
    };
    const trimmed = trimDomPageMap(map, 280);
    expect(trimmed.buttons.some((b) => b.label === '审批')).toBe(true);
    expect(trimmed.trimmed).toBe(true);
    const block = fitPageMapJsonBlock(map, 280);
    expect(() => JSON.parse(block.slice('页面地图JSON:'.length))).not.toThrow();
  });

  it('anchors route/label/purpose in pageData text', () => {
    reportPageData(route, { deliveryPlanProgressPct: 12 });
    const payload = consultantPagePayload(route, 4000);
    expect(payload).toMatch(/路由:\s*\/diagnostics\/fde/);
    expect(payload).toMatch(/页名:/);
    expect(payload).toMatch(/本页目的:/);
    expect(payload).not.toMatch(/页面地图JSON:/);
  });

  it('keeps planPrimaryAction under payload budget without glossary', () => {
    reportPageData(route, {
      activeTab: 'plan',
      planHandoff: true,
      planPrimaryAction: '首选：点「去下一步」进入「选业务域」。打开交付计划只是回看。',
      planNextPhase: '选业务域',
      screen: '你在 FDE 计划驾驶舱。' + 'x'.repeat(200),
    });
    const payload = consultantPagePayload(route);
    expect(payload).toMatch(/本屏首选去向|去下一步/);
    expect(payload).toMatch(/选业务域/);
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

  it('keeps diagnosisPending* after parent reportPageData refresh', () => {
    reportPageData(route, { activeTab: 'assess', hasDiagnosis: true });
    patchPageData(route, {
      hasDiagnosisReport: true,
      diagnosisPendingConfirmCount: 2,
      diagnosisPendingConfirmSummary: '1) 痛点优先级 | 2) 数据驻留',
    });
    reportPageData(route, { activeTab: 'assess', hasDiagnosis: true });
    const after = getPageData(route)!;
    expect(after.hasDiagnosisReport).toBe(true);
    expect(after.diagnosisPendingConfirmCount).toBe(2);
    expect(String(after.diagnosisPendingConfirmSummary)).toMatch(/痛点优先级/);
  });

  it('prioritizes diagnosisPending* before truncation in pageDataToText', () => {
    const data = {
      screen: 'x'.repeat(800),
      activeTab: 'assess',
      hasDiagnosisReport: true,
      diagnosisPendingConfirmCount: 2,
      diagnosisPendingConfirmSummary:
        '1) 痛点优先级是否与表单一致 | 2) 现有系统与数据驻留要求',
    };
    const text = pageDataToText(data, 280);
    expect(text).toMatch(/诊断报告待确认/);
    expect(text).toMatch(/痛点优先级/);
  });

  it('labels AI-Native F-pack fields for Xiaozhu pageData', () => {
    reportPageData(route, {
      fdeOntologyLayersBrief: 'AI-Native三层未齐：缺控制层',
      fdeLegacyBoundaryBrief: '旁路不替代：与 CRM/ERP 长期并存',
      fdeAiNativeHonestyGate: '禁宣称AI-Native生产闭环：缺结果签收席',
      fdeBackpropBrief: '未见现场回灌草稿（Context/Tool/停人/可进生产）',
      fdeSquadRolesSummary: '拼组未齐：缺结果签收席',
      fdeEntryThreeBrief: '进场三问未齐：缺错到哪',
      fdeAgentEntryThreeWarn: '本步标为可交 Agent，但进场三问未齐',
      fdeFieldObsBrief: '未见现场观察草稿（谁在哪做/绕开/痛点/验收句）',
      fdeFieldObsWarn: '本步主缺口是翻译，但未见现场观察',
    });
    const text = pageDataToText(getPageData(route)!, 1600);
    expect(text).toMatch(/AI-Native三层摘要/);
    expect(text).toMatch(/CRM\/ERP旁路边界/);
    expect(text).toMatch(/AI-Native生产诚实门/);
    expect(text).toMatch(/现场回灌摘要/);
    expect(text).toMatch(/拼组认领摘要/);
    expect(text).toMatch(/进场三问摘要/);
    expect(text).toMatch(/可交Agent但三问未齐警示/);
    expect(text).toMatch(/现场观察摘要/);
    expect(text).toMatch(/翻译缺现场观察警示/);
    expect(text).toMatch(/禁宣称/);
  });

  it('keeps diagnosisPending* across shell reportPageData without clear-on-deps', () => {
    // 模拟：评估页 patch → 壳层刷新（切计划驾驶舱）→ 摘要仍在
    patchPageData(route, {
      hasDiagnosisReport: true,
      diagnosisPendingConfirmCount: 2,
      diagnosisPendingConfirmSummary: '1) 痛点优先级 | 2) 数据驻留',
    });
    reportPageData(route, {
      activeTab: 'plan',
      navMode: 'focus',
      hasDiagnosis: true,
      hasDiagnosisReport: true,
      diagnosisPendingConfirmCount: 2,
      diagnosisPendingConfirmSummary: '1) 痛点优先级 | 2) 数据驻留',
    });
    const text = pageDataToText(getPageData(route), 600);
    expect(text).toMatch(/痛点优先级/);
    expect(text).toMatch(/数据驻留/);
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

  it('strips retired *HowTo keys on patch (canvas SSOT retired)', () => {
    reportPageData(route, {
      screen: '业务说明书壳',
      deliveryPlanProgressPct: 12,
    });
    try {
      patchPageData(route, {
        structureHowTo: '把手拖线=新建关系',
        fillRelationHowTo: '先去结构补关系',
      });
    } catch {
      // DEV 态 assert 会 throw；生产态只剥键写入
    }
    const after = getPageData(route)!;
    expect(after.structureHowTo).toBeUndefined();
    expect(after.fillRelationHowTo).toBeUndefined();
    const text = pageDataToText(after, 5600);
    expect(text).not.toMatch(/结构怎么改|补关系怎么做/);
    expect(text).toMatch(/业务说明书壳|12/);
  });

  it('keeps domainRequiredFieldsHint for doc-gen field questions', () => {
    const fieldsHint =
      '面试会话：session_id、candidate_id、position | 求职者：seeker_id、name、desired_position';
    reportPageData(route, {
      screen: '从文档生成',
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

  it('preserves domainClassNames after parent refresh; does not keep *HowTo', () => {
    reportPageData(route, {
      screen: '业务说明书壳',
    });
    patchPageData(route, {
      domainClassNames: 'JobSeeker',
    });
    reportPageData(route, {
      screen: '业务说明书壳刷新',
    });
    const after = getPageData(route)!;
    expect(after.screen).toBe('业务说明书壳刷新');
    expect(after.domainClassNames).toBe('JobSeeker');
    expect(after.structureHowTo).toBeUndefined();
  });
});
