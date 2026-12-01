import type { ReactNode } from "react";

import { PageHeader } from "@/components/Layout";
import { Badge, Card } from "@/components/ui/primitives";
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
      ["FR-AUTH-05", "Route guards for signed-in and admin-only routes", "RequireAuth and RequireAdmin in the UI, plus the same checks in the API"],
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
      ["FR-SCAN-01", "Rule-based matching of JD bullets against the term dictionary, no LLM", "backend/app/engine/scan.py"],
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
      ["FR-KB-01", "Search technology terms, categories and aliases", "Tech Search page, GET /api/kb"],
      ["FR-ADM-01", "Admins toggle account status, effective immediately", "User management page; open sessions are cut off too. Admins can't open other users' audits or resumes"],
      ["FR-DOC-01", "In-app SRS view", "This page"],
    ],
  },
];

const NFRS: Req[] = [
  ["NFR-PERF-01", "Scan and auto-merge rescan under 200 ms for 5,000-word resumes", "Covered by a backend test; typical scans take a few ms"],
  ["NFR-MAINT-01", "UI never touches persistence directly", "Pages go through src/store/auth.ts and src/store/audits.ts"],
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
            <TD className="whitespace-nowrap font-mono text-xs text-indigo-300">{id}</TD>
            <TD className="text-slate-200">{a}</TD>
            <TD className="text-slate-400">{b}</TD>
          </TR>
        ))}
      </TBody>
    </Table>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold text-white">{title}</h2>
      <Card className="overflow-hidden">{children}</Card>
    </section>
  );
}

export default function Srs() {
  const devLogin = useDevLogin();
  return (
    <div className="space-y-8">
      <PageHeader
        title="Software requirements specification"
        description="TechParity AI Audit Suite v2.0 · what each requirement is and how this build meets it"
        actions={<Badge tone="good">Approved for development</Badge>}
      />

      <Card className="space-y-3 p-5 text-sm text-slate-300">
        <h2 className="text-base font-semibold text-white">Scope</h2>
        <p>
          TechParity AI lets job seekers, engineers and technical recruiters evaluate resumes against job descriptions using a
          deterministic, rule-based technology matching engine that also credits equivalent tools.
        </p>
        <p>
          <span className="font-semibold text-white">Architecture change from the baseline:</span> the SRS's migration path is
          already taken. The two Zustand stores call a FastAPI backend instead of writing to localStorage. Accounts, audits and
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
