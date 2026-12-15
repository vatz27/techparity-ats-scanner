import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { isItemActive, pageTitle, SidebarView, sidebarSections } from "./Sidebar";

const items = (user: Parameters<typeof sidebarSections>[0]) =>
  sidebarSections(user).flatMap((s) => s.items.map((i) => `${s.title}:${i.to}`));

describe("sidebarSections", () => {
  it("shows only the user's sides, the shared tools, plus Admin for admins", () => {
    expect(sidebarSections({ is_admin: false, is_job_seeker: true, is_recruiter: false }).map((s) => s.title)).toEqual(["Job seeker", "Tools"]);
    expect(sidebarSections({ is_admin: false, is_job_seeker: false, is_recruiter: true }).map((s) => s.title)).toEqual(["Employer", "Tools"]);
    expect(sidebarSections({ is_admin: true, role: "admin" }).map((s) => s.title)).toEqual(["Job seeker", "Employer", "Tools", "Admin"]);
  });
  it("shows a pending employer only the Employer pages, which show its request", () => {
    const pending = { is_admin: false, is_job_seeker: false, is_recruiter: false, employer_request_pending: true };
    expect(sidebarSections(pending).map((s) => s.title)).toEqual(["Employer"]);
  });
  it("links every page of each side, and Tech Search for both sides", () => {
    const seeker = items({ is_admin: false, is_job_seeker: true, is_recruiter: false });
    expect(seeker).toEqual(expect.arrayContaining(["Job seeker:/audits/new", "Job seeker:/triage", "Job seeker:/openings", "Tools:/tech-search"]));
    expect(items({ is_admin: false, is_job_seeker: false, is_recruiter: true })).not.toContain("Job seeker:/openings");
    const employer = items({ is_admin: false, is_job_seeker: false, is_recruiter: true });
    expect(employer).toEqual(expect.arrayContaining(["Employer:/hire", "Employer:/hire/candidates", "Tools:/tech-search"]));
  });
  it("lights the right item for nested pages", () => {
    const [seeker, employer] = sidebarSections({ is_admin: true, role: "admin" });
    const [hub, newAudit, triage] = seeker!.items;
    expect(isItemActive(hub!, "/audits/7")).toBe(true);
    expect(isItemActive(hub!, "/audits/new")).toBe(false);
    expect(isItemActive(newAudit!, "/audits/new")).toBe(true);
    expect(isItemActive(triage!, "/triage")).toBe(true);
    expect(isItemActive(hub!, "/triage")).toBe(false);
    const [dash, newJob, talent, pool] = employer!.items;
    expect(isItemActive(dash!, "/hiring")).toBe(true);
    expect(isItemActive(dash!, "/hiring/jobs/4/review")).toBe(true);
    expect(isItemActive(dash!, "/hiring/jobs/new")).toBe(false);
    expect(isItemActive(newJob!, "/hiring/jobs/4/edit")).toBe(true);
    // /hire lights Talent Match, not the dashboard; the pool has its own item.
    expect(isItemActive(dash!, "/hire")).toBe(false);
    expect(isItemActive(talent!, "/hire")).toBe(true);
    expect(isItemActive(talent!, "/hire/candidates")).toBe(false);
    expect(isItemActive(pool!, "/hire/candidates")).toBe(true);
  });
});

describe("Sidebar", () => {
  it("renders items as real links (open in a new tab works) and marks the current page", () => {
    const sections = sidebarSections({ is_admin: false, is_recruiter: true, is_job_seeker: false });
    const html = renderToStaticMarkup(createElement(MemoryRouter, { future: { v7_startTransition: true, v7_relativeSplatPath: true } }, createElement(SidebarView, { sections, pathname: "/hire" })));
    expect(html).toMatch(/<a [^>]*aria-current="page"[^>]*href="\/hire"/);
    expect(html).toContain('href="/hire/candidates"');
    expect(html).toContain('href="/tech-search"');
    // Items are links; buttons only fold a group or act (sign out, collapse).
    for (const label of ["Hiring dashboard", "Talent Match", "Candidate pool", "Tech Search"]) {
      expect(html).toMatch(new RegExp(`<a [^>]*>(?:(?!</a>).)*${label}(?:(?!</a>).)*</a>`));
    }
  });

  it("lets each group fold with a button that says whether it is open", () => {
    const sections = sidebarSections({ is_admin: true, role: "admin" });
    const html = renderToStaticMarkup(createElement(MemoryRouter, { future: { v7_startTransition: true, v7_relativeSplatPath: true } }, createElement(SidebarView, { sections, pathname: "/dashboard" })));
    expect(html.match(/<button[^>]*aria-expanded="true"[^>]*aria-controls="nav-group-/g)).toHaveLength(4);
  });
});

describe("pageTitle", () => {
  it("names the page in the top bar from the route", () => {
    expect(pageTitle("/dashboard")).toBe("Application Hub");
    expect(pageTitle("/hiring")).toBe("Hiring dashboard");
    expect(pageTitle("/hire/candidates")).toBe("Candidate pool");
    expect(pageTitle("/audits/7")).toBe("Audit report");
    expect(pageTitle("/hiring/jobs/3/edit")).toBe("Edit job opening");
    expect(pageTitle("/profile")).toBe("Profile");
  });
});
