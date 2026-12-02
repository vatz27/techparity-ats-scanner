import { ArrowRight, BriefcaseBusiness, Building2, CalendarDays, Eye, FileSearch, MapPin, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { EmptyState, PageHeader } from "@/components/Layout";
import { APPLICATION_STATUS_TONE, MatchChip } from "@/components/OpeningMatch";
import { fmtD } from "@/components/pv";
import { Button, buttonVariants } from "@/components/ui/button";
import { IconAction } from "@/components/ui/icon-action";
import { FilterBar } from "@/components/ui/page";
import { PASTEL_ROTATION, pastelChip } from "@/components/ui/pastel";
import { Badge, Card, CardDescription, CardHeader, CardTitle, Input, SearchInput, Skeleton, StatusChip } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { errorMessage } from "@/lib/api";
import { openingApi } from "@/lib/openingApi";
import { openingLocation } from "@/lib/openings";
import type { Application, Opening } from "@/lib/openingTypes";
import { cn } from "@/lib/utils";

type Tab = "open" | "applied";

const TABS: { value: Tab; label: string }[] = [
  { value: "open", label: "Open jobs" },
  { value: "applied", label: "My applications" },
];

const SKILLS_SHOWN = 6;

/** One job in the board: company mark, role, facts, chips and the snippet, with its action on the right. */
function JobCard({ job }: { job: Opening }) {
  const facts: [typeof MapPin, string][] = [
    [Building2, job.company],
    [MapPin, openingLocation(job)],
    ...(job.years ? ([[BriefcaseBusiness, `${job.years}+ yrs`]] as [typeof MapPin, string][]) : []),
    [CalendarDays, `Posted ${fmtD(job.updated_at)}`],
  ];
  return (
    <Card className="flex flex-col gap-4 p-4 transition-colors hover:border-line-strong sm:flex-row sm:items-start sm:p-5">
      <span
        aria-hidden
        className={cn(
          "flex size-11 shrink-0 items-center justify-center rounded-lg text-base font-semibold uppercase",
          pastelChip[PASTEL_ROTATION[job.id % PASTEL_ROTATION.length] ?? "lavender"],
        )}
      >
        {job.company.trim().charAt(0) || <Building2 className="size-5" />}
      </span>
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <h3 className="text-base font-semibold text-fg">
            <Link to={`/openings/${job.id}`} className="rounded-sm text-fg hover:text-link hover:no-underline">
              {job.role}
            </Link>
          </h3>
          <MatchChip match={job.match} />
          {job.applied && <StatusChip tone="success">Applied</StatusChip>}
        </div>
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Job details">
          {facts.map(([Icon, text]) => (
            <li key={text} className="inline-flex items-center gap-1.5">
              <Icon className="size-3.5 shrink-0" aria-hidden />
              {text}
            </li>
          ))}
        </ul>
        {job.skills.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {job.skills.slice(0, SKILLS_SHOWN).map((s) => (
              <Badge key={s}>{s}</Badge>
            ))}
            {job.skills.length > SKILLS_SHOWN && <Badge className="text-muted">+{job.skills.length - SKILLS_SHOWN}</Badge>}
          </div>
        )}
        <p className="line-clamp-2 text-sm text-muted">{job.snippet}</p>
      </div>
      <Link
        className={cn(buttonVariants({ variant: job.applied ? "secondary" : "default", size: "sm" }), "shrink-0 max-sm:w-full")}
        to={`/openings/${job.id}`}
      >
        {job.applied ? "View job" : "View & apply"}
        <ArrowRight aria-hidden />
        <span className="sr-only">: {job.role}</span>
      </Link>
    </Card>
  );
}

/** Job openings (job-seeker side): jobs employers posted on TechParity, each scored against the seeker's newest
 * resume, and the seeker's own applications. */
export default function Openings() {
  const [params, setParams] = useSearchParams();
  const tab: Tab = params.get("tab") === "applied" ? "applied" : "open";
  const [q, setQ] = useState("");
  const [place, setPlace] = useState("");
  const [filtered, setFiltered] = useState(false);
  const [jobs, setJobs] = useState<Opening[] | null>(null);
  const [apps, setApps] = useState<Application[] | null>(null);
  const [busy, setBusy] = useState(false);

  const search = useCallback(async (query: string, location: string) => {
    setBusy(true);
    try {
      setJobs(await openingApi.list(query, location));
      setFiltered(!!(query.trim() || location.trim()));
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void search("", "");
  }, [search]);

  useEffect(() => {
    if (tab !== "applied") return;
    openingApi.applications().then(setApps, (e) => toast.error(errorMessage(e)));
  }, [tab]);

  const setTab = (next: Tab) => setParams(next === "applied" ? { tab: "applied" } : {}, { replace: true });

  return (
    <>
      <PageHeader title="Job openings" description="Jobs employers posted on TechParity, each scored against your most recently updated resume." />
      <Tabs className="mb-5" label="Job openings" items={TABS} value={tab} onChange={setTab} />

      {tab === "open" ? (
        <section aria-label="Open jobs">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void search(q, place);
            }}
          >
            <FilterBar
              action={
                <Button type="submit" loading={busy}>
                  {!busy && <Search aria-hidden />}
                  {busy ? "Searching…" : "Search"}
                </Button>
              }
            >
              <SearchInput
                className="sm:w-72"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                aria-label="Role, skill or company"
                placeholder="Role, skill or company"
                maxLength={80}
              />
              <div className="relative sm:w-56">
                <MapPin className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" aria-hidden />
                <Input className="pl-9" value={place} onChange={(e) => setPlace(e.target.value)} aria-label="Location" placeholder="City or country" maxLength={80} />
              </div>
            </FilterBar>
          </form>
          {jobs && jobs.length > 0 && (
            <p className="mb-3 text-sm text-muted" role="status">
              {jobs.length} open {jobs.length === 1 ? "job" : "jobs"}
              {filtered ? " match your search" : ""}
              {jobs.every((j) => j.match === null) && (
                <>
                  . Build a resume in the <Link to="/resumes/new">Resume builder</Link> to see how well you match each job.
                </>
              )}
            </p>
          )}
          {busy && !jobs && (
            <div className="space-y-3" aria-busy="true" aria-label="Loading jobs">
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} className="h-36" />
              ))}
            </div>
          )}
          {jobs && jobs.length === 0 && (
            <EmptyState
              icon={<FileSearch />}
              title={filtered ? "No matching jobs" : "No open jobs right now"}
              body={filtered ? "No open jobs match these filters. Try a broader search." : "No open jobs right now. Check back soon."}
            />
          )}
          {jobs && jobs.length > 0 && (
            <ul className="space-y-3">
              {jobs.map((j) => (
                <li key={j.id}>
                  <JobCard job={j} />
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : (
        <Card className="overflow-hidden">
          <CardHeader>
            <CardTitle>My applications</CardTitle>
            <CardDescription>Every job you applied to, including ones the employer has since closed.</CardDescription>
          </CardHeader>
          <Table>
            <caption className="sr-only">My applications</caption>
            <THead>
              <tr>
                <TH>Role · company</TH>
                <TH className="hidden sm:table-cell">Applied</TH>
                <TH>Job status</TH>
                <TH className="text-right">Action</TH>
              </tr>
            </THead>
            <TBody>
              {!apps && (
                <tr>
                  <TD colSpan={4} className="py-10 text-center text-muted">
                    Loading your applications…
                  </TD>
                </tr>
              )}
              {(apps ?? []).map((a) => (
                <TR key={a.id}>
                  <TD>
                    <div className="font-semibold text-fg">{a.role}</div>
                    <div className="text-xs text-muted">{a.company}</div>
                    <div className="text-xs text-muted sm:hidden">Applied {fmtD(a.created_at)}</div>
                  </TD>
                  <TD className="hidden whitespace-nowrap text-muted sm:table-cell">{fmtD(a.created_at)}</TD>
                  <TD>
                    <StatusChip tone={APPLICATION_STATUS_TONE[a.job_status]}>{a.job_status}</StatusChip>
                  </TD>
                  <TD className="text-right">
                    {a.job_status === "Open" ? (
                      <div className="flex justify-end">
                        <IconAction to={`/openings/${a.job_id}`} label="View job" tone="primary" align="end" icon={<Eye aria-hidden />} />
                      </div>
                    ) : (
                      <span className="text-xs text-muted">No longer taking applications</span>
                    )}
                  </TD>
                </TR>
              ))}
              {apps && apps.length === 0 && (
                <tr>
                  <TD colSpan={4} className="py-10 text-center text-muted">
                    No applications yet.{" "}
                    <Button variant="link" className="h-auto px-0 align-baseline" onClick={() => setTab("open")}>
                      Browse open jobs
                    </Button>
                    .
                  </TD>
                </tr>
              )}
            </TBody>
          </Table>
        </Card>
      )}
    </>
  );
}
