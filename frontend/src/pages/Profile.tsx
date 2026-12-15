import { CalendarClock, Crown, Phone, ShieldCheck, Sparkles, UserRound } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { Avatar } from "@/components/Avatar";
import { PageHeader } from "@/components/Layout";
import { MembershipPlans } from "@/components/MembershipPlans";
import { REQUEST_SENT_MESSAGE, companyProblem } from "@/components/EmployerRequest";
import { CountryCodeSelect } from "@/components/PhoneFields";
import { Button } from "@/components/ui/button";
import { pastelChip } from "@/components/ui/pastel";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, StatusChip } from "@/components/ui/primitives";
import { ACCESS_LABEL, ACCESS_TONE, daysLeft, phoneText } from "@/lib/account";
import { errorMessage, safeNext } from "@/lib/api";
import { homeFor, takeSignUpSide } from "@/lib/sides";
import type { ProfileInput, User } from "@/lib/types";
import { cn, formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

export interface ProfileForm {
  name: string;
  target_role: string;
  phone_country_code: string;
  phone: string;
}

export const profileForm = (user: User, defaultCode = ""): ProfileForm => ({
  name: user.name,
  target_role: user.target_role ?? "",
  phone_country_code: user.phone_country_code ?? defaultCode,
  phone: user.phone ?? "",
});

/** PUT /api/auth/me's body: blanks become null, and a country code is only kept with a number. Email isn't editable. */
export function profilePayload(form: ProfileForm): ProfileInput {
  return {
    name: form.name.trim(),
    target_role: form.target_role.trim() || null,
    phone_country_code: form.phone.trim() ? form.phone_country_code : null,
    phone: form.phone.trim() || null,
  };
}

/** Why the form can't be saved yet, or null. */
export function profileProblem(form: ProfileForm): string | null {
  if (form.name.trim().length < 2) return "Enter your full name";
  if (form.phone.trim() && !form.phone_country_code) return "Choose a country code for the contact number";
  return null;
}

function Fact({ icon, label, children }: { icon: ReactNode; label: string; children: ReactNode }) {
  return (
    <div className="flex items-start gap-3">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-subtle text-muted [&_svg]:size-4">{icon}</span>
      <div className="min-w-0">
        <p className="text-xs font-medium text-muted">{label}</p>
        <p className="text-sm font-medium text-fg">{children}</p>
      </div>
    </div>
  );
}

function PhoneField({ id, form, current, onChange }: { id: string; form: ProfileForm; current: string | null; onChange: (patch: Partial<ProfileForm>) => void }) {
  return (
    <div className="space-y-1.5 sm:col-span-2">
      <Label htmlFor={id}>
        Contact number <span className="font-normal text-muted">(optional)</span>
      </Label>
      <div className="flex gap-2">
        <CountryCodeSelect
          aria-label="Country code"
          className="w-36 shrink-0 sm:w-44"
          current={current}
          value={form.phone_country_code}
          onChange={(e) => onChange({ phone_country_code: e.target.value })}
        />
        <Input id={id} type="tel" inputMode="tel" autoComplete="tel-national" maxLength={20} placeholder="98765 43210" value={form.phone} onChange={(e) => onChange({ phone: e.target.value })} />
      </div>
    </div>
  );
}

/** The email comes from Google and identifies the account, so it is shown, not edited. */
function EmailField({ id, email }: { id: string; email: string }) {
  return (
    <div className="space-y-1.5 sm:col-span-2">
      <Label htmlFor={id}>Email</Label>
      <Input id={id} type="email" readOnly aria-describedby={`${id}-hint`} value={email} className="cursor-default bg-subtle text-muted hover:border-line-strong" />
      <p id={`${id}-hint`} className="text-xs text-muted">
        Managed by Google. It's the address you sign in with.
      </p>
    </div>
  );
}

export interface WelcomeCardProps {
  user: User;
  saving: boolean;
  /** `company` is set when the user picked "Hire people": an employer access request goes with the save. */
  onSave: (form: ProfileForm, company: string | null) => void;
  onSkip: () => void;
  /** The side picked on the sign-in page; the card starts there. */
  initialPurpose?: Purpose;
}

export type Purpose = "seeker" | "employer";

/** Find a job | Hire people, on the welcome card. */
function PurposeToggle({ value, onChange }: { value: Purpose; onChange: (p: Purpose) => void }) {
  const options: { id: Purpose; label: string }[] = [
    { id: "seeker", label: "Find a job" },
    { id: "employer", label: "Hire people" },
  ];
  return (
    <div className="space-y-1.5 sm:col-span-2">
      <p id="w-purpose" className="text-sm font-medium text-fg">
        How will you use Skora?
      </p>
      <div role="radiogroup" aria-labelledby="w-purpose" className="inline-flex gap-1 rounded-lg border border-line bg-subtle p-1 text-sm font-semibold">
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
    </div>
  );
}

/** First sign-in (/profile?welcome=1): the name comes from Google; ask for the target role and, optionally, a phone. */
export function WelcomeCard({ user, saving, onSave, onSkip, initialPurpose = "seeker" }: WelcomeCardProps) {
  const [form, setForm] = useState<ProfileForm>(() => profileForm(user, "+91"));
  const [purpose, setPurpose] = useState<Purpose>(initialPurpose);
  const [company, setCompany] = useState("");
  const set = (patch: Partial<ProfileForm>) => setForm((f) => ({ ...f, ...patch }));
  const firstName = user.name.trim().split(/\s+/)[0] || "there";
  const hiring = purpose === "employer";

  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSave(form, hiring ? company : null);
  };

  return (
    <Card className="mx-auto max-w-2xl">
      <CardHeader className="p-6 pb-5 sm:p-8 sm:pb-6">
        <div className="flex flex-col items-center gap-3 text-center">
          <Avatar user={user} size="lg" />
          <Badge tone="primary">
            <Sparkles className="size-3.5" aria-hidden />
            Free trial started
          </Badge>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-fg">Welcome, {firstName}</h1>
          <CardDescription className="max-w-md">
            {hiring
              ? "Your account is ready. Tell us the company you hire for and an administrator opens the employer pages."
              : "Your account is ready, with a free trial. Tell us the role you're aiming for and every audit is read against it."}
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent className="border-t border-line p-6 sm:p-8">
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
          <PurposeToggle value={purpose} onChange={setPurpose} />
          <div className="space-y-1.5">
            <Label htmlFor="w-name">Full name</Label>
            <Input id="w-name" required minLength={2} maxLength={120} autoComplete="name" value={form.name} onChange={(e) => set({ name: e.target.value })} />
          </div>
          {hiring ? (
            <div className="space-y-1.5">
              <Label htmlFor="w-company">Company you hire for</Label>
              <Input
                id="w-company"
                required
                minLength={2}
                maxLength={160}
                autoComplete="organization"
                placeholder="e.g. Contoso Pvt Ltd"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
              />
            </div>
          ) : (
            <div className="space-y-1.5">
              <Label htmlFor="w-role">Target role</Label>
              <Input
                id="w-role"
                maxLength={160}
                placeholder="e.g. Senior Platform Engineer"
                autoFocus
                value={form.target_role}
                onChange={(e) => set({ target_role: e.target.value })}
              />
            </div>
          )}
          {hiring && (
            <p className="text-sm text-muted sm:col-span-2">
              An administrator approves employer access, and the employer pages open once it's approved. Job seekers and
              employers use separate accounts, so this one becomes an employer account.
            </p>
          )}
          <PhoneField id="w-phone" form={form} current={user.phone_country_code} onChange={set} />
          <EmailField id="w-email" email={user.email} />
          <div className="flex flex-wrap items-center justify-end gap-3 sm:col-span-2">
            <Button variant="ghost" onClick={onSkip} disabled={saving}>
              Skip for now
            </Button>
            <Button type="submit" loading={saving}>
              {hiring ? "Request employer access" : "Save and continue"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

/** Where the welcome card goes next: the page the user was heading to before sign-in, else their side's home. */
export function welcomeNext(search: string, home: string): string {
  const next = new URLSearchParams(search).get("next");
  return next ? safeNext(next, home) : home;
}

function Welcome({ user }: { user: User }) {
  const updateMe = useAuth((s) => s.updateMe);
  const requestEmployerAccess = useAuth((s) => s.requestEmployerAccess);
  const mode = useMode((s) => s.mode);
  const navigate = useNavigate();
  const location = useLocation();
  const target = welcomeNext(location.search, homeFor(user, mode));
  const [saving, setSaving] = useState(false);
  const [initialPurpose] = useState<Purpose>(() => takeSignUpSide() ?? "seeker");

  const save = async (form: ProfileForm, company: string | null) => {
    const problem = profileProblem(form) ?? (company === null ? null : companyProblem(company));
    if (problem) {
      toast.error(problem);
      return;
    }
    setSaving(true);
    try {
      await updateMe(profilePayload(form));
      if (company === null) {
        toast.success("Profile saved");
        navigate(target, { replace: true });
        return;
      }
      await requestEmployerAccess(company.trim());
      toast.success(REQUEST_SENT_MESSAGE);
      // The Hiring dashboard shows the request's status until an administrator approves it.
      navigate("/hiring", { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
      setSaving(false);
    }
  };

  return (
    <div className="py-4">
      <WelcomeCard
        user={user}
        saving={saving}
        onSave={save}
        onSkip={() => navigate(target, { replace: true })}
        initialPurpose={initialPurpose}
      />
    </div>
  );
}

/** Any user's own profile: their details (editable) and their trial or membership. */
export default function Profile() {
  const { user, updateMe, refreshMe } = useAuth();
  const location = useLocation();
  // Only what the user changed, laid over the account: refreshing the account never wipes what they typed.
  const [edits, setEdits] = useState<Partial<ProfileForm>>({});
  const [saving, setSaving] = useState(false);
  const welcome = new URLSearchParams(location.search).get("welcome") === "1";

  useEffect(() => {
    void refreshMe();
  }, [refreshMe]);

  if (!user) return null;
  const form: ProfileForm = { ...profileForm(user), ...edits };
  const edit = (patch: Partial<ProfileForm>) => setEdits((e) => ({ ...e, ...patch }));
  if (welcome) return <Welcome user={user} />;
  const left = daysLeft(user);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const problem = profileProblem(form);
    if (problem) {
      toast.error(problem);
      return;
    }
    setSaving(true);
    try {
      await updateMe(profilePayload(form));
      setEdits({});
      toast.success("Profile saved");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="My profile" description="Your details, and your trial or membership." />

      <div className="grid gap-6 lg:grid-cols-[2fr_3fr]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2.5">
              <span className={cn("flex size-8 items-center justify-center rounded-full [&_svg]:size-4", pastelChip.butter)}>
                <Crown aria-hidden />
              </span>
              Subscription
            </CardTitle>
            <CardDescription>What your account can do right now.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <StatusChip tone={ACCESS_TONE[user.access]} className="px-3 py-1 text-sm">
                {ACCESS_LABEL[user.access]}
              </StatusChip>
              {user.access === "trial" && left !== null && (
                <span className="text-sm text-muted tabular-nums">{left <= 0 ? "Ends today" : `${left} ${left === 1 ? "day" : "days"} left`}</span>
              )}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <Fact icon={<ShieldCheck />} label="Account">
                {user.is_active ? "Active" : "Inactive"}
              </Fact>
              <Fact icon={<Crown />} label="Membership">
                {user.is_member ? "Member" : "Not a member"}
              </Fact>
              <Fact icon={<CalendarClock />} label={user.access === "expired" ? "Trial ended" : "Trial ends"}>
                {user.access === "admin" || user.access === "member" ? "No limit" : user.expiry_date ? formatDate(user.expiry_date) : "No end date"}
              </Fact>
              <Fact icon={<UserRound />} label="Member since">
                {formatDate(user.created_at)}
              </Fact>
            </div>
            <p className="rounded-lg border border-line bg-subtle p-3 text-sm text-body">
              {user.can_scan
                ? "You can run new scans, re-scans, uploads and triage."
                : "Your saved reports stay available. New scans, uploads and triage need a membership."}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-3">
              <Avatar user={user} size="md" />
              <div className="min-w-0 space-y-0.5">
                <CardTitle>Details</CardTitle>
                <CardDescription>Your name and contact details. Only an administrator can change your access.</CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 sm:grid-cols-2" onSubmit={save}>
              <div className="space-y-1.5">
                <Label htmlFor="p-name">Full name</Label>
                <Input id="p-name" required minLength={2} maxLength={120} value={form.name} onChange={(e) => edit({ name: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="p-role">Target role</Label>
                <Input id="p-role" maxLength={160} value={form.target_role} onChange={(e) => edit({ target_role: e.target.value })} />
              </div>
              <EmailField id="p-email" email={user.email} />
              <PhoneField id="p-phone" form={form} current={user.phone_country_code} onChange={edit} />
              <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2">
                <span className="text-sm text-muted">
                  {phoneText(user) && (
                    <span className="inline-flex items-center gap-1.5">
                      <Phone className="size-4" aria-hidden />
                      {phoneText(user)}
                    </span>
                  )}
                </span>
                <Button type="submit" loading={saving}>
                  Save details
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>

      {user.access !== "admin" && (
        <section id="membership" aria-labelledby="membership-heading" className="space-y-4">
          <h2 id="membership-heading" className="text-lg font-semibold text-fg">
            Membership
          </h2>
          <MembershipPlans compact />
        </section>
      )}
    </div>
  );
}
