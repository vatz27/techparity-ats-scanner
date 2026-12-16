import { ArrowLeftRight, ArrowRight, Briefcase, CalendarRange, Check, FileText, Info, Link2, ShieldCheck, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { HomeFaq, HomeJourneys, IconChip, SectionHead } from "@/components/HomeJourneys";
import { MembershipPlans } from "@/components/MembershipPlans";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { Badge, Card, Progress, StatusChip, type BadgeTone } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { api } from "@/lib/api";
import { hasSide } from "@/lib/sides";
import { useDemoLogin } from "@/lib/useDemoLogin";
import { cn, scoreTone, toneHex, toneText } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

const USPS: [LucideIcon, string, string][] = [
  [Link2, "Proof on every line", "Every score links to the resume line that earns it."],
  [ArrowLeftRight, "Equivalents, credited honestly", "OpenShift counts toward Kubernetes, but only when a source backs it."],
  [ShieldCheck, "Truth Guard", "We never add a skill you don't have."],
  [CalendarRange, "Years that count", "Total, relevant and required years, side by side."],
  [Briefcase, "Talent Match for employers", "Rank the resumes you received against one job, with reasons."],
];

const EXAMPLES: [string, string, string, string, BadgeTone][] = [
  ["Kubernetes", "K8s (EKS)", "Found", "Met", "success"],
  ["Terraform", "ARM templates", "Not found", "Equivalent", "info"],
  ["React", "SharePoint SPFx", "Not found", "Equivalent", "info"],
  ["5+ years React", "9y total, 4.5y relevant", "Found", "Partial", "warning"],
  ["Kafka", "(not mentioned)", "Not found", "Missing", "danger"],
];

const RANKING: [string, string, BadgeTone, number, string, string, string][] = [
  ["#1", "Strong", "success", 86, "8.5y / 6.5y / 5y", "Java, Spring Boot, Kafka", "None"],
  ["#2", "Good", "primary", 74, "11y / 4.5y / 5y", "Java, Spring Boot", "Kafka"],
  ["#3", "Stretch", "warning", 58, "3y / 3y / 5y", "Java, RabbitMQ (equivalent)", "Spring Boot"],
];

const PIPELINE: [string, string][] = [
  ["Read the job", "The job description is split into requirements. Headings decide must-have (counts double) or nice-to-have. Tools, skills, years, degrees and certifications are recognised."],
  ["Match each requirement", "Exact words and aliases first (K8s = Kubernetes), then equivalent tools from the tech dictionary and O*NET (OpenShift ~ Kubernetes), then meaning."],
  ["Check the person", "Years come from the dates of your roles: total, relevant to this job, and per skill. Degrees and certifications have their own checks."],
  ["Score two ways", "Recruiter view: weighted credit per requirement, equivalents included. Keyword ATS view: what an applicant tracking system checks. Overall blends them, capped for a different field."],
  ["Show what to fix", "Every match links to the resume line behind it. Gaps are ranked by how much they cost you, with one-click fixes."],
];

const STEPS: [string, string][] = [
  ["Paste or upload", "Your resume and the job description. PDF, DOCX, TXT and Markdown all work. Or build one from a template."],
  ["Read both views", "The Keyword ATS view, the Recruiter view, and an evidence map linking every requirement to your resume."],
  ["Check in, rescan, export", "Answer a few questions about your gaps, compare versions, apply a template and download your resume or the report. Then apply to jobs scored against it."],
];

/** Three small resume mock-ups for the Resume Studio band (decorative). Accent lines use the pastel inks. */
const THUMBS: { accent: string; sidebar: boolean }[] = [
  { accent: "bg-pastel-lavender-ink", sidebar: false },
  { accent: "bg-pastel-mint-ink", sidebar: true },
  { accent: "bg-pastel-peach-ink", sidebar: false },
];

const LINES = ["w-[95%]", "w-[88%]", "w-[70%]", "accent", "w-[92%]", "w-[80%]"];

function Thumb({ accent, sidebar }: { accent: string; sidebar: boolean }) {
  return (
    <div aria-hidden className="flex aspect-[794/1123] overflow-hidden rounded-md border border-line bg-surface shadow-card">
      {sidebar && <div className={cn("w-[32%] opacity-80", accent)} />}
      <div className="flex-1 space-y-1.5 p-2.5">
        <div className={cn("h-2 w-3/4 rounded-sm", sidebar ? "bg-fg/80" : accent)} />
        <div className="h-1 w-[55%] rounded-full bg-faint" />
        <div className={cn("h-1 w-[40%] rounded-full", accent)} />
        {LINES.map((w, i) => (
          <div key={i} className={cn("h-1 rounded-full", w === "accent" ? cn("w-[40%]", accent) : cn(w, "bg-line-strong"))} />
        ))}
      </div>
    </div>
  );
}

/** A numbered step: a small primary-tint circle, then the title and text. */
function NumberedStep({ n, title, body }: { n: number; title: string; body: string }) {
  return (
    <Card className="flex h-full flex-col gap-3 p-5">
      <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-sm font-semibold text-primary-soft-fg tabular-nums">
        {n}
      </span>
      <div className="min-w-0">
        <h3 className="font-semibold text-fg">
          <span className="sr-only">{n}. </span>
          {title}
        </h3>
        <p className="mt-1 text-sm leading-relaxed text-muted">{body}</p>
      </div>
    </Card>
  );
}

const SAMPLE_SCORES: [string, number][] = [
  ["Overall match", 78],
  ["Recruiter view", 84],
  ["Keyword ATS view", 66],
];

const SAMPLE_EVIDENCE: [string, string, string, BadgeTone][] = [
  ["Kubernetes", "Ran K8s (EKS) clusters for 40 services", "Met", "success"],
  ["Terraform", "Wrote ARM templates for every environment", "Equivalent", "info"],
  ["Kafka", "Not mentioned", "Missing", "danger"],
];

/** The hero's illustration: what a report reads like, with made-up numbers (labelled as a sample). */
function SampleMatch() {
  return (
    <Card className="relative hidden overflow-hidden p-5 shadow-pop lg:block">
      <div aria-hidden className="brand-stripe absolute inset-x-0 top-0 h-1" />
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-muted">Sample report (fictional)</p>
          <p className="mt-0.5 font-semibold text-fg">Senior Platform Engineer</p>
        </div>
        <Badge tone="primary">v1.2</Badge>
      </div>
      <dl className="mt-5 space-y-3.5">
        {SAMPLE_SCORES.map(([label, value]) => (
          <div key={label}>
            <div className="mb-1.5 flex items-center justify-between text-sm">
              <dt className="text-body">{label}</dt>
              <dd className={cn("font-semibold tabular-nums", toneText[scoreTone(value)])}>{value}%</dd>
            </div>
            <Progress value={value} color={toneHex[scoreTone(value)]} label={`${label} ${value}%`} />
          </div>
        ))}
      </dl>
      <ul className="mt-5 divide-y divide-line border-t border-line">
        {SAMPLE_EVIDENCE.map(([req, line, verdict, t]) => (
          <li key={req} className="flex items-start justify-between gap-3 py-2.5 first:pt-3 last:pb-0">
            <div className="min-w-0">
              <p className="text-sm font-medium text-fg">{req}</p>
              <p className="truncate text-xs text-muted">{line}</p>
            </div>
            <StatusChip tone={t}>{verdict}</StatusChip>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const textLink = cn("rounded-sm font-medium text-link hover:underline", focusRing);

const CLAUDE_SCANS =
  "This server uses the Claude engine: the resume and job text are sent to Anthropic's API. Our code checks every quote against your resume and computes the scores.";
const SECOND_LOOK =
  "Our own engine scores every scan. The lines it is unsure about go to Claude for a second look, with your resume text but without your name and contact details. Our code checks every quote and computes the scores.";
const LOCAL_SCANS =
  "Deterministic: the same resume and job description always give the same score. This server scans offline, so a scan sends no data to third parties.";
const CLAUDE_WRITES =
  " Writing help in the Resume builder uses Claude when you ask for it, without your name and contact details.";

/** What this server scans and writes with, and so what leaves it. */
function useEngineNote(): string {
  const [note, setNote] = useState("Deterministic: the same resume and job description always give the same score.");
  useEffect(() => {
    api
      .health()
      .then((h) =>
        setNote(
          h.scan_engine === "claude"
            ? CLAUDE_SCANS
            : (h.ai_second_look ? SECOND_LOOK : LOCAL_SCANS) + (h.ai_writing ? CLAUDE_WRITES : ""),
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

/** The public landing page: hero, what makes it different, both journeys, the two-view example, Talent Match, how a scan
 * works and the plans. */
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
    <div className="space-y-16 pb-4 sm:space-y-20">
      <section aria-labelledby="hero-heading" className="grid items-center gap-10 pt-4 sm:pt-10 lg:grid-cols-[minmax(0,1fr)_400px]">
        <div className="max-w-3xl">
          <Badge tone="primary" className="px-2.5 py-1">
            Explainable resume matching
          </Badge>
          <h1 id="hero-heading" className="mt-4 text-balance text-4xl font-semibold leading-[1.1] tracking-tight text-fg sm:text-5xl">
            The resume match you can <span className="text-link">check line by line.</span>
          </h1>
          <p className="mt-5 max-w-2xl text-pretty text-base leading-relaxed text-muted sm:text-lg">
            Two scores, the ATS view and the recruiter view, each linked to the line that earns it. Equivalent tools get credit, years are counted properly, and we
            never invent a skill. Free to try.
          </p>
          <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
            {seeker && (
              <Link className={cn(buttonVariants())} to="/audits/new">
                Scan my resume
                <ArrowRight aria-hidden />
              </Link>
            )}
            {employer && (
              <Button variant="secondary" onClick={hire}>
                <Briefcase aria-hidden />
                I'm hiring: rank resumes
              </Button>
            )}
            {seeker && (
              <Link className={cn(buttonVariants({ variant: "outline" }))} to="/resumes/new">
                <FileText aria-hidden />
                Build a resume from a template
              </Link>
            )}
            {!user && demo.enabled && (
              <Button variant="ghost" loading={demo.loading} onClick={demo.run}>
                Demo Admin
              </Button>
            )}
          </div>
          <p className="mt-5 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted">
            <Link to="/how-we-score" className={textLink}>
              How we score
            </Link>
            <span aria-hidden>·</span>
            <a href="#how-it-works" className={textLink}>
              How the scan works
            </a>
            {user?.role === "admin" && (
              <>
                <span aria-hidden>·</span>
                <Link to="/srs" className={textLink}>
                  View SRS specs
                </Link>
              </>
            )}
          </p>
        </div>
        <SampleMatch />
      </section>

      <section aria-labelledby="why-heading">
        <h2 id="why-heading" className="sr-only">
          Why Skora
        </h2>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {USPS.map(([icon, t, p], i) => (
            <li key={t}>
              <Card className="flex h-full gap-3.5 p-4 sm:block sm:p-5">
                <IconChip icon={icon} index={i} />
                <div className="min-w-0">
                  <h3 className="font-semibold text-fg sm:mt-3">{t}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-muted">{p}</p>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      </section>

      <HomeJourneys />

      <section aria-labelledby="studio-heading">
        <Card className="grid items-center gap-8 p-6 sm:p-8 lg:grid-cols-2">
          <div>
            <SectionHead id="studio-heading" eyebrow="Resume Studio" title="28 templates, AI fixes and live jobs, inside your audit">
              Build or upload a resume, fix it with the audit, apply an ATS-safe template, download a PDF and apply to jobs scored against it.
            </SectionHead>
            {seeker && (
              <Link className={buttonVariants()} to="/resumes/new">
                Open the resume builder
                <ArrowRight aria-hidden />
              </Link>
            )}
          </div>
          <div className="mx-auto grid w-full max-w-md grid-cols-3 gap-3 rounded-lg bg-subtle p-4 sm:gap-4 sm:p-6">
            {THUMBS.map((t, i) => (
              <Thumb key={i} {...t} />
            ))}
          </div>
        </Card>
      </section>

      <section aria-labelledby="views-heading" className="grid items-start gap-8 lg:grid-cols-[2fr_3fr]">
        <div>
          <SectionHead id="views-heading" eyebrow="Two views" title={'"The ATS can\'t see it" is not "you don\'t have it"'}>
            A keyword ATS sees "ARM templates" and marks Terraform as missing. A recruiter knows they do the same job. The report shows both views, so you can tell a
            wording fix from a real gap, and name Terraform explicitly where it's true.
          </SectionHead>
          <p className="flex gap-2 rounded-lg border border-line bg-surface p-3 text-sm text-muted">
            <Info className="mt-0.5 size-4 shrink-0 text-info-fg" aria-hidden />
            {engineNote}
          </p>
        </div>
        <Card className="overflow-hidden">
          <Table className="min-w-[560px]">
            <caption className="sr-only">How the same resume reads in each view</caption>
            <THead>
              <tr>
                <TH>Job asks for</TH>
                <TH>Resume says</TH>
                <TH>Keyword ATS view</TH>
                <TH>Recruiter view</TH>
              </tr>
            </THead>
            <TBody>
              {EXAMPLES.map(([a, b, c, d, t]) => (
                <TR key={a}>
                  <TD className="font-medium text-fg">{a}</TD>
                  <TD className="text-muted">{b}</TD>
                  <TD>{c}</TD>
                  <TD>
                    <StatusChip tone={t}>{d}</StatusChip>
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </Card>
      </section>

      <section aria-labelledby="employers-heading">
        <Card className="grid items-start gap-8 p-6 sm:p-8 lg:grid-cols-[2fr_3fr]">
          <div>
            <Badge tone="mint" className="px-2.5 py-1">
              For employers
            </Badge>
            <h2 id="employers-heading" className="mt-3 text-balance text-2xl font-semibold tracking-tight text-fg">
              Rank the resumes you received, with reasons
            </h2>
            <p className="mt-2 text-[15px] leading-relaxed text-muted">
              Upload the resumes you have for a role and one job description. Talent Match ranks them with the same line-by-line evidence, shows total, relevant and
              required years side by side, and flags vague or inflated requirements in the job description before you rank.
            </p>
            <ul className="mt-4 space-y-2 text-sm text-body">
              {[
                "Talent Match's blind mode is on by default: candidates appear as \"Candidate #id\".",
                "No auto-reject: every candidate stays visible.",
                "Name, gender, age, photo, location, college and graduation year never affect a score.",
              ].map((item) => (
                <li key={item} className="flex gap-2">
                  <Check className="mt-0.5 size-4 shrink-0 text-success-fg" aria-hidden />
                  {item}
                </li>
              ))}
            </ul>
            {employer && (
              <Button className="mt-6" onClick={hire}>
                I'm hiring: rank resumes
                <ArrowRight aria-hidden />
              </Button>
            )}
          </div>
          <div className="min-w-0">
            <p className="mb-2 text-xs font-medium text-muted">Sample ranking (fictional) for "Backend Engineer, 5+ years Java"</p>
            <div className="overflow-hidden rounded-lg border border-line">
              <Table className="min-w-[620px]">
                <caption className="sr-only">Sample ranking</caption>
                <THead>
                  <tr>
                    <TH>Candidate</TH>
                    <TH>Match</TH>
                    <TH>Years: total / relevant / required</TH>
                    <TH>Matched</TH>
                    <TH>Missing</TH>
                  </tr>
                </THead>
                <TBody>
                  {RANKING.map(([c, l, t, s, y, m, x]) => (
                    <TR key={c}>
                      <TD className="whitespace-nowrap font-medium text-fg">Candidate {c}</TD>
                      <TD className="whitespace-nowrap">
                        <Badge tone={t}>{l}</Badge> <span className="ml-1 font-semibold text-fg">{s}%</span>
                      </TD>
                      <TD className="text-xs">{y}</TD>
                      <TD className="text-xs">{m}</TD>
                      <TD className="text-xs text-muted">{x}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </div>
            <p className="mt-2 text-xs text-muted">Scores are advisory. A person makes every hiring decision.</p>
          </div>
        </Card>
      </section>

      <section aria-labelledby="how-it-works">
        <SectionHead id="how-it-works" eyebrow="Under the hood" title="How the scan works">
          Every score can be traced to a resume line.{" "}
          <Link to="/how-we-score" className={textLink}>
            Read how we score.
          </Link>
        </SectionHead>
        <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {PIPELINE.map(([t, d], i) => (
            <li key={t}>
              <NumberedStep n={i + 1} title={t} body={d} />
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="steps-heading">
        <SectionHead id="steps-heading" eyebrow="Get started" title="Three steps to a stronger match" />
        <ol className="grid gap-4 md:grid-cols-3">
          {STEPS.map(([t, d], i) => (
            <li key={t}>
              <NumberedStep n={i + 1} title={t} body={d} />
            </li>
          ))}
        </ol>
      </section>

      {user?.role !== "admin" && (
        <section id="membership" aria-labelledby="membership-heading">
          <SectionHead id="membership-heading" eyebrow="Pricing" title="Membership">
            {user?.access === "expired"
              ? "Your free trial has ended. Choose a plan to keep scanning; your saved reports stay available either way."
              : "Every new account starts with a free trial. Choose a plan when it ends to keep scanning."}
          </SectionHead>
          <MembershipPlans />
        </section>
      )}

      <HomeFaq />
    </div>
  );
}
