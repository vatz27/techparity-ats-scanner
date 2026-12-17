import { describe, expect, it } from "vitest";

import { FIT_BANDS, fitBand, toneHex, toneText } from "./utils";

describe("fitBand", () => {
  it("splits scores at the shared fit bands", () => {
    expect(FIT_BANDS).toEqual({ strong: 80, good: 65, fair: 50 });
    expect([fitBand(100), fitBand(80), fitBand(79), fitBand(65), fitBand(64), fitBand(50), fitBand(49), fitBand(0)]).toEqual([
      "strong",
      "strong",
      "good",
      "good",
      "fair",
      "fair",
      "low",
      "low",
    ]);
  });
});

describe("score tone colours", () => {
  it("come from the theme tokens, so they read on light and dark pages", () => {
    expect(toneText).toEqual({ good: "text-success-fg", fair: "text-warning-fg", poor: "text-danger-fg" });
    expect(Object.values(toneHex).every((c) => c.startsWith("rgb(var(--tp-"))).toBe(true);
  });
});
