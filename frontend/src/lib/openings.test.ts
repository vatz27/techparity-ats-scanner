import { describe, expect, it } from "vitest";

import { APPLICATION_STATUS_CLASS, CONFIDENTIAL_COMPANY, applyState, isConfidential, matchChip, openingLocation, openingsQuery } from "./openings";

describe("company display", () => {
  it("knows a hidden company", () => {
    expect(isConfidential({ company: CONFIDENTIAL_COMPANY })).toBe(true);
    expect(isConfidential({ company: "Globex" })).toBe(false);
  });
  it("shows the city when there is one", () => {
    expect(openingLocation({ city: " Pune ", country: "India" })).toBe("Pune, India");
    expect(openingLocation({ city: null, country: "India" })).toBe("India");
    expect(openingLocation({ city: "  ", country: "India" })).toBe("India");
  });
});

describe("filters", () => {
  it("leaves blank filters out of the query", () => {
    expect(openingsQuery("", "  ")).toBe("");
    expect(openingsQuery(" react ", "")).toBe("?q=react");
    expect(openingsQuery("C# & .NET", "Chennai")).toBe("?q=C%23+%26+.NET&location=Chennai");
  });
});

describe("match chip", () => {
  it("is empty without a resume", () => {
    expect(matchChip(null)).toBeNull();
  });
  it("names the band with the score", () => {
    expect(matchChip(85)).toEqual({ text: "85% · Excellent match", cls: "b-good" });
    expect(matchChip(70)).toEqual({ text: "70% · Good match", cls: "b-indigo" });
    expect(matchChip(55)).toEqual({ text: "55% · Fair match", cls: "b-fair" });
    expect(matchChip(47)).toEqual({ text: "47% · Fair match", cls: "" });
    expect(matchChip(20)).toEqual({ text: "20% · Low match", cls: "" });
  });
});

describe("applied state", () => {
  const resume = { id: 1, title: "My resume" };
  it("says applied before anything else", () => {
    expect(applyState({ applied: true }, [])).toBe("applied");
    expect(applyState({ applied: true }, [resume])).toBe("applied");
  });
  it("needs a resume to apply", () => {
    expect(applyState({ applied: false }, [])).toBe("no-resume");
    expect(applyState({ applied: false }, [resume])).toBe("ready");
  });
  it("marks closed and expired jobs apart from open ones", () => {
    expect(APPLICATION_STATUS_CLASS.Open).toBe("b-good");
    expect(APPLICATION_STATUS_CLASS.Expired).toBe("b-fair");
    expect(APPLICATION_STATUS_CLASS.Closed).toBe("");
  });
});
