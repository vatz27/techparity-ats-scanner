import { Briefcase, Check, Copy, Crown, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { money } from "@/lib/account";
import { api } from "@/lib/api";
import { userSides } from "@/lib/sides";
import type { Plans, User } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

const INCLUDED = [
  "Unlimited audits and re-scans (within the daily fair-use limit)",
  "Skill Check-in, Parity Bridge and Auto-Merge",
  "Apply-or-Skip Triage for up to 20 jobs at a time",
  "Resume health checks on PDF and DOCX uploads",
  "Report and resume export (PDF, Word, text)",
];

const EMPLOYER_INCLUDED = [
  "Talent Match: rank the resumes you received against one job description",
  "JD quality fixes: vague, inflated or biased requirements flagged before you rank",
  "CSV export of the ranked shortlist",
  "Blind mode on by default: names and emails hidden until you shortlist or contact someone",
  "Uploaded resumes deleted automatically after 180 days",
];

type Audience = "seeker" | "employer";

/** Which plans show first: the ?plans= the link asked for, else the account's side (employer-only: employer). */
export function defaultAudience(search: string, user: Pick<User, "is_admin" | "is_job_seeker" | "is_recruiter"> | null): Audience {
  const asked = new URLSearchParams(search).get("plans");
  if (asked === "employer" || asked === "seeker") return asked;
  return userSides(user).join() === "employer" ? "employer" : "seeker";
}

/** The administrator's email, selectable and with a copy button, so "contact the administrator" leads somewhere. */
export function AdminContact({ email }: { email: string | null | undefined }) {
  if (!email) return <>the administrator</>;
  const copy = () => {
    navigator.clipboard
      ?.writeText(email)
      .then(() => toast.success("Email address copied"))
      .catch(() => toast.error("Couldn't copy. Select the address and copy it instead."));
  };
  return (
    <>
      the administrator at <span className="select-all font-mono font-semibold">{email}</span>{" "}
      <button type="button" onClick={copy} className="inline-flex items-center gap-1 align-middle underline underline-offset-2" aria-label={`Copy ${email}`}>
        <Copy className="size-3.5" aria-hidden />
        Copy
      </button>
    </>
  );
}

/** Job seekers | Employers toggle above the plans. */
function AudienceToggle({ value, onChange }: { value: Audience; onChange: (a: Audience) => void }) {
  const options: { id: Audience; label: string }[] = [
    { id: "seeker", label: "Job seekers" },
    { id: "employer", label: "Employers" },
  ];
  return (
    <div role="radiogroup" aria-label="Plans for" className="inline-flex rounded-lg border border-slate-700 bg-slate-900 p-0.5 text-sm font-semibold">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          role="radio"
          aria-checked={value === o.id}
          onClick={() => onChange(o.id)}
          className={cn(
            "rounded-md px-3 py-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            value === o.id
              ? o.id === "employer"
                ? "bg-cyan-600 text-white"
                : "bg-indigo-600 text-white"
              : "text-slate-300 hover:bg-slate-800 hover:text-white",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Talent Match for employers. There is no payment flow: an administrator turns on employer access. */
function EmployerPlan({ contact }: { contact: string | null | undefined }) {
  const user = useAuth((s) => s.user);
  const [asked, setAsked] = useState(false);
  const hasAccess = !!user && (!!user.is_recruiter || user.is_admin);
  return (
    <div className="space-y-4">
      <Card className="space-y-4 border-cyan-800 p-6">
        <p className="flex items-center gap-2 text-sm font-semibold text-slate-300">
          <Briefcase className="size-4 text-cyan-300" aria-hidden />
          Employer plan
        </p>
        <p className="text-2xl font-bold text-white">Talent Match</p>
        <ul className="grid gap-1.5 text-sm text-slate-300 sm:grid-cols-2">
          {EMPLOYER_INCLUDED.map((item) => (
            <li key={item} className="flex items-start gap-2">
              <Check className="mt-0.5 size-4 shrink-0 text-cyan-400" aria-hidden />
              {item}
            </li>
          ))}
        </ul>
        <p className="text-xs text-slate-400">Scores are advisory. A person makes every hiring decision.</p>
        <Button variant="secondary" disabled={hasAccess} onClick={() => setAsked(true)}>
          {hasAccess ? "Employer access is on" : "Contact admin to enable"}
        </Button>
      </Card>
      {asked && (
        <p role="status" className="rounded-md border border-cyan-800/70 bg-cyan-950/30 p-3 text-sm text-cyan-100">
          Employer access is turned on by the administrator. Ask <AdminContact email={contact} /> to mark your account
          as a recruiter; the Hiring dashboard and Talent Match appear under "For employers" as soon as they do.
        </p>
      )}
    </div>
  );
}

/** Membership plans. Choosing one is shown, but online payment is not connected yet: an admin activates members. */
export function MembershipPlans({ compact = false }: { compact?: boolean }) {
  const user = useAuth((s) => s.user);
  const { search } = useLocation();
  const [plans, setPlans] = useState<Plans | null>(null);
  const [chosen, setChosen] = useState<"monthly" | "yearly" | null>(null);
  const [audience, setAudience] = useState<Audience>(() => defaultAudience(search, user));

  // The session can arrive after the first render, and a link can ask for the other plans.
  useEffect(() => setAudience(defaultAudience(search, user)), [search, user]);

  useEffect(() => {
    api.plans().then(setPlans).catch(() => setPlans(null));
  }, []);

  const toggle = (
    <div className="flex justify-center">
      <AudienceToggle value={audience} onChange={setAudience} />
    </div>
  );
  if (audience === "employer")
    return (
      <div className="space-y-4">
        {toggle}
        <EmployerPlan contact={plans?.admin_contact} />
      </div>
    );
  if (!plans)
    return (
      <div className="space-y-4">
        {toggle}
        <Skeleton className="h-64 w-full" />
      </div>
    );
  const saving = plans.monthly_price > 0 ? Math.round(100 - (100 * plans.yearly_price) / (12 * plans.monthly_price)) : 0;
  // Billing notes only once online payment exists; until then an administrator turns membership on.
  const billing = plans.payments_enabled;
  const options = [
    { id: "monthly" as const, name: "Monthly", price: plans.monthly_price, per: "per month", note: billing ? "Cancel any time" : null },
    {
      id: "yearly" as const,
      name: "Yearly",
      price: plans.yearly_price,
      per: "per year",
      note: saving > 0 ? `Save ${saving}% against monthly` : billing ? "Billed once a year" : null,
      best: true,
    },
  ];
  const isMember = user?.access === "member" || user?.access === "admin";

  return (
    <div className="space-y-4">
      {toggle}
      <div className={cn("grid gap-4", compact ? "sm:grid-cols-2" : "md:grid-cols-3")}>
        {!compact && (
          <Card className="space-y-3 p-6">
            <p className="flex items-center gap-2 text-sm font-semibold text-slate-300">
              <Sparkles className="size-4 text-cyan-300" aria-hidden />
              Free trial
            </p>
            <p className="text-3xl font-bold text-white">{money(0, plans.currency)}</p>
            <p className="text-sm text-slate-400">
              {plans.trial_days} days of full access for every new account. After that you keep reading your saved reports.
            </p>
          </Card>
        )}
        {options.map((plan) => (
          <Card
            key={plan.id}
            className={cn(
              "relative space-y-3 p-6 transition-colors",
              chosen === plan.id ? "border-indigo-500 bg-indigo-950/30" : plan.best && "border-indigo-800",
            )}
          >
            {plan.best && (
              <Badge tone="indigo" className="absolute right-4 top-4">
                Best value
              </Badge>
            )}
            <p className="flex items-center gap-2 text-sm font-semibold text-slate-300">
              <Crown className="size-4 text-amber-300" aria-hidden />
              {plan.name} membership
            </p>
            <p className="text-3xl font-bold text-white">
              {money(plan.price, plans.currency)}
              <span className="ml-1 text-sm font-normal text-slate-400">{plan.per}</span>
            </p>
            {plan.note && <p className="text-sm text-emerald-300">{plan.note}</p>}
            <Button
              className="w-full"
              variant={chosen === plan.id ? "default" : "secondary"}
              disabled={isMember}
              onClick={() => setChosen(plan.id)}
            >
              {isMember ? "You have full access" : chosen === plan.id ? "Selected" : `Choose ${plan.name.toLowerCase()}`}
            </Button>
          </Card>
        ))}
      </div>
      <ul className="grid gap-1.5 text-sm text-slate-300 sm:grid-cols-2">
        {INCLUDED.map((item) => (
          <li key={item} className="flex items-start gap-2">
            <Check className="mt-0.5 size-4 shrink-0 text-emerald-400" aria-hidden />
            {item}
          </li>
        ))}
      </ul>
      {chosen && (
        <p role="status" className="rounded-md border border-amber-800/70 bg-amber-950/30 p-3 text-sm text-amber-100">
          Online payment is coming soon. Until then, contact <AdminContact email={plans.admin_contact} /> to activate
          your {chosen} membership; it turns on as soon as they mark your account as a member.
        </p>
      )}
    </div>
  );
}
