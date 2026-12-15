import { describe, expect, it } from 'vitest';
import {
  extractDiagnosisPendingConfirms,
  formatDiagnosisPendingSummary,
  reportHasPendingConfirmSection,
} from './fdeDiagnosisPending';

describe('fdeDiagnosisPending', () => {
  const report = `## 第一层
### 8. 风险与待确认
- 痛点优先级是否与表单一致（待确认）
- 现有系统与数据驻留要求（待确认）
- 域「ai-interview」推理路径补齐计划（待确认）
`;

  it('detects pending section by semantics not fixed number', () => {
    expect(reportHasPendingConfirmSection(report)).toBe(true);
    expect(reportHasPendingConfirmSection('### 待确认问题清单\n- a')).toBe(true);
    expect(reportHasPendingConfirmSection('### 3. 风险与待确认\n- a')).toBe(true);
    expect(reportHasPendingConfirmSection('无此节')).toBe(false);
  });

  it('extracts bullets from pending section', () => {
    const items = extractDiagnosisPendingConfirms(report);
    expect(items.length).toBe(3);
    expect(items[0]).toContain('痛点优先级');
    expect(items.join('')).not.toContain('（待确认）');
  });

  it('formats short summary without Chinese semicolon', () => {
    const s = formatDiagnosisPendingSummary(['甲', '乙'], 80);
    expect(s).toContain('1) 甲');
    expect(s).toContain('2) 乙');
    expect(s).toContain(' | ');
    expect(s).not.toContain('；');
  });

  it('extracts from title variants without section 8', () => {
    const alt = `## 落地
### 待确认事项
- 评分口径是否可本地化（待确认）
`;
    expect(extractDiagnosisPendingConfirms(alt)[0]).toMatch(/评分口径/);
  });

  it('falls back to inline （待确认） marks', () => {
    const loose = `## 建议
1. 数据驻留策略（待确认）
2. 一期范围边界（待确认）
`;
    const items = extractDiagnosisPendingConfirms(loose);
    expect(items.length).toBeGreaterThanOrEqual(2);
    expect(items.join('')).toMatch(/数据驻留/);
  });
});
