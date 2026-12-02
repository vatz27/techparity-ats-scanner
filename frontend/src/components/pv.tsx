/** Small formatting helpers kept from the preview port: fmtD() for dates, tone() for a score band. */

export const tone = (n: number) => (n >= 75 ? "good" : n >= 50 ? "fair" : "poor");

/** "30 Nov 2026" from an ISO date or date-time. */
export function fmtD(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00` : iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}
