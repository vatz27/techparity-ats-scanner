import { Briefcase, ChevronDown, Columns3, FileSearch, MapPin, Pencil, Plus, Star, Target, Trash2, UsersRound } from "lucide-react";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { fmtD, tone } from "@/components/pv";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { IconAction } from "@/components/ui/icon-action";
import { FilterBar, Pagination, popoverPanel } from "@/components/ui/page";
import {
  Badge,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  Checkbox,
  Label,
  SearchInput,
  Select,
  StatCard,
  StatusChip,
  type BadgeTone,
} from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { errorMessage } from "@/lib/api";
import {
  DEFAULT_COLUMNS,
  EXTRA_COLUMNS,
  hiringStats,
  jdPreview,
  jobStatusLabel,
  parseColumnPrefs,
  postingNote,
  visibleColumns,
  type ColumnPrefs,
  type ExtraColumn,
} from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import { JOB_STATUSES, type HiringJob } from "@/lib/hiringTypes";
import { useTalent } from "@/store/talent";

const COLS_KEY = "techparity-hiring-columns";

/** Chip tone per shown status (lib/hiring jobStatusLabel). */
export const STATUS_TONE: Record<string, BadgeTone> = { Draft: "neutral", Open: "success", "In Progress": "info", Completed: "primary", Expired: "warning" };

/** Status filter options: every shown status (lib/hiring jobStatusLabel adds Expired). */
const STATUS_FILTERS = [...JOB_STATUSES, "Expired"] as const;
const PAGE_SIZE = 10;

/** Jobs matching the status filter ("" = all) and the search text (role, client or location). */
export function filterJobs(jobs: HiringJob[], status: string, query: string): HiringJob[] {
  const q = query.trim().toLowerCase();
  return jobs.filter(
    (j) => (!status || jobStatusLabel(j) === status) && (!q || [j.role, j.client ?? "", j.location].some((v) => v.toLowerCase().includes(q))),
  );
}

const dash = <span className="text-faint">–</span>;

function readCols(): ColumnPrefs {
  try {
    return parseColumnPrefs(localStorage.getItem(COLS_KEY));
  } catch {
    return { ...DEFAULT_COLUMNS };
  }
}

function extraCell(col: ExtraColumn, j: HiringJob) {
  switch (col) {
    case "ranked":
      return <TD>{j.ranked === null ? dash : j.ranked}</TD>;
    case "strong":
      return <TD>{j.strong === null ? dash : <Badge tone={j.strong ? "success" : "neutral"}>{j.strong}</Badge>}</TD>;
    case "best":
      return (
        <TD>
          {j.best_fit === null ? dash : <Badge tone={j.best_fit >= 80 ? "success" : j.best_fit >= 65 ? "primary" : "warning"}>{j.best_fit}%</Badge>}
        </TD>
      );
    case "quality":
      return <TD>{j.quality === null ? dash : <Badge tone={tone(j.quality)}>{j.quality}/100</Badge>}</TD>;
    case "updated":
      return <TD className="whitespace-nowrap text-muted">{fmtD(j.updated_at)}</TD>;
  }
}

/** Employer home: stats, then the jobs table with filters, optional columns and pagination. */
export default function HiringDashboard() {
  const navigate = useNavigate();
  const { pool, loadPool } = useTalent();
  const [jobs, setJobs] = useState<HiringJob[]>([]);
  const [cols, setCols] = useState<ColumnPrefs>(readCols);
  const [colMenu, setColMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const [jdMore, setJdMore] = useState<HiringJob | null>(null);
  const [del, setDel] = useState<HiringJob | null>(null);
  const [status, setStatus] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  const load = useCallback(() => {
    hiringApi.list().then(setJobs, (e) => toast.error(errorMessage(e)));
    loadPool().catch(() => undefined);
  }, [loadPool]);
  useEffect(load, [load]);

  // The Columns menu closes on an outside click or Escape.
  useEffect(() => {
    if (!colMenu) return;
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setColMenu(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setColMenu(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [colMenu]);

  const stats = hiringStats(jobs);
  const shortlisted = (pool?.resumes ?? []).filter((c) => c.status === "shortlisted").length;
  const extra = visibleColumns(cols);
  const filtered = useMemo(() => filterJobs(jobs, status, query), [jobs, status, query]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const rows = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);
  const filtering = !!status || !!query.trim();

  const setCol = (key: ExtraColumn, on: boolean) => {
    const next = { ...cols, [key]: on };
    setCols(next);
    try {
      localStorage.setItem(COLS_KEY, JSON.stringify(next));
    } catch {
      // storage blocked: holds for this visit
    }
  };

  const doDel = async () => {
    if (!del) return;
    try {
      await hiringApi.remove(del.id);
      toast(`"${del.role}" deleted`);
      setDel(null);
      load();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  return (
    <>
      <PageHeader title="Hiring dashboard" description="Your job descriptions and how the candidates in your pool rank against each one." />
      <div className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard label="Open jobs" value={stats.openJobs} pastel="peach" icon={<Briefcase />} />
        <StatCard label="Candidates in pool" value={pool?.total ?? 0} pastel="sky" icon={<UsersRound />} />
        <StatCard
          label="Strong fits, all jobs (80%+)"
          value={stats.strongFits ?? "–"}
          pastel="mint"
          icon={<Target />}
          hint="From each job's last Suggested profiles run; one person can count for several jobs"
        />
        <StatCard label="Shortlisted" value={shortlisted} pastel="butter" icon={<Star />} />
      </div>

      <FilterBar
        action={
          <Link className={buttonVariants()} to="/hiring/jobs/new">
            <Plus aria-hidden />
            New job opening
          </Link>
        }
      >
        <div className="flex items-center gap-2">
          <Label htmlFor="job-status" className="whitespace-nowrap">
            Status:
          </Label>
          <Select
            id="job-status"
            className="flex-1 sm:w-44 sm:flex-none"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {STATUS_FILTERS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </Select>
        </div>
        <SearchInput
          className="w-full sm:w-72"
          aria-label="Search jobs"
          placeholder="Search role, client or location…"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setPage(1);
          }}
        />
      </FilterBar>

      <Card>
        <CardHeader
          actions={
            <div className="relative" ref={menuRef}>
              <Button variant="secondary" size="sm" aria-expanded={colMenu} onClick={() => setColMenu((v) => !v)}>
                <Columns3 aria-hidden />
                Columns
                <ChevronDown aria-hidden />
              </Button>
              {colMenu && (
                <div className={`${popoverPanel} w-60 space-y-1 p-3`}>
                  {EXTRA_COLUMNS.map((c) => (
                    <Checkbox key={c.key} className="w-full py-1" label={c.label} checked={cols[c.key]} onChange={(e) => setCol(c.key, e.target.checked)} />
                  ))}
                  <p className="pt-1 text-xs text-muted">Role, location, status, JD and actions are always shown.</p>
                </div>
              )}
            </div>
          }
        >
          <CardTitle>My jobs</CardTitle>
          <CardDescription>
            Each job keeps its JD and the counts from its last Suggested profiles run. Use Talent Match to rank your pool for a job; match results aren't saved.
          </CardDescription>
        </CardHeader>
        <Table className="min-w-[980px]">
          <THead>
            <tr>
              <TH>Target role · client</TH>
              <TH>Location</TH>
              <TH>Status · expiry</TH>
              <TH>Applicants</TH>
              <TH>Job description</TH>
              {extra.map((c) => (
                <TH key={c.key}>{c.label}</TH>
              ))}
              <TH className="text-right">Actions</TH>
            </tr>
          </THead>
          <TBody>
            {rows.map((j) => {
              const p = jdPreview(j.jd_text);
              const label = jobStatusLabel(j);
              return (
                <TR key={j.id}>
                  <TD>
                    <div className="font-semibold text-fg">{j.role}</div>
                    <div className="text-xs text-muted">
                      {j.client || "—"}
                      {j.years ? ` · ${j.years}+ yrs` : ""}
                    </div>
                  </TD>
                  <TD>
                    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
                      <MapPin className="size-3.5 shrink-0 text-faint" aria-hidden />
                      {j.location}
                    </span>
                  </TD>
                  <TD className="whitespace-nowrap">
                    <StatusChip tone={STATUS_TONE[label] ?? "neutral"}>{label}</StatusChip>
                    <div className="mt-1 text-xs text-muted">{j.expiry_date ? `Expires ${fmtD(j.expiry_date)}` : "No expiry"}</div>
                  </TD>
                  <TD className="whitespace-nowrap" title="Job seekers who applied through Job openings">
                    {j.posted ? <span className="font-semibold text-fg">{j.applicants}</span> : <span className="text-xs text-muted">{postingNote(j)}</span>}
                  </TD>
                  <TD className="min-w-[220px] max-w-[340px] text-muted">
                    {p.text}
                    {p.more && (
                      <>
                        …{" "}
                        <button type="button" className="font-medium text-link hover:underline" onClick={() => setJdMore(j)}>
                          more…
                        </button>
                      </>
                    )}
                  </TD>
                  {extra.map((c) => (
                    <Fragment key={c.key}>{extraCell(c.key, j)}</Fragment>
                  ))}
                  <TD>
                    <div className="flex flex-nowrap items-center justify-end gap-0.5">
                      <IconAction to={`/hire?job=${j.id}`} label="Talent Match: rank candidates for this job" tone="primary" icon={<Target aria-hidden />} />
                      <IconAction to={`/hire/candidates?job=${j.id}`} label="View candidates" icon={<UsersRound aria-hidden />} extra={j.candidates} />
                      <IconAction to={`/hiring/jobs/${j.id}/review`} label="Review JD" icon={<FileSearch aria-hidden />} />
                      <IconAction to={`/hiring/jobs/${j.id}/edit`} label="Edit job" icon={<Pencil aria-hidden />} />
                      <IconAction onClick={() => setDel(j)} label="Delete job" tone="danger" align="end" icon={<Trash2 aria-hidden />} />
                    </div>
                  </TD>
                </TR>
              );
            })}
            {rows.length === 0 && (
              <tr>
                <TD colSpan={11} className="py-10 text-center text-muted">
                  {jobs.length === 0 ? (
                    <>
                      No jobs yet. <Link to="/hiring/jobs/new">Create a job opening</Link>.
                    </>
                  ) : (
                    "No jobs match these filters."
                  )}
                </TD>
              </tr>
            )}
          </TBody>
        </Table>
        {filtered.length > PAGE_SIZE && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3">
            <p className="text-xs text-muted tabular-nums">
              Showing {(current - 1) * PAGE_SIZE + 1}–{Math.min(current * PAGE_SIZE, filtered.length)} of {filtered.length} jobs
              {filtering ? " (filtered)" : ""}
            </p>
            <Pagination page={current} pages={pages} onChange={setPage} label="Jobs pages" />
          </div>
        )}
      </Card>

      <Dialog
        open={!!jdMore}
        onClose={() => setJdMore(null)}
        title={jdMore?.role ?? ""}
        description={jdMore ? [jdMore.client, jdMore.location].filter(Boolean).join(" · ") : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setJdMore(null)}>
              Close
            </Button>
            <Button onClick={() => jdMore && navigate(`/hiring/jobs/${jdMore.id}/edit`)}>
              <Pencil aria-hidden />
              Edit job
            </Button>
          </>
        }
      >
        {jdMore && <div className="whitespace-pre-wrap text-sm leading-relaxed text-body">{jdMore.jd_text}</div>}
      </Dialog>

      <Dialog
        open={!!del}
        onClose={() => setDel(null)}
        title={del ? `Delete "${del.role}"?` : "Delete job?"}
        description={
          del
            ? `This removes the job and its job description. The ${del.candidates} candidate${del.candidates === 1 ? "" : "s"} linked to it stay in your candidate pool, no longer linked to a job. This can't be undone.`
            : undefined
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setDel(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={() => void doDel()}>
              Delete job
            </Button>
          </>
        }
      />
    </>
  );
}
