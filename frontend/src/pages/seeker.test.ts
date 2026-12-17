import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";
import type { AuditSummary } from "@/lib/types";

import { hubStats } from "./Dashboard";
import { auditFor, stopsBatch } from "./Triage";

describe("Application Hub stats", () => {
  it("counts scans, not applications", () => {
    const v = { overall: 60, missing_count: 3 } as AuditSummary["latest"];
    const stats = hubStats([{ first: v, latest: { ...v, overall: 70, missing_count: 1 }, version_count: 2 } as AuditSummary]);
    expect(stats[0]!.slice(0, 2)).toEqual(["Scans", "1"]);
    expect(stats.map((s) => s[0])).not.toContain("Total applications");
  });
});

describe("Triage", () => {
  it("stops sending rows after a 402 (trial ended) or 429 (daily limit), not after other errors", () => {
    expect(stopsBatch(new ApiError(402, "trial ended"))).toBe(true);
    expect(stopsBatch(new ApiError(429, "limit"))).toBe(true);
    expect(stopsBatch(new ApiError(422, "short JD"))).toBe(false);
    expect(stopsBatch(new Error("network"))).toBe(false);
  });

  it("opens a builder resume's own audit through the resume-linked scan instead of creating a duplicate", async () => {
    const createAudit = vi.fn(async () => ({ id: 99 }));
    const scan = vi.fn(async () => ({ audit_id: 7, version_label: "v1.0", overall: 80, ats: 70, recruiter: 75, new_audit: false, unchanged: true }));
    const job = { title: "Backend Engineer", jd: "  Requirements: 5+ years of Python and Django  " };
    expect(await auditFor(job, { text: "resume", resumeId: 3 }, { createAudit, scan })).toBe(7);
    expect(scan).toHaveBeenCalledWith(3, { title: "Backend Engineer", jd_text: "Requirements: 5+ years of Python and Django" });
    expect(createAudit).not.toHaveBeenCalled();
  });

  it("creates an audit for a pasted resume", async () => {
    const createAudit = vi.fn(async () => ({ id: 99 }));
    const scan = vi.fn();
    expect(await auditFor({ title: "Job 1", jd: "jd text" }, { text: "pasted resume" }, { createAudit, scan })).toBe(99);
    expect(createAudit).toHaveBeenCalledWith({ title: "Job 1", jd_text: "jd text", resume_text: "pasted resume" });
    expect(scan).not.toHaveBeenCalled();
  });
});
