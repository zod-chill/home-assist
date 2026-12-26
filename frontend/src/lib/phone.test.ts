import { describe, expect, it } from 'vitest';
import { isValidE164 } from './phone';

describe('isValidE164', () => {
  it('accepts valid E.164 numbers', () => {
    expect(isValidE164('+12015550123')).toBe(true);
    expect(isValidE164('+447911123456')).toBe(true);
    expect(isValidE164('+912015550123')).toBe(true);
    expect(isValidE164('  +12015550123  ')).toBe(true);
  });

  it('rejects numbers that are not E.164', () => {
    expect(isValidE164('')).toBe(false);
    expect(isValidE164('12015550123')).toBe(false); // missing leading +
    expect(isValidE164('+012015550123')).toBe(false); // leading zero
    expect(isValidE164('+120155')).toBe(false); // too short
    expect(isValidE164('+1201555012345678')).toBe(false); // too long (16 digits)
    expect(isValidE164('+1201 5550 123')).toBe(false); // spaces
    expect(isValidE164('+1201555012a')).toBe(false); // non-digit
  });
});
