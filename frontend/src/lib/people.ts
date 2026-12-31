/**
 * Theme variant for the person at `index` in the people list.
 *
 * Index-based (not name-based) so any name gets a stable variant: the first
 * two people map to the themed .avatar.person-a / .person-b and .cal-chip
 * counterparts; anyone beyond that falls back to the generic styling.
 */
export function personVariant(index: number): string {
  if (index === 0) return 'person-a';
  if (index === 1) return 'person-b';
  return '';
}
