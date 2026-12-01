import { Copy, FileDown, FileText } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Skeleton, Textarea } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { exportCoverLetterDocx, exportCoverLetterTxt } from "@/lib/export";
import type { Audit, AuditVersion, CoverLetter } from "@/lib/types";
import { useAudits } from "@/store/audits";

export const wordCount = (text: string) => text.split(/\s+/).filter(Boolean).length;

/** The editable draft and the resume lines it cites. */
export function CoverLetterView({
  letter,
  text,
  onTextChange,
}: {
  letter: CoverLetter;
  text: string;
  onTextChange: (text: string) => void;
}) {
  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <div className="flex items-baseline justify-between gap-2">
          <label htmlFor="cover-letter-text" className="text-xs font-semibold uppercase tracking-wide text-slate-300">
            Draft for the {letter.role} role
          </label>
          <span className="text-xs text-slate-400">{wordCount(text)} words</span>
        </div>
        <Textarea
          id="cover-letter-text"
          value={text}
          onChange={(e) => onTextChange(e.target.value)}
          className="min-h-[320px] font-sans text-sm"
        />
        <p className="text-xs text-slate-400">Edit freely, but keep it true: an interviewer can ask about every line.</p>
      </div>
      <section aria-label="Evidence used" className="space-y-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Evidence used</h3>
        {letter.claims.length ? (
          <ul className="space-y-2">
            {letter.claims.map((claim) => (
              <li key={claim.requirement_id} className="rounded-md border border-slate-800 bg-slate-950/40 p-2.5 text-sm">
                <p className="font-medium text-slate-100">
                  {claim.label}
                  {claim.status === "equivalent" && <span className="font-normal text-slate-400"> (equivalent)</span>}
                </p>
                <p className="text-slate-300">
                  Line {claim.line + 1}: “{claim.evidence}”
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-400">
            No requirement had a resume line from a role to quote, so the draft makes no claims. Add bullets with Skill
            Check-in, then open this again.
          </p>
        )}
        {letter.ramping && <p className="text-sm text-slate-400">Named honestly as still ramping up: {letter.ramping}.</p>}
        <p className="text-xs text-slate-500">Skills marked missing, answered No in Check-in or flagged by Truth Guard are left out.</p>
      </section>
    </div>
  );
}

/** Loads the draft for one version when opened; Copy and Download use the edited text. */
export function CoverLetterDialog({ audit, version, onClose }: { audit: Audit; version: AuditVersion; onClose: () => void }) {
  const fetchLetter = useAudits((s) => s.coverLetter);
  const [letter, setLetter] = useState<CoverLetter | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    fetchLetter(audit.id, version.label)
      .then((draft) => {
        if (!live) return;
        setLetter(draft);
        setText(draft.text);
      })
      .catch((e) => live && setError(errorMessage(e)));
    return () => {
      live = false;
    };
  }, [fetchLetter, audit.id, version.label]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Cover letter copied");
    } catch {
      toast.error("Couldn't copy. Select the text and copy it instead");
    }
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title="Cover letter draft"
      description={`Built only from evidence in ${version.label} of your resume, matched to the job's must-haves.`}
      footer={
        letter && (
          <>
            <Button variant="ghost" onClick={copy}>
              <Copy aria-hidden />
              Copy
            </Button>
            <Button variant="secondary" onClick={() => exportCoverLetterTxt(audit, version, text)}>
              <FileDown aria-hidden />
              Download .txt
            </Button>
            <Button onClick={() => exportCoverLetterDocx(audit, version, text)}>
              <FileText aria-hidden />
              Download .docx
            </Button>
          </>
        )
      }
    >
      {error ? (
        <p role="alert" className="text-sm text-rose-300">
          {error}
        </p>
      ) : letter ? (
        <CoverLetterView letter={letter} text={text} onTextChange={setText} />
      ) : (
        <div className="space-y-3" aria-busy="true" aria-label="Loading cover letter">
          <Skeleton className="h-72" />
          <Skeleton className="h-16" />
        </div>
      )}
    </Dialog>
  );
}
