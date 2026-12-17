import { focusRing } from "@/components/ui/button";
import { THRESHOLDS, type Threshold } from "@/lib/talent";
import { cn } from "@/lib/utils";

/** A pressed / unpressed filter pill on the employer (mint) accent. */
export const filterChip = (on: boolean) =>
  cn(
    "inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-full border px-3 text-xs font-semibold transition-colors",
    focusRing,
    on ? "border-pastel-mint-ink/30 bg-pastel-mint text-pastel-mint-ink" : "border-line-strong bg-surface text-body hover:bg-subtle hover:text-fg",
  );

/** Fit thresholds with the number of candidates at or above each ("80%+ 3"). */
export function ThresholdChips({
  value,
  counts,
  onChange,
}: {
  value: Threshold;
  counts: Record<Threshold, number>;
  onChange: (t: Threshold) => void;
}) {
  return (
    <div role="group" aria-label="Minimum fit" className="flex flex-wrap items-center gap-1.5">
      {THRESHOLDS.map((t) => (
        <button key={t.value} type="button" aria-pressed={t.value === value} className={filterChip(t.value === value)} onClick={() => onChange(t.value)}>
          {t.label} <span className="tabular-nums opacity-80">{counts[t.value]}</span>
        </button>
      ))}
    </div>
  );
}
