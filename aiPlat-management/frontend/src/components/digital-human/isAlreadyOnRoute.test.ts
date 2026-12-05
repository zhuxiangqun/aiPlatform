import { describe, expect, it } from 'vitest';
import { isAlreadyOnRoute } from './FloatingDigitalHuman';

describe('isAlreadyOnRoute', () => {
  it('suppresses CTA when already on FDE', () => {
    expect(isAlreadyOnRoute('/diagnostics/fde', '/diagnostics/fde')).toBe(true);
    expect(isAlreadyOnRoute('/diagnostics/fde/', '/diagnostics/fde')).toBe(true);
  });

  it('still offers CTA when on a different page', () => {
    expect(isAlreadyOnRoute('/eval', '/diagnostics/fde')).toBe(false);
    expect(isAlreadyOnRoute('/diagnostics/fde', '/app/factory')).toBe(false);
  });
});
