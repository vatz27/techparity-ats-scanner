import { THRESHOLDS, type Threshold } from "@/lib/talent";

/** Preview `.chip` fit thresholds with the number of candidates at or above each ("80%+ 3"). */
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
    <div role="group" aria-label="Minimum fit" className="row" style={{ gap: 6 }}>
      {THRESHOLDS.map((t) => (
        <button key={t.value} type="button" aria-pressed={t.value === value} className={`chip${t.value === value ? " on" : ""}`} onClick={() => onChange(t.value)}>
          {t.label} {counts[t.value]}
        </button>
      ))}
    </div>
  );
}
