import { Scale } from "lucide-react";

import { pastelCallout } from "@/lib/reportTone";
import { cn } from "@/lib/utils";

export const ADVISORY_TEXT = "Scores are advisory. A person makes every hiring decision.";

/** The fairness note above Talent Match results. */
export function AdvisoryBanner({ className }: { className?: string }) {
  return (
    <div role="note" className={cn("mb-4 flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-sm", pastelCallout.sky, className)}>
      <Scale className="mt-0.5 size-4 shrink-0" aria-hidden />
      <p>
        <b className="font-semibold">{ADVISORY_TEXT}</b> Names, gender, age, photos, location, graduation year and college are never scored. Career gaps are
        shown, never penalised.
      </p>
    </div>
  );
}
