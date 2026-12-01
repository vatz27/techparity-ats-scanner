import { scoreTone, toneHex, toneText } from "@/lib/utils";

const STROKE = 0.11; // ring width as a share of the size, the same 78%-100% ring the chart version drew

/**
 * A score ring in plain SVG. It shows on every report at first paint, so it doesn't pull in the charts library;
 * the charts lower on the page load on their own.
 */
export function ScoreGauge({ value, label, size = 168 }: { value: number; label: string; size?: number }) {
  const tone = scoreTone(value);
  const stroke = size * STROKE;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const shown = Math.min(100, Math.max(0, value));
  return (
    <div className="relative mx-auto" style={{ width: size, height: size }} role="img" aria-label={`${label}: ${value}%`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="#1e293b" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={toneHex[tone]}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${(shown / 100) * circumference} ${circumference}`}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={`text-4xl font-extrabold tracking-tight ${toneText[tone]}`}>{value}%</span>
        <span className="text-xs font-medium text-slate-400">{label}</span>
      </div>
    </div>
  );
}
