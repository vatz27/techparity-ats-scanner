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
import { ApiError, errorMessage } from "@/lib/api";
import type { AdminUser, AdminUserCreate, AdminUserInput } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

export interface UserForm {
  name: string;
  email: string;
  target_role: string;
  phone_country_code: string;
  phone: string;
  is_active: boolean;
  is_admin: boolean;
  is_member: boolean;
  expiry: string;
}

/** A new account starts like a first Google sign-in: active, not admin, not member, standard trial (blank expiry). */
export const NEW_USER: UserForm = {
  name: "",
  email: "",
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
  target_role: u.target_role ?? "",
  phone_country_code: u.phone_country_code ?? "",
  phone: u.phone ?? "",
  is_active: u.is_active,
  is_admin: u.is_admin,
  is_member: !!u.is_member,
  expiry: dateInputValue(u.expiry_date),
});

const contact = (form: UserForm) => ({
  target_role: form.target_role.trim() || null,
  phone_country_code: form.phone.trim() ? form.phone_country_code : null,
  phone: form.phone.trim() || null,
});

const access = (form: UserForm) => ({ is_active: form.is_active, is_admin: form.is_admin, is_member: form.is_member });

/** POST /api/admin/users: an invitation by email. A blank name is left for Google to fill on their first sign-in, and a
 * blank expiry gives the standard trial. */
export function invitePayload(form: UserForm): AdminUserCreate {
  const name = form.name.trim();
  return {
    email: form.email.trim(),
    ...(name ? { name } : {}),
    ...contact(form),
    ...access(form),
    ...(form.expiry ? { expiry_date: endOfDayIso(form.expiry) } : {}),
  };
}

/** PATCH /api/admin/users/{id}. The email is sent only when it changed (the API refuses to change a Google-linked
 * account's email), and the expiry only when it changed, so editing another field never moves it; a cleared date sends
 * null: no end date. */
export function editPayload(form: UserForm, user: AdminUser): AdminUserInput {
  const email = form.email.trim();
  return {
    name: form.name.trim(),
    ...(email !== user.email && { email }),
    ...contact(form),
    ...access(form),
    ...(form.expiry !== dateInputValue(user.expiry_date) && { expiry_date: form.expiry ? endOfDayIso(form.expiry) : null }),
  };
}

/** Why the dialog can't be saved yet, or null. */
export function userFormProblem(form: UserForm, creating: boolean): string | null {
  if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) return creating ? "Enter the email they sign in to Google with" : "Enter a valid email address";
  if (!creating && form.name.trim().length < 2) return "Enter their name";
  if (form.phone.trim() && !form.phone_country_code) return "Choose a country code for the contact number";
  return null;
}

export const GOOGLE_EMAIL_LOCKED = "This account signs in with Google, so its email can't be changed here.";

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

/** Invite a user by email (`user` is "new") or edit one. Access fields are the admin-only part. */
function UserDialog({ user, isMe, onClose }: { user: AdminUser | "new" | null; isMe: boolean; onClose: () => void }) {
  const { createUser, updateUser } = useAuth();
  const [form, setForm] = useState<UserForm | null>(null);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const creating = user === "new";

  useEffect(() => {
    setForm(user === null ? null : user === "new" ? NEW_USER : toForm(user));
    setEmailError(null);
  }, [user]);
  if (!user || !form) return <Dialog open={false} onClose={onClose} title="" />;
  const set = (patch: Partial<UserForm>) => setForm({ ...form, ...patch });

  const save = async (event?: FormEvent) => {
    event?.preventDefault();
    const problem = userFormProblem(form, creating);
    if (problem) {
      toast.error(problem);
      return;
    }
    setEmailError(null);
    setSaving(true);
    try {
      if (creating) {
        const invited = await createUser(invitePayload(form));
        toast.success(`Invited ${invited.email}. They sign in with Google using this email.`);
      } else {
        const saved = await updateUser(user.id, editPayload(form, user));
        toast.success(`${saved.name} saved`);
      }
      onClose();
    } catch (error) {
      // 409 on an edit that changed the email: the account is linked to Google, and that email is its identity.
      if (!creating && error instanceof ApiError && error.status === 409 && form.email.trim() !== user.email) {
        setEmailError(GOOGLE_EMAIL_LOCKED);
        toast.error(GOOGLE_EMAIL_LOCKED);
      } else {
        toast.error(errorMessage(error));
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title={creating ? "Invite by email" : `Edit ${user.name}`}
      description={
        creating
          ? "Adds the account now. They sign in with Google using this email; leave the expiry blank for the standard free trial."
          : `Joined ${formatDate(user.created_at)} · ${user.audit_count} ${user.audit_count === 1 ? "audit" : "audits"}`
      }
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={saving} onClick={() => save()}>
            {creating ? "Invite user" : "Save changes"}
          </Button>
        </>
      }
    >
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={save}>
        <div className="space-y-1.5">
          <Label htmlFor="u-email">Email</Label>
          <Input
            id="u-email"
            type="email"
            required
            autoComplete="off"
            value={form.email}
            aria-invalid={!!emailError}
            aria-describedby={emailError ? "u-email-error" : undefined}
            onChange={(e) => {
              set({ email: e.target.value });
              setEmailError(null);
            }}
          />
          {emailError && (
            <p id="u-email-error" role="alert" className="text-xs text-rose-400">
              {emailError}
            </p>
          )}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="u-name">
            Name {creating && <span className="font-normal normal-case text-slate-500">(optional)</span>}
          </Label>
          <Input
            id="u-name"
            required={!creating}
            value={form.name}
            minLength={2}
            maxLength={120}
            placeholder={creating ? "Filled from Google if blank" : undefined}
            onChange={(e) => set({ name: e.target.value })}
          />
        </div>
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
            ? `${users.length} ${users.length === 1 ? "account" : "accounts"} · ${counts.admin} admin · ${counts.member} ${counts.member === 1 ? "member" : "members"} · ${counts.trial} on trial · ${counts.expired} trial ended`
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
              Invite by email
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
        description={`The account ${deleting?.email ?? ""} and its ${deleting?.audit_count ?? 0} ${deleting?.audit_count === 1 ? "audit" : "audits"} will be removed. This can't be undone.`}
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
