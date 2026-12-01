import { CalendarClock, Crown, Phone, ShieldCheck, Sparkles, UserRound } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { Avatar } from "@/components/Avatar";
import { PageHeader } from "@/components/Layout";
import { MembershipPlans } from "@/components/MembershipPlans";
import { CountryCodeSelect } from "@/components/PhoneFields";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui/primitives";
import { ACCESS_LABEL, ACCESS_TONE, daysLeft, phoneText } from "@/lib/account";
import { errorMessage, safeNext } from "@/lib/api";
import { homeFor } from "@/lib/sides";
import type { ProfileInput, User } from "@/lib/types";
import { formatDate } from "@/lib/utils";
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
      <span className="mt-0.5 text-slate-400 [&_svg]:size-4">{icon}</span>
      <div>
        <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
        <p className="text-sm text-slate-100">{children}</p>
      </div>
    </div>
  );
}

function PhoneField({ id, form, current, onChange }: { id: string; form: ProfileForm; current: string | null; onChange: (patch: Partial<ProfileForm>) => void }) {
  return (
    <div className="space-y-1.5 sm:col-span-2">
      <Label htmlFor={id}>
        Contact number <span className="font-normal normal-case text-slate-500">(optional)</span>
      </Label>
      <div className="flex gap-2">
        <CountryCodeSelect
          aria-label="Country code"
          className="w-44"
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
      <Input id={id} type="email" readOnly aria-describedby={`${id}-hint`} value={email} className="cursor-default text-slate-400" />
      <p id={`${id}-hint`} className="text-xs text-slate-500">
        Managed by Google. It's the address you sign in with.
      </p>
    </div>
  );
}

export interface WelcomeCardProps {
  user: User;
  saving: boolean;
  onSave: (form: ProfileForm) => void;
  onSkip: () => void;
}

/** First sign-in (/profile?welcome=1): the name comes from Google; ask for the target role and, optionally, a phone. */
export function WelcomeCard({ user, saving, onSave, onSkip }: WelcomeCardProps) {
  const [form, setForm] = useState<ProfileForm>(() => profileForm(user, "+91"));
  const set = (patch: Partial<ProfileForm>) => setForm((f) => ({ ...f, ...patch }));
  const firstName = user.name.trim().split(/\s+/)[0] || "there";

  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSave(form);
  };

  return (
    <Card className="mx-auto max-w-2xl bg-slate-900/70">
      <CardHeader className="items-center gap-3 text-center">
        <Avatar user={user} size="lg" />
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <Sparkles className="size-5 text-indigo-300" aria-hidden />
          Welcome, {firstName}
        </h1>
        <CardDescription>
          Your account is ready, with a free trial. Tell us the role you're aiming for and every audit is read against it.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={submit}>
          <div className="space-y-1.5">
            <Label htmlFor="w-name">Full name</Label>
            <Input id="w-name" required minLength={2} maxLength={120} autoComplete="name" value={form.name} onChange={(e) => set({ name: e.target.value })} />
          </div>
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
          <PhoneField id="w-phone" form={form} current={user.phone_country_code} onChange={set} />
          <EmailField id="w-email" email={user.email} />
          <div className="flex flex-wrap items-center justify-end gap-3 sm:col-span-2">
            <Button variant="ghost" onClick={onSkip} disabled={saving}>
              Skip for now
            </Button>
            <Button type="submit" loading={saving}>
              Save and continue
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
  const mode = useMode((s) => s.mode);
  const navigate = useNavigate();
  const location = useLocation();
  const target = welcomeNext(location.search, homeFor(user, mode));
  const [saving, setSaving] = useState(false);

  const save = async (form: ProfileForm) => {
    const problem = profileProblem(form);
    if (problem) {
      toast.error(problem);
      return;
    }
    setSaving(true);
    try {
      await updateMe(profilePayload(form));
      toast.success("Profile saved");
      navigate(target, { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
      setSaving(false);
    }
  };

  return (
    <div className="py-4">
      <WelcomeCard user={user} saving={saving} onSave={save} onSkip={() => navigate(target, { replace: true })} />
    </div>
  );
}

/** Any user's own profile: their details (editable) and their trial or membership. */
export default function Profile() {
  const { user, updateMe, refreshMe } = useAuth();
  const location = useLocation();
  const [form, setForm] = useState<ProfileForm>({ name: "", target_role: "", phone_country_code: "", phone: "" });
  const [saving, setSaving] = useState(false);
  const welcome = new URLSearchParams(location.search).get("welcome") === "1";

  useEffect(() => {
    void refreshMe();
  }, [refreshMe]);

  useEffect(() => {
    if (user) setForm(profileForm(user));
  }, [user]);

  if (!user) return null;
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
            <CardTitle className="flex items-center gap-2">
              <Crown className="size-4 text-amber-300" aria-hidden />
              Subscription
            </CardTitle>
            <CardDescription>What your account can do right now.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-3">
              <Badge tone={ACCESS_TONE[user.access]} className="px-3 py-1 text-sm">
                {ACCESS_LABEL[user.access]}
              </Badge>
              {user.access === "trial" && left !== null && (
                <span className="text-sm text-slate-300">{left <= 0 ? "Ends today" : `${left} ${left === 1 ? "day" : "days"} left`}</span>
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
            <p className="rounded-md border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300">
              {user.can_scan
                ? "You can run new scans, re-scans, uploads and triage."
                : "Your saved reports stay available. New scans, uploads and triage need a membership."}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center gap-3">
            <Avatar user={user} size="md" />
            <div className="min-w-0 space-y-0.5">
              <CardTitle>Details</CardTitle>
              <CardDescription>Your name and contact details. Only an administrator can change your access.</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 sm:grid-cols-2" onSubmit={save}>
              <div className="space-y-1.5">
                <Label htmlFor="p-name">Full name</Label>
                <Input id="p-name" required minLength={2} maxLength={120} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="p-role">Target role</Label>
                <Input id="p-role" maxLength={160} value={form.target_role} onChange={(e) => setForm({ ...form, target_role: e.target.value })} />
              </div>
              <EmailField id="p-email" email={user.email} />
              <PhoneField id="p-phone" form={form} current={user.phone_country_code} onChange={(patch) => setForm({ ...form, ...patch })} />
              <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2">
                <span className="text-sm text-slate-400">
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
          <h2 id="membership-heading" className="text-xl font-bold text-white">
            Membership
          </h2>
          <MembershipPlans compact />
        </section>
      )}
    </div>
  );
}
