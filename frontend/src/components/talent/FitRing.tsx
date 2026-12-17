import { fitBand, type EmployerLabel } from "@/lib/talent";
import { cn } from "@/lib/utils";

/** Ring colour per fit band (80 / 65 / 50), from the design tokens so it reads in light and dark. */
const BAND_STROKE: Record<EmployerLabel, string> = {
  Strong: "stroke-success",
  Good: "stroke-primary",
  Stretch: "stroke-warning",
  Low: "stroke-faint",
};

/** Ring colour for a 0-100 quality score (75 / 50), like the audit report's score rings. */
export const qualityStroke = (score: number) => (score >= 75 ? "stroke-success" : score >= 50 ? "stroke-warning" : "stroke-danger");

const SIZES = {
  48: { stroke: 5, box: "size-12", text: "text-sm" },
  58: { stroke: 5, box: "size-[58px]", text: "text-base" },
  64: { stroke: 6, box: "size-16", text: "text-base" },
} as const;

export type RingSize = keyof typeof SIZES;

/** A circular 0-100 score with the number printed in the middle, so colour is never the only cue. */
export function ScoreRing({
  value,
  label,
  strokeClass,
  caption,
  size = 48,
  className,
}: {
  value: number;
  /** read by screen readers */
  label: string;
  strokeClass: string;
  /** small word under the number ("fit", "JD") */
  caption?: string;
  size?: RingSize;
  className?: string;
}) {
  const { stroke, box, text } = SIZES[size];
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div className={cn("relative shrink-0", box, className)} role="img" aria-label={label}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" className="stroke-subtle" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          className={strokeClass}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - v / 100)}
        />
      </svg>
      <span className="absolute inset-0 flex flex-col items-center justify-center leading-none" aria-hidden>
        <span className={cn("font-bold tabular-nums text-fg", text)}>{v}</span>
        {caption && <span className="mt-0.5 text-[9px] font-medium text-muted">{caption}</span>}
      </span>
    </div>
  );
}

/** Circular fit score. Colour follows the 80 / 65 / 50 bands; the number is always printed. */
export function FitRing({ value, size = 48, caption, className }: { value: number; size?: RingSize; caption?: string; className?: string }) {
  const v = Math.max(0, Math.min(100, Math.round(value)));
  const band = fitBand(v);
  return <ScoreRing value={v} size={size} caption={caption} className={className} label={`Fit ${v}%, ${band.label}`} strokeClass={BAND_STROKE[band.label]} />;
}
