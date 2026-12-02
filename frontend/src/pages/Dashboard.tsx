import { BriefcaseBusiness, ChartColumn, ChevronDown, Columns3, Gauge, History, ListChecks, Pencil, Plus, ScanSearch, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { Thumb } from "@/components/resume/ResumeView";
import { ScanDialog } from "@/components/resume/ScanDialog";
import { tone } from "@/components/resume/ui";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { IconAction } from "@/components/ui/icon-action";
import { popoverPanel } from "@/components/ui/page";
import type { Pastel } from "@/components/ui/pastel";
import { Badge, Card, CardDescription, CardHeader, CardTitle, Checkbox, StatCard, type StatTone } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { normalize, sampleData } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeData, ResumeOut, ResumeSummary } from "@/lib/resumeTypes";
import type { AuditSummary } from "@/lib/types";
import { getTemplate, hasTemplate } from "@/lib/templates";
import { formatDate } from "@/lib/utils";
import { useAudits } from "@/store/audits";

type ColKey = "tpl" | "ats" | "vers" | "upd";
const RCOLS: [ColKey, string][] = [
  ["tpl", "Template"],
  ["ats", "ATS readiness"],
  ["vers", "Versions"],
  ["upd", "Updated"],
];
const COLS_KEY = "techparity-hub-columns";
const NO_COLS: Record<ColKey, boolean> = { tpl: false, ats: false, vers: false, upd: false };

function readCols(): Record<ColKey, boolean> {
  try {
    return { ...NO_COLS, ...(JSON.parse(localStorage.getItem(COLS_KEY) ?? "{}") as object) };
  } catch {
    return NO_COLS;
  }
}

/** Stat tone for a score band (resume/ui tone: good 75+, fair 50+, else poor). */
const SCORE_TONE: Record<ReturnType<typeof tone>, StatTone> = { good: "success", fair: "warning", poor: "danger" };

/** The four stat tiles, from the person's audits (one per job scanned against): label, value, value tone. */
export function hubStats(audits: AuditSummary[]): [string, string, StatTone][] {
  const n = audits.length;
  const avg = n ? Math.round(audits.reduce((sum, a) => sum + a.latest.overall, 0) / n) : 0;
  const gaps = audits.reduce((sum, a) => sum + Math.max(0, a.first.missing_count - a.latest.missing_count), 0);
  const versions = audits.reduce((sum, a) => sum + a.version_count, 0);
  return [
    ["Scans", String(n), "neutral"],
    ["Avg overall match", n ? `${avg}%` : "—", n ? SCORE_TONE[tone(avg)] : "neutral"],
    ["Keyword gaps closed", String(gaps), "neutral"],
    ["Saved versions", String(versions), "neutral"],
  ];
}

const STAT_ICONS = [<ScanSearch key="scans" />, <Gauge key="avg" />, <ListChecks key="gaps" />, <History key="versions" />];
const STAT_PASTELS: Pastel[] = ["lavender", "mint", "peach", "sky"];

const atsBadge = (n: number): "good" | "fair" | "poor" => (n >= 80 ? "good" : n >= 60 ? "fair" : "poor");
const placeholder = sampleData();

/** A row's thumbnail. The list has no resume content, so a row asks for it only once it scrolls into view. */
function RowThumb({ resume, data, onVisible }: { resume: ResumeSummary; data: ResumeData | undefined; onVisible: (id: number) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (data || !el) return;
    if (typeof IntersectionObserver === "undefined") return void onVisible(resume.id);
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      io.disconnect();
      onVisible(resume.id);
    });
    io.observe(el);
    return () => io.disconnect();
  }, [data, resume.id, onVisible]);
  return (
    <div ref={ref} className="w-[38px] shrink-0">
      <Thumb data={data ?? placeholder} templateId={resume.template_id} accent={resume.accent} font={resume.font} />
    </div>
  );
}

/** V.dashboard: Application Hub. */
export default function Dashboard() {
  const { summaries, loadSummaries, summariesLoaded } = useAudits();
  const location = useLocation();
  const navigate = useNavigate();
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [full, setFull] = useState<Record<number, ResumeData>>({});
  const [cols, setCols] = useState(readCols);
  const [menu, setMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const [toDelete, setToDelete] = useState<ResumeSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [scan, setScan] = useState<{ resume: ResumeOut; prefill: { title: string; jd: string } | null } | null>(null);

  useEffect(() => {
    if ((location.state as { blocked?: boolean } | null)?.blocked) {
      toast.error("That page is for administrators only", { id: "admin-only" });
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [location, navigate]);

  useEffect(() => {
    if (!summariesLoaded) loadSummaries().catch((error) => toast.error(errorMessage(error)));
  }, [summariesLoaded, loadSummaries]);

  const requested = useRef(new Set<number>());
  const loadThumb = useCallback((id: number) => {
    if (requested.current.has(id)) return;
    requested.current.add(id);
    resumeApi.get(id).then(
      (r) => setFull((f) => ({ ...f, [id]: normalize(r.data) })),
      () => requested.current.delete(id),
    );
  }, []);

  const loadResumes = useCallback(() => {
    resumeApi
      .list()
      .then(setResumes)
      .catch((error) => {
        setResumes([]);
        toast.error(errorMessage(error));
      });
  }, []);
  useEffect(loadResumes, [loadResumes]);

  useEffect(() => {
    if (!menu) return;
    const close = (e: MouseEvent) => !menuRef.current?.contains(e.target as Node) && setMenu(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menu]);

  const stats = useMemo(() => hubStats(summaries), [summaries]);
  const shown = RCOLS.filter(([k]) => cols[k]);

  const toggleCol = (k: ColKey) => {
    const next = { ...cols, [k]: !cols[k] };
    setCols(next);
    try {
      localStorage.setItem(COLS_KEY, JSON.stringify(next));
    } catch {
      // Private mode: the choice lasts for this visit.
    }
  };

  const openScan = async (r: ResumeSummary) => {
    try {
      const resume = await resumeApi.get(r.id);
      let prefill: { title: string; jd: string } | null = null;
      if (r.last_audit) {
        const audit = await api.getAudit(r.last_audit.id).catch(() => null);
        const v = audit?.versions[audit.versions.length - 1];
        if (audit && v) prefill = { title: audit.title, jd: v.jd_text };
      }
      setScan({ resume: { ...resume, data: normalize(resume.data) }, prefill });
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  const runDelete = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await resumeApi.remove(toDelete.id);
      toast.success(`Deleted "${toDelete.title}"`);
      setToDelete(null);
      loadResumes();
      useAudits.setState({ summariesLoaded: false });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Application Hub"
        description="Your resumes, how they score and the jobs you're applying to."
        actions={
          <>
            <Link className={buttonVariants({ variant: "secondary" })} to="/audits/new">
              <ScanSearch aria-hidden />
              Scan a resume
            </Link>
            <Link className={buttonVariants()} to="/resumes/new">
              <Plus aria-hidden />
              New resume
            </Link>
          </>
        }
      />
      <div className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        {stats.map(([l, v, t], i) => (
          <StatCard key={l} label={l} value={summariesLoaded ? v : "…"} valueTone={t} pastel={STAT_PASTELS[i]} icon={STAT_ICONS[i]} />
        ))}
      </div>
      <Card>
        <CardHeader
          actions={
            <div className="relative" ref={menuRef}>
              <Button variant="secondary" size="sm" aria-expanded={menu} onClick={() => setMenu((m) => !m)}>
                <Columns3 aria-hidden />
                Columns
                <ChevronDown aria-hidden />
              </Button>
              {menu && (
                <div className={`${popoverPanel} w-60 space-y-1 p-3`}>
                  {RCOLS.map(([k, l]) => (
                    <Checkbox key={k} className="w-full py-1" label={l} checked={cols[k]} onChange={() => toggleCol(k)} />
                  ))}
                  <p className="pt-1 text-xs text-muted">Resume, last scan and actions are always shown.</p>
                </div>
              )}
            </div>
          }
        >
          <CardTitle>My resumes</CardTitle>
          <CardDescription>Open a resume to edit it, review it and scan it again. Each scan adds a version to its audit report.</CardDescription>
        </CardHeader>
        <Table className="min-w-[680px]">
          <THead>
            <tr>
              <TH>Resume</TH>
              <TH>Last scan</TH>
              {shown.map(([k, l]) => (
                <TH key={k}>{l}</TH>
              ))}
              <TH className="text-right">Actions</TH>
            </tr>
          </THead>
          <TBody>
            {!resumes ? (
              <tr>
                <TD colSpan={9} className="py-10 text-center text-muted">
                  Loading your resumes…
                </TD>
              </tr>
            ) : resumes.length === 0 ? (
              <tr>
                <TD colSpan={9} className="py-10 text-center text-muted">
                  No resumes yet. <Link to="/resumes/new">Create your first resume</Link>, or <Link to="/audits/new">scan a resume</Link> you already
                  have.
                </TD>
              </tr>
            ) : (
              resumes.map((p) => {
                const last = p.last_audit;
                return (
                  <TR key={p.id}>
                    <TD>
                      <div className="flex items-center gap-3">
                        <RowThumb resume={p} data={full[p.id]} onVisible={loadThumb} />
                        <Link to={`/resumes/${p.id}/edit`} className="font-semibold text-fg hover:text-link">
                          {p.title}
                        </Link>
                      </div>
                    </TD>
                    <TD>
                      {last ? (
                        <div className="space-y-1">
                          <div className="text-sm text-body">{last.title}</div>
                          <Badge tone={tone(last.overall)}>{last.overall}% overall</Badge>
                        </div>
                      ) : (
                        <span className="text-sm text-muted">Not scanned yet</span>
                      )}
                    </TD>
                    {cols.tpl && (
                      <TD className={hasTemplate(p.template_id) ? "text-body" : "text-muted"}>
                        {hasTemplate(p.template_id) ? getTemplate(p.template_id).name : "No template yet"}
                      </TD>
                    )}
                    {cols.ats && (
                      <TD>
                        <Badge tone={atsBadge(p.ats_score)}>{p.ats_score}/100</Badge>
                      </TD>
                    )}
                    {cols.vers && <TD className="text-muted">{last ? `${last.versions} (${last.version_label})` : "—"}</TD>}
                    {cols.upd && <TD className="whitespace-nowrap text-muted">{formatDate(p.updated_at)}</TD>}
                    <TD>
                      <div className="flex flex-nowrap items-center justify-end gap-0.5">
                        <IconAction to={`/resumes/${p.id}/edit`} label="Edit resume" icon={<Pencil aria-hidden />} />
                        <IconAction onClick={() => void openScan(p)} label="Scan again" icon={<ScanSearch aria-hidden />} />
                        {last ? (
                          <IconAction to={`/audits/${last.id}`} label="Audit report" icon={<ChartColumn aria-hidden />} />
                        ) : (
                          <IconAction onClick={() => undefined} disabled label="Audit report (scan it first)" icon={<ChartColumn aria-hidden />} />
                        )}
                        <IconAction to={`/resumes/${p.id}/review?tab=jobs`} label="Apply jobs" tone="primary" icon={<BriefcaseBusiness aria-hidden />} />
                        <IconAction onClick={() => setToDelete(p)} label="Delete resume" tone="danger" align="end" icon={<Trash2 aria-hidden />} />
                      </div>
                    </TD>
                  </TR>
                );
              })
            )}
          </TBody>
        </Table>
      </Card>

      <Dialog
        open={!!toDelete}
        onClose={() => setToDelete(null)}
        title="Delete this resume?"
        description={`"${toDelete?.title ?? ""}" and the audit reports scanned from it will be removed. This can't be undone.`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setToDelete(null)}>
              Cancel
            </Button>
            <Button variant="destructive" loading={deleting} onClick={() => void runDelete()}>
              {deleting ? "Deleting…" : "Delete resume"}
            </Button>
          </>
        }
      />
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={scan.resume.title}
          data={scan.resume.data}
          templateId={scan.resume.template_id}
          accent={scan.resume.accent}
          font={scan.resume.font}
          rescan={!!scan.resume.last_audit}
          prefill={scan.prefill}
          ensureId={async () => scan.resume.id}
          onScanned={loadResumes}
        />
      )}
    </>
  );
}
