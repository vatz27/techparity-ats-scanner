import { Briefcase, Check, Copy, Crown, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";

import { EmployerRequestForm, EmployerRequestPending } from "@/components/EmployerRequest";
import { Button, focusRing } from "@/components/ui/button";
import { pastelChip } from "@/components/ui/pastel";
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
      <button
        type="button"
        onClick={copy}
        className={`inline-flex items-center gap-1 rounded-sm align-middle font-medium underline underline-offset-2 ${focusRing}`}
        aria-label={`Copy ${email}`}
      >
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
    <div role="radiogroup" aria-label="Plans for" className="inline-flex gap-1 rounded-lg border border-line bg-subtle p-1 text-sm font-semibold">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          role="radio"
          aria-checked={value === o.id}
          onClick={() => onChange(o.id)}
          className={cn(
            "rounded-md px-3 py-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
            value === o.id ? "bg-surface text-fg shadow-card" : "text-muted hover:text-fg",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Talent Match for employers. There is no payment flow: a signed-in user requests employer access and an
 * administrator approves it. */
function EmployerPlan({ contact }: { contact: string | null | undefined }) {
  const user = useAuth((s) => s.user);
  const [asked, setAsked] = useState(false);
  const hasAccess = !!user && (!!user.is_recruiter || user.is_admin);
  return (
    <div className="space-y-4">
      <Card className="space-y-4 p-6">
        <p className="flex items-center gap-2.5 text-sm font-semibold text-body">
          <span className={cn("flex size-8 items-center justify-center rounded-full [&_svg]:size-4", pastelChip.mint)}>
            <Briefcase aria-hidden />
          </span>
          Employer plan
        </p>
        <p className="text-2xl font-semibold tracking-tight text-fg">Talent Match</p>
        <ul className="grid gap-2 text-sm text-body sm:grid-cols-2">
          {EMPLOYER_INCLUDED.map((item) => (
            <li key={item} className="flex items-start gap-2">
              <Check className="mt-0.5 size-4 shrink-0 text-success-fg" aria-hidden />
              {item}
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted">Scores are advisory. A person makes every hiring decision.</p>
        {hasAccess ? (
          <Button variant="secondary" disabled>
            Employer access is on
          </Button>
        ) : user?.employer_request_pending ? (
          <EmployerRequestPending user={user} />
        ) : user ? (
          <EmployerRequestForm />
        ) : (
          <Button variant="secondary" onClick={() => setAsked(true)}>
            Contact admin to enable
          </Button>
        )}
      </Card>
      {asked && (
        <p role="status" className="rounded-lg border border-info/25 bg-info-soft p-3 text-sm text-info-fg">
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
            <p className="flex items-center gap-2.5 text-sm font-semibold text-body">
              <span className={cn("flex size-8 items-center justify-center rounded-full [&_svg]:size-4", pastelChip.sky)}>
                <Sparkles aria-hidden />
              </span>
              Free trial
            </p>
            <p className="text-3xl font-semibold tracking-tight text-fg tabular-nums">{money(0, plans.currency)}</p>
            <p className="text-sm text-muted">
              {plans.trial_days} days of full access for every new account. After that you keep reading your saved reports.
            </p>
          </Card>
        )}
        {options.map((plan) => (
          <Card
            key={plan.id}
            className={cn(
              "space-y-3 p-6 transition-colors",
              chosen === plan.id ? "border-primary ring-1 ring-primary" : plan.best && "border-primary/40",
            )}
          >
            <p className="flex items-center gap-2.5 text-sm font-semibold text-body">
              <span className={cn("flex size-8 items-center justify-center rounded-full [&_svg]:size-4", pastelChip.butter)}>
                <Crown aria-hidden />
              </span>
              {plan.name} membership
              {plan.best && (
                <Badge tone="primary" className="ml-auto">
                  Best value
                </Badge>
              )}
            </p>
            <p className="text-3xl font-semibold tracking-tight text-fg tabular-nums">
              {money(plan.price, plans.currency)}
              <span className="ml-1 text-sm font-normal text-muted">{plan.per}</span>
            </p>
            {plan.note && <p className="text-sm font-medium text-success-fg">{plan.note}</p>}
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
      <ul className="grid gap-2 text-sm text-body sm:grid-cols-2">
        {INCLUDED.map((item) => (
          <li key={item} className="flex items-start gap-2">
            <Check className="mt-0.5 size-4 shrink-0 text-success-fg" aria-hidden />
            {item}
          </li>
        ))}
      </ul>
      {chosen && (
        <p role="status" className="rounded-lg border border-warning/30 bg-warning-soft p-3 text-sm text-warning-fg">
          Online payment is coming soon. Until then, contact <AdminContact email={plans.admin_contact} /> to activate
          your {chosen} membership; it turns on as soon as they mark your account as a member.
        </p>
      )}
    </div>
  );
}
