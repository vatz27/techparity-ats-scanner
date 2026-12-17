import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { AdminContact, defaultAudience } from "./MembershipPlans";

const seeker = { is_admin: false, is_job_seeker: true, is_recruiter: false };
const employerOnly = { is_admin: false, is_job_seeker: false, is_recruiter: true };

describe("defaultAudience", () => {
  it("opens on the account's side, or on what the link asked for", () => {
    expect(defaultAudience("", employerOnly)).toBe("employer");
    expect(defaultAudience("", seeker)).toBe("seeker");
    expect(defaultAudience("", { ...seeker, is_recruiter: true })).toBe("seeker");
    expect(defaultAudience("", null)).toBe("seeker");
    expect(defaultAudience("?plans=employer", seeker)).toBe("employer");
    expect(defaultAudience("?plans=bogus", employerOnly)).toBe("employer");
  });
});

describe("AdminContact", () => {
  it("shows the admin's email as selectable text with a copy button", () => {
    const html = renderToStaticMarkup(<AdminContact email="owner@techparity.io" />);
    expect(html).toMatch(/<span class="select-all[^"]*">owner@techparity.io<\/span>/);
    expect(html).toContain('aria-label="Copy owner@techparity.io"');
  });

  it("falls back to plain words when no contact is set", () => {
    expect(renderToStaticMarkup(<AdminContact email={null} />)).toBe("the administrator");
  });
});
