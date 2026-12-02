import { CircleCheck, Wand2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/primitives";
import { applySuggestion, canApply } from "@/lib/talent";
import type { JdReview, JdSuggestion } from "@/lib/talentTypes";

const SEVERITY_TONE: Record<JdSuggestion["severity"], "danger" | "warning" | "neutral"> = {
  high: "danger",
  medium: "warning",
  low: "neutral",
};

/** JD quality suggestions with one-click plain-text fixes applied to the JD the employer is editing. */
export function JdSuggestions({
  review,
  jdText,
  onChange,
}: {
  review: JdReview;
  jdText: string;
  /** receives the fixed JD text */
  onChange: (text: string) => void;
}) {
  const applicable = review.suggestions.filter((s) => canApply(jdText, s));
  const fixAll = () => onChange(applicable.reduce(applySuggestion, jdText));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-body">
          {review.suggestions.length
            ? `${review.suggestions.length} suggestion${review.suggestions.length === 1 ? "" : "s"} to make this JD clearer and fairer.`
            : "No issues found in this JD."}
        </p>
        <Button size="sm" disabled={!applicable.length} onClick={fixAll}>
          <Wand2 aria-hidden />
          Fix all ({applicable.length})
        </Button>
      </div>

      {review.suggestions.length > 0 && (
        <ul className="space-y-2">
          {review.suggestions.map((s) => {
            const ready = canApply(jdText, s);
            return (
              <li key={s.id} className="rounded-lg border border-line bg-surface p-3.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={SEVERITY_TONE[s.severity]} className="capitalize">
                        {s.severity}
                      </Badge>
                      <span className="font-semibold text-fg">{s.title}</span>
                    </div>
                    <p className="text-sm text-body">{s.desc}</p>
                    {s.evidence && <p className="font-mono text-xs text-muted">“{s.evidence}”</p>}
                  </div>
                  {s.fixes.length > 0 &&
                    (ready ? (
                      <Button size="sm" variant="secondary" onClick={() => onChange(applySuggestion(jdText, s))} aria-label={`Apply fix: ${s.title}`}>
                        Apply fix
                      </Button>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs text-success-fg">
                        <CircleCheck className="size-3.5" aria-hidden /> Applied
                      </span>
                    ))}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {review.strengths.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-fg">What this JD does well</h3>
          <ul className="space-y-1">
            {review.strengths.map((s) => (
              <li key={s} className="flex items-start gap-2 text-sm text-body">
                <CircleCheck className="mt-0.5 size-4 shrink-0 text-success-fg" aria-hidden />
                {s}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
