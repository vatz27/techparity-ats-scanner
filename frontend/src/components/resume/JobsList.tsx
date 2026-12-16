import { BriefcaseBusiness, ChevronDown, ChevronUp, ExternalLink, Gauge, Lightbulb, Search, Star, ThumbsUp, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Checkbox, Input, Select, Skeleton, StatusChip, type BadgeTone } from "@/components/ui/primitives";

import { errorMessage } from "@/lib/api";
import { JOB_COUNTRIES, homeCountry } from "@/lib/countries";
import { LEVELS, levelsOf, readApplied, writeApplied } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { Job, JobResults, JobSearch, ResumeOut } from "@/lib/resumeTypes";
import { pastelCallout, pastelChip, type Pastel } from "@/lib/reportTone";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

import { MultiSelect } from "./fields";
import { ScanDialog } from "./ScanDialog";
import { FIT_FILL, fitBand, FitRing } from "./ui";

const COUNTRIES = ["Anywhere", "Remote", ...JOB_COUNTRIES];

export function ago(iso: string | null): string {
  if (!iso) return "";
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 864e5);
  if (!Number.isFinite(days)) return "";
  if (days <= 0) return "today";
  if (days === 1) return "1 day ago";
  if (days < 7) return `${days} days ago`;
  if (days < 30) return `${Math.floor(days / 7)} week${days < 14 ? "" : "s"} ago`;
  return `${Math.floor(days / 30)} mo ago`;
}

export const fitLabel = (s: number) => (s >= 80 ? "Excellent" : s >= 65 ? "Good" : s >= 45 ? "Fair" : "Low");
const fitBadge = (s: number): BadgeTone => (s >= 80 ? "success" : s >= 65 ? "primary" : s >= 50 ? "warning" : "neutral");

const STAT_ICONS = [<BriefcaseBusiness key="jobs" />, <Gauge key="avg" />, <Star key="excellent" />, <ThumbsUp key="good" />];
const STAT_PASTELS: Pastel[] = ["lavender", "mint", "peach", "sky"];

/** Jobs shown at first, and added by each "Show more". */
const PAGE = 20;

/** Live jobs from job boards and company career pages, each scored against this resume, best fit first. With no role
 * typed it searches for the person: their own titles and skills. Only the search terms leave the server. */
export function JobsList({ resume, defaultRole, level }: { resume: ResumeOut; defaultRole: string; level?: string }) {
  const data = resume.data;
  const user = useAuth((s) => s.user);
  const userId = user?.id;
  const [role, setRole] = useState(defaultRole);
  // The person's own country first: the resume's location, else their phone's country, else India.
  const [country, setCountry] = useState(() => homeCountry(user, data.personal.location));
  const [levels, setLevels] = useState<string[]>(() => levelsOf(level));
  const [remote, setRemote] = useState(true);
  const [res, setRes] = useState<JobResults | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [shown, setShown] = useState(PAGE);
  const [applied, setApplied] = useState<Record<string, string>>(() => readApplied(userId));
  const [scanJob, setScanJob] = useState<{ job: Job; prefill: { title: string; jd: string } } | null>(null);

  const runSearch = useCallback(async (q: JobSearch) => {
    setBusy(true);
    try {
      setRes(await resumeApi.searchJobs(q));
      setShown(PAGE);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }, []);

  const query = (r: string): JobSearch => ({
    role: r.trim(),
    country: country === "Anywhere" ? "" : country,
    level: levels.join(","),
    include_remote: remote,
    resume_id: resume.id,
  });

  // Search once on open with the starting filters; later searches are explicit.
  const firstQuery = useRef(query(defaultRole));
  useEffect(() => {
    void runSearch(firstQuery.current);
  }, [runSearch]);

  const jobs = res?.jobs ?? [];
  const stats = useMemo(() => {
    const scores = jobs.map((j) => j.fit?.score ?? 0);
    return [
      [String(res?.total ?? jobs.length), "jobs scored against your resume"],
      [jobs.length ? String(Math.round(scores.reduce((a, b) => a + b, 0) / jobs.length)) : "—", "average fit"],
      [String(scores.filter((s) => s >= 80).length), "excellent matches (80+)"],
      [String(scores.filter((s) => s >= 65 && s < 80).length), "good matches (65–79)"],
    ];
  }, [jobs, res?.total]);

  // Applied marks are the person's own record, set and cleared by hand: opening a job post doesn't mean they applied.
  const toggleApplied = (job: Job) => {
    const { [job.id]: was, ...rest } = applied;
    const next = was === undefined ? { ...applied, [job.id]: resume.title } : rest;
    setApplied(next);
    writeApplied(userId, next);
    toast.success(was === undefined ? `Marked as applied with "${resume.title}"` : "Applied mark removed");
  };

  const down = (res?.sources ?? []).filter((s) => !s.ok);

  return (
    <div>
      <form
        className="mb-4 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center"
        onSubmit={(e) => {
          e.preventDefault();
          void runSearch(query(role));
        }}
      >
        <Input className="sm:max-w-[260px]" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Role or keywords" placeholder="Any role that suits me" />
        <Select className="sm:w-[160px]" aria-label="Country" value={country} onChange={(e) => setCountry(e.target.value)}>
          {COUNTRIES.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </Select>
        <Button type="submit" disabled={busy}>
          {!busy && <Search aria-hidden />}
          {busy ? "Searching…" : "Search jobs"}
        </Button>
        <div className="sm:w-[200px]">
          <MultiSelect id="job-levels" label="Experience level" options={LEVELS} value={levels} onChange={setLevels} placeholder="Any level" />
        </div>
        <Checkbox label="Include remote jobs open worldwide" checked={remote} onChange={(e) => setRemote(e.target.checked)} />
      </form>
      <dl className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map(([v, l], i) => (
          <div key={l} className="flex items-center gap-3 rounded-lg border border-line bg-surface p-3 shadow-card">
            <span className={cn("flex size-9 shrink-0 items-center justify-center rounded-full [&_svg]:size-4", pastelChip[STAT_PASTELS[i] ?? "lavender"])}>
              {STAT_ICONS[i]}
            </span>
            <div className="flex min-w-0 flex-col-reverse">
              <dt className="text-xs text-muted">{l}</dt>
              <dd className="text-xl font-semibold leading-tight tabular-nums text-fg">{v}</dd>
            </div>
          </div>
        ))}
      </dl>
      {down.length > 0 && (
        <p className={cn("mb-3 flex items-start gap-2 rounded-lg border p-3 text-sm", pastelCallout.butter)}>
          <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          {down.map((s) => s.name).join(", ")} didn't answer this time, so their jobs are missing.
        </p>
      )}
      {busy && !res && (
        <div className="space-y-3" aria-busy="true">
          <p className="text-sm text-muted">Searching job boards and company sites, then scoring each job against your resume. This can take 15 seconds.</p>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      )}
      {res && jobs.length > 0 && res.searched.length > 0 && (
        <p className="mb-1 text-sm text-muted" role="status">
          Best fits first. Searched for {res.searched.join(", ")}.
        </p>
      )}
      {res && jobs.length === 0 && <p className="text-sm text-muted">No jobs found for these filters. Try a broader role, another country or include remote jobs.</p>}
      <ul className="divide-y divide-line">
        {jobs.slice(0, shown).map((j) => {
          const fit = j.fit;
          const s = fit?.score ?? 0;
          const m = fit?.matched.length ?? 0;
          const p = fit?.partial.length ?? 0;
          const x = fit?.missing.length ?? 0;
          const tot = fit?.total || m + p + x || 1;
          const isOpen = open === j.id;
          return (
            <li key={j.id} className="grid grid-cols-[58px_minmax(0,1fr)] items-start gap-x-3.5 gap-y-3 py-4 md:grid-cols-[58px_minmax(0,1fr)_auto]">
              <FitRing score={s} />
              <div className="min-w-0">
                <p className="flex items-center gap-2 font-semibold text-fg">
                  <span aria-hidden className={cn("size-3 shrink-0 rounded", FIT_FILL[fitBand(s)])} />
                  <span className="min-w-0">{j.title}</span>
                </p>
                <p className="text-sm text-muted">{[j.company, j.location || (j.remote ? "Remote" : ""), ago(j.posted_at)].filter(Boolean).join(" · ")}</p>
                <div className="my-2 flex flex-wrap gap-1.5">
                  <Badge tone={fitBadge(s)}>{fit?.label || fitLabel(s)} match</Badge>
                  {j.salary && <Badge>{j.salary}</Badge>}
                  <Badge>via {j.source}</Badge>
                  {/* The skills they share say more than the board's own tags. */}
                  {(fit?.matched.length ? fit.matched : j.tags).slice(0, 5).map((t) => (
                    <Badge key={t}>{t}</Badge>
                  ))}
                </div>
                {fit && (
                  <>
                    <div className="flex h-1.5 max-w-[360px] overflow-hidden rounded-full bg-subtle" aria-hidden>
                      <span className="bg-success" style={{ width: `${(m / tot) * 100}%` }} />
                      <span className="bg-warning" style={{ width: `${(p / tot) * 100}%` }} />
                    </div>
                    <p className="mt-1 text-xs text-muted">
                      {fit.total ? `${m} matched · ${p} partial · ${x} missing of ${fit.total} skills in the post` : "The post names no specific skills"}
                    </p>
                  </>
                )}
                {isOpen && fit && (
                  <div className="mt-2 space-y-0.5 text-sm">
                    {fit.matched.length > 0 && (
                      <p>
                        <span className="font-semibold text-fg">Matched:</span> <span className="text-muted">{fit.matched.join(", ")}</span>
                      </p>
                    )}
                    {fit.partial.length > 0 && (
                      <p>
                        <span className="font-semibold text-fg">Partial:</span> <span className="text-muted">{fit.partial.map((q) => `${q.skill} ≈ ${q.via}`).join(", ")}</span>
                      </p>
                    )}
                    {fit.missing.length > 0 && (
                      <p>
                        <span className="font-semibold text-fg">Missing:</span> <span className="text-muted">{fit.missing.join(", ")}</span>
                      </p>
                    )}
                    {fit.tips.length > 0 && (
                      <ul className="mt-1 space-y-0.5">
                        {fit.tips.map((tip) => (
                          <li key={tip} className="flex items-start gap-1.5 text-body">
                            <Lightbulb className="mt-0.5 size-3.5 shrink-0 text-warning-fg" aria-hidden />
                            {tip}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
              <div className="col-start-2 flex flex-col items-stretch gap-1.5 sm:max-w-[240px] md:col-start-auto md:w-[200px]">
                {j.id in applied && (
                  <StatusChip tone="success" className="justify-center whitespace-normal text-center">
                    Applied{applied[j.id] ? ` with ${applied[j.id]}` : ""}
                  </StatusChip>
                )}
                <a className={cn(buttonVariants({ size: "sm" }), "relative")} href={j.url} target="_blank" rel="noopener noreferrer">
                  Apply now
                  <ExternalLink aria-hidden />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
                <Button variant="ghost" size="sm" aria-pressed={j.id in applied} onClick={() => toggleApplied(j)}>
                  {j.id in applied ? "Unmark applied" : "Mark as applied"}
                </Button>
                <Button variant="secondary" size="sm" onClick={() => setScanJob({ job: j, prefill: { title: j.title, jd: "" } })}>
                  Scan against this job
                </Button>
                <Button variant="ghost" size="sm" aria-expanded={isOpen} disabled={!fit} onClick={() => setOpen(isOpen ? null : j.id)}>
                  {isOpen ? "Hide details" : "Why this score"}
                  {isOpen ? <ChevronUp aria-hidden /> : <ChevronDown aria-hidden />}
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
      {jobs.length > shown && (
        <div className="flex justify-center border-t border-line pt-4">
          <Button variant="secondary" onClick={() => setShown(shown + PAGE)}>
            Show {Math.min(PAGE, jobs.length - shown)} more
          </Button>
        </div>
      )}
      {res && res.links.length > 0 && (
        <p className="mt-3 text-xs text-muted">
          Search the big job sites with the same filters:{" "}
          {res.links.map((l, i) => (
            <span key={l.url}>
              {i > 0 && " · "}
              <a href={l.url} target="_blank" rel="noopener noreferrer" className="font-medium text-link">
                {l.name}
              </a>
            </span>
          ))}
        </p>
      )}
      {scanJob && (
        <ScanDialog
          open
          onClose={() => setScanJob(null)}
          title={resume.title}
          data={data}
          templateId={resume.template_id}
          accent={resume.accent}
          font={resume.font}
          rescan={!!resume.last_audit}
          prefill={scanJob.prefill}
          jobLink={{ url: scanJob.job.url, site: scanJob.job.source }}
          ensureId={async () => resume.id}
        />
      )}
    </div>
  );
}
