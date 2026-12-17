import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { describe, expect, it, vi } from "vitest";

import { sampleData } from "@/lib/resumeData";

import { savedResumePdfTitle } from "./ReportSections";
import { reviewTabsFor } from "./ReviewTabs";
import { ScanDialog } from "./ScanDialog";

// The store's server snapshot is its initial state, so the signed-in user's access is set here instead.
const access = vi.hoisted(() => ({ canScan: true }));
vi.mock("./access", async (load) => ({ ...(await load<typeof import("./access")>()), useCanScan: () => access.canScan }));
const signIn = (canScan: boolean) => {
  access.canScan = canScan;
};

const dialog = (props: Partial<Parameters<typeof ScanDialog>[0]> = {}) =>
  renderToStaticMarkup(
    <StaticRouter location="/dashboard">
      <ScanDialog open onClose={() => undefined} title="Priya – Engineer" data={sampleData()} templateId={null} rescan={false} ensureId={async () => 1} {...props} />
    </StaticRouter>,
  );

describe("ScanDialog", () => {
  it("asks for the full job description when opened from a job board listing", () => {
    signIn(true);
    const html = dialog({ jobLink: { url: "https://jobs.example/1", site: "Remotive" }, prefill: { title: "SRE", jd: "" } });
    expect(html).toContain('href="https://jobs.example/1"');
    expect(html).toContain("full job post on Remotive");
    expect(html).not.toContain("Pre-filled from the last scan");
  });

  it("disables the scan up front, with the plans link, when the trial has ended", () => {
    signIn(false);
    const html = dialog();
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Run ATS scan/);
    expect(html).toContain('href="/profile#membership"');
    signIn(true);
    expect(dialog()).not.toContain("/profile#membership");
  });
});

describe("Resume review on the audit report", () => {
  it("hides Tailor and Cover letter, which the report already has for this job", () => {
    expect(reviewTabsFor(true).map((t) => t.value)).toEqual(["ai", "picks", "roles", "jobs"]);
    expect(reviewTabsFor(false).map((t) => t.value)).toContain("cover");
  });

  it("names the PDF as the saved resume, never a report version", () => {
    expect(savedResumePdfTitle("Priya Raman")).toBe("Priya Raman - Your saved resume");
    expect(savedResumePdfTitle(" ")).toBe("Resume - Your saved resume");
  });
});
