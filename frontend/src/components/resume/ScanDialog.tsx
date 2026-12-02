import { ArrowRight, CircleCheck, ExternalLink, Loader2, WandSparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { Button, focusRing } from "@/components/ui/button";
import { Badge, Input, Label, StatusChip, Textarea } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { lines } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeData, ScanOut } from "@/lib/resumeTypes";
import { SAMPLE_JD, SAMPLE_TITLE } from "@/lib/samples";
import { pastelCallout, toneInk } from "@/lib/reportTone";
import { getTemplate } from "@/lib/templates";
import { cn } from "@/lib/utils";
import { useAudits } from "@/store/audits";

import { ScanLockedNote, useCanScan } from "./access";
import { Thumb } from "./ResumeView";
import { Modal, tone } from "./ui";

/** scanModal: the resume is selected automatically; add the job and run the ATS scan. */
export function ScanDialog({
  open,
  onClose,
  title,
  data,
  templateId,
  accent,
  font,
  rescan,
  prefill,
  ensureId,
  onScanned,
  jobLink,
  prefillNote = "Pre-filled from the last scan of this resume. Change the job if you're aiming for a different one.",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  data: ResumeData;
  templateId: string | null;
  accent?: string | null;
  font?: string | null;
  rescan: boolean;
  /** The last scan's job, so "Scan again" is one click. */
  prefill?: { title: string; jd: string } | null;
  /** Saves the resume when needed and returns its id. */
  ensureId: () => Promise<number>;
  onScanned?: (out: ScanOut) => void;
  /** A job board listing: its post holds the full description, which scores far better than the listing's snippet. */
  jobLink?: { url: string; site: string };
  /** Says where the pre-filled job came from. */
  prefillNote?: string;
}) {
  const navigate = useNavigate();
  const canScan = useCanScan();
  const [jobTitle, setJobTitle] = useState("");
  const [jd, setJd] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ScanOut | null>(null);

  useEffect(() => {
    if (!open) return;
    setResult(null);
    setJobTitle(prefill?.title ?? "");
    setJd(prefill?.jd ?? "");
  }, [open, prefill]);

  const t = getTemplate(templateId);
  const run = async () => {
    if (!jobTitle.trim()) return void toast.error("Enter the target job title");
    if (jd.trim().length < 30) return void toast.error("Paste at least 30 characters of the job description");
    setBusy(true);
    try {
      const id = await ensureId();
      const out = await resumeApi.scan(id, { title: jobTitle.trim(), jd_text: jd.trim() });
      setResult(out);
      useAudits.setState({ summariesLoaded: false });
      toast.success(out.unchanged ? `Nothing changed since ${out.version_label}: still ${out.overall}%` : `Scan complete: ${out.overall}% overall match`);
      onScanned?.(out);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const sample = () => {
    setJobTitle(SAMPLE_TITLE);
    setJd(SAMPLE_JD);
  };

  const footer = result ? (
    <>
      <Button variant="secondary" onClick={onClose}>
        Close
      </Button>
      <Button onClick={() => navigate(`/audits/${result.audit_id}`)}>
        View report
        <ArrowRight aria-hidden />
      </Button>
    </>
  ) : busy ? null : (
    <>
      <Button variant="secondary" onClick={onClose}>
        Cancel
      </Button>
      <Button onClick={run} disabled={!canScan}>
        Run ATS scan
      </Button>
    </>
  );

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={rescan ? "Scan again" : "Scan my resume"}
      description="Your resume is selected. Add the job you're aiming for and run the ATS scan."
      footer={footer}
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-canvas p-3">
          <div className="flex min-w-0 items-center gap-3">
            <div className="w-[46px] shrink-0">
              <Thumb data={data} templateId={t.id} accent={accent} font={font} />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-medium text-muted">1. Your resume</p>
              <p className="truncate font-semibold text-fg">{title}</p>
              <p className="text-xs text-muted">
                From the resume builder · {data.experience.length} roles · {lines(data.skills).length} skills · {t.name}
              </p>
            </div>
          </div>
          <StatusChip tone="success">Selected automatically</StatusChip>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="smt" className="block">
            2. Target job title
          </Label>
          <Input id="smt" placeholder="e.g. Principal Solutions Architect" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Label htmlFor="smj">Job description</Label>
            <button type="button" className={cn("inline-flex items-center gap-1.5 rounded text-sm font-medium text-link hover:underline", focusRing)} onClick={sample}>
              <WandSparkles className="size-4" aria-hidden />
              Load sample job
            </button>
          </div>
          <Textarea
            id="smj"
            rows={8}
            placeholder="Paste the requirements, mandatory stack items and scope expectations…"
            value={jd}
            onChange={(e) => setJd(e.target.value)}
          />
          {jobLink && !result && (
            <p className="text-xs text-muted">
              Job boards only share a snippet of the job. Open the{" "}
              <a href={jobLink.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-0.5 font-medium text-link">
                full job post on {jobLink.site}
                <ExternalLink className="size-3" aria-hidden />
              </a>{" "}
              and paste its whole description above, so the scan sees every requirement.
            </p>
          )}
          {prefill?.jd && !result && <p className="text-xs text-muted">{prefillNote}</p>}
        </div>
        {busy && (
          <p className={cn("flex items-center gap-2 rounded-lg border p-3 text-sm", pastelCallout.lavender)} role="status">
            <Loader2 className="size-4 shrink-0 animate-spin" aria-hidden />
            Scanning… Checking every requirement against your resume. This usually takes a second or two.
          </p>
        )}
        {result && (
          <div className="rounded-lg border border-success/30 bg-success-soft/40 p-4" role="status">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="flex min-w-0 items-start gap-2 font-semibold text-fg">
                {!result.unchanged && <CircleCheck className="mt-0.5 size-4 shrink-0 text-success-fg" aria-hidden />}
                {result.unchanged
                  ? `Nothing changed since ${result.version_label}: same resume and job, so no new scan ran`
                  : `Scan complete: ${jobTitle}${result.new_audit ? "" : ` · saved as ${result.version_label}`}`}
              </p>
              <Badge tone={tone(result.overall)}>{result.overall}% overall</Badge>
            </div>
            <dl className="mt-3 grid grid-cols-3 gap-3">
              {(
                [
                  ["Overall match", result.overall],
                  ["Keyword ATS view", result.ats],
                  ["Recruiter view", result.recruiter],
                ] as const
              ).map(([l, n]) => (
                <div key={l}>
                  <dt className="text-xs text-muted">{l}</dt>
                  <dd className={cn("text-2xl font-semibold tabular-nums", toneInk[tone(n)])}>{n}%</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
        {!canScan && !result && <ScanLockedNote className="text-xs text-muted" />}
      </div>
    </Modal>
  );
}
