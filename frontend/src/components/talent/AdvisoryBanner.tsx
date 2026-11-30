export const ADVISORY_TEXT = "Scores are advisory. A person makes every hiring decision.";

/** Preview `.note` advisory banner. */
export function AdvisoryBanner({ className }: { className?: string }) {
  return (
    <div role="note" className={`note ${className ?? ""}`} style={{ marginBottom: 16 }}>
      ⚖ <b>{ADVISORY_TEXT}</b> Names, gender, age, photos, location, graduation year and college are never scored. Career gaps are shown, never penalised.
    </div>
  );
}
