// Matched vs unmatched JD skills, per category and in total, for the Skills match chart.
// New scans read metrics.categories; versions saved before it fall back to the matched / implicit / missing chips.

import type { Metrics } from "./types";

export type SkillStatus = "matched" | "partial" | "missing";

export interface SkillGroup {
  name: string;
  matched: string[];
  partial: string[];
  missing: string[];
  /** Missing terms the job lists as must-haves (empty for versions saved before categories). */
  mustMissing: string[];
}

export interface SkillsMatch {
  groups: SkillGroup[];
  totals: Record<SkillStatus, number> & { all: number; mustMissing: number };
}

export function skillsMatch(m: Metrics): SkillsMatch {
  let groups: SkillGroup[];
  if (m.categories?.length) {
    groups = m.categories.map((c) => ({
      name: c.name,
      matched: c.present,
      partial: c.partial,
      missing: c.missing,
      mustMissing: c.must_missing,
    }));
  } else {
    const byName = new Map<string, SkillGroup>();
    const group = (name: string) => {
      if (!byName.has(name)) byName.set(name, { name, matched: [], partial: [], missing: [], mustMissing: [] });
      return byName.get(name)!;
    };
    for (const t of m.matched) group(t.category).matched.push(t.name);
    for (const t of m.implicit) group(t.category).partial.push(t.name);
    for (const t of m.missing) group(t.category).missing.push(t.name);
    groups = [...byName.values()].sort((a, b) => total(b) - total(a));
  }
  groups = groups.filter((g) => total(g) > 0);
  const sum = (pick: (g: SkillGroup) => number) => groups.reduce((n, g) => n + pick(g), 0);
  const totals = {
    matched: sum((g) => g.matched.length),
    partial: sum((g) => g.partial.length),
    missing: sum((g) => g.missing.length),
    mustMissing: sum((g) => g.mustMissing.length),
    all: sum(total),
  };
  return { groups, totals };
}

function total(g: SkillGroup): number {
  return g.matched.length + g.partial.length + g.missing.length;
}

/** Whole percentages of `all` for each count (0 when there is nothing to divide). */
export const pct = (n: number, all: number) => (all ? Math.round((100 * n) / all) : 0);
