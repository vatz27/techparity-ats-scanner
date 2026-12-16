import { Info } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { applyImprove, type ImproveDiff } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ImproveKind, ResumeData } from "@/lib/resumeTypes";
import { pastelCallout } from "@/lib/reportTone";
import { cn } from "@/lib/utils";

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
    <Modal
      open={!!diff}
      onClose={onClose}
      size="lg"
      title={diff?.title ?? "Suggestion"}
      titleExtra={diff && <Badge tone="primary">{diff.mode === "claude" ? "Claude" : "Built-in rules"}</Badge>}
      description="Review the suggestion before applying it. Your numbers are kept exactly; AI never invents facts. Fill the [placeholders] or delete them before you send the resume."
      footer={
        diff && (
          <>
            <Button variant="secondary" onClick={onClose}>
              Discard
            </Button>
            <Button loading={busy} onClick={() => onAccept(diff.next)}>
              {busy ? "Saving…" : acceptLabel}
            </Button>
          </>
        )
      }
    >
      {diff && (
        <>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <DiffSide title="Before" tone="rose" items={diff.before} />
            <DiffSide title="Suggestion" tone="mint" items={diff.after} />
          </div>
          {note && (
            <p className={cn("mt-3 flex items-start gap-2 rounded-lg border p-3 text-sm", pastelCallout.lavender)}>
              <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
              {note}
            </p>
          )}
        </>
      )}
    </Modal>
  );
}

function DiffSide({ title, tone, items }: { title: string; tone: "rose" | "mint"; items: string[] }) {
  return (
    <div className={cn("rounded-lg border p-3 text-sm", pastelCallout[tone])}>
      <h3 className="text-xs font-semibold uppercase tracking-wide">{title}</h3>
      {items.length > 1 ? (
        <ul className="mt-2 list-disc space-y-1 pl-4 text-fg">
          {items.map((b, i) => (
            <li key={i}>{b}</li>
          ))}
        </ul>
      ) : (
        <p className={cn("mt-2 leading-relaxed", items.length ? "text-fg" : "text-muted")}>{items[0] ?? "(empty)"}</p>
      )}
    </div>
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
      if (!next) toast.info("Nothing to change here. It already reads well.", out.tip ? { description: out.tip, duration: 12_000 } : undefined);
      else setDiff({ ...next, mode: out.mode });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy("");
    }
  };
  return { busy, diff, setDiff, run };
}
