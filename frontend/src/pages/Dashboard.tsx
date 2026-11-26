import { FilePlus2, FileSearch } from "lucide-react";
import { useEffect, useMemo } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { EmptyState, PageHeader } from "@/components/Layout";
import { ScoreBadge } from "@/components/ScoreBadge";
import { buttonVariants } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { errorMessage } from "@/lib/api";
import type { AuditSummary } from "@/lib/types";
import { formatDate, scoreTone, toneText } from "@/lib/utils";
import { useAudits } from "@/store/audits";

function stats(audits: AuditSummary[]) {
  const total = audits.length;
  const avg = total ? Math.round(audits.reduce((sum, a) => sum + a.latest.overall, 0) / total) : 0;
  const gapsClosed = audits.reduce((sum, a) => sum + Math.max(0, a.first.missing_count - a.latest.missing_count), 0);
  const versions = audits.reduce((sum, a) => sum + a.version_count, 0);
  return [
    { label: "Total audits", value: String(total), tone: "text-white" },
    { label: "Avg overall match", value: total ? `${avg}%` : "-", tone: total ? toneText[scoreTone(avg)] : "text-white" },
    { label: "Keyword gaps closed", value: String(gapsClosed), tone: "text-indigo-300" },
    { label: "Saved versions", value: String(versions), tone: "text-cyan-300" },
  ];
}

export default function Dashboard() {
  const { summaries, summariesLoaded, loadSummaries } = useAudits();
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if ((location.state as { blocked?: boolean } | null)?.blocked) {
      // A fixed id stops a duplicate toast when React StrictMode runs this effect twice in dev.
      toast.error("That page is for administrators only", { id: "admin-only" });
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [location, navigate]);

  useEffect(() => {
    if (!summariesLoaded) loadSummaries().catch((error) => toast.error(errorMessage(error)));
  }, [summariesLoaded, loadSummaries]);

  const cards = useMemo(() => stats(summaries), [summaries]);

  return (
    <div>
      <PageHeader
        title="Audit operations dashboard"
        description="Your recent technical evaluations and how they improved across versions."
        actions={
          <Link to="/audits/new" className={buttonVariants()}>
            <FilePlus2 aria-hidden />
            New audit
          </Link>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map((card) => (
          <Card key={card.label} className="p-4">
            <p className="text-xs font-semibold text-slate-400">{card.label}</p>
            {summariesLoaded ? (
              <p className={`mt-1 text-2xl font-bold ${card.tone}`}>{card.value}</p>
            ) : (
              <Skeleton className="mt-2 h-7 w-16" />
            )}
          </Card>
        ))}
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-border px-5 py-4 font-semibold text-white">Recent audit reports</div>
        {!summariesLoaded ? (
          <div className="space-y-3 p-5">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : summaries.length === 0 ? (
          <div className="p-5">
            <EmptyState
              icon={<FileSearch />}
              title="No audits yet"
              body="Run your first audit to see your Recruiter view, Keyword ATS view and the resume line behind every match."
              action={
                <Link to="/audits/new" className={buttonVariants()}>
                  Start an audit
                </Link>
              }
            />
          </div>
        ) : (
          <Table>
            <caption className="sr-only">Audit reports</caption>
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
              {summaries.map((audit) => {
                const delta = audit.latest.overall - audit.first.overall;
                return (
                  <TR key={audit.id}>
                    <TD className="whitespace-nowrap">{formatDate(audit.updated_at)}</TD>
                    <TD className="font-medium text-white">{audit.title}</TD>
                    <TD>
                      <ScoreBadge value={audit.latest.overall} />
                    </TD>
                    <TD>
                      <ScoreBadge value={audit.latest.recruiter_view} />
                    </TD>
                    <TD>
                      <ScoreBadge value={audit.latest.ats_view} />
                    </TD>
                    <TD className={delta > 0 ? "text-emerald-400" : "text-slate-500"}>
                      {delta > 0 ? `+${delta} pts` : "-"}
                    </TD>
                    <TD>
                      {audit.version_count} <span className="text-slate-500">({audit.latest.label})</span>
                    </TD>
                    <TD className="text-right">
                      <Link
                        to={`/audits/${audit.id}`}
                        className="text-xs font-semibold text-indigo-300 hover:text-indigo-200 hover:underline"
                      >
                        Open report<span className="sr-only">: {audit.title}</span>
                      </Link>
                    </TD>
                  </TR>
                );
              })}
            </TBody>
          </Table>
        )}
      </Card>
    </div>
  );
}
