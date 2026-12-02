import { Badge, type BadgeTone } from "@/components/ui/primitives";
import { matchChip } from "@/lib/openings";
import type { ApplicationJobStatus } from "@/lib/openingTypes";
import { cn } from "@/lib/utils";

/** Bar fill per tone, for the detail page's meter. */
const BAR: Partial<Record<BadgeTone, string>> = { success: "bg-success", primary: "bg-primary", warning: "bg-warning" };

/** Chip tone per job status in My applications. */
export const APPLICATION_STATUS_TONE: Record<ApplicationJobStatus, BadgeTone> = { Open: "success", Closed: "neutral", Expired: "warning" };

export const matchTone = (match: number): BadgeTone => matchChip(match)?.tone ?? "neutral";

/** "72% · Good match" as a score chip, like the Hub's; nothing without a resume. */
export function MatchChip({ match, className }: { match: number | null; className?: string }) {
  const chip = matchChip(match);
  if (match === null || !chip) return null;
  return (
    <Badge tone={matchTone(match)} className={className}>
      {chip.text}
    </Badge>
  );
}

/** The match as a large number and a bar, for the job's detail page. */
export function MatchMeter({ match }: { match: number }) {
  const tone = matchTone(match);
  const shown = Math.min(100, Math.max(0, match));
  return (
    <div className="space-y-2">
      <div className="flex items-end justify-between gap-3">
        <span className="text-3xl font-semibold leading-none tracking-tight tabular-nums text-fg">{match}%</span>
        <MatchChip match={match} />
      </div>
      <div
        role="progressbar"
        aria-label="Your match"
        aria-valuenow={shown}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-2 w-full overflow-hidden rounded-full bg-subtle"
      >
        <div className={cn("h-full rounded-full", BAR[tone] ?? "bg-faint")} style={{ width: `${shown}%` }} />
      </div>
    </div>
  );
}
