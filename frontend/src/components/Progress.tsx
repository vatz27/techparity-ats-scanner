import { GitCompareArrows } from "lucide-react";
import { useId, useState } from "react";

import { SectionHeader } from "@/components/ReportCard";import { Card, CardContent, Select } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { progressDiff, progressHeadline, signed, type ScoreChange } from "@/lib/progress";
import type { AuditVersion } from "@/lib/types";
import { cn } from "@/lib/utils";

const changeTone = (n: number | null) => (n ? (n > 0 ? "text-success-fg" : "text-danger-fg") : "text-muted");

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
    <Card className="overflow-hidden">
      <SectionHeader
        icon={<GitCompareArrows />}
        tone="mint"
        title={progressHeadline(d)}
        description={
          <span className="flex flex-wrap gap-x-4">
            <Lens label="ATS" s={d.ats} />
            <Lens label="Recruiter" s={d.recruiter} />
          </span>
        }
        actions={
          earlier.length > 1 && (
            <label htmlFor={id} className="flex items-center gap-2 text-sm text-muted">
              {version.label} against
              <Select id={id} className="w-24" value={older.label} onChange={(e) => setLabel(e.target.value)}>
                {earlier.map((v) => (
                  <option key={v.id} value={v.label}>
                    {v.label}
                  </option>
                ))}
              </Select>
            </label>
          )
        }
      />
      <CardContent className={d.categories ? "border-t border-line p-0" : undefined}>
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
                  <TD className="font-medium text-fg">{c.name}</TD>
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
            <p className="text-muted">Category breakdown not available for versions saved before this update.</p>
            {d.notes.length > 0 && <p className="text-body">{d.notes.join("; ")}</p>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
