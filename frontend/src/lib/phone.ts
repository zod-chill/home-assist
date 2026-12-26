/**
 * Client-side E.164 phone-number validation.
 *
 * E.164 (ITU-T): a leading `+` followed by 7–15 digits, first digit
 * non-zero — e.g. `+12015550123`. The backend re-validates every number
 * with the `phonenumbers` library, so this is a pre-flight check for fast
 * inline errors, not the final gate.
 */

const E164 = /^\+[1-9]\d{6,14}$/;

export function isValidE164(value: string): boolean {
  return E164.test(value.trim());
}
