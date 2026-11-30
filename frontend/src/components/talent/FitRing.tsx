import { fitBand } from "@/lib/talent";
import { cn } from "@/lib/utils";

/** Circular fit score. Colour follows the 80 / 65 / 50 bands; the number is always printed, so colour is never the only cue. */
export function FitRing({ value, size = 48, className }: { value: number; size?: 48 | 64; className?: string }) {
  const stroke = size === 64 ? 6 : 5;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, Math.round(value)));
  const band = fitBand(v);
  return (
    <div
      className={cn("relative shrink-0", className)}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`Fit ${v}%, ${band.label}`}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1e293b" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={band.hex}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - v / 100)}
        />
      </svg>
      <span
        className={cn("absolute inset-0 flex items-center justify-center font-bold text-white", size === 64 ? "text-base" : "text-sm")}
        aria-hidden
      >
        {v}
      </span>
    </div>
  );
}
