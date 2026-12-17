import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { LEVELS } from "@/lib/resumeData";

import { MultiSelect, TagInput, togglePick } from "./fields";

describe("togglePick", () => {
  it("adds and removes a choice, keeping the options' own order", () => {
    expect(togglePick(LEVELS, [], "Manager")).toEqual(["Manager"]);
    expect(togglePick(LEVELS, ["Manager"], "Fresher")).toEqual(["Fresher", "Manager"]);
    expect(togglePick(LEVELS, ["Fresher", "Manager"], "Manager")).toEqual(["Fresher"]);
    expect(togglePick(LEVELS, ["Fresher"], "Fresher")).toEqual([]);
  });

  it("ignores a choice that isn't an option", () => {
    expect(togglePick(LEVELS, ["Experienced"], "Wizard")).toEqual(["Experienced"]);
  });
});

describe("MultiSelect", () => {
  const html = (value: string[]) =>
    renderToStaticMarkup(<MultiSelect id="x" label="Career level" options={LEVELS} value={value} onChange={() => {}} placeholder="Detect automatically" />);

  it("says what is picked, or what picking nothing means", () => {
    expect(html(["Fresher", "Manager"])).toContain("Career level: Fresher, Manager");
    expect(html([])).toContain("Career level: Detect automatically");
  });
});

describe("TagInput", () => {
  const html = (value: string[], max?: number) =>
    renderToStaticMarkup(<TagInput label="Skills" value={value} onChange={() => {}} max={max} placeholder="Add a skill" />);

  it("closes at its limit and opens again below it", () => {
    expect(html(["Go", "React"], 2)).toContain("Remove one to add another");
    expect(html(["Go"], 2)).not.toContain("Remove one to add another");
    expect(html(["Go", "React"])).not.toContain("Remove one to add another");
  });
});
