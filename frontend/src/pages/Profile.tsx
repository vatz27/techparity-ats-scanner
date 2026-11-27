import { CalendarClock, Crown, Mail, Phone, ShieldCheck, UserRound } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { MembershipPlans } from "@/components/MembershipPlans";
import { CountryCodeSelect } from "@/components/PhoneFields";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui/primitives";
import { ACCESS_LABEL, ACCESS_TONE, daysLeft, phoneText } from "@/lib/account";
import { errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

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

/** Any user's own profile: their details (editable) and their trial or membership. */
export default function Profile() {
  const { user, updateMe, refreshMe } = useAuth();
  const location = useLocation();
  const [form, setForm] = useState({ name: "", target_role: "", phone_country_code: "", phone: "" });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    refreshMe().catch(() => undefined);
  }, [refreshMe]);

  useEffect(() => {
    if (user)
      setForm({
        name: user.name,
        target_role: user.target_role ?? "",
        phone_country_code: user.phone_country_code ?? "",
        phone: user.phone ?? "",
      });
  }, [user]);

  useEffect(() => {
    if (location.hash === "#membership") document.getElementById("membership")?.scrollIntoView({ behavior: "smooth" });
  }, [location.hash]);

  if (!user) return null;
  const left = daysLeft(user);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (form.phone && !form.phone_country_code) {
      toast.error("Choose a country code for the contact number");
      return;
    }
    setSaving(true);
    try {
      await updateMe({
        name: form.name,
        target_role: form.target_role || null,
        phone_country_code: form.phone ? form.phone_country_code : null,
        phone: form.phone || null,
      });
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
          <CardHeader>
            <CardTitle>Details</CardTitle>
            <CardDescription>Only an administrator can change your email or access.</CardDescription>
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
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="p-phone">
                  Contact number <span className="font-normal normal-case text-slate-500">(optional)</span>
                </Label>
                <div className="flex gap-2">
                  <CountryCodeSelect
                    aria-label="Country code"
                    className="w-44"
                    current={user.phone_country_code}
                    value={form.phone_country_code}
                    onChange={(e) => setForm({ ...form, phone_country_code: e.target.value })}
                  />
                  <Input id="p-phone" inputMode="tel" maxLength={20} placeholder="98765 43210" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2">
                <span className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-400">
                  <span className="inline-flex items-center gap-1.5">
                    <Mail className="size-4" aria-hidden />
                    {user.email}
                  </span>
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
