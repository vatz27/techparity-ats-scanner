import { ArrowRight, BriefcaseBusiness, Building2, CalendarDays, Eye, FileSearch, MapPin, Search } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { EmptyState, PageHeader } from "@/components/Layout";
import { JobsList } from "@/components/resume/JobsList";
import { APPLICATION_STATUS_TONE, MatchChip } from "@/components/OpeningMatch";
import { fmtD } from "@/components/pv";
import { Button, buttonVariants } from "@/components/ui/button";
import { IconAction } from "@/components/ui/icon-action";
import { FilterBar } from "@/components/ui/page";
import { PASTEL_ROTATION, pastelChip } from "@/components/ui/pastel";
import { Badge, Card, CardDescription, CardHeader, CardTitle, Input, SearchInput, Select, Skeleton, StatusChip } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { api, errorMessage } from "@/lib/api";
import { homeCountry } from "@/lib/countries";
import { COUNTRIES } from "@/lib/hiring";
import { openingApi } from "@/lib/openingApi";
import { openingLocation, techQuery } from "@/lib/openings";
import type { Application, Opening } from "@/lib/openingTypes";
import { normalize } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeOut, ResumeSummary } from "@/lib/resumeTypes";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

type Tab = "live" | "open" | "applied";

const TABS: { value: Tab; label: string }[] = [
  { value: "live", label: "Jobs for you" },
  { value: "open", label: "Posted on Skora" },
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

/** Live jobs from across the web for one of the person's resumes, the most recently updated one to start with. */
function JobsForYou() {
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [resume, setResume] = useState<ResumeOut | null>(null);
  const [failed, setFailed] = useState("");

  const open = useCallback((id: number) => {
    resumeApi.get(id).then(
      (r) => setResume({ ...r, data: normalize(r.data) }),
      (e) => setFailed(errorMessage(e)),
    );
  }, []);

  useEffect(() => {
    resumeApi.list().then(
      (all) => {
        const newest = [...all].sort((a, b) => b.updated_at.localeCompare(a.updated_at));
        setResumes(newest);
        if (newest[0]) open(newest[0].id);
      },
      (e) => setFailed(errorMessage(e)),
    );
  }, [open]);

  if (failed) return <EmptyState icon={<FileSearch />} title="Couldn't load your resume" body={failed} />;
  if (resumes?.length === 0)
    return (
      <EmptyState
        icon={<FileSearch />}
        title="Add your resume to see jobs that suit you"
        body="Build or upload a resume. Live jobs from job boards and company sites are then matched to your skills and experience."
        action={
          <Link className={buttonVariants()} to="/resumes/new">
            Add my resume
          </Link>
        }
      />
    );
  return (
    <section aria-label="Jobs for you">
      {resumes && resumes.length > 1 && (
        <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-muted">
          <label htmlFor="jobs-resume">Matched to</label>
          <Select id="jobs-resume" className="sm:w-96" value={resume?.id ?? ""} onChange={(e) => open(Number(e.target.value))}>
            {resumes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </Select>
        </div>
      )}
      {resume ? (
        <JobsList key={resume.id} resume={resume} defaultRole="" />
      ) : (
        <div className="space-y-3" aria-busy="true" aria-label="Loading your resume">
          <Skeleton className="h-10" />
          <Skeleton className="h-24" />
        </div>
      )}
    </section>
  );
}

/** Job openings (job-seeker side): live jobs from the web that suit the seeker's resume, jobs employers posted on Skora,
 * each scored against the seeker's newest resume, and the seeker's own applications. The Skora tab opens searching the
 * seeker's own country for the technologies Tech Search finds in their resume. */
export default function Openings() {
  const [params, setParams] = useSearchParams();
  const asked = params.get("tab");
  const tab: Tab = asked === "applied" || asked === "open" ? asked : "live";
  const user = useAuth((s) => s.user);
  const [q, setQ] = useState("");
  const [place, setPlace] = useState("");
  const [country, setCountry] = useState(() => homeCountry(user));
  // The resume the opening search's technologies came from, until the seeker searches for something else.
  const [suggestedFrom, setSuggestedFrom] = useState<string | null>(null);
  const [filtered, setFiltered] = useState(false);
  const [jobs, setJobs] = useState<Opening[] | null>(null);
  const [apps, setApps] = useState<Application[] | null>(null);
  const [busy, setBusy] = useState(false);
  // Only the newest search's answer is shown; and once the seeker types or searches, the first search stands down.
  const latest = useRef(0);
  const touched = useRef(false);

  const search = useCallback(async (query: string, location: string, inCountry: string) => {
    const mine = ++latest.current;
    setBusy(true);
    try {
      const found = await openingApi.list(query, location, inCountry);
      if (mine !== latest.current) return;
      setJobs(found);
      setFiltered(!!(query.trim() || location.trim() || inCountry.trim()));
    } catch (e) {
      if (mine === latest.current) toast.error(errorMessage(e));
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }, []);

  // The first search: the resume's top technologies (Tech Search's names, no live lookups) in the seeker's country.
  // Without a resume, or if that call fails, every open job in their country.
  const started = useRef(false);
  useEffect(() => {
    if (tab !== "open" || started.current) return;
    started.current = true;
    let cancelled = false;
    const start = homeCountry(useAuth.getState().user);
    api
      .techMine()
      .then(
        (mine) => ({ first: techQuery(mine.technologies), from: mine.resume_source?.title ?? null }),
        () => ({ first: "", from: null }),
      )
      .then(({ first, from }) => {
        if (cancelled || touched.current) return;
        setQ(first);
        setSuggestedFrom(first ? from : null);
        void search(first, "", start);
      });
    return () => {
      cancelled = true;
      started.current = false;
    };
  }, [search, tab]);

  const showAll = () => {
    touched.current = true;
    setQ("");
    setPlace("");
    setCountry("");
    setSuggestedFrom(null);
    void search("", "", "");
  };

  useEffect(() => {
    if (tab !== "applied") return;
    openingApi.applications().then(setApps, (e) => toast.error(errorMessage(e)));
  }, [tab]);

  const setTab = (next: Tab) => setParams(next === "live" ? {} : { tab: next }, { replace: true });

  return (
    <>
      <PageHeader title="Job openings" description="Live jobs that suit your skills and experience, from job boards, company sites and employers on Skora." />
      <Tabs className="mb-5" label="Job openings" items={TABS} value={tab} onChange={setTab} />

      {tab === "live" ? (
        <JobsForYou />
      ) : tab === "open" ? (
        <section aria-label="Open jobs">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              touched.current = true;
              setSuggestedFrom(null);
              void search(q, place, country);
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
                className="sm:w-80"
                value={q}
                onFocus={() => (touched.current = true)}
                onChange={(e) => {
                  touched.current = true;
                  setQ(e.target.value);
                }}
                aria-label="Role, skill or company"
                placeholder="Role, skills or company (e.g. Java, Kafka)"
                maxLength={80}
              />
              <Select
                className="sm:w-52"
                aria-label="Country"
                value={country}
                onChange={(e) => {
                  touched.current = true;
                  setCountry(e.target.value);
                }}
              >
                <option value="">Any country</option>
                {COUNTRIES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </Select>
              <div className="relative sm:w-44">
                <MapPin className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" aria-hidden />
                <Input className="pl-9" value={place} onChange={(e) => setPlace(e.target.value)} aria-label="City" placeholder="City" maxLength={80} />
              </div>
            </FilterBar>
          </form>
          {jobs && jobs.length > 0 && (
            <p className="mb-3 text-sm text-muted" role="status">
              {jobs.length} open {jobs.length === 1 ? "job" : "jobs"}
              {suggestedFrom !== null
                ? ` ${jobs.length === 1 ? "matches" : "match"} the technologies Tech Search found in your resume "${suggestedFrom}"${country ? ` in ${country}` : ""}`
                : filtered
                  ? ` ${jobs.length === 1 ? "matches" : "match"} your search`
                  : ""}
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
              action={
                filtered ? (
                  <Button variant="secondary" onClick={showAll}>
                    Show all open jobs
                  </Button>
                ) : undefined
              }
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
