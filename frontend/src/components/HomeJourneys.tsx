import { useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";

import { hasSide, userSides } from "@/lib/sides";
import { useAuth } from "@/store/auth";

type Journey = "seeker" | "employer";

interface Step {
  icon: string;
  title: string;
  body: string;
  get: string;
  to: string;
}

const SEEKER_STEPS: Step[] = [
  {
    icon: "📝",
    title: "Build or bring your resume",
    body: "Upload a PDF or DOCX, paste the text, import from LinkedIn, reuse a saved resume, or fill an 8-step form with a live preview.",
    get: "A structured resume saved to your account, ready for any job.",
    to: "/resumes/new",
  },
  {
    icon: "🎨",
    title: "Pick a template that ATS can read",
    body: "28 designs filtered by career level and domain. Each shows its ATS rating, and the scan recommends the three safest picks for you.",
    get: "A polished PDF in your chosen colour and font.",
    to: "/resumes/new",
  },
  {
    icon: "⚡",
    title: "Scan it against a real job",
    body: "Enter the target title and paste the job description. Every requirement is checked two ways: the Keyword ATS view and the Recruiter view.",
    get: "An overall match, both scores and an evidence map linking each requirement to the line that earns it.",
    to: "/audits/new",
  },
  {
    icon: "🛠",
    title: "Fix gaps with proof, not padding",
    body: "Skill Check-in turns a gap into a real bullet in your own words. Bridge wording names the job's term next to an equivalent tool. Truth Guard flags skills you list but never show.",
    get: "A new, rescanned version every time. Older versions never change.",
    to: "/dashboard",
  },
  {
    icon: "🧭",
    title: "Review, tailor and write",
    body: "ATS readiness checks, AI rewrites you approve line by line, matched roles with gaps, keyword tailoring and a cover letter.",
    get: "A resume tuned for the role, without invented facts.",
    to: "/dashboard",
  },
  {
    icon: "💼",
    title: "Apply to jobs that fit",
    body: "Live jobs from free job boards, each scored against your resume. Apply in one click, audit against a posting, or triage many jobs at once.",
    get: "Every scan tracked in your Application Hub.",
    to: "/dashboard",
  },
];

const EMPLOYER_STEPS: Step[] = [
  {
    icon: "📋",
    title: "Open a job",
    body: "Role, client, location, status, expiry date, years and skills, plus a rich-text job description. ✨ Enhance with AI turns rough notes into clear sections.",
    get: "A clean job opening saved as Draft or Open.",
    to: "/hiring/jobs/new",
  },
  {
    icon: "🔍",
    title: "Review the job description",
    body: "A JD quality score with fixes for biased, vague or inflated wording, the ATS keywords candidates will be scored on, and the standard roles it maps to.",
    get: "A fairer JD that attracts the right people.",
    to: "/hiring/jobs/new",
  },
  {
    icon: "👥",
    title: "Find matching profiles",
    body: "Resumes job seekers chose to share with employers, and the resumes in your own pool, each scored against the JD with matched, equivalent and missing skills.",
    get: "A shortlist with reasons, not just names.",
    to: "/hiring/jobs/new",
  },
  {
    icon: "✉️",
    title: "Reach out in one step",
    body: "An email template with placeholders like {first_name} and {matched_skills}. Sending adds the person to your candidate pool as Contacted.",
    get: "Outreach and pool stay in sync automatically.",
    to: "/hiring/jobs/new",
  },
  {
    icon: "🎯",
    title: "Rank with Talent Match",
    body: "Blind mode on by default, total, relevant and required years side by side, compare up to three candidates, and export CSV. Nobody is rejected automatically.",
    get: "A ranked, explainable shortlist for each job.",
    to: "/hiring",
  },
  {
    icon: "📊",
    title: "Track every opening",
    body: "The Hiring dashboard shows each job's status, expiry, candidates and JD quality, with one-click Talent Match, review and edit.",
    get: "One place to run all your hiring.",
    to: "/hiring",
  },
];

const MODULES: [string, string, string][] = [
  ["🗂", "Application Hub", "Every resume, its last scan, versions and actions in one grid."],
  ["📝", "Resume builder", "Five ways to start, eight guided steps, live template preview."],
  ["🎨", "28 templates", "Career level and domain filters, ATS ratings and picks."],
  ["🔭", "Two-lens scan", "Keyword ATS view plus Recruiter view, blended and capped by field."],
  ["🔗", "Evidence map", "Click a requirement to see the exact resume line behind it."],
  ["🛡", "Truth Guard", "Never adds a skill you don't have; flags unsupported ones."],
  ["📅", "Years that count", "Total, relevant and required years, per skill, from your dated roles."],
  ["✨", "Resume review", "AI suggestions, matched roles, tailoring and cover letters."],
  ["💼", "Live job matches", "Free job boards scored against your resume, with apply tracking."],
  ["📊", "Hiring dashboard", "Jobs, clients, status, expiry and candidates at a glance."],
  ["🧾", "JD review", "Quality score, inclusive-language fixes and a tailored JD."],
  ["🎯", "Talent Match & pool", "Blind, explainable ranking and a private candidate pool."],
];

const TRUST: [string, string, string][] = [
  ["⚖", "Deterministic", "Same resume and job, same score, every time."],
  ["🙈", "Blind by default", "Employers see names only once they shortlist or contact someone."],
  ["🚫", "No auto-reject", "Every candidate stays visible; people decide."],
  ["🔒", "Private data", "Resumes employers upload are deleted after 180 days. Yours stay until you delete them."],
  ["🧾", "Explainable", "Every score links to the line behind it."],
];

const FAQ: [string, string][] = [
  [
    "Does TechParity ever add skills to my resume?",
    "No. Truth Guard only adds a bullet when you answer Yes or Some in your own words, and it flags skills you list but never show in a role.",
  ],
  [
    "What's the difference between ATS readiness and the Keyword ATS view?",
    "ATS readiness checks the resume on its own: contact details, bullets, numbers, spelling and format. The Keyword ATS view checks it against one job description.",
  ],
  [
    "Can one account be both a job seeker and an employer?",
    "Yes. An administrator chooses For job seekers, For employers, or both for each account. With one side, you only see that side.",
  ],
  [
    "What happens when my free trial ends?",
    "Your saved resumes and reports stay readable and downloadable, and you can still edit resumes and change templates. New scans, uploads and AI fixes need a membership.",
  ],
];

/** Port of the preview's homeJourneys(): six steps per side, the twelve modules, the trust strip and the FAQ. */
export function HomeJourneys() {
  const user = useAuth((s) => s.user);
  // An employer-only account opens on the employer journey; "Open this step" shows only for the account's own sides.
  const [tab, setTab] = useState<Journey>(() => (userSides(user).join() === "employer" ? "employer" : "seeker"));
  const canOpen = !user || hasSide(user, tab);
  const steps = tab === "seeker" ? SEEKER_STEPS : EMPLOYER_STEPS;
  const circle = { width: 34, height: 34, borderRadius: "50%", background: "var(--pv-primary)", display: "grid", placeItems: "center", fontWeight: 800, flex: "none" } as const;

  return (
    <section style={{ marginBottom: 40 }}>
      <div style={{ textAlign: "center", maxWidth: 760, margin: "0 auto 18px" }}>
        <span className="eyebrow">How TechParity works</span>
        <h2 style={{ color: "#fff", fontSize: 30, margin: "8px 0 6px", textWrap: "balance" } as CSSProperties}>One platform, two journeys</h2>
        <p className="muted">Job seekers build, prove and apply. Employers write fair job descriptions and rank candidates with reasons. Pick a side to see every step.</p>
        <div className="seg" role="tablist" style={{ marginTop: 8 }}>
          <button type="button" role="tab" aria-selected={tab === "seeker"} className={tab === "seeker" ? "on" : ""} onClick={() => setTab("seeker")}>
            For job seekers
          </button>
          <button type="button" role="tab" aria-selected={tab === "employer"} className={tab === "employer" ? "on" : ""} onClick={() => setTab("employer")}>
            For employers
          </button>
        </div>
      </div>
      <div className="g3">
        {steps.map((st, n) => (
          <div className="card pad" key={st.title} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
              <span style={circle}>{n + 1}</span>
              <span style={{ fontSize: 22 }}>{st.icon}</span>
              <b style={{ color: "#fff", fontSize: 15 }}>{st.title}</b>
            </div>
            <p className="small muted" style={{ margin: 0 }}>
              {st.body}
            </p>
            <div className="small" style={{ marginTop: "auto", padding: "8px 10px", borderRadius: 8, background: "rgba(30,27,75,.45)", color: "#c7d2fe" }}>
              <b>You get:</b> {st.get}
            </div>
            {canOpen && (
              <Link className="small" to={st.to}>
                Open this step →
              </Link>
            )}
          </div>
        ))}
      </div>
      <div style={{ marginTop: 34 }}>
        <h2 style={{ color: "#fff", margin: "0 0 4px" }}>Everything inside</h2>
        <p className="muted" style={{ margin: "0 0 14px" }}>
          Twelve tools that work together, from the first resume to the final hire.
        </p>
        <div className="g4">
          {MODULES.map(([i, t, d]) => (
            <div className="card pad" key={t} style={{ padding: 16 }}>
              <div style={{ fontSize: 22 }}>{i}</div>
              <b style={{ color: "#fff", display: "block", margin: "6px 0 4px" }}>{t}</b>
              <span className="small muted">{d}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="card pad" style={{ marginTop: 24 }}>
        <div className="g5">
          {TRUST.map(([i, t, d]) => (
            <div key={t}>
              <div style={{ fontSize: 20 }}>{i}</div>
              <b style={{ color: "#fff" }}>{t}</b>
              <div className="xs muted">{d}</div>
            </div>
          ))}
        </div>
      </div>
      <div style={{ marginTop: 24 }} className="stack">
        <h2 style={{ color: "#fff", margin: 0 }}>Questions people ask</h2>
        {FAQ.map(([q, a]) => (
          <details className="card pad" key={q} style={{ padding: "14px 18px" }}>
            <summary style={{ cursor: "pointer", color: "#fff", fontWeight: 600 }}>{q}</summary>
            <p className="small muted" style={{ margin: "8px 0 0" }}>
              {a}
            </p>
          </details>
        ))}
      </div>
    </section>
  );
}
