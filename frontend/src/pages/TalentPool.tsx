import { CircleCheck, CircleX, Eye, EyeOff, Filter, Target, Trash2, Upload, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { CandidateDrawer } from "@/components/talent/CandidateDrawer";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { IconAction } from "@/components/ui/icon-action";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Checkbox, Label, Select, StatusChip } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { errorMessage } from "@/lib/api";
import { CANDIDATE_STATUS_TONE } from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import { formatYears } from "@/lib/experience";
import { STATUS_LABEL, daysUntil, displayName, isRevealed } from "@/lib/talent";
import { MAX_UPLOAD_FILES, ORIGINS, UPLOAD_ACCEPT } from "@/lib/talentApi";
import type { PoolResume, UploadOut } from "@/lib/talentTypes";
import { pastelCallout } from "@/lib/reportTone";
import { cn } from "@/lib/utils";
import { useTalent } from "@/store/talent";

const MAX_BYTES = 5 * 1024 * 1024;
const EXT = /\.(pdf|docx|txt|md)$/i;

/** Upload resumes and manage the private candidate pool. */
export default function TalentPool() {
  const { pool, loadPool, upload, updateResume, removeResume, removeAll, blind, setBlind } = useTalent();
  const [files, setFiles] = useState<File[]>([]);
  const [origin, setOrigin] = useState<string>("Applicant");
  const [consent, setConsent] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [lastUpload, setLastUpload] = useState<UploadOut | null>(null);
  const [confirmAll, setConfirmAll] = useState(false);
  const [confirmOne, setConfirmOne] = useState<PoolResume | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [jobName, setJobName] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [params, setParams] = useSearchParams();
  const jobFilter = Number(params.get("job")) || null;

  useEffect(() => {
    loadPool().catch((e) => toast.error(errorMessage(e)));
  }, [loadPool]);

  // Name the job from the jobs API, so the banner never falls back to "job #2".
  useEffect(() => {
    setJobName(null);
    if (!jobFilter) return;
    let live = true;
    hiringApi.get(jobFilter).then(
      (j) => live && setJobName(j.role),
      () => live && setJobName("a job that no longer exists"),
    );
    return () => {
      live = false;
    };
  }, [jobFilter]);

  const add = (list: FileList | null | undefined) => {
    if (!list) return;
    const incoming = [...list];
    const bad = incoming.filter((f) => !EXT.test(f.name) || f.size > MAX_BYTES);
    if (bad.length) toast.error(`Skipped ${bad.length} file${bad.length === 1 ? "" : "s"}: use PDF, DOCX, TXT or MD up to 5 MB`);
    const merged = [...files];
    for (const f of incoming.filter((x) => !bad.includes(x))) if (!merged.some((m) => m.name === f.name && m.size === f.size)) merged.push(f);
    if (merged.length > MAX_UPLOAD_FILES) toast.error(`Up to ${MAX_UPLOAD_FILES} files per upload`);
    setFiles(merged.slice(0, MAX_UPLOAD_FILES));
    if (inputRef.current) inputRef.current.value = "";
  };

  const submit = async () => {
    setUploading(true);
    try {
      const out = await upload(files, origin, consent, jobFilter);
      setLastUpload(out);
      setFiles([]);
      toast(`${out.added} added, ${out.updated} updated`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setUploading(false);
    }
  };

  const all = pool?.resumes ?? [];
  const rows = jobFilter ? all.filter((r) => r.job_id === jobFilter) : all;
  const jobRole = jobName ?? all.find((r) => r.job_id === jobFilter)?.job_role ?? "this job";
  const opened = all.find((r) => r.id === openId) ?? null;
  const byOrigin = pool ? Object.entries(pool.by_origin).map(([o, n]) => `${o} ${n}`).join(" · ") : "";

  const clearJob = () =>
    setParams((p) => {
      const n = new URLSearchParams(p);
      n.delete("job");
      return n;
    });

  const deleteAll = () =>
    removeAll().then(
      () => {
        toast("All resumes deleted");
        setConfirmAll(false);
      },
      (e) => toast.error(errorMessage(e)),
    );

  const deleteOne = (c: PoolResume) =>
    removeResume(c.id).then(
      () => {
        toast("Resume deleted");
        setConfirmOne(null);
      },
      (e) => toast.error(errorMessage(e)),
    );

  return (
    <>
      <PageHeader
        title="Candidate pool"
        description="Resumes you upload stay private to your account and are only ranked against your own job descriptions."
        actions={
          <Link className={buttonVariants()} to={jobFilter ? `/hire?job=${jobFilter}` : "/hire"}>
            <Target aria-hidden />
            Match a JD
          </Link>
        }
      />
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        <Card>
          <CardHeader>
            <CardTitle>Add resumes</CardTitle>
            <CardDescription>
              Resumes with the same email replace the earlier copy.{jobFilter ? ` New people are linked to ${jobRole}.` : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <label
              className={
                "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-pastel-mint-ink/35 bg-pastel-mint/40 px-4 py-8 " +
                "text-center transition-colors hover:border-pastel-mint-ink/60 hover:bg-pastel-mint/70 " +
                "focus-within:ring-2 focus-within:ring-primary focus-within:ring-offset-2 focus-within:ring-offset-surface"
              }
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                add(e.dataTransfer.files);
              }}
            >
              <span className="flex size-10 items-center justify-center rounded-full bg-pastel-mint text-pastel-mint-ink">
                <Upload className="size-[18px]" aria-hidden />
              </span>
              <b className="font-semibold text-fg">Drop resumes here or click to choose</b>
              <span className="text-xs text-muted">Up to {MAX_UPLOAD_FILES} files · PDF, DOCX, TXT or MD · 5 MB each</span>
              <input ref={inputRef} type="file" multiple accept={UPLOAD_ACCEPT} className="sr-only" onChange={(e) => add(e.target.files)} />
            </label>
            {files.length > 0 && (
              <ul className="divide-y divide-line rounded-lg border border-line">
                {files.map((f) => (
                  <li className="flex items-center justify-between gap-2 py-1 pl-3 pr-1 text-xs text-body" key={`${f.name}-${f.size}`}>
                    <span className="min-w-0 truncate">{f.name}</span>
                    <IconAction label={`Remove ${f.name}`} tone="danger" align="end" icon={<X aria-hidden />} onClick={() => setFiles((x) => x.filter((y) => y !== f))} />
                  </li>
                ))}
              </ul>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="pool-origin" className="block">
                Where they came from
              </Label>
              <Select id="pool-origin" value={origin} onChange={(e) => setOrigin(e.target.value)}>
                {ORIGINS.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </Select>
            </div>
            <Checkbox label="I obtained these resumes lawfully for recruiting." checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <div>
              <Button disabled={!files.length || !consent} loading={uploading} onClick={() => void submit()}>
                {!uploading && <Upload aria-hidden />}
                Upload resumes
              </Button>
            </div>
            {lastUpload && (
              <ul className="space-y-1 text-sm" aria-live="polite">
                {lastUpload.results.map((r) => (
                  <li key={r.file} className={cn("flex items-start gap-1.5", r.ok ? "text-body" : "text-muted")}>
                    {r.ok ? (
                      <CircleCheck className="mt-0.5 size-4 shrink-0 text-success-fg" role="img" aria-label="Done" />
                    ) : (
                      <CircleX className="mt-0.5 size-4 shrink-0 text-danger-fg" role="img" aria-label="Failed" />
                    )}
                    <span className="min-w-0 break-words">
                      {r.file} <span className="text-muted">{r.ok ? (r.updated ? "updated (same email)" : "added") : r.error}</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card className="min-w-0">
          <CardHeader
            actions={
              <>
                <Button variant="secondary" size="sm" aria-pressed={blind} onClick={() => setBlind(!blind)}>
                  {blind ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
                  Blind mode {blind ? "on" : "off"}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="text-danger-fg hover:bg-danger-soft hover:text-danger-fg"
                  disabled={!all.length}
                  onClick={() => setConfirmAll(true)}
                >
                  <Trash2 aria-hidden />
                  Delete all
                </Button>
              </>
            }
          >
            <CardTitle>Your pool ({pool?.total ?? 0})</CardTitle>
            <CardDescription>
              Resumes are deleted automatically after {pool?.retention_days ?? 180} days. {byOrigin}
            </CardDescription>
          </CardHeader>
          {jobFilter && (
            <div className={cn("mx-5 mb-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border py-1.5 pl-3.5 pr-1.5 text-sm", pastelCallout.mint)}>
              <span className="inline-flex items-center gap-2">
                <Filter className="size-4 shrink-0" aria-hidden />
                <span>
                  Showing candidates for <b className="font-semibold">{jobRole}</b>
                </span>
              </span>
              <Button variant="ghost" size="sm" className="text-pastel-mint-ink hover:bg-surface/60 hover:text-pastel-mint-ink" onClick={clearJob}>
                Show all jobs
                <X aria-hidden />
              </Button>
            </div>
          )}
          <Table className="min-w-[640px]">
            <THead>
              <tr>
                <TH>Candidate</TH>
                <TH>Job</TH>
                <TH>Origin</TH>
                <TH>Years</TH>
                <TH>Status</TH>
                <TH>Expires</TH>
                <TH>
                  <span className="sr-only">Actions</span>
                </TH>
              </tr>
            </THead>
            <TBody>
              {rows.map((c) => {
                const days = daysUntil(c.expires_at);
                const name = displayName(c, blind);
                return (
                  <TR key={c.id}>
                    <TD className="min-w-[200px] max-w-[260px]">
                      <button
                        type="button"
                        onClick={() => setOpenId(c.id)}
                        aria-label={`Open ${name}: status and notes`}
                        className={cn("rounded-sm text-left font-semibold text-fg hover:text-link hover:underline", focusRing)}
                      >
                        {name}
                      </button>
                      {isRevealed(c.status, blind) && c.email && <div className="text-xs text-muted [overflow-wrap:anywhere]">{c.email}</div>}
                      {c.status === "contacted" && c.job_id ? (
                        <div className="text-xs text-info-fg">Emailed from JD review</div>
                      ) : c.status === "applied" ? (
                        <div className="text-xs text-info-fg">Applied through Job openings</div>
                      ) : (
                        <div className="text-xs text-muted [overflow-wrap:anywhere]">{c.file_name}</div>
                      )}
                    </TD>
                    <TD className="min-w-[120px] text-sm">{c.job_role || "—"}</TD>
                    <TD>{c.origin}</TD>
                    <TD className="whitespace-nowrap">{formatYears(c.total_years)}</TD>
                    <TD>
                      <StatusChip tone={CANDIDATE_STATUS_TONE[c.status] ?? "neutral"}>{STATUS_LABEL[c.status] ?? c.status}</StatusChip>
                    </TD>
                    <TD className={cn("whitespace-nowrap", days <= 14 ? "font-medium text-warning-fg" : "text-muted")}>
                      {days === 0 ? "today" : `in ${days} days`}
                    </TD>
                    <TD className="text-right">
                      <IconAction label={`Delete ${name}`} tone="danger" align="end" icon={<Trash2 aria-hidden />} onClick={() => setConfirmOne(c)} />
                    </TD>
                  </TR>
                );
              })}
              {rows.length === 0 && (
                <tr>
                  <TD colSpan={7} className="py-10 text-center text-muted">
                    {jobFilter ? "No one is linked to this job yet." : "No resumes yet. Add some on the left, then match them against a JD."}
                  </TD>
                </tr>
              )}
            </TBody>
          </Table>
        </Card>
      </div>

      <CandidateDrawer
        candidate={null}
        resume={opened}
        detail={null}
        error={null}
        blind={blind}
        onClose={() => setOpenId(null)}
        onUpdate={(id, patch) => updateResume(id, patch)}
      />

      <Dialog
        open={confirmAll}
        onClose={() => setConfirmAll(false)}
        title="Delete every resume?"
        description={`This permanently deletes all ${pool?.total ?? 0} resumes and their notes. It cannot be undone.`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmAll(false)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={() => void deleteAll()}>
              Delete all
            </Button>
          </>
        }
      />
      <Dialog
        open={!!confirmOne}
        onClose={() => setConfirmOne(null)}
        title="Delete this resume?"
        description={confirmOne ? `${displayName(confirmOne, blind)} (${confirmOne.file_name}) and its notes will be deleted.` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmOne(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={() => confirmOne && void deleteOne(confirmOne)}>
              Delete
            </Button>
          </>
        }
      />
    </>
  );
}
