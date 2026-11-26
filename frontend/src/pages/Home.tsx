import { ArrowRight, CircleCheck, CircleDashed, CircleX, GitCompareArrows, History, ListChecks, Sparkles } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { AnimatedGradientText, BlurFade, ShimmerButton } from "@/components/magic";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/primitives";
import { useDemoLogin } from "@/lib/useDemoLogin";
import { useAuth } from "@/store/auth";

const FEATURES = [
  {
    icon: GitCompareArrows,
    tint: "bg-cyan-950 text-cyan-300",
    title: "Two lenses: ATS and recruiter",
    body: "See what a keyword ATS finds next to what a recruiter would credit, so OpenShift still counts toward Kubernetes for the person reading it.",
  },
  {
    icon: ListChecks,
    tint: "bg-indigo-950 text-indigo-300",
    title: "Evidence map",
    body: "Click any requirement to jump to the exact resume line that proves it, or click a line to see which requirements it supports.",
  },
  {
    icon: History,
    tint: "bg-emerald-950 text-emerald-300",
    title: "Ask before adding",
    body: "For each gap we ask \"Have you done this?\" If yes, you say where and what, and we add one real bullet under that job and rescan. Every version is kept.",
  },
];

// How each lens reads the same resume line. Equivalents are where the two disagree: fix the wording, not the skill.
const EXAMPLES = [
  { jd: "Kubernetes", resume: "K8s (EKS)", ats: "Found", verdict: "Met", icon: CircleCheck, tone: "text-emerald-400" },
  { jd: "Terraform", resume: "ARM templates", ats: "Not found", verdict: "Equivalent", icon: CircleDashed, tone: "text-cyan-400" },
  { jd: "React", resume: "SharePoint SPFx", ats: "Not found", verdict: "Equivalent", icon: CircleDashed, tone: "text-cyan-400" },
  { jd: "Kafka", resume: "(not mentioned)", ats: "Not found", verdict: "Missing", icon: CircleX, tone: "text-rose-400" },
];

const STEPS = [
  ["Paste or upload", "Your resume and the job description. PDF, DOCX, TXT and Markdown all work."],
  ["Read both views", "The Keyword ATS view, the Recruiter view, and an evidence map linking every requirement to your resume."],
  ["Check in, rescan, export", "Answer a few questions about your gaps, compare versions, and download your resume or the report."],
];

export default function Home() {
  const user = useAuth((s) => s.user);
  const navigate = useNavigate();
  const demo = useDemoLogin();

  return (
    <div className="space-y-24 py-6">
      <section className="mx-auto max-w-3xl space-y-7 text-center">
        <BlurFade>
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-800 bg-indigo-950/70 px-3 py-1 text-xs font-semibold uppercase tracking-wider">
            <Sparkles className="size-3.5 text-indigo-300" aria-hidden />
            <AnimatedGradientText>Next-gen tech career audit engine</AnimatedGradientText>
          </span>
        </BlurFade>
        <BlurFade delay={80}>
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight text-white sm:text-6xl">
            Stop getting rejected by <AnimatedGradientText>dumb ATS scanners</AnimatedGradientText>
          </h1>
        </BlurFade>
        <BlurFade delay={160}>
          <p className="text-lg text-slate-400">
            Standard ATS tools fail senior engineers because they don't understand architecture equivalencies. TechParity
            AI shows what a keyword ATS sees next to what a recruiter would credit, and exactly which words to change.
          </p>
        </BlurFade>
        <BlurFade delay={240} className="flex flex-wrap justify-center gap-3 pt-2">
          <ShimmerButton onClick={() => navigate(user ? "/audits/new" : "/register")}>
            Start free tech audit
            <ArrowRight aria-hidden />
          </ShimmerButton>
          {!user && demo.enabled && (
            <Button variant="secondary" size="lg" className="rounded-xl" loading={demo.loading} onClick={demo.run}>
              Demo Admin
            </Button>
          )}
          <Link to="/srs" className={buttonVariants({ variant: "ghost", size: "lg", className: "rounded-xl" })}>
            View SRS specs
          </Link>
        </BlurFade>
      </section>

      <section aria-labelledby="features-heading" className="space-y-6">
        <h2 id="features-heading" className="sr-only">
          Features
        </h2>
        <div className="grid gap-5 md:grid-cols-3">
          {FEATURES.map((feature, index) => (
            <BlurFade key={feature.title} delay={index * 90}>
              <Card className="h-full space-y-3 bg-slate-900/60 p-6">
                <span className={`flex size-12 items-center justify-center rounded-lg ${feature.tint}`}>
                  <feature.icon className="size-6" aria-hidden />
                </span>
                <h3 className="text-lg font-bold text-white">{feature.title}</h3>
                <p className="text-sm text-slate-400">{feature.body}</p>
              </Card>
            </BlurFade>
          ))}
        </div>
      </section>

      <section aria-labelledby="engine-heading" className="grid items-center gap-10 lg:grid-cols-2">
        <BlurFade className="space-y-4">
          <h2 id="engine-heading" className="text-3xl font-bold tracking-tight text-white">
            "The ATS can't see it" is not "you don't have it"
          </h2>
          <p className="text-slate-400">
            A keyword ATS sees "ARM templates" and marks Terraform as missing. A recruiter knows they do the same job. The
            report shows both views, so you can tell a wording fix from a real gap, and name Terraform explicitly where it's true.
          </p>
          <p className="text-sm text-slate-500">
            Fully deterministic: the same resume and job description always give the same score. No LLM, no data sent to
            third parties.
          </p>
        </BlurFade>
        <BlurFade delay={120}>
          <Card className="overflow-hidden">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Examples of how the engine scores a requirement</caption>
              <thead className="bg-slate-950/60 text-xs uppercase tracking-wide text-slate-400">
                <tr>
                  <th scope="col" className="px-4 py-3">Job asks for</th>
                  <th scope="col" className="px-4 py-3">Resume says</th>
                  <th scope="col" className="px-4 py-3">Keyword ATS view</th>
                  <th scope="col" className="px-4 py-3">Recruiter view</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {EXAMPLES.map((row) => (
                  <tr key={row.jd}>
                    <td className="px-4 py-3 font-medium text-white">{row.jd}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-300">{row.resume}</td>
                    <td className="px-4 py-3 text-slate-300">{row.ats}</td>
                    <td className={`px-4 py-3 ${row.tone}`}>
                      <span className="inline-flex items-center gap-1.5">
                        <row.icon className="size-4" aria-hidden />
                        {row.verdict}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </BlurFade>
      </section>

      <section aria-labelledby="steps-heading" className="space-y-8">
        <h2 id="steps-heading" className="text-center text-3xl font-bold tracking-tight text-white">
          Three steps to a stronger match
        </h2>
        <ol className="grid gap-6 md:grid-cols-3">
          {STEPS.map(([title, body], index) => (
            <li key={title}>
              <BlurFade delay={index * 90} className="flex gap-4">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-indigo-600 font-bold text-white">
                  {index + 1}
                </span>
                <div>
                  <h3 className="font-semibold text-white">{title}</h3>
                  <p className="text-sm text-slate-400">{body}</p>
                </div>
              </BlurFade>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
