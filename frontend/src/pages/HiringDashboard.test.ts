import { describe, expect, it } from "vitest";

import type { HiringJob } from "@/lib/hiringTypes";

import { filterJobs } from "./HiringDashboard";

const job = (over: Partial<HiringJob>) => ({ role: "Engineer", client: null, location: "Remote", status: "Open", expiry_date: null, ...over }) as HiringJob;

describe("Hiring dashboard filters", () => {
  const jobs = [
    job({ id: 1, role: "Backend Engineer", client: "Acme", location: "Berlin, Germany" }),
    job({ id: 2, role: "Data Analyst", status: "Draft", location: "Singapore" }),
    job({ id: 3, role: "SRE", status: "Open", expiry_date: "2000-01-01" }),
  ];

  it("filters by shown status, including Expired", () => {
    expect(filterJobs(jobs, "", "").map((j) => j.id)).toEqual([1, 2, 3]);
    expect(filterJobs(jobs, "Draft", "").map((j) => j.id)).toEqual([2]);
    expect(filterJobs(jobs, "Expired", "").map((j) => j.id)).toEqual([3]);
    expect(filterJobs(jobs, "Open", "").map((j) => j.id)).toEqual([1]);
  });

  it("searches role, client and location, ignoring case", () => {
    expect(filterJobs(jobs, "", "acme").map((j) => j.id)).toEqual([1]);
    expect(filterJobs(jobs, "", " singapore ").map((j) => j.id)).toEqual([2]);
    expect(filterJobs(jobs, "", "engineer").map((j) => j.id)).toEqual([1]);
  });
});
