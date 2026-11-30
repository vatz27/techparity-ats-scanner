import { describe, expect, it } from "vitest";

import { isItemActive, sidebarSections } from "./Sidebar";

describe("sidebarSections", () => {
  it("shows only the user's sides, plus Admin for admins", () => {
    expect(sidebarSections({ is_admin: false, is_job_seeker: true, is_recruiter: false }).map((s) => s.title)).toEqual(["Job seeker"]);
    expect(sidebarSections({ is_admin: false, is_job_seeker: false, is_recruiter: true }).map((s) => s.title)).toEqual(["Employer"]);
    expect(sidebarSections({ is_admin: true, role: "admin" }).map((s) => s.title)).toEqual(["Job seeker", "Employer", "Admin"]);
  });
  it("lights the right item for nested pages", () => {
    const [, employer] = sidebarSections({ is_admin: true, role: "admin" });
    const [dash, newJob] = employer!.items;
    expect(isItemActive(dash!, "/hiring")).toBe(true);
    expect(isItemActive(dash!, "/hiring/jobs/4/review")).toBe(true);
    expect(isItemActive(dash!, "/hiring/jobs/new")).toBe(false);
    expect(isItemActive(newJob!, "/hiring/jobs/4/edit")).toBe(true);
  });
});
