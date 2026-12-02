import { describe, expect, it } from "vitest";

import { expiredMessage } from "./AccessBanner";

const ended = { expiry_date: "2026-11-20T12:00:00Z", is_admin: false };

describe("expiredMessage", () => {
  it("talks about scans to a job seeker", () => {
    expect(expiredMessage({ ...ended, is_job_seeker: true, is_recruiter: false })).toMatch(/saved reports are still here; new scans need a membership/);
  });

  it("talks about Talent Match to an employer-only account, not scans", () => {
    const text = expiredMessage({ ...ended, is_job_seeker: false, is_recruiter: true });
    expect(text).toMatch(/jobs and candidate pool are still here; uploading and ranking resumes in Talent Match need a membership/);
    expect(text).not.toMatch(/scan/);
  });
});
