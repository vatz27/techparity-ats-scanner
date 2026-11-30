import { cn } from "@/lib/utils";

type Kind = "matched" | "equivalent" | "missing";

const STYLE: Record<Kind, string> = {
  matched: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
  equivalent: "border-amber-800 bg-amber-950/50 text-amber-300",
  missing: "border-rose-800 bg-rose-950/50 text-rose-300",
};

const PREFIX: Record<Kind, string> = { matched: "✓ ", equivalent: "≈ ", missing: "✕ " };
const SR: Record<Kind, string> = { matched: "has", equivalent: "has equivalent", missing: "missing" };

/**
 * Matched (green), equivalent (amber "≈") and missing (red) skills. Shows at most `max` chips plus "+N";
 * up to two missing ones always make the cut so gaps are never hidden behind strengths.
 */
export function SkillChips({
  matched,
  equivalent = [],
  missing = [],
  max = 6,
  className,
}: {
  matched: string[];
  equivalent?: string[];
  missing?: string[];
  max?: number;
  className?: string;
}) {
  const all: { kind: Kind; term: string }[] = [
    ...matched.map((term) => ({ kind: "matched" as const, term })),
    ...equivalent.map((term) => ({ kind: "equivalent" as const, term })),
    ...missing.map((term) => ({ kind: "missing" as const, term })),
  ];
  let shown = all;
  if (all.length > max) {
    const keepMissing = Math.min(missing.length, 2, max);
    const positives = all.filter((c) => c.kind !== "missing").slice(0, max - keepMissing);
    const gaps = all.filter((c) => c.kind === "missing").slice(0, max - positives.length);
    shown = [...positives, ...gaps];
  }
  const more = all.length - shown.length;
  if (!all.length) return null;
  return (
    <ul className={cn("flex flex-wrap gap-1.5", className)} aria-label="Skills">
      {shown.map((c) => (
        <li key={`${c.kind}-${c.term}`} className={cn("rounded-full border px-2 py-0.5 text-[11px] font-medium", STYLE[c.kind])}>
          <span aria-hidden>{c.kind === "equivalent" && c.term.includes("≈") ? "" : PREFIX[c.kind]}</span>
          <span className="sr-only">{SR[c.kind]}: </span>
          {c.term}
        </li>
      ))}
      {more > 0 && (
        <li className="rounded-full border border-slate-700 bg-slate-800/70 px-2 py-0.5 text-[11px] font-medium text-slate-300">
          +{more}
          <span className="sr-only"> more</span>
        </li>
      )}
    </ul>
  );
}
