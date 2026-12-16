// Core user journeys against a running Skora build (production build + the deploy Caddyfile, so the real CSP applies)
// with dev login and the demo seed on. Every page visited is watched for page errors, console errors, 5xx answers,
// missing /assets files and the app's error screens.
//
//   node e2e/flows.e2e.mjs                    BASE_URL=http://localhost:8280 by default
//   E2E_ONLY=b,c node e2e/flows.e2e.mjs       some scenarios (h needs g first: it applies to the job g posts)
//   E2E_HEADED=1 / E2E_OUT=/some/dir          watch the browser / where failure screenshots go
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

// Playwright: a normal install, or point PLAYWRIGHT_MODULE at one elsewhere (its index.mjs).
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE ?? "playwright");

const BASE = process.env.BASE_URL ?? "http://localhost:8280";
const OUT = process.env.E2E_OUT ?? path.join(os.tmpdir(), "skora-flows-e2e");
const ONLY = (process.env.E2E_ONLY ?? "").split(",").map((s) => s.trim()).filter(Boolean);
const RUN = Date.now().toString(36);
mkdirSync(OUT, { recursive: true });

// The demo seed (backend/app/seed.py): an admin (both sides, so also the employer here) and a job seeker.
const ADMIN = { email: "alex.engineer@example.com", name: "Alex Mercer" };
const SEEKER = { email: "sarah@cyber.io", name: "Sarah Chen" };
const ERROR_SCREENS = /Unexpected Application Error|Something went wrong/;

const SAMPLE_RESUME = `Priya Raman
Senior Platform Engineer
priya.raman@example.com | +91 98765 43210 | Bengaluru, India | linkedin.com/in/priyaraman

SUMMARY
Platform engineer with 9 years building cloud infrastructure on AWS and Kubernetes for payment and retail teams.

EXPERIENCE
Platform Lead, Fabrikam Retail (2020 - Present)
- Led a team of 5 engineers running 60 services on Kubernetes (EKS) with Terraform
- Built CI/CD pipelines in GitHub Actions, cutting release time by 70%
- Wrote Python and Go tooling for deployments and on-call checks

DevOps Engineer, Litware (2016 - 2020)
- Migrated 40 services from VMs to Docker on AWS, cutting hosting costs by 35%
- Set up Prometheus and Grafana monitoring with SLOs for every service

EDUCATION
B.E. Computer Science, Anna University (2016)

SKILLS
AWS, Kubernetes, Terraform, Docker, GitHub Actions, Python, Go, Prometheus, Grafana`;

const JD_PLATFORM = `Senior DevOps Engineer
Requirements
- 6+ years in DevOps or platform engineering
- Must have: AWS, Kubernetes, Terraform and CI/CD with GitHub Actions
- Python or Go scripting
- Observability with Prometheus and Grafana`;

const JD_FRONTEND = `Frontend Developer
Requirements
- 4+ years building web apps with React and TypeScript
- Must have: React, TypeScript, CSS, accessibility
- Testing with Jest and Playwright`;

// --- checks ---------------------------------------------------------------------------------------------------------
function check(ok, message) {
  if (!ok) throw new Error(message);
}

let browser;
const contexts = [];
let problems = [];
// Requests a scenario expects to fail (the stale-release test blocks one chunk on purpose). Matched by full URL.
let expectedFailures = new Set();

/** Records anything that went wrong on a page: page errors, console errors, 5xx, missing assets. */
function watch(page) {
  page.on("pageerror", (error) => problems.push(`pageerror on ${page.url()}: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const at = message.location().url ?? "";
    // The signed-out session check: the app asks /api/auth/me on start and a visitor without a session gets a 401.
    if (/status of 401/.test(message.text()) && at.endsWith("/api/auth/me")) return;
    // A request a scenario fails on purpose, and the app's own report of that failure (it names the URL).
    if ([...expectedFailures].some((url) => at === url || message.text().includes(url))) return;
    problems.push(`console error on ${page.url()}: ${message.text()}${at ? ` (${at})` : ""}`);
  });
  page.on("response", (response) => {
    const url = response.url();
    const status = response.status();
    if (expectedFailures.has(url)) return;
    if (status >= 500) problems.push(`${status} from ${response.request().method()} ${url}`);
    else if (status >= 400 && new URL(url).pathname.startsWith("/assets/")) problems.push(`${status} for ${url}`);
  });
}

async function newContext(options = {}) {
  const context = await browser.newContext({ baseURL: BASE, viewport: { width: 1366, height: 900 }, ...options });
  // "Download PDF" prints from a window it opens; a stub keeps the test from waiting on a print dialog.
  await context.addInitScript(() => {
    window.print = () => {
      window.__printed = (window.__printed ?? 0) + 1;
    };
  });
  context.on("page", watch);
  contexts.push(context);
  return context;
}

async function newPage(options) {
  return (await newContext(options)).newPage();
}

/** Fails if the page shows an error screen. Call after each step that renders something new. */
async function clean(page, label = page.url()) {
  const text = await page.locator("body").innerText();
  const hit = text.match(ERROR_SCREENS);
  check(!hit, `${label}: page shows "${hit?.[0]}"`);
}

/** Navigates, waits for the app to settle and checks for error screens. */
async function visit(page, url) {
  await page.goto(url);
  await page.waitForLoadState("networkidle");
  await clean(page, url);
}

/** No horizontal page scroll at phone width (390px). Restores the viewport afterwards. */
async function fitsPhone(page, label) {
  const before = page.viewportSize();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(300);
  const [scroll, inner] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  check(scroll <= inner, `${label} at 390px: page scrolls sideways (scrollWidth ${scroll} > ${inner})`);
  await page.setViewportSize(before);
}

async function signIn(user, options, side) {
  const page = await newPage(options);
  await visit(page, "/login");
  // The sign-in page asks "I'm looking for a job" | "I'm hiring" before the provider (job seeker by default).
  if (side) await page.getByRole("radio", { name: side }).click();
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Name").fill(user.name);
  await page.getByRole("button", { name: "Dev sign in" }).click();
  await page.waitForURL((u) => u.pathname !== "/login");
  await page.waitForLoadState("networkidle");
  await clean(page, `after signing in as ${user.email}`);
  return page;
}

const main = (page) => page.getByRole("main");
const heading = (page, name) => main(page).getByRole("heading", { name, exact: true });

async function seeHeading(page, name, timeout = 15000) {
  await heading(page, name).first().waitFor({ timeout });
}

async function toast(page, text, timeout = 15000) {
  await page.getByRole("region", { name: /Notifications/ }).getByText(text).first().waitFor({ timeout });
}

let shotNo = 0;
async function shot(page, name) {
  shotNo += 1;
  const file = path.join(OUT, `${String(shotNo).padStart(2, "0")}-${name}.png`);
  await page.screenshot({ path: file, fullPage: true });
  return file;
}

// Shared between scenarios: the job the employer posts in (g), which the job seeker applies to in (h).
const shared = {};

// --- scenarios ------------------------------------------------------------------------------------------------------
const scenarios = {
  // Public pages, signed out.
  async a(log) {
    const page = await newPage();
    await visit(page, "/");
    await page.getByRole("link", { name: "Sign in" }).first().waitFor();
    await fitsPhone(page, "Home");
    await visit(page, "/how-we-score");
    await seeHeading(page, /How (we|Skora) score/i);
    await fitsPhone(page, "How we score");
    await visit(page, "/login");
    await seeHeading(page, "Sign in to Skora");
    await page.getByRole("button", { name: "Continue with Google" }).waitFor();
    await page.getByRole("button", { name: "Dev sign in" }).waitFor();
    await fitsPhone(page, "Login");
    await visit(page, `/no-such-page-${RUN}`);
    await main(page).getByText(/not found|404/i).first().waitFor();
    const icon = await page.locator('link[rel~="icon"]').first().getAttribute("href");
    check(icon, "no favicon link in the page head");
    const favicon = await page.request.get(new URL(icon, BASE).href);
    check(favicon.ok(), `favicon ${icon} answered ${favicon.status()}`);
    log.notes.push(`favicon ${icon}: ${favicon.status()} ${favicon.headers()["content-type"]}`);
  },

  // Job seeker: New audit with the sample, scan, then the report's sections, rail links, exports and dialogs.
  async b(log) {
    const page = await signIn(SEEKER);
    await page.getByRole("link", { name: "New audit" }).click();
    await seeHeading(page, "Start a resume audit");
    await page.getByRole("button", { name: "Load sample" }).click();
    check((await page.getByRole("textbox", { name: "Resume text" }).inputValue()).length > 200, "Load sample left the resume empty");
    check((await page.getByRole("textbox", { name: "Job description" }).inputValue()).length > 100, "Load sample left the job description empty");
    await page.getByRole("button", { name: "Scan my resume" }).click();
    await page.waitForURL(/\/audits\/\d+$/, { timeout: 60000 });
    await seeHeading(page, "Match summary", 30000);
    await clean(page, "report");

    for (const name of ["Summary", "Path to 85%", "ATS score breakdown", "Categories", "Resume health", "Interview prep"]) {
      await main(page).getByRole("region", { name, exact: true }).waitFor();
    }
    // The category table's other view.
    await main(page).getByRole("tab", { name: "By skill" }).click();
    await main(page).getByRole("tab", { name: "By skill", selected: true }).waitFor();

    // Right rail "On this page": each link scrolls its section into view.
    const rail = page.getByRole("navigation", { name: "Report sections" });
    const links = await rail.getByRole("link").all();
    check(links.length >= 8, `the "On this page" rail has ${links.length} links`);
    for (const link of links) {
      const hash = await link.getAttribute("href");
      check(await page.locator(hash).count(), `rail link ${hash} has no section with that id`);
      await link.click();
      // The jump scrolls smoothly; wait for the section to arrive in view.
      const arrived = await page
        .waitForFunction(
          (id) => {
            const box = document.getElementById(id).getBoundingClientRect();
            return box.top < window.innerHeight && box.bottom > 0;
          },
          hash.slice(1),
          { timeout: 5000 },
        )
        .then(() => true, () => false);
      check(arrived, `rail link ${hash} did not scroll its section into view`);
    }

    // Export menu: the text and Word downloads, then the cover letter draft.
    const exportMenu = async (item) => {
      await main(page).getByRole("button", { name: "Export" }).click();
      await page.getByRole("menuitem", { name: item }).click();
    };
    for (const item of ["Report as text", "Report as Word", /Resume .* as text/]) {
      const [download] = await Promise.all([page.waitForEvent("download"), exportMenu(item)]);
      const file = await download.path();
      check(readFileSync(file).length > 200, `"${item}" downloaded an almost empty file`);
      log.notes.push(`export "${item}": ${download.suggestedFilename()}`);
    }
    const [print] = await Promise.all([page.waitForEvent("popup"), exportMenu("Report as PDF")]);
    await print.waitForLoadState("load");
    await print.getByText("Lead DevOps Engineer").first().waitFor();
    await print.waitForFunction(() => window.__printed >= 1, null, { timeout: 5000 });
    await print.close();
    await exportMenu("Cover letter draft");
    const letter = page.getByRole("dialog");
    await letter.waitFor();
    await letter.getByText(/Dear|Hiring/).first().waitFor({ timeout: 15000 });
    await clean(page, "cover letter dialog");
    await page.keyboard.press("Escape");
    await letter.waitFor({ state: "hidden" });

    // Skill Check-in from the header button.
    await main(page).getByRole("button", { name: /^Add proof for \d+ gaps?$/ }).click();
    const checkin = page.getByRole("dialog");
    await checkin.waitFor();
    await checkin.getByText(/Have you (done|used)/i).first().waitFor();
    await clean(page, "check-in dialog");
    await page.keyboard.press("Escape");
    await checkin.waitFor({ state: "hidden" });

    await fitsPhone(page, "Report");
  },

  // Application Hub row's "Audit report" (chart) icon opens the report: where the tester hit the stale chunk.
  async c() {
    const page = await signIn(SEEKER);
    await visit(page, "/dashboard");
    await seeHeading(page, "Application Hub");
    const report = main(page).getByRole("link", { name: "Audit report", exact: true }).first();
    await report.waitFor();
    await report.click();
    await page.waitForURL(/\/audits\/\d+$/);
    await seeHeading(page, "Match summary", 30000);
    await clean(page, "report from the Hub");
    await fitsPhone(page, "Application Hub report");
    await page.getByRole("link", { name: "Application Hub" }).first().click();
    await seeHeading(page, "Application Hub");
    await fitsPhone(page, "Application Hub");
  },

  // Resume builder: a blank form with only a name, all 8 steps, then Download PDF on an incomplete resume.
  async d(log) {
    const page = await signIn(SEEKER);
    await page.getByRole("link", { name: "Resume builder" }).click();
    await seeHeading(page, "Resume builder");
    await main(page).getByRole("button", { name: "Start blank form" }).click();
    const name = `Flow Tester ${RUN}`;
    await page.getByLabel("Full name").fill(name);
    const steps = page.getByRole("navigation", { name: "Builder steps" }).getByRole("button");
    check((await steps.count()) === 8, `the builder has ${await steps.count()} steps`);
    for (let step = 1; step < 8; step += 1) {
      await main(page).getByRole("button", { name: /^Next/ }).click();
      await page.waitForTimeout(150);
      await clean(page, `builder step ${step + 1}`);
    }
    await main(page).getByRole("heading", { level: 2 }).filter({ hasText: /Review/ }).first().waitFor();
    check(!(await main(page).getByRole("button", { name: /^Next/ }).isVisible()), "the last step still shows Next");
    // Saved to the account on the way: the URL now has the resume's id.
    await page.waitForURL(/\/resumes\/\d+\/edit/, { timeout: 15000 });

    await main(page).getByRole("button", { name: "Download PDF" }).first().click();
    const dialog = page.getByRole("dialog", { name: "Your resume is missing a few things" });
    await dialog.waitFor();
    const [popup] = await Promise.all([page.waitForEvent("popup"), dialog.getByRole("button", { name: "Download anyway" }).click()]);
    await popup.waitForLoadState("load");
    await popup.getByRole("heading", { name, level: 1 }).waitFor();
    await popup.waitForFunction(() => window.__printed === 1, null, { timeout: 5000 });
    log.notes.push(`print window title: ${await popup.title()}`);
    await popup.close();
    await dialog.waitFor({ state: "hidden" });
    await clean(page, "builder after printing");
    await fitsPhone(page, "Resume builder");

    // Delete it from the Application Hub, so the seeker's latest resume is a full one again (Tech Search, Openings).
    await page.getByRole("link", { name: "Application Hub" }).first().click();
    await seeHeading(page, "Application Hub");
    const row = main(page).getByRole("row").filter({ hasText: name });
    await row.getByRole("button", { name: "Delete resume" }).click();
    const confirm = page.getByRole("dialog", { name: "Delete this resume?" });
    await confirm.getByRole("button", { name: "Delete resume" }).click();
    await toast(page, /^Deleted "/);
    await row.waitFor({ state: "detached" });
  },

  // Resume review page and each tab.
  async e(log) {
    const page = await signIn(SEEKER);
    await visit(page, "/dashboard");
    await main(page).getByRole("link", { name: "Apply jobs" }).first().click();
    await page.waitForURL(/\/resumes\/\d+\/review/);
    const tabs = main(page).getByRole("tablist", { name: "Resume review" });
    await tabs.waitFor({ timeout: 15000 });
    const names = ["Suggestions", "ATS template picks", "Matched roles", "Tailor to a job", "Cover letter", "Suggested jobs"];
    for (const tab of names) {
      await tabs.getByRole("tab", { name: tab }).click();
      const panel = main(page).getByRole("tabpanel", { name: tab });
      await panel.waitFor();
      await page.waitForLoadState("networkidle");
      await clean(page, `review tab ${tab}`);
    }
    // Tailor: the keyword check against a pasted job.
    await tabs.getByRole("tab", { name: "Tailor to a job" }).click();
    const tailor = main(page).getByRole("tabpanel", { name: "Tailor to a job" });
    await tailor.getByLabel("Paste a job description").fill(JD_PLATFORM);
    await tailor.getByRole("button", { name: "Analyse keywords" }).click();
    await tailor.getByRole("progressbar", { name: /Keyword match/ }).waitFor({ timeout: 15000 });
    // Cover letter, generated into an editable box. A scanned resume gets the letter built from its last scan's
    // evidence; one never scanned asks for the company and role.
    await tabs.getByRole("tab", { name: "Cover letter" }).click();
    const cover = main(page).getByRole("tabpanel", { name: "Cover letter" });
    await cover.getByRole("button", { name: "Generate cover letter" }).waitFor();
    const fromScan = (await cover.getByLabel("Company").count()) === 0;
    if (!fromScan) await cover.getByLabel("Company").fill("Contoso");
    await cover.getByRole("button", { name: "Generate cover letter" }).click();
    const letter = cover.getByRole("textbox", { name: "Cover letter" });
    await letter.waitFor({ timeout: 20000 });
    const text = await letter.inputValue();
    check(fromScan ? text.length > 200 : /Contoso/.test(text), `the cover letter is wrong: ${text.slice(0, 120)}`);
    log.notes.push(`cover letter ${fromScan ? "from the last scan" : "for a company"}: ${text.length} chars`);
    // Suggested jobs asks outside job boards; no results is fine, an error screen is not.
    await tabs.getByRole("tab", { name: "Suggested jobs" }).click();
    const jobs = main(page).getByRole("tabpanel", { name: "Suggested jobs" });
    await jobs.getByRole("button", { name: "Search jobs" }).waitFor({ timeout: 60000 });
    await clean(page, "Suggested jobs");
    const scored = await jobs.getByRole("definition").first().innerText();
    log.notes.push(`Suggested jobs: ${scored} jobs scored against the resume`);
    await fitsPhone(page, "Resume review");
  },

  // Triage: a pasted resume against two jobs, then Copy as CSV.
  async f() {
    const page = await signIn(SEEKER, { permissions: ["clipboard-read", "clipboard-write"] });
    await page.getByRole("link", { name: "Triage" }).click();
    await seeHeading(page, "Apply-or-Skip Triage");
    await main(page).getByRole("button", { name: "Paste text" }).click();
    await main(page).getByRole("textbox", { name: /resume/i }).first().fill(SAMPLE_RESUME);
    await page.getByLabel("Job 1 title").fill("Senior DevOps Engineer");
    await page.getByLabel("Job 1 description").fill(JD_PLATFORM);
    await page.getByLabel("Job 2 title").fill("Frontend Developer");
    await page.getByLabel("Job 2 description").fill(JD_FRONTEND);
    await main(page).getByRole("button", { name: "Triage 2 jobs" }).click();
    await main(page).getByText("2 of 2 scanned.").waitFor({ timeout: 60000 });
    await clean(page, "triage results");
    await main(page).getByRole("button", { name: "Copy as CSV" }).click();
    await toast(page, "Copied as CSV");
    const csv = await page.evaluate(() => navigator.clipboard.readText());
    check(csv.split("\n").length >= 3, `the copied CSV has ${csv.split("\n").length} lines`);
    check(/Senior DevOps Engineer/.test(csv) && /Frontend Developer/.test(csv), "the copied CSV is missing a job");
  },

  // Employer: a new job opening posted to job seekers, its JD review, Talent Match and the candidate pool.
  async g(log) {
    const page = await signIn(ADMIN);
    await visit(page, "/hiring");
    await seeHeading(page, "Hiring dashboard");
    await main(page).getByRole("link", { name: "New job opening" }).click();
    await seeHeading(page, "New job opening");
    // The sample fills the role and JD too, so it goes first and the fields below override it.
    await main(page).getByRole("button", { name: "Try a sample JD" }).click();
    const role = `Platform Engineer ${RUN}`;
    await page.getByLabel("Target role").fill(role);
    await page.getByLabel("Client name").fill("Tailspin Toys");
    await page.getByLabel("Job status").selectOption("Open");
    await page.getByLabel("Years of experience (optional)").fill("5");
    await page.getByLabel("Skills (optional, comma-separated)").fill("AWS, Kubernetes, Terraform");
    await page.getByLabel("City (optional)").fill("Chennai");
    const posted = page.getByRole("checkbox", { name: "Post to job seekers" });
    if (!(await posted.isChecked())) await posted.check();
    check((await page.getByRole("textbox", { name: "Job description" }).innerText()).length > 100, "the sample JD is empty");
    await main(page).getByRole("button", { name: "Review" }).click();
    await page.waitForURL(/\/hiring\/jobs\/\d+\/review$/, { timeout: 30000 });
    await seeHeading(page, new RegExp(role));
    await clean(page, "JD review");
    shared.job = { id: Number(page.url().split("/").at(-2)), role };

    const tabs = await main(page).getByRole("tablist", { name: "JD review" }).getByRole("tab").all();
    check(tabs.length >= 4, `JD review has ${tabs.length} tabs`);
    const names = [];
    for (const tab of tabs) {
      await tab.click();
      await page.waitForFunction((el) => el.getAttribute("aria-selected") === "true", await tab.elementHandle(), { timeout: 5000 });
      await page.waitForLoadState("networkidle");
      names.push((await tab.innerText()).replace(/\s+/g, " ").trim());
      await clean(page, `JD review tab ${names.at(-1)}`);
    }
    log.notes.push(`JD review tabs: ${names.join(", ")}`);
    await fitsPhone(page, "JD review");

    await visit(page, "/hire");
    await seeHeading(page, "Talent Match");
    await main(page).getByRole("button", { name: "Sample JD" }).click();
    await main(page).getByRole("button", { name: "Find matching candidates" }).click();
    // Results open on the 80%+ filter; the demo pool may have no one there, so show everyone.
    await main(page).getByText(/Pool size/).waitFor({ timeout: 60000 });
    await main(page).getByRole("button", { name: /^All \d+$/ }).click();
    await main(page).getByText(/^Candidate #\d+$/).first().waitFor();
    await clean(page, "Talent Match results");

    await visit(page, "/hire/candidates");
    await seeHeading(page, "Candidate pool");
    await main(page).getByRole("button", { name: /^Open Candidate #\d+: status and notes$/ }).first().click();
    const drawer = page.getByRole("dialog");
    await drawer.waitFor();
    await clean(page, "candidate drawer");
    await page.keyboard.press("Escape");
    await drawer.waitFor({ state: "hidden" });
  },

  // Job seeker: the job (g) posted shows in Job openings; apply, the repeat is refused, My applications lists it.
  async h() {
    check(shared.job, "needs scenario g (it posts the job this one applies to)");
    const page = await signIn(SEEKER);
    await page.getByRole("link", { name: "Job openings" }).click();
    await seeHeading(page, "Job openings");
    await page.getByRole("tab", { name: "Posted on Skora" }).click();
    await page.getByRole("searchbox", { name: "Role, skill or company" }).fill(shared.job.role);
    await main(page).getByRole("button", { name: "Search" }).click();
    await main(page).getByRole("link", { name: shared.job.role, exact: true }).click();
    await page.waitForURL(`**/openings/${shared.job.id}`);
    await seeHeading(page, shared.job.role);
    const apply = page.getByRole("complementary", { name: "Apply" });
    await apply.getByRole("button", { name: "Apply", exact: true }).click();
    await apply.getByText("Application sent.").waitFor({ timeout: 15000 });
    await clean(page, "after applying");
    await page.reload();
    await page.waitForLoadState("networkidle");
    await apply.getByText("You've applied to this job.").waitFor();
    check(!(await apply.getByRole("button", { name: "Apply", exact: true }).isVisible()), "Apply is offered again after applying");
    // The API refuses a second application with a clear message.
    const [resume] = await (await page.request.get("/api/resumes")).json();
    const again = await page.request.post(`/api/openings/${shared.job.id}/apply`, { data: { resume_id: resume.id }, headers: { Origin: BASE } });
    const body = await again.json().catch(() => ({}));
    check(again.status() === 409, `a second application answered ${again.status()}`);
    check(body.detail === "You've already applied to this job", `a second application said ${JSON.stringify(body)}`);

    await page.getByRole("link", { name: "See my applications" }).click();
    await main(page).getByRole("tab", { name: "My applications", selected: true }).waitFor();
    await main(page).getByRole("table").getByText(shared.job.role, { exact: true }).waitFor();
    await clean(page, "My applications");
    await fitsPhone(page, "My applications");
  },

  // Tech Search: insights for the resume's technologies, then a lookup. Live sources: their own error box is fine.
  async i(log) {
    const page = await signIn(SEEKER);
    await page.getByRole("link", { name: "Tech Search" }).click();
    await seeHeading(page, "Tech Search");
    const insights = main(page).getByRole("region", { name: "Your technologies" });
    await insights.getByRole("heading", { level: 3 }).or(insights.getByRole("alert")).first().waitFor({ timeout: 45000 });
    log.notes.push(`insights: ${await insights.getByRole("heading", { level: 3 }).count()} technologies`);
    const lookup = main(page).getByRole("region", { name: "Look up a technology" });
    await lookup.getByRole("searchbox", { name: "Technology name" }).fill("Rust");
    await lookup.getByRole("button", { name: "Look up" }).click();
    await lookup.getByRole("heading", { name: /Rust/, level: 3 }).or(lookup.getByRole("alert")).first().waitFor({ timeout: 45000 });
    await page.waitForLoadState("networkidle");
    await clean(page, "Tech Search");
    await fitsPhone(page, "Tech Search");
  },

  // Profile: change the target role, save, and see it after a reload.
  async j() {
    const page = await signIn(SEEKER);
    // The page refreshes the account when it opens. On a slow connection that answer arrives while the user types.
    await page.route("**/api/auth/me", async (route) => {
      if (route.request().method() === "GET") await new Promise((done) => setTimeout(done, 1000));
      await route.continue();
    });
    const refreshed = page.waitForResponse((r) => r.url().endsWith("/api/auth/me") && r.request().method() === "GET");
    await page.getByRole("link", { name: "Profile and settings" }).click();
    await seeHeading(page, "My profile");
    const target = `Security Engineer ${RUN}`;
    await page.getByLabel("Target role").fill(target);
    await refreshed;
    await page.waitForTimeout(200);
    check((await page.getByLabel("Target role").inputValue()) === target, "the account refresh wiped what the user typed");
    await page.unroute("**/api/auth/me");
    await main(page).getByRole("button", { name: "Save details" }).click();
    await toast(page, /saved|updated/i);
    await page.reload();
    await page.waitForLoadState("networkidle");
    check((await page.getByLabel("Target role").inputValue()) === target, "the saved target role did not stick");
    await page.getByLabel("Target role").fill("Security Engineer");
    await main(page).getByRole("button", { name: "Save details" }).click();
    await page.waitForLoadState("networkidle");
    await fitsPhone(page, "Profile");
  },

  // Admin: User management, a user's detail page, Settings and the SRS.
  async k() {
    const page = await signIn(ADMIN);
    await visit(page, "/admin/users");
    await seeHeading(page, "User management");
    const table = main(page).getByRole("table", { name: "Accounts" });
    await table.getByText(SEEKER.email).waitFor();
    await table.getByRole("link", { name: `View ${SEEKER.name}'s dashboard` }).click();
    await page.waitForURL(/\/admin\/users\/\d+$/);
    await main(page).getByText(SEEKER.email).first().waitFor();
    await page.waitForLoadState("networkidle");
    await clean(page, "user detail");
    await fitsPhone(page, "User detail");
    await visit(page, "/admin/settings");
    await seeHeading(page, "Settings");
    await main(page).getByRole("button", { name: "Save settings" }).click();
    await toast(page, /saved/i);
    await visit(page, "/srs");
    await seeHeading(page, "Software requirements specification");
  },

  // Theme toggle (and that it sticks), the collapsed sidebar, the phone menu, and sign out.
  async l() {
    const page = await signIn(SEEKER);
    const theme = () => page.evaluate(() => document.documentElement.dataset.theme);
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    check((await theme()) === "dark", "the dark theme button did not switch the theme");
    await page.reload();
    await page.waitForLoadState("networkidle");
    check((await theme()) === "dark", "the dark theme did not survive a reload");
    await clean(page, "dark theme");
    await page.getByRole("button", { name: "Switch to light theme" }).click();
    check((await theme()) === "light", "the light theme button did not switch back");

    await page.getByRole("button", { name: "Collapse sidebar" }).click();
    await page.getByRole("button", { name: "Expand sidebar" }).waitFor();
    await page.getByRole("link", { name: "Triage" }).click();
    await seeHeading(page, "Apply-or-Skip Triage");
    await page.getByRole("button", { name: "Expand sidebar" }).click();
    await page.getByRole("button", { name: "Collapse sidebar" }).waitFor();

    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "Open menu" }).click();
    await page.getByRole("link", { name: "Job openings" }).click();
    await seeHeading(page, "Job openings");
    await page.setViewportSize({ width: 1366, height: 900 });

    const ended = page.waitForResponse((r) => r.url().endsWith("/api/auth/logout"));
    await page.getByRole("button", { name: "Sign out" }).click();
    check((await ended).status() === 204, "signing out did not end the session on the server");
    await page.waitForURL((u) => ["/", "/login"].includes(u.pathname));
    await page.waitForLoadState("networkidle");
    await visit(page, "/dashboard");
    await page.waitForURL((u) => u.pathname === "/login");
  },

  // A tab opened before a deploy asks for a page file that is gone: the app reloads once and shows the page.
  async m() {
    const page = await signIn(SEEKER);
    // Remembers any error screen that shows, even for a moment before the reload, across the reload.
    await page.context().addInitScript((pattern) => {
      const errorScreen = new RegExp(pattern);
      new MutationObserver(() => {
        const text = document.body?.innerText ?? "";
        if (errorScreen.test(text)) sessionStorage.setItem("e2e-error-screen", text.slice(0, 300));
      }).observe(document, { subtree: true, childList: true, characterData: true });
    }, ERROR_SCREENS.source);
    await visit(page, "/dashboard");
    let blocked = null;
    await page.route(/\/assets\/Report-[\w-]+\.js$/, async (route) => {
      if (blocked) return route.continue();
      blocked = route.request().url();
      expectedFailures.add(blocked);
      await route.fulfill({ status: 404, contentType: "text/plain", body: "gone" });
    });
    let reloads = 0;
    page.on("framenavigated", (frame) => frame === page.mainFrame() && (reloads += 1));
    await main(page).getByRole("link", { name: "Audit report", exact: true }).first().click();
    await seeHeading(page, "Match summary", 30000);
    check(blocked, "the Report page file was never requested (it was already loaded?)");
    check(reloads >= 1, "the page rendered without the reload that fetches the new release");
    await clean(page, "report after the stale-release reload");
    const flashed = await page.evaluate(() => sessionStorage.getItem("e2e-error-screen"));
    check(!flashed, `an error screen showed during the recovery: ${flashed}`);
  },

  // Employer sign-up and RBAC: a new account picks "I'm hiring" on the sign-in page, so the welcome step starts on
  // "Hire people"; it waits for approval (employer, job-seeker and admin pages stay shut, in the UI and the API), the
  // admin approves it from User management, then the employer pages open and the job-seeker ones stay shut.
  async n(log) {
    const hirer = { email: `hirer-${RUN}@example.com`, name: "Hari Recruiter" };
    const page = await signIn(hirer, undefined, "I'm hiring");
    await page.waitForURL(/\/profile\?welcome=1/);
    const hire = main(page).getByRole("radio", { name: "Hire people" });
    check((await hire.getAttribute("aria-checked")) === "true", "welcome step didn't start on Hire people after I'm hiring");
    await main(page).getByLabel("Company you hire for").fill("Contoso Pvt Ltd");
    await main(page).getByRole("button", { name: "Request employer access" }).click();
    await toast(page, "Request sent");
    await page.waitForURL((u) => u.pathname === "/hiring");
    await main(page).getByText("Employer access is waiting for approval").waitFor();
    await fitsPhone(page, "Employer request pending");
    for (const [url, want] of [["/api/hiring/jobs", 403], ["/api/talent/pool", 403], ["/api/admin/users", 403], ["/api/resumes", 403]]) {
      const status = (await page.request.get(new URL(url, BASE).href)).status();
      check(status === want, `pending employer: GET ${url} answered ${status}, want ${want}`);
    }
    await page.goto(new URL("/admin/users", BASE).href);
    await toast(page, "That page is for administrators only");
    check(!page.url().includes("/admin"), `pending employer stayed on an admin page: ${page.url()}`);

    const seeker = await signIn(SEEKER);
    await visit(seeker, "/hire");
    await main(seeker).getByRole("button", { name: "Request employer access" }).waitFor();
    const seekerApi = (await seeker.request.get(new URL("/api/hiring/jobs", BASE).href)).status();
    check(seekerApi === 403, `job seeker: GET /api/hiring/jobs answered ${seekerApi}, want 403`);

    const admin = await signIn(ADMIN);
    await visit(admin, "/admin/users");
    const table = main(admin).getByRole("table", { name: "Accounts" });
    await main(admin).getByLabel("Search name or email").fill(hirer.email);
    await table.getByText(hirer.email).waitFor();
    // This run's account: other accounts may have open requests too.
    await table.getByRole("row").filter({ hasText: hirer.email }).getByRole("link").filter({ hasText: "Employer request" }).click();
    await admin.waitForURL(/\/admin\/users\/\d+$/);
    await main(admin).getByText("Contoso Pvt Ltd").waitFor();
    await main(admin).getByRole("button", { name: "Approve" }).click();
    await toast(admin, `Employer access approved for ${hirer.name}`);
    await clean(admin, "user detail after approving");

    await visit(page, "/hiring");
    await seeHeading(page, "Hiring dashboard");
    const after = (await page.request.get(new URL("/api/hiring/jobs", BASE).href)).status();
    check(after === 200, `approved employer: GET /api/hiring/jobs answered ${after}, want 200`);
    const seekerSide = (await page.request.get(new URL("/api/resumes", BASE).href)).status();
    check(seekerSide === 403, `approved employer: GET /api/resumes answered ${seekerSide}, want 403 (employer only)`);
    const nav = page.getByRole("navigation", { name: /main|sidebar/i }).first();
    check((await nav.getByText("Application Hub").count()) === 0, "approved employer still sees the Job seeker pages");
    log.notes.push(`${hirer.email}: I'm hiring -> pending -> approved, employer only; seeker and admin pages checked`);
  },
};

const ORDER = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n"];
const TITLES = {
  a: "public pages: Home, How we score, Login, 404, favicon; Home/How we score/Login fit 390px",
  b: "seeker: New audit (Load sample) -> scan -> Report sections, rail links, exports, cover letter, check-in",
  c: "seeker: Application Hub row's Audit report icon opens the report",
  d: "seeker: Resume builder blank form, 8 steps, Download PDF -> missing-things dialog -> print window",
  e: "seeker: Resume review page, all six tabs",
  f: "seeker: Triage two jobs, Copy as CSV",
  g: "employer: New job opening (Open, posted) -> JD review tabs -> Talent Match -> Candidate pool drawer",
  h: "seeker: the posted job in Job openings, apply, repeat refused, My applications",
  i: "Tech Search: resume insights and a Rust lookup",
  j: "Profile: save details and reload",
  k: "admin: User management, user detail, Settings, SRS",
  l: "theme toggle, collapsed sidebar, phone menu, sign out",
  m: "stale release: a missing Report chunk reloads once and the page renders",
  n: "employer sign-up: I'm hiring -> pending (UI + API shut) -> admin approves -> employer-only Hiring dashboard",
};

browser = await chromium.launch({ headless: process.env.E2E_HEADED !== "1" });
const results = [];
for (const id of ORDER.filter((s) => !ONLY.length || ONLY.includes(s))) {
  const log = { shots: [], notes: [] };
  const started = Date.now();
  problems = [];
  expectedFailures = new Set();
  try {
    await scenarios[id](log);
    check(problems.length === 0, `errors on the pages:\n        ${problems.join("\n        ")}`);
    results.push({ id, title: TITLES[id], result: "PASS", ...log });
  } catch (error) {
    const page = contexts.at(-1)?.pages().at(0);
    if (page) log.shots.push(await shot(page, `${id}-FAILED`).catch(() => "(no screenshot)"));
    const extra = problems.length && !String(error.message).startsWith("errors on") ? `\n      also: ${problems.join("\n      also: ")}` : "";
    results.push({ id, title: TITLES[id], result: "FAIL", error: String(error.message ?? error) + extra, url: page?.url(), ...log });
  } finally {
    await Promise.all(contexts.splice(0).map((c) => c.close().catch(() => undefined)));
  }
  const r = results.at(-1);
  console.log(`${r.result}  (${id}) ${r.title}  [${((Date.now() - started) / 1000).toFixed(1)}s]`);
  if (r.error) console.log(`      ${r.error}\n      at ${r.url}`);
  for (const note of r.notes) console.log(`      - ${note}`);
}
await browser.close();
writeFileSync(path.join(OUT, "results.json"), JSON.stringify(results, null, 2));
const failed = results.filter((r) => r.result === "FAIL").length;
console.log(`\n${results.length - failed}/${results.length} scenarios passed. Failure screenshots and results.json in ${OUT}`);
process.exit(failed ? 1 : 0);
