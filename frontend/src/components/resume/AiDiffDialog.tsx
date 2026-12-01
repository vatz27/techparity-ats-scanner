import { useState } from "react";
import { toast } from "sonner";

import { errorMessage } from "@/lib/api";
import { applyImprove, type ImproveDiff } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ImproveKind, ResumeData } from "@/lib/resumeTypes";

import { Modal } from "./ui";

export interface PendingDiff extends ImproveDiff {
  mode: string;
}

/** fixModal: the AI suggestion side by side with what it replaces. Nothing changes until "Accept". */
export function AiDiffDialog({
  diff,
  onClose,
  onAccept,
  busy,
  note,
  acceptLabel = "Accept changes",
}: {
  diff: PendingDiff | null;
  onClose: () => void;
  onAccept: (next: ResumeData) => void;
  busy?: boolean;
  note?: string;
  acceptLabel?: string;
}) {
  return (
    <Modal open={!!diff} onClose={onClose} label={diff?.title}>
      {diff && (
        <>
          <div className="row between">
            <h3>✨ {diff.title}</h3>
            <span className="badge b-indigo">{diff.mode === "claude" ? "Claude" : "Built-in rules"}</span>
          </div>
          <p className="cd">
            Review the suggestion before applying it. Your numbers are kept exactly; AI never invents facts. Fill the [placeholders] or delete them before you
            send the resume.
          </p>
          <div className="diff">
            <div className="bf">
              <b className="small">Before</b>
              <ul>{diff.before.length ? diff.before.map((b, i) => <li key={i}>{b}</li>) : <li className="muted">(empty)</li>}</ul>
            </div>
            <div className="af">
              <b className="small">Suggestion</b>
              <ul>
                {diff.after.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            </div>
          </div>
          {note && (
            <div className="note" style={{ marginTop: 12 }}>
              {note}
            </div>
          )}
          <div className="row end" style={{ marginTop: 14 }}>
            <button type="button" className="btn out" onClick={onClose}>
              Discard
            </button>
            <button type="button" className="btn" disabled={busy} onClick={() => onAccept(diff.next)}>
              {busy ? "Saving…" : acceptLabel}
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}

/** Calls /ai/improve and turns the answer into a diff (or a toast when there is nothing to change). */
export function useAiImprove() {
  const [busy, setBusy] = useState("");
  const [diff, setDiff] = useState<PendingDiff | null>(null);
  const run = async (kind: ImproveKind, data: ResumeData, index?: number) => {
    setBusy(`${kind}${index ?? ""}`);
    try {
      const out = await resumeApi.improve(kind, data, index);
      const next = applyImprove(kind, data, out, index);
      if (!next) toast.info("Nothing to change here. It already reads well.");
      else setDiff({ ...next, mode: out.mode });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy("");
    }
  };
  return { busy, diff, setDiff, run };
}
