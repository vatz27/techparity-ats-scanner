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
 * One track: total years on a light fill, relevant years over it in the verdict colour, and a tick marks what the JD
 * asks for. Caption: "Total 12y · Relevant 8y · JD asks 7+ ✓".
 */
export function ExperienceBar({ total, relevant, required, verdict, shortBy = 0, estimated, compact, className }: Props) {
  const max = Math.max(total, relevant, required ?? 0, 1) * 1.15;
  const pct = (y: number) => `${Math.min(100, (y / max) * 100)}%`;
  const tone = verdict === "short" ? "bg-danger" : verdict === null || verdict === undefined ? "bg-primary" : "bg-success";
  return (
    <div className={cn("w-full", className)}>
      <div
        className={cn("relative w-full rounded-full bg-subtle", compact ? "h-1.5" : "h-2.5")}
        role="img"
        aria-label={`Total ${formatYears(total)}, relevant ${formatYears(relevant)}${required ? `, job asks ${required}+ years` : ""}`}
      >
        <div className="absolute inset-y-0 left-0 rounded-full bg-line-strong" style={{ width: pct(total) }} />
        <div className={cn("absolute inset-y-0 left-0 rounded-full", tone)} style={{ width: pct(relevant) }} />
        {required ? (
          <div className="absolute -inset-y-1 w-0.5 rounded bg-fg" style={{ left: pct(required) }} title={`${required}+ asked`} />
        ) : null}
      </div>
      <div className={cn("mt-2 flex flex-wrap items-center gap-x-1.5 text-muted", compact ? "text-[11px]" : "text-sm")}>
        <span>
          Total <b className="font-semibold text-fg">{formatYears(total)}</b>
        </span>
        <span aria-hidden>·</span>
        <span>
          Relevant <b className="font-semibold text-fg">{formatYears(relevant)}</b>
        </span>
        {required ? (
          <>
            <span aria-hidden>·</span>
            <span>JD asks {required}+</span>
            {verdict === "short" ? (
              <span className="inline-flex items-center gap-0.5 font-medium text-danger-fg">
                <CircleX className="h-3.5 w-3.5" aria-hidden /> {verdictText(verdict, shortBy)}
              </span>
            ) : verdict ? (
              <span className="inline-flex items-center gap-0.5 font-medium text-success-fg">
                <CircleCheck className="h-3.5 w-3.5" aria-hidden /> {verdictText(verdict, shortBy)}
              </span>
            ) : null}
          </>
        ) : null}
        {estimated ? <span className="rounded bg-subtle px-1 text-[10px] uppercase tracking-wide text-muted">est.</span> : null}
      </div>
    </div>
  );
}
