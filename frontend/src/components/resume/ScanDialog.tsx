import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { errorMessage } from "@/lib/api";
import { lines } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeData, ScanOut } from "@/lib/resumeTypes";
import { SAMPLE_JD, SAMPLE_TITLE } from "@/lib/samples";
import { getTemplate } from "@/lib/templates";
import { useAudits } from "@/store/audits";

import { ScanLockedNote, useCanScan } from "./access";
import { Thumb } from "./ResumeView";
import { CloseX, Modal, tone, toneC } from "./ui";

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

  return (
    <Modal open={open} onClose={onClose} label={rescan ? "Scan again" : "Scan my resume"}>
      <div className="row between">
        <h3>⚡ {rescan ? "Scan again" : "Scan my resume"}</h3>
        <CloseX onClose={onClose} />
      </div>
      <p className="cd" style={{ margin: "0 0 14px" }}>
        Your resume is selected. Add the job you're aiming for and run the ATS scan.
      </p>
      <div className="entry row between" style={{ marginBottom: 14 }}>
        <div className="row" style={{ gap: 12, flexWrap: "nowrap" }}>
          <div style={{ width: 46, flex: "none" }}>
            <Thumb data={data} templateId={t.id} accent={accent} font={font} />
          </div>
          <div>
            <span className="lbl" style={{ margin: 0 }}>
              1. Your resume
            </span>
            <b style={{ color: "#fff" }}>{title}</b>
            <div className="xs muted">
              From the resume builder · {data.experience.length} roles · {lines(data.skills).length} skills · {t.name}
            </div>
          </div>
        </div>
        <span className="badge b-good">✓ Selected automatically</span>
      </div>
      <div className="fld">
        <label className="lbl" htmlFor="smt">
          2. Target job title
        </label>
        <input className="inp" id="smt" placeholder="e.g. Principal Solutions Architect" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} />
      </div>
      <div className="row between" style={{ margin: "14px 0 6px" }}>
        <label className="lbl" htmlFor="smj" style={{ margin: 0 }}>
          Job description
        </label>
        <a
          className="small"
          role="button"
          tabIndex={0}
          onClick={() => {
            setJobTitle(SAMPLE_TITLE);
            setJd(SAMPLE_JD);
          }}
          onKeyDown={(e) => e.key === "Enter" && (setJobTitle(SAMPLE_TITLE), setJd(SAMPLE_JD))}
        >
          🪄 Load sample job
        </a>
      </div>
      <textarea
        className="ta"
        id="smj"
        rows={8}
        placeholder="Paste the requirements, mandatory stack items and scope expectations…"
        value={jd}
        onChange={(e) => setJd(e.target.value)}
      />
      {jobLink && !result && (
        <p className="xs muted" style={{ margin: "8px 0 0" }}>
          Job boards only share a snippet of the job. Open the{" "}
          <a href={jobLink.url} target="_blank" rel="noopener noreferrer">
            full job post on {jobLink.site} ↗
          </a>{" "}
          and paste its whole description above, so the scan sees every requirement.
        </p>
      )}
      {prefill?.jd && !result && (
        <p className="xs muted" style={{ margin: "8px 0 0" }}>
          {prefillNote}
        </p>
      )}
      {busy && (
        <div className="note" style={{ marginTop: 14 }} role="status">
          Scanning… Checking every requirement against your resume. This usually takes a second or two.
        </div>
      )}
      {result ? (
        <>
          <div className="entry" style={{ marginTop: 14, borderColor: "var(--good-bd)" }} role="status">
            <div className="row between">
              <b style={{ color: "#fff" }}>
                {result.unchanged
                  ? `Nothing changed since ${result.version_label}: same resume and job, so no new scan ran`
                  : `✓ Scan complete: ${jobTitle}${result.new_audit ? "" : ` · saved as ${result.version_label}`}`}
              </b>
              <span className={`badge b-${tone(result.overall)}`}>{result.overall}% overall</span>
            </div>
            <div className="g3" style={{ marginTop: 10 }}>
              {(
                [
                  ["Overall match", result.overall],
                  ["Keyword ATS view", result.ats],
                  ["Recruiter view", result.recruiter],
                ] as const
              ).map(([l, n]) => (
                <div key={l}>
                  <div className="xs muted">{l}</div>
                  <b className="num" style={{ fontSize: 24, color: toneC(n) }}>
                    {n}%
                  </b>
                </div>
              ))}
            </div>
          </div>
          <div className="row end" style={{ marginTop: 16 }}>
            <button type="button" className="btn out" onClick={onClose}>
              Close
            </button>
            <button type="button" className="btn lg" onClick={() => navigate(`/audits/${result.audit_id}`)}>
              View report →
            </button>
          </div>
        </>
      ) : (
        !busy && (
          <div className="row end" style={{ marginTop: 16 }}>
            <button type="button" className="btn out" onClick={onClose}>
              Cancel
            </button>
            <button type="button" className="btn lg" onClick={run} disabled={!canScan}>
              Run ATS scan
            </button>
          </div>
        )
      )}
      {!canScan && !result && <ScanLockedNote className="xs muted" />}
    </Modal>
  );
}
