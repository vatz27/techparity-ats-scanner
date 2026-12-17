import { describe, expect, it } from "vitest";

import { activeSide, hasSide, homeFor, isPendingEmployer, sideOfPath, sidesError, userSides } from "./sides";

const u = (is_admin: boolean, is_job_seeker?: boolean, is_recruiter?: boolean) => ({ is_admin, is_job_seeker, is_recruiter });

describe("userSides", () => {
  it("gives admins both sides", () => {
    expect(userSides(u(true, false, false))).toEqual(["seeker", "employer"]);
  });
  it("reads the two flags for everyone else", () => {
    expect(userSides(u(false, true, false))).toEqual(["seeker"]);
    expect(userSides(u(false, false, true))).toEqual(["employer"]);
    expect(userSides(u(false, true, true))).toEqual(["seeker", "employer"]);
  });
  it("treats a missing is_job_seeker as a job seeker (older sessions)", () => {
    expect(userSides(u(false, undefined, false))).toEqual(["seeker"]);
  });
  it("is empty when signed out", () => {
    expect(userSides(null)).toEqual([]);
    expect(hasSide(null, "seeker")).toBe(false);
  });
});

describe("home and active side", () => {
  it("keeps the stored mode only when the user has it", () => {
    expect(activeSide(u(false, true, true), "employer")).toBe("employer");
    expect(activeSide(u(false, true, false), "employer")).toBe("seeker");
    expect(activeSide(u(false, false, true), "seeker")).toBe("employer");
  });
  it("sends employers to /hiring and seekers to /dashboard", () => {
    expect(homeFor(u(false, false, true))).toBe("/hiring");
    expect(homeFor(u(false, true, false), "employer")).toBe("/dashboard");
  });
});

describe("a pending employer", () => {
  const pending = { is_admin: false, is_job_seeker: false, is_recruiter: false, employer_request_pending: true };
  it("has no side yet but lives on the employer pages, which show the request", () => {
    expect(userSides(pending)).toEqual([]);
    expect(hasSide(pending, "employer")).toBe(false);
    expect(isPendingEmployer(pending)).toBe(true);
    expect(activeSide(pending, "seeker")).toBe("employer");
    expect(homeFor(pending)).toBe("/hiring");
  });
  it("is no longer pending once approved", () => {
    expect(isPendingEmployer({ ...pending, is_recruiter: true })).toBe(false);
  });
});

describe("sideOfPath", () => {
  it("maps pages to sides", () => {
    expect(sideOfPath("/hiring")).toBe("employer");
    expect(sideOfPath("/hiring/jobs/3/review")).toBe("employer");
    expect(sideOfPath("/hire/candidates")).toBe("employer");
    expect(sideOfPath("/resumes/new")).toBe("seeker");
    expect(sideOfPath("/audits/4")).toBe("seeker");
    expect(sideOfPath("/openings/7")).toBe("seeker");
    expect(sideOfPath("/profile")).toBeNull();
    // Shared pages: the navbar's mode switch highlights neither side there.
    for (const shared of ["/", "/admin/users", "/admin/users/3", "/admin/settings", "/how-we-score", "/tech-search", "/srs"]) {
      expect(sideOfPath(shared)).toBeNull();
    }
    expect(sideOfPath("/hirings")).toBeNull();
  });
});

describe("sidesError", () => {
  it("needs at least one side unless admin", () => {
    expect(sidesError({ is_admin: false, is_job_seeker: false, is_recruiter: false })).toMatch(/or both/);
    expect(sidesError({ is_admin: true, is_job_seeker: false, is_recruiter: false })).toBeNull();
    expect(sidesError({ is_admin: false, is_job_seeker: false, is_recruiter: true })).toBeNull();
  });
});
