import { CircleCheck, CircleX } from "lucide-react";

import { formatYears, verdictText, type YearsVerdict } from "@/lib/experience";
import { cn } from "@/lib/utils";

interface Props {
  total: number;
  relevant: number;
  required?: number | null;
  verdict?: YearsVerdict | null;
  shortBy?: number;
  /** years came from a summary line, not dated roles */
  estimated?: boolean;
  compact?: boolean;
  className?: string;
}

/**
 * One track: total years fill slate, relevant years overlay in the verdict colour, and a white tick marks what the JD asks for.
 * Caption: "Total 12y · Relevant 8y · JD asks 7+ ✓".
 */
export function ExperienceBar({ total, relevant, required, verdict, shortBy = 0, estimated, compact, className }: Props) {
  const max = Math.max(total, relevant, required ?? 0, 1) * 1.15;
  const pct = (y: number) => `${Math.min(100, (y / max) * 100)}%`;
  const tone =
    verdict === "short" ? "bg-rose-400" : verdict === null || verdict === undefined ? "bg-indigo-400" : "bg-emerald-400";
  return (
    <div className={cn("w-full", className)}>
      <div
        className={cn("relative w-full rounded-full bg-slate-800", compact ? "h-1.5" : "h-2")}
        role="img"
        aria-label={`Total ${formatYears(total)}, relevant ${formatYears(relevant)}${required ? `, job asks ${required}+ years` : ""}`}
      >
        <div className="absolute inset-y-0 left-0 rounded-full bg-slate-600" style={{ width: pct(total) }} />
        <div className={cn("absolute inset-y-0 left-0 rounded-full", tone)} style={{ width: pct(relevant) }} />
        {required ? (
          <div className="absolute -inset-y-1 w-0.5 rounded bg-white" style={{ left: pct(required) }} title={`${required}+ asked`} />
        ) : null}
      </div>
      <div className={cn("mt-1.5 flex flex-wrap items-center gap-x-1.5 text-slate-400", compact ? "text-[11px]" : "text-xs")}>
        <span>
          Total <b className="text-slate-200">{formatYears(total)}</b>
        </span>
        <span aria-hidden>·</span>
        <span>
          Relevant <b className="text-slate-200">{formatYears(relevant)}</b>
        </span>
        {required ? (
          <>
            <span aria-hidden>·</span>
            <span>JD asks {required}+</span>
            {verdict === "short" ? (
              <span className="inline-flex items-center gap-0.5 text-rose-400">
                <CircleX className="h-3.5 w-3.5" aria-hidden /> {verdictText(verdict, shortBy)}
              </span>
            ) : verdict ? (
              <span className="inline-flex items-center gap-0.5 text-emerald-400">
                <CircleCheck className="h-3.5 w-3.5" aria-hidden /> {verdictText(verdict, shortBy)}
              </span>
            ) : null}
          </>
        ) : null}
        {estimated ? <span className="rounded bg-slate-800 px-1 text-[10px] uppercase tracking-wide text-slate-400">est.</span> : null}
      </div>
    </div>
  );
}
