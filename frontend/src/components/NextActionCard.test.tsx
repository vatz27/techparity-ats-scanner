import { describe, expect, it } from "vitest";

import { nextAction } from "./NextActionCard";
import type { CheckinCard } from "@/lib/checkin";

const card = (over: Partial<CheckinCard> = {}): CheckinCard => ({
  id: "R1",
  label: "Kafka",
  term: "Kafka",
  text: "Kafka streaming",
  unsupported: false,
  importance: "must",
  ...over,
});

describe("nextAction", () => {
  it("picks the top-ranked Check-in gap with its estimated gain", () => {
    const gain = { id: "R1", label: "Kafka", category: "Tools", importance: "must" as const, gain_overall: 6, category_before: 40, category_after: 62 };
    const action = nextAction([card({ gain }), card({ id: "R2", label: "Go" })], 3);
    expect(action).toMatchObject({ kind: "checkin", id: "R1", title: "Check in on Kafka", gain: "+6 overall" });
    expect(action?.detail).toContain("Tools 40 → 62");
  });

  it("works without estimates, then falls back to keywords, then nothing", () => {
    expect(nextAction([card()], 0)?.gain).toBeNull();
    expect(nextAction([], 2)).toMatchObject({ kind: "merge", title: "Add 2 missing keywords" });
    expect(nextAction([], 0)).toBeNull();
  });
});
