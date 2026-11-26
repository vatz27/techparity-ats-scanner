import { useId, useState } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { progressDiff, progressHeadline, signed, type ScoreChange } from "@/lib/progress";
import type { AuditVersion } from "@/lib/types";
import { cn } from "@/lib/utils";

const changeTone = (n: number | null) => (n ? (n > 0 ? "text-emerald-400" : "text-rose-400") : "text-slate-400");

function Lens({ label, s }: { label: string; s: ScoreChange }) {
  return (
    <span>
      {label} {s.before}% → {s.now}% <span className={changeTone(s.change)}>({signed(s.change)})</span>
    </span>
  );
}

/** Before -> Now: this version against an earlier one (v1.0 by default), overall and per category. */
export function ProgressCard({ version, earlier }: { version: AuditVersion; earlier: AuditVersion[] }) {
  const id = useId();
  const [label, setLabel] = useState(earlier[0]?.label);
  const older = earlier.find((v) => v.label === label) ?? earlier[0];
  if (!older) return null;
  const d = progressDiff(older.metrics, version.metrics);
  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div className="space-y-1.5">
          <CardTitle>{progressHeadline(d)}</CardTitle>
          <CardDescription className="flex flex-wrap gap-x-4">
            <Lens label="ATS" s={d.ats} />
            <Lens label="Recruiter" s={d.recruiter} />
          </CardDescription>
        </div>
        {earlier.length > 1 && (
          <label htmlFor={id} className="flex items-center gap-2 text-sm text-slate-400">
            {version.label} against
            <select
              id={id}
              className="h-9 rounded-md border border-input bg-slate-950/70 px-2 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              value={older.label}
              onChange={(e) => setLabel(e.target.value)}
            >
              {earlier.map((v) => (
                <option key={v.id} value={v.label}>
                  {v.label}
                </option>
              ))}
            </select>
          </label>
        )}
      </CardHeader>
      <CardContent>
        {d.categories ? (
          <Table>
            <THead>
              <tr>
                <TH>Category</TH>
                <TH>Weight</TH>
                <TH>Before</TH>
                <TH>Now</TH>
                <TH>Change</TH>
                <TH>Notes</TH>
              </tr>
            </THead>
            <TBody>
              {d.categories.map((c) => (
                <TR key={c.name}>
                  <TD className="font-medium text-white">{c.name}</TD>
                  <TD className="tabular-nums">{c.weight_pct}%</TD>
                  <TD className="tabular-nums">{c.before === null ? "–" : `${c.before}%`}</TD>
                  <TD className="tabular-nums">{c.now}%</TD>
                  <TD className={cn("font-semibold tabular-nums", changeTone(c.change))}>{c.change === null ? "new" : signed(c.change)}</TD>
                  <TD>{c.notes.join("; ")}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        ) : (
          <div className="space-y-2 text-sm">
            <p className="text-slate-400">Category breakdown not available for versions saved before this update.</p>
            {d.notes.length > 0 && <p className="text-slate-300">{d.notes.join("; ")}</p>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
