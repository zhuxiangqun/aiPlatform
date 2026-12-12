/**
 * 计划交接文案：domain_new 与「选业务域」同页签时勿写成「去评估域/去选业务域」误导。
 */
import { describe, expect, it } from 'vitest';
import { buildPrimaryAction, nextStepDestination } from './FdePlanShell';

describe('nextStepDestination', () => {
  it('domain_new 不带「评估域」页签后缀', () => {
    const s = nextStepDestination({
      id: 'domain_new',
      title: '新建域（插段）',
      fde_tab: 'capability',
    });
    expect(s).toContain('新建域');
    expect(s).not.toMatch(/页签「评估域」/);
  });

  it('普通阶段可带页签名', () => {
    const s = nextStepDestination({
      id: 'fde3',
      title: '③ 问题重构',
      fde_tab: 'assess',
    });
    expect(s).toMatch(/问题重构/);
    expect(s).toMatch(/页签「问题重构」|「③ 问题重构」/);
  });
});

describe('buildPrimaryAction handoff', () => {
  it('交接下一步为 domain_new 时不写去评估域', () => {
    const msg = buildPrimaryAction({
      hasPlan: true,
      isHandoff: true,
      focus: { id: 'domain_new', title: '新建域（插段）', fde_tab: 'capability' },
      next: { id: 'domain_new', title: '新建域（插段）', fde_tab: 'capability' },
      openTitles: [],
    });
    expect(msg).toMatch(/去下一步/);
    expect(msg).toMatch(/新建域/);
    expect(msg).not.toMatch(/进入「评估域」/);
    expect(msg).not.toMatch(/页签「评估域」/);
    expect(msg).toMatch(/深链先别点/);
  });
});
