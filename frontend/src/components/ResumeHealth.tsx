import { CircleAlert, CircleCheck, CircleX, HeartPulse } from "lucide-react";

import { Eyebrow, SectionHeader } from "@/components/ReportCard";import { Badge, Card, CardContent } from "@/components/ui/primitives";
import type { HealthCheck, Metrics } from "@/lib/types";
import { cn } from "@/lib/utils";

const GROUPS: { id: HealthCheck["group"]; title: string }[] = [
  { id: "parse", title: "Parse check" },
  { id: "title", title: "Job title match" },
  { id: "bullets", title: "Bullet strength" },
];

const STATUS = {
  pass: { icon: CircleCheck, text: "text-success-fg", label: "Pass" },
  warn: { icon: CircleAlert, text: "text-warning-fg", label: "Check" },
  fail: { icon: CircleX, text: "text-danger-fg", label: "Fix" },
} as const;

/** Problems first (fail, then warn), passes last; the API's order within each. */
const RANK = { fail: 0, warn: 1, pass: 2 } as const;

function CheckRow({ check }: { check: HealthCheck }) {
  const style = STATUS[check.status];
  const Icon = style.icon;
  return (
    <li className="flex gap-2.5 py-2.5">
      <Icon className={cn("mt-0.5 size-4 shrink-0", style.text)} aria-label={style.label} />
      <div className="min-w-0 space-y-0.5 text-sm">
        <p className="font-medium text-fg">{check.label}</p>
        <p className="text-body">{check.detail}</p>
        {check.status !== "pass" && check.fix && <p className="text-muted">{check.fix}</p>}
      </div>
    </li>
  );
}

/** Parse check, job title match and bullet strength. Advice only: nothing here changes a score. Renders nothing for
 * versions saved before it. */
export function ResumeHealth({ m }: { m: Metrics }) {
  const health = m.health;
  if (!health) return null;
  const problems = health.checks.filter((c) => c.status !== "pass").length;
  return (
    <Card>
      <SectionHeader
        icon={<HeartPulse />}
        tone="rose"
        title={
          <>
            Resume health
            <Badge tone={problems ? "fair" : "good"}>{problems ? `${problems} to check` : "All clear"}</Badge>
          </>
        }
        description="Advice only: these checks never change your scores."
      />
      <CardContent className="grid gap-4 md:grid-cols-3">
        {GROUPS.map((group) => {
          const checks = health.checks.filter((c) => c.group === group.id).sort((a, b) => RANK[a.status] - RANK[b.status]);
          return (
            <section key={group.id} aria-label={group.title} className="min-w-0 rounded-lg border border-line bg-canvas/60 p-3.5">
              <Eyebrow>{group.title}</Eyebrow>
              {group.id === "parse" && !health.file_checked && (
                <p className="mt-1 text-xs text-muted">Upload a PDF or DOCX to also check tables, columns, images, headers and footers.</p>
              )}
              <ul className="divide-y divide-line">
                {checks.map((check) => (
                  <CheckRow key={check.id} check={check} />
                ))}
              </ul>
              {group.id === "bullets" && health.bullets.examples.length > 0 && (
                <details className="mt-2 text-sm">
                  <summary className="cursor-pointer rounded-sm font-medium text-link focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">Bullets to look at ({health.bullets.examples.length})</summary>
                  <ul className="mt-2 space-y-2">
                    {health.bullets.examples.map((example, index) => (
                      <li key={`${example.line}-${index}`} className="border-l-2 border-line-strong pl-3">
                        <p className="text-fg">
                          Line {example.line + 1}: {example.text}
                        </p>
                        <p className="text-xs text-muted">{example.issue}</p>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </section>
          );
        })}
      </CardContent>
    </Card>
  );
}
