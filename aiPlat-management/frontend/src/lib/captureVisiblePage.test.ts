import { describe, expect, it } from 'vitest';
import { capturePageMap, captureVisiblePage } from './captureVisiblePage';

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
});
