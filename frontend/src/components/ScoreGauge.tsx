import { toneInk, toneStroke } from "@/lib/reportTone";
import { cn, scoreTone } from "@/lib/utils";

const STROKE = 0.1; // ring width as a share of the size

/**
 * A score ring in plain SVG on a light token track. It shows at first paint, so it doesn't pull in the charts
 * library. The label inside is shown only on rings big enough to hold it.
 */
export function ScoreGauge({ value, label, size = 168 }: { value: number; label: string; size?: number }) {
  const tone = scoreTone(value);
  const stroke = size * STROKE;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const shown = Math.min(100, Math.max(0, value));
  const roomy = size >= 120;
  return (
    <div className="relative mx-auto shrink-0" style={{ width: size, height: size }} role="img" aria-label={`${label}: ${value}%`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" className="stroke-line" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          className={toneStroke[tone]}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${(shown / 100) * circumference} ${circumference}`}
        />
      </svg>
      <div aria-hidden className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={cn("font-bold leading-none tracking-tight tabular-nums", toneInk[tone])} style={{ fontSize: Math.round(size * 0.24) }}>
          {value}%
        </span>
        {roomy && <span className="mt-1 text-xs font-medium text-muted">{label}</span>}
      </div>
    </div>
  );
}
