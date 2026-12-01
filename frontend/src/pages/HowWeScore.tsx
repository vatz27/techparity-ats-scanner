import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { PageHeader } from "@/components/Layout";
import { Card } from "@/components/ui/primitives";

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-heading`} className="scroll-mt-24">
      <Card className="space-y-3 p-6">
        <h2 id={`${id}-heading`} className="text-xl font-bold text-white">
          {title}
        </h2>
        <div className="space-y-3 text-sm leading-relaxed text-slate-300">{children}</div>
      </Card>
    </section>
  );
}

const YEAR_RULES: [string, string][] = [
  ["Meets", "You have at least the required years, less a quarter of a year (0.25y). 4.8 years meets \"5+ years\"."],
  ["Exceeds", "You have at least 2 years more than required."],
  ["Short", "Anything less. We say by how much, rounded up to the half year (\"short by 0.5y\"). A short requirement earns partial credit; it is never an automatic reject."],
];

const TOC = [
  ["two-lenses", "Two lenses"],
  ["equivalents", "Equivalents"],
  ["truth-guard", "Truth Guard"],
  ["years", "Years of experience"],
  ["employers", "Talent Match fairness"],
  ["accuracy", "How accurate is it?"],
];

/** Public page: how a scan turns a resume and a job description into scores, in plain words. */
export default function HowWeScore() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="How we score"
        description="Plain answers to what the numbers mean, where they come from, and what they never use."
      />
      <nav aria-label="On this page" className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {TOC.map(([id, label]) => (
          <a key={id} href={`#${id}`} className="text-indigo-300 underline-offset-4 hover:underline">
            {label}
          </a>
        ))}
      </nav>

      <Section id="two-lenses" title="Two lenses, one resume">
        <p>
          The job description is split into requirements. Section headings decide whether each one is a must-have (it
          counts double) or a nice-to-have. Each requirement is then scored two ways:
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="text-white">Keyword ATS view</strong>: what an applicant tracking system checks. Exact
            keywords, job title, experience, education and a readable format.
          </li>
          <li>
            <strong className="text-white">Recruiter view</strong>: what a person reading it would credit. Weighted credit
            per requirement, equivalents included.
          </li>
        </ul>
        <p>
          Every match links to the resume line that earns it, so you can check each score yourself. The overall match
          blends the two and is capped when the resume is from a different field.
        </p>
      </Section>

      <Section id="equivalents" title="Equivalents, credited honestly">
        <p>
          OpenShift does the job of Kubernetes; ARM templates do the job of Terraform. A keyword ATS misses that, so the
          recruiter view credits an equivalent tool, but only when a source backs it: a link in our Tech KB, or the two
          tools sharing a specific O*NET tool category. A match by meaning alone never earns the equivalent label.
        </p>
        <p>"No Kubernetes experience" counts as missing, not as a mention.</p>
      </Section>

      <Section id="truth-guard" title="Truth Guard: we never add a skill you don't have">
        <p>
          Every suggestion is about wording a skill you have, never inventing one. For a gap we ask "Have you done this?"
          Only a Yes or Some, with what you did in your own words, becomes a new bullet. Truth Guard also flags a skill
          that only appears in the skills list, a keyword repeated too often, and lines copied from the job ad.
        </p>
      </Section>

      <Section id="years" title="Years of experience: total, relevant, required">
        <p>Years come from the dates of your roles, and three numbers are shown side by side:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="text-white">Total</strong>: all dated work. Internships are counted separately.
          </li>
          <li>
            <strong className="text-white">Relevant</strong>: the roles that match this job's field.
          </li>
          <li>
            <strong className="text-white">Required</strong>: what the job asks for.
          </li>
        </ul>
        <p>
          A requirement like "7+ years overall" is judged on relevant years. A requirement like "5+ years Java" is judged
          on years per skill: the roles where you used Java, and when you last used it. A skill that is only listed, with
          no role behind it, is shown as listed only. 9 years in total with 4.5 relevant to React meets "5+ years React"
          only partly.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">How a years requirement is judged</caption>
            <thead className="text-xs uppercase tracking-wide text-slate-400">
              <tr>
                <th scope="col" className="py-2 pr-4">Verdict</th>
                <th scope="col" className="py-2">Rule</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {YEAR_RULES.map(([verdict, rule]) => (
                <tr key={verdict}>
                  <td className="py-2 pr-4 font-semibold text-white">{verdict}</td>
                  <td className="py-2">{rule}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>Gaps between roles are shown neutrally and never lower a score.</p>
      </Section>

      <Section id="employers" title="Talent Match: fairness rules for employers">
        <ul className="list-disc space-y-1 pl-5">
          <li>No auto-reject. Every candidate stays visible, labelled Strong, Good, Stretch or Low.</li>
          <li>The score never uses name, gender, age, photo, location, graduation year or college.</li>
          <li>
            Blind mode is on by default in Talent Match, the candidate pool and Suggested profiles: candidates appear as
            "Candidate #id" until you shortlist or contact them, or turn it off.
          </li>
          <li>Employment gaps are shown neutrally and never penalised.</li>
          <li>
            Uploading needs a confirmation that the resumes were obtained lawfully for recruiting. Uploaded resumes are
            deleted after 180 days by default.
          </li>
          <li>
            No scraping and no profile fetching from other job sites. Suggested profiles only show TechParity resumes
            whose owners opted in to employers, and every outreach email is one you send yourself.
          </li>
        </ul>
        <p className="font-semibold text-white">Scores are advisory. A person makes every hiring decision.</p>
      </Section>

      <Section id="accuracy" title="How accurate is it?">
        <p>
          On our own eval set, the local engine agreed with the labels on 24 of 25 held-out checks (96%). That set is
          small (15 cases, 61 checks, synthetic people) and the labels were written by a developer, not reviewed by a
          recruiter yet. Treat it as a sanity check, not a guarantee.
        </p>
        <p>
          The default engine runs on our server, offline after its first download, and gives the same score for the same
          input. A server can instead be set to use the Claude engine, which sends the resume and job text to Anthropic's
          API; the home page says which engine this server runs.
        </p>
      </Section>

      <p className="text-center text-sm text-slate-400">
        <Link to="/" className="text-indigo-300 underline-offset-4 hover:underline">
          Back to the home page
        </Link>
      </p>
    </div>
  );
}
