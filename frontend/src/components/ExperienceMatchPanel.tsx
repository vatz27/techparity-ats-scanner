import { CalendarClock } from "lucide-react";

import { ExperienceBar } from "@/components/ExperienceBar";
import { SkillYearsTable } from "@/components/SkillYearsTable";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { formatYears, type ExperienceMatch, type ExperienceRole } from "@/lib/experience";
import { cn } from "@/lib/utils";

const year = (ym: string) => ym.slice(0, 4);
const span = (role: ExperienceRole) => `${year(role.start)}–${role.end === "present" ? "now" : year(role.end)}`;

/** "10-month gap 2019–2020 — not penalised"; gaps are shown for context and never lower a score. */
export function gapText(gap: ExperienceMatch["gaps"][number]): string {
  const from = year(gap.from);
  const to = year(gap.to);
  const length = gap.months >= 24 ? `${Math.round(gap.months / 12)}-year` : `${gap.months}-month`;
  return `${length} gap ${from === to ? from : `${from}–${to}`} — not penalised`;
}

/** Total vs relevant vs required years, per-skill years, the dated roles behind them, and any gaps (neutral). */
export function ExperienceMatchPanel({ experience: e }: { experience: ExperienceMatch }) {
  const roles = e.roles ?? [];
  const gaps = e.gaps ?? [];
  const lines = e.lines ?? [];
  const nothing = e.source === "none" && !lines.length;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <CalendarClock className="size-4 text-indigo-300" aria-hidden />
          Years of experience match
        </CardTitle>
        <CardDescription>
          Total years, the years relevant to this job, and what the job asks for, from the dates on each role.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {nothing ? (
          <p className="text-sm text-slate-400">
            No dated roles or stated years were found in the resume, so years could not be measured. Add start and end dates
            (e.g. "Jan 2021 – Present") to each role.
          </p>
        ) : (
          <ExperienceBar
            total={e.total_years}
            relevant={e.relevant_years}
            required={e.required_years}
            verdict={e.verdict}
            shortBy={e.short_by}
            estimated={e.source === "stated"}
          />
        )}
        {e.source === "stated" && e.stated_years != null && (
          <p className="text-xs text-slate-400">
            Estimated from "{e.stated_years}+ years" in your summary, since the roles have no dates.
          </p>
        )}
        {e.source === "dated" && e.stated_years != null && Math.abs(e.stated_years - e.total_years) >= 1 && (
          <p className="text-xs text-slate-400">
            Your summary says {e.stated_years}+ years; the dated roles add up to {e.total_years.toFixed(1)}. The match uses the dated roles.
          </p>
        )}

        {lines.length > 0 && <SkillYearsTable lines={lines} />}

        {roles.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Roles counted</h3>
            <ul className="space-y-1.5">
              {roles.map((role) => (
                <li
                  key={`${role.line}-${role.start}`}
                  className={cn(
                    "flex flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-1.5 text-sm",
                    role.relevant ? "border-indigo-800/70 bg-indigo-950/30 text-slate-100" : "border-slate-800 text-slate-400",
                  )}
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="truncate">{role.title}</span>
                    {role.kind === "intern" && <Badge>Internship</Badge>}
                    {role.kind === "project" && <Badge>Project</Badge>}
                    {role.relevant && <Badge tone="indigo">Relevant</Badge>}
                  </span>
                  <span className="text-xs tabular-nums text-slate-400">
                    {span(role)} · line {role.line + 1}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {e.internship_years > 0 && (
          <p className="text-xs text-slate-400">Internships: {formatYears(e.internship_years)}, labelled below.</p>
        )}

        {gaps.length > 0 && (
          <ul className="space-y-1 text-xs text-slate-400" aria-label="Gaps between roles">
            {gaps.map((gap) => (
              <li key={`${gap.from}-${gap.to}`}>{gapText(gap)}</li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
