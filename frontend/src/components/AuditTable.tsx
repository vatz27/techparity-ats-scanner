import { Link } from "react-router-dom";

import { ScoreBadge } from "@/components/ScoreBadge";
import { focusRing } from "@/components/ui/button";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import type { AuditSummary } from "@/lib/types";
import { cn, formatDate } from "@/lib/utils";

/** The audits list: one row per audit with its latest scores and a link to the report. */
export function AuditTable({ audits, caption = "Audit reports" }: { audits: AuditSummary[]; caption?: string }) {
  return (
    <Table>
      <caption className="sr-only">{caption}</caption>
      <THead>
        <tr>
          <TH>Updated</TH>
          <TH>Target role</TH>
          <TH>Overall</TH>
          <TH>Recruiter view</TH>
          <TH>Keyword ATS view</TH>
          <TH>Change</TH>
          <TH>Versions</TH>
          <TH className="text-right">Action</TH>
        </tr>
      </THead>
      <TBody>
        {audits.map((audit) => {
          const delta = audit.latest.overall - audit.first.overall;
          return (
            <TR key={audit.id}>
              <TD className="whitespace-nowrap">{formatDate(audit.updated_at)}</TD>
              <TD className="font-medium text-fg">{audit.title}</TD>
              <TD>
                <ScoreBadge value={audit.latest.overall} />
              </TD>
              <TD>
                <ScoreBadge value={audit.latest.recruiter_view} />
              </TD>
              <TD>
                <ScoreBadge value={audit.latest.ats_view} />
              </TD>
              <TD className={delta > 0 ? "font-medium text-success-fg" : "text-muted"}>{delta > 0 ? `+${delta} pts` : "-"}</TD>
              <TD>
                {audit.version_count} <span className="text-muted">({audit.latest.label})</span>
              </TD>
              <TD className="text-right">
                <Link to={`/audits/${audit.id}`} className={cn("rounded-sm text-xs font-semibold text-link hover:underline", focusRing)}>
                  Open report<span className="sr-only">: {audit.title}</span>
                </Link>
              </TD>
            </TR>
          );
        })}
      </TBody>
    </Table>
  );
}
