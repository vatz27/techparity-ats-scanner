import { describe, expect, it } from "vitest";

import { toggleLevel } from "./JobsList";

describe("experience levels", () => {
  it("adds and removes levels, several at once", () => {
    expect(toggleLevel([], "Manager")).toEqual(["Manager"]);
    expect(toggleLevel(["Manager"], "Fresher")).toEqual(["Fresher", "Manager"]); // kept in the levels' own order
    expect(toggleLevel(["Fresher", "Manager"], "Manager")).toEqual(["Fresher"]);
    expect(toggleLevel(["Fresher"], "Fresher")).toEqual([]); // none chosen means any level
  });

  it("ignores names that aren't levels", () => {
    expect(toggleLevel(["Experienced"], "Wizard")).toEqual(["Experienced"]);
  });
});
