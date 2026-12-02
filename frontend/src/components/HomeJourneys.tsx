import {
  ArrowRight,
  Ban,
  Binoculars,
  BriefcaseBusiness,
  CalendarRange,
  ChartColumn,
  ChevronDown,
  ClipboardList,
  Compass,
  EyeOff,
  FileCheck2,
  FilePen,
  FileSearch,
  FolderKanban,
  LayoutDashboard,
  LayoutTemplate,
  Link2,
  Lock,
  Mail,
  Scale,
  ScanSearch,
  ShieldCheck,
  Sparkles,
  Target,
  UsersRound,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { focusRing } from "@/components/ui/button";
import { PASTEL_ROTATION, pastelChip } from "@/components/ui/pastel";
import { Card } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { hasSide, userSides } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

type Journey = "seeker" | "employer";

interface Step {
  icon: LucideIcon;
  title: string;
  body: string;
  get: string;
  to: string;
}

const SEEKER_STEPS: Step[] = [
  {
    icon: FilePen,
    title: "Build or bring your resume",
    body: "Upload a PDF or DOCX, paste the text, import from LinkedIn, reuse a saved resume, or fill an 8-step form with a live preview.",
    get: "A structured resume saved to your account, ready for any job.",
    to: "/resumes/new",
  },
  {
    icon: LayoutTemplate,
    title: "Pick a template that ATS can read",
    body: "28 designs filtered by career level and domain. Each shows its ATS rating, and the scan recommends the three safest picks for you.",
    get: "A polished PDF in your chosen colour and font.",
    to: "/resumes/new",
  },
  {
    icon: ScanSearch,
    title: "Scan it against a real job",
    body: "Enter the target title and paste the job description. Every requirement is checked two ways: the Keyword ATS view and the Recruiter view.",
    get: "An overall match, both scores and an evidence map linking each requirement to the line that earns it.",
    to: "/audits/new",
  },
  {
    icon: Wrench,
    title: "Fix gaps with proof, not padding",
    body: "Skill Check-in turns a gap into a real bullet in your own words. Bridge wording names the job's term next to an equivalent tool. Truth Guard flags skills you list but never show.",
    get: "A new, rescanned version every time. Older versions never change.",
    to: "/dashboard",
  },
  {
    icon: Compass,
    title: "Review, tailor and write",
    body: "ATS readiness checks, AI rewrites you approve line by line, matched roles with gaps, keyword tailoring and a cover letter.",
    get: "A resume tuned for the role, without invented facts.",
    to: "/dashboard",
  },
  {
    icon: BriefcaseBusiness,
    title: "Apply to jobs that fit",
    body: "Live jobs from free job boards, each scored against your resume. Apply in one click, audit against a posting, or triage many jobs at once.",
    get: "Every scan tracked in your Application Hub.",
    to: "/dashboard",
  },
];

const EMPLOYER_STEPS: Step[] = [
  {
    icon: ClipboardList,
    title: "Open a job",
    body: "Role, client, location, status, expiry date, years and skills, plus a rich-text job description. Enhance with AI turns rough notes into clear sections.",
    get: "A clean job opening saved as Draft or Open.",
    to: "/hiring/jobs/new",
  },
  {
    icon: FileSearch,
    title: "Review the job description",
    body: "A JD quality score with fixes for biased, vague or inflated wording, the ATS keywords candidates will be scored on, and the standard roles it maps to.",
    get: "A fairer JD that attracts the right people.",
    to: "/hiring/jobs/new",
  },
  {
    icon: UsersRound,
    title: "Find matching profiles",
    body: "Resumes job seekers chose to share with employers, and the resumes in your own pool, each scored against the JD with matched, equivalent and missing skills.",
    get: "A shortlist with reasons, not just names.",
    to: "/hiring/jobs/new",
  },
  {
    icon: Mail,
    title: "Reach out in one step",
    body: "An email template with placeholders like {first_name} and {matched_skills}. Sending adds the person to your candidate pool as Contacted.",
    get: "Outreach and pool stay in sync automatically.",
    to: "/hiring/jobs/new",
  },
  {
    icon: Target,
    title: "Rank with Talent Match",
    body: "Blind mode on by default, total, relevant and required years side by side, compare up to three candidates, and export CSV. Nobody is rejected automatically.",
    get: "A ranked, explainable shortlist for each job.",
    to: "/hiring",
  },
  {
    icon: ChartColumn,
    title: "Track every opening",
    body: "The Hiring dashboard shows each job's status, expiry, candidates and JD quality, with one-click Talent Match, review and edit.",
    get: "One place to run all your hiring.",
    to: "/hiring",
  },
];

const MODULES: [LucideIcon, string, string][] = [
  [FolderKanban, "Application Hub", "Every resume, its last scan, versions and actions in one grid."],
  [FilePen, "Resume builder", "Five ways to start, eight guided steps, live template preview."],
  [LayoutTemplate, "28 templates", "Career level and domain filters, ATS ratings and picks."],
  [Binoculars, "Two-lens scan", "Keyword ATS view plus Recruiter view, blended and capped by field."],
  [Link2, "Evidence map", "Click a requirement to see the exact resume line behind it."],
  [ShieldCheck, "Truth Guard", "Never adds a skill you don't have; flags unsupported ones."],
  [CalendarRange, "Years that count", "Total, relevant and required years, per skill, from your dated roles."],
  [Sparkles, "Resume review", "AI suggestions, matched roles, tailoring and cover letters."],
  [BriefcaseBusiness, "Live job matches", "Free job boards scored against your resume, with apply tracking."],
  [LayoutDashboard, "Hiring dashboard", "Jobs, clients, status, expiry and candidates at a glance."],
  [FileSearch, "JD review", "Quality score, inclusive-language fixes and a tailored JD."],
  [Target, "Talent Match & pool", "Blind, explainable ranking and a private candidate pool."],
];

const TRUST: [LucideIcon, string, string][] = [
  [Scale, "Deterministic", "Same resume and job, same score, every time."],
  [EyeOff, "Blind by default", "Employers see names only once they shortlist or contact someone."],
  [Ban, "No auto-reject", "Every candidate stays visible; people decide."],
  [Lock, "Private data", "Resumes employers upload are deleted after 180 days. Yours stay until you delete them."],
  [FileCheck2, "Explainable", "Every score links to the line behind it."],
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

/** A home-page section heading: an eyebrow, the title and a one-line lead. */
export function SectionHead({
  eyebrow,
  title,
  children,
  id,
  center = false,
}: {
  eyebrow?: string;
  title: ReactNode;
  children?: ReactNode;
  id?: string;
  center?: boolean;
}) {
  return (
    <div className={cn("mb-6 max-w-2xl", center && "mx-auto text-center")}>
      {eyebrow && <p className="text-xs font-semibold uppercase tracking-wider text-link">{eyebrow}</p>}
      <h2 id={id} className="mt-1.5 text-balance text-2xl font-semibold tracking-tight text-fg sm:text-[1.75rem]">
        {title}
      </h2>
      {children && <p className="mt-2 text-pretty text-[15px] leading-relaxed text-muted">{children}</p>}
    </div>
  );
}

/** A pastel icon circle; the pastel rotates by index so neighbours differ. */
export function IconChip({ icon: Icon, index, className }: { icon: LucideIcon; index: number; className?: string }) {
  return (
    <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-full", pastelChip[PASTEL_ROTATION[index % PASTEL_ROTATION.length]!], className)}>
      <Icon className="size-[18px]" aria-hidden />
    </span>
  );
}

/** Six steps per side, the twelve modules and the trust strip. */
export function HomeJourneys() {
  const user = useAuth((s) => s.user);
  // An employer-only account opens on the employer journey; "Open this step" shows only for the account's own sides.
  const [tab, setTab] = useState<Journey>(() => (userSides(user).join() === "employer" ? "employer" : "seeker"));
  const canOpen = !user || hasSide(user, tab);
  const steps = tab === "seeker" ? SEEKER_STEPS : EMPLOYER_STEPS;

  return (
    <div className="space-y-16">
      <section aria-labelledby="journeys-heading">
        <SectionHead id="journeys-heading" eyebrow="How TechParity works" title="One platform, two journeys" center>
          Job seekers build, prove and apply. Employers write fair job descriptions and rank candidates with reasons. Pick a side to see every step.
        </SectionHead>
        <div className="mb-6 flex justify-center">
          <Tabs
            label="Journey"
            value={tab}
            onChange={setTab}
            items={[
              { value: "seeker", label: "For job seekers" },
              { value: "employer", label: "For employers" },
            ]}
          />
        </div>
        <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {steps.map((st, n) => (
            <li key={st.title}>
              <Card className="flex h-full flex-col gap-3 p-5">
                <div className="flex items-center gap-3">
                  <IconChip icon={st.icon} index={n} />
                  <span className="text-xs font-semibold uppercase tracking-wide text-muted">Step {n + 1}</span>
                </div>
                <h3 className="text-[15px] font-semibold text-fg">{st.title}</h3>
                <p className="text-sm leading-relaxed text-muted">{st.body}</p>
                <p className="mt-auto rounded-lg bg-subtle px-3 py-2 text-sm text-body">
                  <span className="font-semibold text-fg">You get:</span> {st.get}
                </p>
                {canOpen && (
                  <Link to={st.to} className={cn("inline-flex w-fit items-center gap-1 rounded-sm text-sm font-semibold text-link hover:underline", focusRing)}>
                    Open this step
                    <ArrowRight className="size-4" aria-hidden />
                  </Link>
                )}
              </Card>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="modules-heading">
        <SectionHead id="modules-heading" eyebrow="Everything inside" title="Twelve tools that work together">
          From the first resume to the final hire.
        </SectionHead>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {MODULES.map(([icon, t, d], i) => (
            <li key={t}>
              <Card className="flex h-full gap-3.5 p-4">
                <IconChip icon={icon} index={i} />
                <div className="min-w-0">
                  <h3 className="font-semibold text-fg">{t}</h3>
                  <p className="mt-0.5 text-sm text-muted">{d}</p>
                </div>
              </Card>
            </li>
          ))}
        </ul>
        <Card className="mt-4 p-5">
          <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-5">
            {TRUST.map(([Icon, t, d]) => (
              <li key={t} className="flex gap-3">
                <Icon className="mt-0.5 size-5 shrink-0 text-link" aria-hidden />
                <div>
                  <p className="font-semibold text-fg">{t}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-muted">{d}</p>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </section>
    </div>
  );
}

/** The FAQ, as disclosure rows in one card. */
export function HomeFaq() {
  return (
    <section aria-labelledby="faq-heading">
      <SectionHead id="faq-heading" eyebrow="FAQ" title="Questions people ask" />
      <Card className="divide-y divide-line">
        {FAQ.map(([q, a]) => (
          <details key={q} className="group">
            <summary
              className={cn(
                "flex cursor-pointer list-none items-center justify-between gap-4 rounded-lg px-5 py-4 font-semibold text-fg hover:bg-subtle/60 [&::-webkit-details-marker]:hidden",
                focusRing,
              )}
            >
              {q}
              <ChevronDown className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden />
            </summary>
            <p className="px-5 pb-4 text-sm leading-relaxed text-muted">{a}</p>
          </details>
        ))}
      </Card>
    </section>
  );
}
