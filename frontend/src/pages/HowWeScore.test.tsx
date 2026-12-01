import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import HowWeScore from "./HowWeScore";
import Srs from "./Srs";

const render = (node: JSX.Element) =>
  renderToStaticMarkup(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>{node}</MemoryRouter>).replace(/&quot;/g, '"');

describe("How we score", () => {
  it("says exactly where blind mode applies and where Suggested profiles come from", () => {
    const html = render(<HowWeScore />);
    expect(html).toContain("Blind mode is on by default in Talent Match, the candidate pool and Suggested profiles");
    expect(html).toContain("Suggested profiles only show TechParity resumes whose owners opted in to employers");
    expect(html).not.toContain("no automated outreach");
  });
});

describe("SRS", () => {
  it("matches the current build", () => {
    const html = render(<Srs />).replace(/&#x27;/g, "'");
    expect(html).toContain("Admins can open any user's audits and resumes");
    expect(html).not.toContain("Admins can't open");
    expect(html).not.toContain("two Zustand stores");
    expect(html).not.toContain("deterministic, rule-based");
    expect(html).toContain("RequireSeeker");
    for (const id of ["FR-AUTH-06", "FR-STUDIO-01", "FR-HIRE-01", "FR-HIRE-02", "FR-ACC-01"]) expect(html).toContain(id);
  });
});
