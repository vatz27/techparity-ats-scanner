import { BriefcaseBusiness, CalendarClock } from "lucide-react";

import { ExperienceBar } from "@/components/ExperienceBar";
import { Eyebrow, SectionHeader } from "@/components/ReportCard";
import { SkillYearsTable } from "@/components/SkillYearsTable";
import { Badge, Card, CardContent } from "@/components/ui/primitives";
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
      <SectionHeader
        icon={<CalendarClock />}
        tone="sky"
        title="Years of experience match"
        description="Total years, the years relevant to this job, and what the job asks for, from the dates on each role."
      />
      <CardContent className="space-y-5">
        {nothing ? (
          <p className="text-sm text-muted">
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
          <p className="text-xs text-muted">Estimated from "{e.stated_years}+ years" in your summary, since the roles have no dates.</p>
        )}
        {e.source === "dated" && e.stated_years != null && Math.abs(e.stated_years - e.total_years) >= 1 && (
          <p className="text-xs text-muted">
            Your summary says {e.stated_years}+ years; the dated roles add up to {e.total_years.toFixed(1)}. The match uses the dated roles.
          </p>
        )}

        {lines.length > 0 && <SkillYearsTable lines={lines} />}

        {roles.length > 0 && (
          <div className="space-y-2">
            <Eyebrow>Roles counted</Eyebrow>
            <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line">
              {roles.map((role) => (
                <li key={`${role.line}-${role.start}`} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-3.5 py-2.5 text-sm">
                  <span className="flex min-w-0 items-center gap-2.5">
                    <BriefcaseBusiness className={cn("size-4 shrink-0", role.relevant ? "text-pastel-sky-ink" : "text-faint")} aria-hidden />
                    <span className={cn("truncate font-medium", role.relevant ? "text-fg" : "text-muted")}>{role.title}</span>
                    {role.kind === "intern" && <Badge>Internship</Badge>}
                    {role.kind === "project" && <Badge>Project</Badge>}
                    {role.relevant && <Badge tone="success">Relevant</Badge>}
                  </span>
                  <span className="text-xs tabular-nums text-muted">
                    {span(role)} · line {role.line + 1}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {e.internship_years > 0 && <p className="text-xs text-muted">Internships: {formatYears(e.internship_years)}, labelled below.</p>}

        {gaps.length > 0 && (
          <ul className="space-y-1 text-xs text-muted" aria-label="Gaps between roles">
            {gaps.map((gap) => (
              <li key={`${gap.from}-${gap.to}`}>{gapText(gap)}</li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
