import { describe, expect, it } from 'vitest';
import {
  filterConcreteGapPoints,
  formatL1SkippedMessage,
  shouldShowAdoptReject,
} from './prereviewPanelHelpers';

describe('formatL1SkippedMessage', () => {
  it('distinguishes unconfigured vs endpoint_down', () => {
    expect(formatL1SkippedMessage('ollaya_endpoint_unconfigured')).toContain(
      '未配置',
    );
    expect(formatL1SkippedMessage('endpoint_empty')).toContain('未配置');
    const down = formatL1SkippedMessage('endpoint_down', 'connection refused');
    expect(down).toContain('未就绪');
    expect(down).not.toContain('未配置');
  });

  it('keeps timeout / judge_off wording', () => {
    expect(formatL1SkippedMessage('judge_off')).toContain('已关闭');
    expect(formatL1SkippedMessage('timeout', '5000ms')).toContain('超时');
  });
});

describe('filterConcreteGapPoints', () => {
  it('drops qualitative fallback shared across artifacts', () => {
    expect(
      filterConcreteGapPoints([
        'structured check found no concrete id/title gaps (qualitative; open full text vs upstream)',
      ]),
    ).toEqual([]);
    expect(
      filterConcreteGapPoints([
        "confirmed baseline FR 'FR-2 · transcribe' not found in artifact under review",
        'structured check found no concrete id/title gaps (qualitative; open full text vs upstream)',
      ]),
    ).toEqual([
      "confirmed baseline FR 'FR-2 · transcribe' not found in artifact under review",
    ]);
  });
});

describe('shouldShowAdoptReject', () => {
  it('hides when L0 approve and L1 skipped (screenshot regression)', () => {
    expect(
      shouldShowAdoptReject({
        hitlActions: true,
        feedbackBlob: 'L0 ok\nL1 skipped: endpoint_down',
        l1Status: 'skipped',
        l1Choice: undefined,
        recommendation: 'approve',
      }),
    ).toBe(false);
  });

  it('shows when L1 revise/reject with usable status', () => {
    expect(
      shouldShowAdoptReject({
        hitlActions: true,
        feedbackBlob: 'MUST fix…',
        l1Status: 'ok',
        l1Choice: 'revise',
        recommendation: 'approve',
      }),
    ).toBe(true);
  });

  it('hides for weak L1 or missing blob/actions', () => {
    expect(
      shouldShowAdoptReject({
        hitlActions: true,
        feedbackBlob: 'x',
        weakL1: true,
        l1Status: 'ok',
        l1Choice: 'reject',
        recommendation: 'approve',
      }),
    ).toBe(false);
    expect(
      shouldShowAdoptReject({
        hitlActions: false,
        feedbackBlob: 'x',
        l1Status: 'ok',
        l1Choice: 'reject',
      }),
    ).toBe(false);
  });
});
