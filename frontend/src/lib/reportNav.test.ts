import { describe, expect, it } from "vitest";

import { activeSection } from "./reportNav";

const ids = ["summary", "lift", "years", "history"];

describe("activeSection", () => {
  it("is the first section before any heading reaches the line", () => {
    expect(activeSection(ids, [200, 900, 1500, 2400], false)).toBe("summary");
  });

  it("is the last section whose top has passed the line", () => {
    expect(activeSection(ids, [-900, -200, 100, 1200], false)).toBe("years");
  });

  it("skips sections that are not on the page", () => {
    expect(activeSection(ids, [-900, null, 400, 1200], false)).toBe("summary");
    expect(activeSection(ids, [null, null, null, null], false)).toBeNull();
  });

  it("is the last section at the bottom of the page, even when it is short", () => {
    expect(activeSection(ids, [-3000, -2000, -900, 500], true)).toBe("history");
  });
});
