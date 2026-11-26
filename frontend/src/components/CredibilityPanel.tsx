import { ShieldCheck, TriangleAlert } from "lucide-react";

import type { EvidenceFocus } from "@/components/EvidenceMap";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { listedAfterNo, removeSkillEdit } from "@/lib/truthguard";
import type { Credibility, CredibilityFlag, CredibilityKind, ResumeEdit } from "@/lib/types";

const KIND: Record<CredibilityKind, { label: string; tone: "poor" | "fair" | "neutral" }> = {
  no_role_evidence: { label: "No roles", tone: "poor" },
  unsupported_claim: { label: "Listed, not shown", tone: "fair" },
  repetition: { label: "Repeated", tone: "fair" },
  jd_copy: { label: "Copied from the job ad", tone: "fair" },
  legacy_block: { label: "Keyword block", tone: "neutral" },
};

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** Plain counts, no score: "2 skills listed but not backed by a role · 3 lines copied from the job ad". */
export function credibilitySummary(c: Credibility): string {
  const count = (kind: CredibilityKind) => c.flags.filter((f) => f.kind === kind).length;
  const parts = [
    c.unsupported_count && `${plural(c.unsupported_count, "skill", "skills")} listed but not backed by a role`,
    count("repetition") && `${plural(count("repetition"), "keyword", "keywords")} repeated too often`,
    count("jd_copy") && `${plural(count("jd_copy"), "line", "lines")} copied from the job ad`,
  ].filter(Boolean);
  return parts.join(" · ");
}

function target(flag: CredibilityFlag): { focus: EvidenceFocus; label: string } | null {
  if (flag.line !== null) return { focus: { line: flag.line }, label: `Line ${flag.line + 1}` };
  if (flag.requirement_id) return { focus: { requirement: flag.requirement_id }, label: flag.requirement_id };
  return null;
}

/** "Remove line" when the line held only the skill, "Remove from line" when other words stay. */
export const removeLabel = (edit: ResumeEdit) => (edit.text ? "Remove from line" : "Remove line");

/** Truth Guard: what a recruiter would question, each flag linked to its resume line in the evidence map.
 * With `onBackUp`, a skill listed but not shown in a role gets "Back it up", which opens Skill Check-in for it.
 * With `onRemove` and the resume's `lines`, it also gets "Remove line", which cuts the skill from that line. */
export function CredibilityPanel({
  credibility,
  onShow,
  onBackUp,
  onRemove,
  lines = [],
  busy = false,
}: {
  credibility: Credibility;
  onShow: (focus: EvidenceFocus) => void;
  onBackUp?: (requirementId: string) => void;
  onRemove?: (edit: ResumeEdit) => void;
  lines?: string[];
  busy?: boolean;
}) {
  const summary = credibilitySummary(credibility);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ShieldCheck className="size-4 text-indigo-300" aria-hidden />
          Credibility
        </CardTitle>
        <CardDescription>
          {credibility.flags.length === 0
            ? "Nothing a recruiter would question: every skill you list is shown in a role."
            : summary || "Things a recruiter would question before reading further."}
        </CardDescription>
      </CardHeader>
      {credibility.flags.length > 0 && (
        <CardContent>
          <ul className="max-h-[360px] space-y-2 overflow-auto pr-1" aria-label="Credibility flags">
            {credibility.flags.map((flag, index) => {
              const link = target(flag);
              const backUp = onBackUp && flag.kind === "unsupported_claim" ? flag.requirement_id : null;
              const remove = onRemove ? removeSkillEdit(flag, lines) : null;
              return (
                <li key={index} className="space-y-1 rounded-md border border-slate-800 px-3 py-2">
                  <span className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={KIND[flag.kind].tone}>{KIND[flag.kind].label}</Badge>
                    {link && (
                      <button
                        type="button"
                        onClick={() => onShow(link.focus)}
                        className="rounded-sm font-mono text-xs text-indigo-300 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                      >
                        {link.label}
                      </button>
                    )}
                  </span>
                  <p className="text-sm text-slate-200">{flag.message}</p>
                  <p className="text-xs text-slate-400">{flag.fix}</p>
                  {(backUp || remove) && (
                    <span className="flex flex-wrap gap-2">
                      {backUp && (
                        <Button variant="secondary" size="sm" className="h-7" onClick={() => onBackUp!(backUp)}>
                          Back it up
                        </Button>
                      )}
                      {remove && (
                        <Button variant="ghost" size="sm" className="h-7" onClick={() => onRemove!(remove)} loading={busy} title={remove.text || "Delete the line"}>
                          {removeLabel(remove)}
                        </Button>
                      )}
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </CardContent>
      )}
    </Card>
  );
}

/** After a Check-in "No" on a skill the resume still lists: say so up front and offer to remove it from its line. */
export function ListedAfterNo({
  credibility,
  saidNo,
  lines,
  onRemove,
  busy = false,
}: {
  credibility: Credibility;
  saidNo: Set<string>;
  lines: string[];
  onRemove: (edit: ResumeEdit) => void;
  busy?: boolean;
}) {
  const listed = listedAfterNo(credibility.flags, saidNo, lines);
  if (listed.length === 0) return null;
  const names = [...new Set(listed.map(({ flag }) => flag.term))].join(", ");
  return (
    <Card className="space-y-3 border-amber-800/70 bg-amber-950/20 p-4" role="status">
      <p className="flex gap-2 text-sm text-amber-100">
        <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-300" aria-hidden />
        You said you haven't done {names}, but your resume still lists {listed.length === 1 ? "it" : "them"}. Recruiters ask
        about every skill listed: remove it, or back it up in a role if you have used it.
      </p>
      <div className="flex flex-wrap gap-2">
        {listed.map(({ flag, edit }) => (
          <Button key={`${flag.requirement_id}-${edit.line}`} variant="secondary" size="sm" onClick={() => onRemove(edit)} loading={busy} title={edit.text || "Delete the line"}>
            {edit.text ? `Remove ${flag.term} from line ${edit.line + 1}` : `Remove line ${edit.line + 1}`}
          </Button>
        ))}
      </div>
    </Card>
  );
}
