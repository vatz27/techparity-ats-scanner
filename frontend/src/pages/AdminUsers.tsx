import { LayoutDashboard, Pencil, Search, Trash2, UserPlus } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { CountryCodeSelect } from "@/components/PhoneFields";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Badge, Card, Input, Label, Skeleton } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { ACCESS_LABEL, ACCESS_TONE, dateInputValue, endOfDayIso, phoneText } from "@/lib/account";
import { errorMessage } from "@/lib/api";
import type { AdminUser } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

interface UserForm {
  name: string;
  email: string;
  password: string;
  target_role: string;
  phone_country_code: string;
  phone: string;
  is_active: boolean;
  is_admin: boolean;
  is_member: boolean;
  expiry: string;
}

/** A new account starts like a self-registration: active, not admin, not member, standard trial (blank expiry). */
const NEW_USER: UserForm = {
  name: "",
  email: "",
  password: "",
  target_role: "",
  phone_country_code: "+91",
  phone: "",
  is_active: true,
  is_admin: false,
  is_member: false,
  expiry: "",
};

const toForm = (u: AdminUser): UserForm => ({
  name: u.name,
  email: u.email,
  password: "",
  target_role: u.target_role ?? "",
  phone_country_code: u.phone_country_code ?? "",
  phone: u.phone ?? "",
  is_active: u.is_active,
  is_admin: u.is_admin,
  is_member: !!u.is_member,
  expiry: dateInputValue(u.expiry_date),
});

function Toggle({ id, label, hint, checked, disabled, onChange }: {
  id: string;
  label: string;
  hint: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (on: boolean) => void;
}) {
  return (
    <label htmlFor={id} className="flex cursor-pointer items-start gap-3 rounded-md border border-slate-800 p-3 has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-60">
      <input id={id} type="checkbox" className="mt-0.5 size-4 accent-indigo-500" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span>
        <span className="block text-sm font-semibold text-white">{label}</span>
        <span className="block text-xs text-slate-400">{hint}</span>
      </span>
    </label>
  );
}

function YesNo({ on, yesTone = "good" }: { on: boolean; yesTone?: "good" | "indigo" }) {
  return <Badge tone={on ? yesTone : "neutral"}>{on ? "Yes" : "No"}</Badge>;
}

/** Add a user (`user` is "new") or edit one. Access fields are the admin-only part. */
function UserDialog({ user, isMe, onClose }: { user: AdminUser | "new" | null; isMe: boolean; onClose: () => void }) {
  const { createUser, updateUser } = useAuth();
  const [form, setForm] = useState<UserForm | null>(null);
  const [saving, setSaving] = useState(false);
  const creating = user === "new";

  useEffect(() => setForm(user === null ? null : user === "new" ? NEW_USER : toForm(user)), [user]);
  if (!user || !form) return <Dialog open={false} onClose={onClose} title="" />;
  const set = (patch: Partial<UserForm>) => setForm({ ...form, ...patch });

  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    if (form.phone && !form.phone_country_code) {
      toast.error("Choose a country code for the contact number");
      return;
    }
    if (creating && form.password.length < 8) {
      toast.error("Set a password of at least 8 characters");
      return;
    }
    const profile = {
      name: form.name,
      email: form.email,
      target_role: form.target_role || null,
      phone_country_code: form.phone ? form.phone_country_code : null,
      phone: form.phone || null,
      is_active: form.is_active,
      is_admin: form.is_admin,
      is_member: form.is_member,
      ...(form.expiry ? { expiry_date: endOfDayIso(form.expiry) } : {}),
    };
    setSaving(true);
    try {
      const saved = creating
        ? await createUser({ ...profile, password: form.password })
        : await updateUser(user.id, profile);
      toast.success(creating ? `${saved.name} added. Share their email and password with them.` : `${saved.name} saved`);
      onClose();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title={creating ? "Add user" : `Edit ${user.name}`}
      description={
        creating
          ? "Creates the account now. Leave the expiry blank for the standard free trial."
          : `Joined ${formatDate(user.created_at)} · ${user.audit_count} ${user.audit_count === 1 ? "audit" : "audits"}`
      }
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={saving} onClick={() => save()}>
            {creating ? "Add user" : "Save changes"}
          </Button>
        </>
      }
    >
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={save}>
        <div className="space-y-1.5">
          <Label htmlFor="u-name">Name</Label>
          <Input id="u-name" required value={form.name} minLength={2} maxLength={120} onChange={(e) => set({ name: e.target.value })} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="u-email">Email</Label>
          <Input id="u-email" type="email" required value={form.email} onChange={(e) => set({ email: e.target.value })} />
        </div>
        {creating && (
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="u-password">Password</Label>
            <Input
              id="u-password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              maxLength={128}
              value={form.password}
              onChange={(e) => set({ password: e.target.value })}
            />
            <p className="text-xs text-slate-400">At least 8 characters. Give it to the user so they can sign in.</p>
          </div>
        )}
        <div className="space-y-1.5 sm:col-span-2">
          <Label htmlFor="u-role">Target role</Label>
          <Input id="u-role" value={form.target_role} maxLength={160} onChange={(e) => set({ target_role: e.target.value })} />
        </div>
        <div className="space-y-1.5 sm:col-span-2">
          <Label htmlFor="u-phone">Contact number</Label>
          <div className="flex gap-2">
            <CountryCodeSelect
              aria-label="Country code"
              className="w-44"
              current={creating ? null : user.phone_country_code}
              value={form.phone_country_code}
              onChange={(e) => set({ phone_country_code: e.target.value })}
            />
            <Input id="u-phone" inputMode="tel" maxLength={20} value={form.phone} onChange={(e) => set({ phone: e.target.value })} />
          </div>
        </div>
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 sm:col-span-2">Access (admin only)</p>
        <Toggle id="u-active" label="Is active" hint="Inactive accounts can't sign in." checked={form.is_active} disabled={isMe} onChange={(v) => set({ is_active: v })} />
        <Toggle id="u-admin" label="Is admin" hint="Full access to every account and audit." checked={form.is_admin} disabled={isMe} onChange={(v) => set({ is_admin: v })} />
        <Toggle id="u-member" label="Is member" hint="Paid membership: no trial limit." checked={form.is_member} onChange={(v) => set({ is_member: v })} />
        <div className="space-y-1.5 rounded-md border border-slate-800 p-3">
          <Label htmlFor="u-expiry">Expiry date</Label>
          <Input id="u-expiry" type="date" value={form.expiry} onChange={(e) => set({ expiry: e.target.value })} />
          <p className="text-xs text-slate-400">
            {creating ? "Blank: today + the default trial length (Settings)." : "End of the free trial (ignored for members and admins)."}
          </p>
        </div>
        <button type="submit" hidden />
      </form>
    </Dialog>
  );
}

/** User management: every account, with add, edit, delete (not admins) and each user's dashboard. Admin only. */
export default function AdminUsers() {
  const { user: me, users, loadUsers, deleteUser } = useAuth();
  const [loaded, setLoaded] = useState(false);
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<AdminUser | "new" | null>(null);
  const [deleting, setDeleting] = useState<AdminUser | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    loadUsers()
      .then(() => setLoaded(true))
      .catch((error) => toast.error(errorMessage(error)));
  }, [loadUsers]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? users.filter((u) => `${u.name} ${u.email} ${u.target_role ?? ""}`.toLowerCase().includes(q)) : users;
  }, [users, query]);

  const counts = useMemo(() => {
    const by = { admin: 0, member: 0, trial: 0, expired: 0 };
    for (const u of users) by[u.access] += 1;
    return by;
  }, [users]);

  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await deleteUser(deleting.id);
      toast.success(`${deleting.name} and their audits were deleted`);
      setDeleting(null);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="User management"
        description={
          loaded
            ? `${users.length} accounts · ${counts.admin} admin · ${counts.member} members · ${counts.trial} on trial · ${counts.expired} trial ended`
            : "Loading accounts…"
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden />
              <Input aria-label="Search users" placeholder="Search name or email" className="w-64 pl-9" value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            <Button onClick={() => setEditing("new")}>
              <UserPlus aria-hidden />
              Add user
            </Button>
          </div>
        }
      />
      <Card className="overflow-hidden">
        {!loaded ? (
          <div className="space-y-3 p-5">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-10" />
            ))}
          </div>
        ) : (
          <Table>
            <caption className="sr-only">All accounts</caption>
            <THead>
              <tr>
                <TH>User</TH>
                <TH>Contact</TH>
                <TH>Is active</TH>
                <TH>Is admin</TH>
                <TH>Is member</TH>
                <TH>Status</TH>
                <TH>Expiry</TH>
                <TH>Audits</TH>
                <TH>Joined</TH>
                <TH className="text-right">Actions</TH>
              </tr>
            </THead>
            <TBody>
              {shown.map((user) => {
                const isMe = user.id === me?.id;
                return (
                  <TR key={user.id}>
                    <TD>
                      <p className="font-medium text-white">
                        {user.name}
                        {isMe && <span className="ml-2 text-xs text-slate-500">(you)</span>}
                      </p>
                      <p className="font-mono text-xs text-slate-400">{user.email}</p>
                      {user.target_role && <p className="text-xs text-slate-500">{user.target_role}</p>}
                    </TD>
                    <TD className="whitespace-nowrap text-xs">{phoneText(user) ?? <span className="text-slate-600">—</span>}</TD>
                    <TD>
                      <Badge tone={user.is_active ? "good" : "poor"}>{user.is_active ? "Yes" : "No"}</Badge>
                    </TD>
                    <TD>
                      <YesNo on={user.is_admin} yesTone="indigo" />
                    </TD>
                    <TD>
                      <YesNo on={!!user.is_member} />
                    </TD>
                    <TD>
                      <Badge tone={ACCESS_TONE[user.access]}>{ACCESS_LABEL[user.access]}</Badge>
                    </TD>
                    <TD className="whitespace-nowrap">
                      {user.access === "admin" || user.access === "member" ? (
                        <span className="text-slate-500">No limit</span>
                      ) : user.expiry_date ? (
                        formatDate(user.expiry_date)
                      ) : (
                        "—"
                      )}
                    </TD>
                    <TD>{user.audit_count}</TD>
                    <TD className="whitespace-nowrap">{formatDate(user.created_at)}</TD>
                    <TD>
                      <div className="flex justify-end gap-1">
                        <Link to={`/admin/users/${user.id}`} className={buttonVariants({ variant: "ghost", size: "sm" })} title="View dashboard">
                          <LayoutDashboard aria-hidden />
                          <span className="sr-only">View dashboard of {user.name}</span>
                        </Link>
                        <Button variant="ghost" size="sm" title="Edit" onClick={() => setEditing(user)}>
                          <Pencil aria-hidden />
                          <span className="sr-only">Edit {user.name}</span>
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={user.is_admin}
                          title={user.is_admin ? "Admin accounts can't be deleted" : "Delete"}
                          onClick={() => setDeleting(user)}
                        >
                          <Trash2 aria-hidden className={user.is_admin ? "" : "text-rose-400"} />
                          <span className="sr-only">Delete {user.name}</span>
                        </Button>
                      </div>
                    </TD>
                  </TR>
                );
              })}
              {shown.length === 0 && (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-sm text-slate-500">
                    No account matches “{query}”.
                  </td>
                </tr>
              )}
            </TBody>
          </Table>
        )}
      </Card>

      <UserDialog user={editing} isMe={editing !== "new" && editing?.id === me?.id} onClose={() => setEditing(null)} />
      <Dialog
        open={!!deleting}
        onClose={() => setDeleting(null)}
        title={`Delete ${deleting?.name ?? ""}?`}
        description={`The account ${deleting?.email ?? ""} and its ${deleting?.audit_count ?? 0} audits will be removed. This can't be undone.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleting(null)}>
              Cancel
            </Button>
            <Button variant="destructive" loading={busy} onClick={remove}>
              Delete user
            </Button>
          </>
        }
      />
    </div>
  );
}
