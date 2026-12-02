import { CreditCard, Settings2 } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { pastelChip } from "@/components/ui/pastel";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Skeleton } from "@/components/ui/primitives";
import { money } from "@/lib/account";
import { api, errorMessage } from "@/lib/api";
import type { AppSettings } from "@/lib/types";

/** Admin pages carry the rose accent of the sidebar's Admin group. */
const iconChip = `flex size-8 items-center justify-center rounded-full [&_svg]:size-4 ${pastelChip.rose}`;

/** Configuration (admin only). New settings get a field here and a default in backend/app/app_settings.py. */
export default function AdminSettings() {
  const [values, setValues] = useState<AppSettings | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getSettings().then(setValues).catch((error) => toast.error(errorMessage(error)));
  }, []);

  if (!values) return <Skeleton className="h-96 w-full" />;
  const set = (patch: Partial<AppSettings>) => setValues({ ...values, ...patch });

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    try {
      setValues(await api.saveSettings(values));
      toast.success("Settings saved");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={save} className="space-y-6">
      <PageHeader
        title="Settings"
        description="Application configuration. Changes apply to new accounts (first sign-in or invite) and the plans shown to users."
        actions={
          <Button type="submit" loading={saving}>
            Save settings
          </Button>
        }
      />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2.5">
              <span className={iconChip}>
                <Settings2 aria-hidden />
              </span>
              Accounts
            </CardTitle>
            <CardDescription>Defaults for new accounts (first sign-in or invite).</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="s-trial">Default expiry (free trial length, days)</Label>
              <Input id="s-trial" type="number" min={1} max={365} required value={values.trial_days} onChange={(e) => set({ trial_days: Number(e.target.value) })} />
              <p className="text-xs text-muted">
                A new account's expiry date is the day it is created (first sign-in or invite) + {values.trial_days} days. Existing accounts keep theirs;
                change one in User management.
              </p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2.5">
              <span className={iconChip}>
                <CreditCard aria-hidden />
              </span>
              Membership
            </CardTitle>
            <CardDescription>Prices shown on the plans. Online payment is not connected yet.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="s-currency">Currency</Label>
              <Input id="s-currency" required maxLength={3} pattern="[A-Za-z]{3}" value={values.membership_currency} onChange={(e) => set({ membership_currency: e.target.value.toUpperCase() })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="s-monthly">Monthly price</Label>
              <Input id="s-monthly" type="number" min={0} step="0.01" required value={values.membership_monthly_price} onChange={(e) => set({ membership_monthly_price: Number(e.target.value) })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="s-yearly">Yearly price</Label>
              <Input id="s-yearly" type="number" min={0} step="0.01" required value={values.membership_yearly_price} onChange={(e) => set({ membership_yearly_price: Number(e.target.value) })} />
            </div>
            <p className="text-xs text-muted sm:col-span-3">
              Shown as {money(values.membership_monthly_price || 0, values.membership_currency || "USD")} per month and{" "}
              {money(values.membership_yearly_price || 0, values.membership_currency || "USD")} per year.
            </p>
          </CardContent>
        </Card>
      </div>
    </form>
  );
}
