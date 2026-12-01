import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { HomeJourneys } from "@/components/HomeJourneys";
import { MembershipPlans } from "@/components/MembershipPlans";
import { api } from "@/lib/api";
import { hasSide } from "@/lib/sides";
import { useDemoLogin } from "@/lib/useDemoLogin";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

const USPS: [string, string, string][] = [
  ["🔗", "Proof on every line", "Every score links to the resume line that earns it."],
  ["⇄", "Equivalents, credited honestly", "OpenShift counts toward Kubernetes, but only when a source backs it."],
  ["🛡", "Truth Guard", "We never add a skill you don't have."],
  ["📅", "Years that count", "Total, relevant and required years, side by side."],
  ["💼", "Talent Match for employers", "Rank the resumes you received against one job, with reasons."],
];

const EXAMPLES: [string, string, string, string, string][] = [
  ["Kubernetes", "K8s (EKS)", "Found", "Met", "b-good"],
  ["Terraform", "ARM templates", "Not found", "Equivalent", "b-cyan"],
  ["React", "SharePoint SPFx", "Not found", "Equivalent", "b-cyan"],
  ["5+ years React", "9y total, 4.5y relevant", "Found", "Partial", "b-fair"],
  ["Kafka", "(not mentioned)", "Not found", "Missing", "b-poor"],
];

const RANKING: [string, string, string, number, string, string, string][] = [
  ["#1", "Strong", "b-good", 86, "8.5y / 6.5y / 5y", "Java, Spring Boot, Kafka", "None"],
  ["#2", "Good", "b-indigo", 74, "11y / 4.5y / 5y", "Java, Spring Boot", "Kafka"],
  ["#3", "Stretch", "b-fair", 58, "3y / 3y / 5y", "Java, RabbitMQ (equivalent)", "Spring Boot"],
];

const PIPELINE: [string, string][] = [
  ["1. Read the job", "The job description is split into requirements. Headings decide must-have (counts double) or nice-to-have. Tools, skills, years, degrees and certifications are recognised."],
  ["2. Match each requirement", "Exact words and aliases first (K8s = Kubernetes), then equivalent tools from the tech dictionary and O*NET (OpenShift ~ Kubernetes), then meaning."],
  ["3. Check the person", "Years come from the dates of your roles: total, relevant to this job, and per skill. Degrees and certifications have their own checks."],
  ["4. Score two ways", "Recruiter view: weighted credit per requirement, equivalents included. Keyword ATS view: what an applicant tracking system checks. Overall blends them, capped for a different field."],
  ["5. Show what to fix", "Every match links to the resume line behind it. Gaps are ranked by how much they cost you, with one-click fixes."],
];

const STEPS: [string, string, string][] = [
  ["1", "Paste or upload", "Your resume and the job description. PDF, DOCX, TXT and Markdown all work. Or build one from a template."],
  ["2", "Read both views", "The Keyword ATS view, the Recruiter view, and an evidence map linking every requirement to your resume."],
  ["3", "Check in, rescan, export", "Answer a few questions about your gaps, compare versions, apply a template and download your resume or the report. Then apply to jobs scored against it."],
];

/** Three small static resume mock-ups for the Resume Studio band (decorative). */
const THUMBS = [
  { accent: "#4f46e5", sidebar: false },
  { accent: "#0f766e", sidebar: true },
  { accent: "#b45309", sidebar: false },
];

function Thumb({ accent, sidebar }: { accent: string; sidebar: boolean }) {
  const line = (w: string, c = "#d1d5db") => <div style={{ height: 4, width: w, background: c, borderRadius: 99, marginTop: 6 }} />;
  return (
    <div className="thumb" style={{ aspectRatio: "794 / 1123", display: "flex" }} aria-hidden>
      {sidebar && <div style={{ width: "32%", background: accent }} />}
      <div style={{ flex: 1, padding: 10 }}>
        <div style={{ height: 9, width: "75%", background: sidebar ? "#1f2937" : accent, borderRadius: 2 }} />
        {line("55%", "#9ca3af")}
        {line("40%", accent)}
        {line("95%")}
        {line("88%")}
        {line("70%")}
        {line("40%", accent)}
        {line("92%")}
        {line("80%")}
      </div>
    </div>
  );
}

/** Whether the server scans offline (deterministic note) or with Claude. */
function useEngineNote(): string {
  const [note, setNote] = useState("Deterministic: the same resume and job description always give the same score.");
  useEffect(() => {
    api
      .health()
      .then((h) =>
        setNote(
          h.scan_engine === "claude"
            ? "This server uses the Claude engine: the resume and job text are sent to Anthropic's API. Our code checks every quote against your resume and computes the scores."
            : "Deterministic: the same resume and job description always give the same score. This server's engine runs offline, with no data sent to third parties.",
        ),
      )
      .catch(() => undefined);
  }, []);
  return note;
}

/** Which side's buttons the home page shows. Signed out: both (the guard sends them to Login and back to that page
 * afterwards). Signed in: only the account's own side(s), so nobody is bounced off the other side's page. */
export function ctaSides(user: Parameters<typeof hasSide>[0]): { seeker: boolean; employer: boolean } {
  return { seeker: !user || hasSide(user, "seeker"), employer: !user || hasSide(user, "employer") };
}

/** Port of the preview's V.home (with homeJourneys). */
export default function Home() {
  const user = useAuth((s) => s.user);
  const setMode = useMode((s) => s.setMode);
  const navigate = useNavigate();
  const demo = useDemoLogin();
  const engineNote = useEngineNote();

  const { seeker, employer } = ctaSides(user);

  const hire = () => {
    if (user) setMode("employer");
    navigate("/hiring");
  };

  return (
    <>
      <section className="hero">
        <span className="pill">Explainable resume matching</span>
        <h1>
          The resume match you can <span className="grad">check line by line.</span>
        </h1>
        <p className="muted" style={{ maxWidth: 720, fontSize: 17 }}>
          Two scores, the ATS view and the recruiter view, each linked to the line that earns it. Equivalent tools get credit, years are counted properly, and we never
          invent a skill. Free to try.
        </p>
        <div className="row" style={{ marginTop: 18 }}>
          {seeker && (
            <Link className="btn lg" to="/audits/new">
              Scan my resume →
            </Link>
          )}
          {employer && (
            <button type="button" className="btn sec lg" onClick={hire}>
              💼 I'm hiring: rank resumes
            </button>
          )}
          {seeker && (
            <Link className="btn out lg" to="/resumes/new">
              Build a resume from a template
            </Link>
          )}
          {!user && demo.enabled && (
            <button type="button" className="btn ghost lg" disabled={demo.loading} onClick={demo.run}>
              Demo Admin
            </button>
          )}
        </div>
        <p className="small" style={{ marginTop: 12 }}>
          <Link to="/how-we-score">How we score</Link> · <a href="#how-it-works">How the scan works</a>
          {user?.role === "admin" && (
            <>
              {" "}
              · <Link to="/srs">View SRS specs</Link>
            </>
          )}
        </p>
      </section>
      <div className="g5" style={{ margin: "10px 0 34px" }}>
        {USPS.map(([i, t, p]) => (
          <div className="card pad" key={t}>
            <div style={{ fontSize: 22 }}>{i}</div>
            <b style={{ color: "#fff", display: "block", margin: "8px 0 4px" }}>{t}</b>
            <span className="small muted">{p}</span>
          </div>
        ))}
      </div>
      <HomeJourneys />
      <div className="card pad" style={{ marginBottom: 34 }}>
        <div className="g2" style={{ alignItems: "center" }}>
          <div>
            <span className="eyebrow">Resume Studio</span>
            <h2 style={{ color: "#fff", margin: "6px 0" }}>28 templates, AI fixes and live jobs, inside your audit</h2>
            <p className="muted">Build or upload a resume, fix it with the audit, apply an ATS-safe template, download a PDF and apply to jobs scored against it.</p>
            {seeker && (
              <Link className="btn" to="/resumes/new">
                Open the resume builder
              </Link>
            )}
          </div>
          <div className="g3">
            {THUMBS.map((t, i) => (
              <Thumb key={i} {...t} />
            ))}
          </div>
        </div>
      </div>
      <div className="g2" style={{ marginBottom: 34, alignItems: "start" }}>
        <div>
          <h2 style={{ color: "#fff", margin: "0 0 10px" }}>"The ATS can't see it" is not "you don't have it"</h2>
          <p className="muted">
            A keyword ATS sees "ARM templates" and marks Terraform as missing. A recruiter knows they do the same job. The report shows both views, so you can tell a
            wording fix from a real gap, and name Terraform explicitly where it's true.
          </p>
          <p className="small muted">{engineNote}</p>
        </div>
        <div className="card sx">
          <table className="tbl">
            <thead>
              <tr>
                <th>Job asks for</th>
                <th>Resume says</th>
                <th>Keyword ATS view</th>
                <th>Recruiter view</th>
              </tr>
            </thead>
            <tbody>
              {EXAMPLES.map(([a, b, c, d, t]) => (
                <tr key={a}>
                  <td>{a}</td>
                  <td className="muted">{b}</td>
                  <td>{c}</td>
                  <td>
                    <span className={`badge ${t}`}>{d}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="card pad" style={{ borderColor: "#155e75", background: "linear-gradient(135deg,rgba(8,51,68,.45),var(--pv-card))", marginBottom: 34 }}>
        <div className="g2" style={{ alignItems: "start" }}>
          <div>
            <span className="pill" style={{ borderColor: "#155e75", color: "var(--cy300)", background: "rgba(8,51,68,.6)" }}>
              For employers
            </span>
            <h2 style={{ color: "#fff", margin: "10px 0" }}>Rank the resumes you received, with reasons</h2>
            <p className="muted">
              Upload the resumes you have for a role and one job description. Talent Match ranks them with the same line-by-line evidence, shows total, relevant and
              required years side by side, and flags vague or inflated requirements in the job description before you rank.
            </p>
            <ul className="small muted" style={{ lineHeight: 1.9, paddingLeft: 18 }}>
              <li>Talent Match's blind mode is on by default: candidates appear as "Candidate #id".</li>
              <li>No auto-reject: every candidate stays visible.</li>
              <li>Name, gender, age, photo, location, college and graduation year never affect a score.</li>
            </ul>
            {employer && (
              <button type="button" className="btn cyan" onClick={hire}>
                I'm hiring: rank resumes →
              </button>
            )}
          </div>
          <div>
            <p className="xs muted" style={{ margin: "0 0 6px" }}>
              Sample ranking (fictional) for "Backend Engineer, 5+ years Java"
            </p>
            <div className="card sx">
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Candidate</th>
                    <th>Match</th>
                    <th>Years: total / relevant / required</th>
                    <th>Matched</th>
                    <th>Missing</th>
                  </tr>
                </thead>
                <tbody>
                  {RANKING.map(([c, l, t, s, y, m, x]) => (
                    <tr key={c}>
                      <td>Candidate {c}</td>
                      <td>
                        <span className={`badge ${t}`}>{l}</span> <b className="num">{s}%</b>
                      </td>
                      <td className="small">{y}</td>
                      <td className="small">{m}</td>
                      <td className="small muted">{x}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="xs muted">Scores are advisory. A person makes every hiring decision.</p>
          </div>
        </div>
      </div>
      <h2 style={{ color: "#fff" }} id="how-it-works">
        How the scan works
      </h2>
      <p className="muted">
        Every score can be traced to a resume line. <Link to="/how-we-score">Read how we score.</Link>
      </p>
      <div className="g5" style={{ margin: "12px 0 34px" }}>
        {PIPELINE.map(([t, d]) => (
          <div className="card pad" key={t}>
            <b style={{ color: "#fff" }}>{t}</b>
            <p className="small muted" style={{ margin: "6px 0 0" }}>
              {d}
            </p>
          </div>
        ))}
      </div>
      <h2 style={{ color: "#fff" }}>Three steps to a stronger match</h2>
      <div className="g3" style={{ margin: "12px 0 34px" }}>
        {STEPS.map(([n, t, d]) => (
          <div className="card pad row" key={n} style={{ alignItems: "flex-start", flexWrap: "nowrap" }}>
            <span style={{ width: 34, height: 34, borderRadius: "50%", background: "var(--pv-primary)", display: "grid", placeItems: "center", fontWeight: 800, flex: "none" }}>
              {n}
            </span>
            <div>
              <b style={{ color: "#fff" }}>{t}</b>
              <p className="small muted" style={{ margin: "4px 0 0" }}>
                {d}
              </p>
            </div>
          </div>
        ))}
      </div>
      {user?.role !== "admin" && (
        <section id="membership">
          <h2 style={{ color: "#fff" }}>Membership</h2>
          <p className="muted">
            {user?.access === "expired"
              ? "Your free trial has ended. Choose a plan to keep scanning; your saved reports stay available either way."
              : "Every new account starts with a free trial. Choose a plan when it ends to keep scanning."}
          </p>
          <MembershipPlans />
        </section>
      )}
    </>
  );
}
