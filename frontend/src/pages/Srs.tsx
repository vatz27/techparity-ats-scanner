import type { ReactNode } from "react";

import { PageHeader } from "@/components/Layout";
import { Badge, Card, CardHeader, CardTitle } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { DEMO } from "@/lib/demo";
import { useDevLogin } from "@/lib/useDemoLogin";

// FR-DOC-01: the requirements, and how this build meets each one, inside the app.

type Req = [id: string, requirement: string, implementation: string];

const SECTIONS: { title: string; reqs: Req[] }[] = [
  {
    title: "Authentication and RBAC (FR-AUTH)",
    reqs: [
      ["FR-AUTH-01", "Sign in with Google", "Google OpenID Connect via /api/auth/google/login; the API sets an httpOnly session cookie (no token in the browser)"],
      ["FR-AUTH-02", "Inactive accounts are refused with an explanation", "Sign-in returns to Login with ?error=inactive; a live session ended by deactivation gets a 403 and is signed out"],
      ["FR-AUTH-03", "First Google sign-in creates an active Standard User", "Role user, active, free trial; then a welcome step on the profile asks for the target role. Admins can also invite by email"],
      ["FR-AUTH-04", "Dev login on Home and Login", "Local dev and QA only: shown when /api/auth/providers reports dev_login; POST /api/auth/dev/login signs in by email (Demo Admin in a dev build)"],
      [
        "FR-AUTH-05",
        "Route guards for signed-in, admin-only and side-specific routes",
        "RequireAuth and RequireAdmin, plus side guards: RequireSeeker for job-seeker pages and RequireRecruiter for employer pages (others see the employer upsell). The API makes the same checks",
      ],
      [
        "FR-AUTH-06",
        "Google sign-in lands on the right page",
        "Returns to the page that was asked for, else the account's home (/dashboard, or /hiring for employer-only accounts). A first sign-in shows the welcome step, then continues there",
      ],
    ],
  },
  {
    title: "Audit input (FR-INPUT)",
    reqs: [
      ["FR-INPUT-01", "Paste a job description and resume into validated fields", "react-hook-form + Zod, same limits as the API"],
      ["FR-INPUT-02", "Upload .txt / .md into the text fields", "Extended: .pdf and .docx are parsed server-side too"],
    ],
  },
  {
    title: "Scan engine (FR-SCAN)",
    reqs: [
      [
        "FR-SCAN-01",
        "Match JD requirements against the resume and the term dictionary",
        "Default engine is semantic: exact terms, dictionary and O*NET equivalents, then meaning with a local embedding model, no outside LLM (backend/app/engine/semantic). The rule engine (engine/scan.py) is the fallback; Claude is optional",
      ],
      ["FR-SCAN-02", "Per-bullet scores, matched/missing lists, competency bars, radar, overall score", "Returned with every version"],
      ["FR-SCAN-03", "Extending the dictionary extends coverage with no UI change", "Add a term in backend/app/engine/techkb.py"],
    ],
  },
  {
    title: "Optimization and versioning (FR-OPT)",
    reqs: [
      ["FR-OPT-01", "Immutable version history per audit", "audit_versions rows are insert-only (v1.0, v1.1, …)"],
      ["FR-OPT-02", "Auto-Merge appends missing keywords, rescans, saves the next version", "POST /api/audits/{id}/auto-merge"],
    ],
  },
  {
    title: "Reporting and export (FR-REP)",
    reqs: [
      ["FR-REP-01", "Interactive report with gauge, bars, radar and bullet breakdown", "Recharts on the Report page"],
      ["FR-REP-02", "TXT export", "Plain-text download"],
      ["FR-REP-03", "DOCX export", "Word-compatible HTML .doc download"],
      ["FR-REP-04", "PDF export", "Print-optimized view and the browser's Save as PDF"],
    ],
  },
  {
    title: "Knowledge base, administration, docs",
    reqs: [
      ["FR-KB-01", "Live facts about the technologies in your resume and any you look up (Wikipedia, Stack Overflow)", "Tech Search page, GET /api/tech/insights and /api/tech/lookup"],
      [
        "FR-ADM-01",
        "Admins toggle account status, effective immediately",
        "User management page; open sessions are cut off too. Admins can open any user's audits and resumes, but not employers' jobs or candidate pools",
      ],
      ["FR-DOC-01", "In-app SRS view", "This page"],
    ],
  },
  {
    title: "Resume Studio, hiring and two-sided accounts",
    reqs: [
      [
        "FR-STUDIO-01",
        "Resume Studio: build, import and polish a resume",
        "Resume builder (/resumes/new): upload, paste, form, LinkedIn basics or a saved resume; 8 steps; 28 templates; review with AI suggestions, tailoring, cover letter and live jobs",
      ],
      [
        "FR-HIRE-01",
        "Hiring Hub: employers open jobs and review the job description",
        "/hiring: openings with status and expiry, AI enhance, JD quality review, suggested profiles (opted-in job-seeker resumes and the employer's own pool) and outreach email",
      ],
      ["FR-HIRE-02", "Talent Match ranks the resumes an employer received", "/hire and /hire/candidates: blind by default, no auto-reject, uploads kept 180 days"],
      [
        "FR-ACC-01",
        "One account can be a job seeker, an employer, or both",
        "An admin sets is_job_seeker / is_recruiter; the sidebar, home buttons and route guards follow the account's sides. Admins have both",
      ],
    ],
  },
];

const NFRS: Req[] = [
  ["NFR-PERF-01", "Scan and auto-merge rescan under 200 ms for 5,000-word resumes", "Covered by a backend test; typical scans take a few ms"],
  ["NFR-MAINT-01", "UI never touches persistence directly", "Pages go through the stores in src/store and the API clients in src/lib (api.ts, resumeApi.ts, hiringApi.ts, talentApi.ts)"],
  ["NFR-REL-01", "Vite pinned to 5.x", "vite 5.4.11 pinned exactly in package.json"],
];

const ACCEPTANCE: [string, string, string][] = [
  ["AC-01", "npm install && npm run dev", "Dev server on http://localhost:5173 (start the API too; see README)"],
  ["AC-02", "Sign in as an inactive account", "Rejected with an inactive-account message"],
  ["AC-03", "Activate Jane, then sign in as Jane", "Login works; /admin/* still blocked for her"],
  ["AC-04", "Auto-Merge an audit with missing keywords", "Keywords appended, score rises, next version saved"],
  ["AC-05", "Export TXT, DOCX and PDF", ".txt and .doc download; PDF opens the print view"],
  ["AC-06", "Refresh or restart", "Session, user status and versions persist (database + httpOnly session cookie)"],
];

function ReqTable({ rows, headers }: { rows: string[][]; headers: [string, string, string] }) {
  return (
    <Table>
      <THead>
        <tr>
          {headers.map((h) => (
            <TH key={h}>{h}</TH>
          ))}
        </tr>
      </THead>
      <TBody>
        {rows.map(([id, a, b]) => (
          <TR key={id}>
            <TD className="whitespace-nowrap align-top font-mono text-xs font-medium text-pastel-rose-ink">{id}</TD>
            <TD className="min-w-[200px] align-top font-medium text-fg">{a}</TD>
            <TD className="min-w-[240px] align-top text-muted">{b}</TD>
          </TR>
        ))}
      </TBody>
    </Table>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      {children}
    </Card>
  );
}

export default function Srs() {
  const devLogin = useDevLogin();
  return (
    <div className="space-y-6">
      <PageHeader
        title="Software requirements specification"
        description="TechParity AI Audit Suite v2.0 · what each requirement is and how this build meets it"
        actions={<Badge tone="good">Approved for development</Badge>}
      />

      <Card className="space-y-3 p-5 text-sm leading-relaxed text-body">
        <h2 className="text-base font-semibold text-fg">Scope</h2>
        <p>
          TechParity AI lets job seekers, engineers and technical recruiters evaluate resumes against job descriptions using a
          technology matching engine that also credits equivalent tools. By default it runs locally (semantic matching with a
          small open-source model); a rule-based engine is the fallback and Claude is optional.
        </p>
        <p>
          <span className="font-semibold text-fg">Architecture change from the baseline:</span> the SRS's migration path is
          already taken. The Zustand stores (auth, audits and talent; mode only remembers the side) call a FastAPI backend instead of writing to localStorage. Accounts, audits and
          versions live in a database (SQLite by default, Postgres in production). People sign in with Google, sessions live in
          an httpOnly cookie, and admin rules are enforced by the API, not only by the UI. The scan engine runs server-side.
        </p>
      </Card>

      {SECTIONS.map((section) => (
        <Section key={section.title} title={section.title}>
          <ReqTable rows={section.reqs} headers={["ID", "Requirement", "How it's met"]} />
        </Section>
      ))}

      <Section title="Non-functional requirements">
        <ReqTable rows={NFRS} headers={["ID", "Requirement", "How it's met"]} />
      </Section>

      <Section title="Acceptance criteria">
        <ReqTable rows={ACCEPTANCE} headers={["Test", "Scenario", "Expected behaviour"]} />
      </Section>

      {devLogin && DEMO && (
        <Section title="Demo accounts (local dev with SEED_DEMO_DATA=true, through the dev login)">
          <ReqTable headers={["Email", "Role", "State"]} rows={DEMO.accounts.map((a) => [a.email, a.role, a.state])} />
        </Section>
      )}
    </div>
  );
}
