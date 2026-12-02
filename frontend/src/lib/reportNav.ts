/** A report section the jump links and the phone pills point at. */
export interface ReportSection {
  id: string;
  label: string;
}

/** How far below the viewport top a section's heading counts as "reached" (sticky top bar plus some air). */
export const ACTIVE_OFFSET = 140;

/**
 * The section being read: the last one whose top has scrolled above the offset line, the first while none has, and
 * the last once the page is scrolled to the bottom (a short last section never reaches the line).
 * `tops` are each section's top relative to the viewport, in section order; null for one not on the page.
 */
export function activeSection(ids: string[], tops: (number | null)[], atBottom: boolean, offset = ACTIVE_OFFSET): string | null {
  const present = ids.filter((_, i) => tops[i] != null);
  if (!present.length) return null;
  if (atBottom) return present[present.length - 1]!;
  let active = present[0]!;
  ids.forEach((id, i) => {
    const top = tops[i];
    if (top != null && top <= offset) active = id;
  });
  return active;
}
