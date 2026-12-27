import { describe, expect, it } from 'vitest';
import {
  humanizeBlameReason,
  humanizeTrueTestBugTitle,
  humanizeTrueTestFix,
  humanizeTrueTestReason,
  summarizeBlameReasonsForAgent,
} from './trueTestPlain';

describe('trueTestPlain', () => {
  it('humanizes no_platform_handler reason', () => {
    const out = humanizeTrueTestReason(
      'no_platform_handler:videosense_orchestrator; prompt_skill_skip_structured_asserts:videosense_orchestrator; no_platform_handler',
    );
    expect(out).toMatch(/找不到可执行能力/);
    expect(out).toMatch(/提示词技能/);
    expect(out).not.toMatch(/no_platform_handler:/);
  });

  it('humanizes unknown_platform_assert failures', () => {
    const out = humanizeTrueTestReason('', [
      'unknown_platform_assert:platform.result.contains',
      'unknown_platform_assert:platform.result.contains',
    ]);
    expect(out).toMatch(/还不认识的检查/);
    expect(out).not.toMatch(/unknown_platform_assert/);
  });

  it('humanizes legacy suggested_fix', () => {
    const fix = humanizeTrueTestFix(
      "按 asserts/execution=platform_check 修复对应 Skill/页面接线或平台校验；failures=['unknown_platform_assert:platform.result.contains']",
    );
    expect(fix).toMatch(/测试用例|平台侧校验|不支持的检查/);
    expect(fix).not.toMatch(/asserts\/execution=/);
  });

  it('humanizes media handler fix jargon', () => {
    const fix = humanizeTrueTestFix(
      '将 Skill `videosense_orchestrator` 重命名/映射为平台媒体目录名（见 media_skill_handlers 目录）；或开启 quality_gate.normalize_media_skill_names 后重跑 agent_engineer。',
    );
    expect(fix).toMatch(/videosense_orchestrator/);
    expect(fix).not.toMatch(/media_skill_handlers/);
    expect(fix).not.toMatch(/quality_gate/);
  });

  it('humanizes bug titles', () => {
    expect(humanizeTrueTestBugTitle('平台无 handler: videosense_orchestrator')).toMatch(
      /缺少可执行能力/,
    );
  });

  it('summarizes blame reasons for an agent', () => {
    expect(humanizeBlameReason('no_platform_handler')).toMatch(/缺少可执行能力/);
    expect(humanizeBlameReason('agent_as_skill')).toMatch(/Agent 当成了 Skill/);
    expect(humanizeBlameReason('deterministic_media_remap')).toMatch(/技能与题意错绑/);
    expect(humanizeBlameReason('wrong_invoke_skill')).toMatch(/角色不一致/);
    expect(humanizeBlameReason('deterministic_invoke_skill_realign')).toMatch(/Path0 role/);
    const summary = summarizeBlameReasonsForAgent(
      [
        { owner_agent_id: 'agent_engineer', reason: 'no_platform_handler' },
        { owner_agent_id: 'agent_engineer', reason: 'no_platform_handler' },
        { owner_agent_id: 'agent_engineer', reason: 'missing_executable_capability' },
        { owner_agent_id: 'qa_agent', reason: 'unknown_assert_qa' },
      ],
      'agent_engineer',
    );
    expect(summary).toMatch(/缺少可执行能力/);
    expect(summary).toMatch(/（2）/);
    expect(summary).toMatch(/缺可执行能力/);
    expect(summary).not.toMatch(/测试断言/);
  });
});
