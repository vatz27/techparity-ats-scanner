import { CircleCheck, CircleX } from "lucide-react";

import { formatYears, verdictText, type ExperienceLine } from "@/lib/experience";
import { cn } from "@/lib/utils";

/** "current" for a skill used in the latest role, "last used 2021" for an older one, null when unknown. */
export function lastUsedText(lastUsed: string | null | undefined): string | null {
  if (!lastUsed) return null;
  if (lastUsed === "present") return "current";
  const year = /^(\d{4})/.exec(lastUsed)?.[1];
  return year ? `last used ${year}` : null;
}

function MiniBar({ have, required, short }: { have: number; required: number; short: boolean }) {
  const max = Math.max(have, required, 1) * 1.15;
  const pct = (y: number) => `${Math.min(100, (y / max) * 100)}%`;
  return (
    <div className="relative h-1.5 w-full rounded-full bg-slate-800" aria-hidden>
      <div className={cn("absolute inset-y-0 left-0 rounded-full", short ? "bg-rose-400" : "bg-emerald-400")} style={{ width: pct(have) }} />
      {required > 0 && <div className="absolute -inset-y-1 w-0.5 rounded bg-white" style={{ left: pct(required) }} />}
    </div>
  );
}

/**
 * One row per years need in the job description: the need, a bar of the years shown against a tick for the years
 * asked, and the verdict. Notes say when years came via an equivalent, when the skill was last used, and when a
 * skill is only listed (not shown in any dated role).
 */
export function SkillYearsTable({ lines: all }: { lines: ExperienceLine[] }) {
  // A JD often says "7+ years" in two places; each is its own requirement for scoring, but one row is enough here.
  const seen = new Set<string>();
  const key = (l: ExperienceLine) => JSON.stringify({ ...l, requirement_id: "" });
  const lines = all.filter((l) => !seen.has(key(l)) && !!seen.add(key(l)));
  if (!lines.length) return null;
  return (
    <ul className="divide-y divide-slate-800" aria-label="Years per requirement">
      {lines.map((line) => {
        const short = line.verdict === "short";
        const used = lastUsedText(line.last_used);
        const Icon = short ? CircleX : CircleCheck;
        return (
          <li
            key={line.requirement_id}
            className="grid grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 py-2 text-sm"
          >
            <span className="min-w-0 truncate text-slate-200" title={line.label}>
              {line.term ?? line.label}
            </span>
            <MiniBar have={line.have} required={line.required} short={short} />
            <span className={cn("inline-flex items-center gap-1 whitespace-nowrap font-semibold tabular-nums", short ? "text-rose-400" : "text-emerald-400")}>
              {formatYears(line.have)}
              <span className="font-normal text-slate-500">/ {line.required}+</span>
              <Icon className="size-3.5" aria-hidden />
              <span className="sr-only">{verdictText(line.verdict, line.short_by)}</span>
            </span>
            {(used || !!line.equivalent_years || line.listed_only || short) && (
              <span className="col-span-3 flex flex-wrap gap-x-3 text-xs text-slate-400">
                {short && <span className="text-rose-300">{verdictText(line.verdict, line.short_by)}</span>}
                {used && <span>{used}</span>}
                {!!line.equivalent_years && (
                  <span className="text-cyan-300" title="Years earned with an equivalent technology the Tech KB backs">
                    ≈ {formatYears(line.equivalent_years)} via equivalent
                  </span>
                )}
                {line.listed_only && <span className="text-amber-300">listed only, not shown in a role</span>}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
