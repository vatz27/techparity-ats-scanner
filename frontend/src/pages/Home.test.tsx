import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import Home, { ctaSides } from "./Home";

describe("Home buttons", () => {
  it("show only the account's own side once signed in", () => {
    expect(ctaSides({ is_admin: false, is_job_seeker: true, is_recruiter: false })).toEqual({ seeker: true, employer: false });
    expect(ctaSides({ is_admin: false, is_job_seeker: false, is_recruiter: true })).toEqual({ seeker: false, employer: true });
    expect(ctaSides({ is_admin: true })).toEqual({ seeker: true, employer: true });
    expect(ctaSides(null)).toEqual({ seeker: true, employer: true });
  });

  it("send signed-out visitors to the page itself, whose guard brings them back after sign-in", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Home />
      </MemoryRouter>,
    );
    expect(html).toContain('href="/audits/new"');
    expect(html).toContain('href="/resumes/new"');
    expect(html).not.toContain('href="/login"');
  });

  it("promises only what is true", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Home />
      </MemoryRouter>,
    ).replace(/&#x27;/g, "'");
    expect(html).toContain("Every scan tracked in your Application Hub");
    expect(html).not.toContain("Every application tracked");
    expect(html).toContain("Resumes employers upload are deleted after 180 days. Yours stay until you delete them.");
    expect(html).toContain("you can still edit resumes and change templates");
    expect(html).not.toContain("template changes need a membership");
    expect(html).toContain("Employers see names only once they shortlist or contact someone");
  });
});
