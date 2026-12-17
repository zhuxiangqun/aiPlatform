import { describe, expect, it } from 'vitest';
import {
  capturePageMap,
  captureVisiblePage,
  includeEmptyField,
} from './captureVisiblePage';

describe('capturePageMap / captureVisiblePage', () => {
  it('returns sparse map outside browser DOM', () => {
    const map = capturePageMap('/diagnostics/fde');
    expect(map.route).toBe('/diagnostics/fde');
    expect(Array.isArray(map.buttons)).toBe(true);
    expect(Array.isArray(map.headings)).toBe(true);
  });

  it('captureVisiblePage is capped and non-throwing', () => {
    const text = captureVisiblePage(200);
    expect(typeof text).toBe('string');
    expect(text.length).toBeLessThanOrEqual(201);
  });

  it('includeEmptyField keeps labeled empty drafts for advisor closed-set', () => {
    expect(includeEmptyField('目击：谁 / 在哪 / 做什么', '')).toBe(true);
    expect(includeEmptyField('绕开系统', '')).toBe(true);
    expect(includeEmptyField('', '')).toBe(false);
    expect(includeEmptyField('x', '已填')).toBe(true);
  });
});
