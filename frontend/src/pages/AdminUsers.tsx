import { AlertTriangle, Eye, Pencil, Trash2, UserPlus } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { CountryCodeSelect } from "@/components/PhoneFields";
import { Button, focusRing } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { IconAction } from "@/components/ui/icon-action";
import { FilterBar, Pagination } from "@/components/ui/page";
import { Badge, Card, CardDescription, CardHeader, CardTitle, Checkbox, Input, Label, SearchInput, Select, StatusChip } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { ACCESS_LABEL, ACCESS_TONE, dateInputValue, endOfDayIso, phoneText } from "@/lib/account";
import { ApiError, errorMessage } from "@/lib/api";
import { SIDE_LABEL, SIDES_REQUIRED_MESSAGE, sidesError, userSides } from "@/lib/sides";
import type { AdminUser, AdminUserCreate, AdminUserInput } from "@/lib/types";
import { cn, formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

interface UserForm {
  name: string;
  email: string;
  target_role: string;
  phone_country_code: string;
  phone: string;
  is_active: boolean;
  is_admin: boolean;
  is_member: boolean;
  is_recruiter: boolean;
  is_job_seeker: boolean;
  expiry: string;
}

/** A new account starts like a first Google sign-in: active, job seeker, standard trial (blank expiry). */
export const NEW_USER: UserForm = {
  name: "",
  email: "",
  target_role: "",
  phone_country_code: "+91",
  phone: "",
  is_active: true,
  is_admin: false,
  is_member: false,
  is_recruiter: false,
  is_job_seeker: true,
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
  is_recruiter: !!u.is_recruiter,
  is_job_seeker: u.is_job_seeker !== false,
  expiry: dateInputValue(u.expiry_date),
});

const contact = (form: UserForm) => ({
  target_role: form.target_role.trim() || null,
  phone_country_code: form.phone.trim() ? form.phone_country_code : null,
  phone: form.phone.trim() || null,
});

// Admins always have both sides.
const access = (form: UserForm) => ({
  is_active: form.is_active,
  is_admin: form.is_admin,
  is_member: form.is_member,
  is_recruiter: form.is_admin || form.is_recruiter,
  is_job_seeker: form.is_admin || form.is_job_seeker,
});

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
  if (sidesError(form)) return SIDES_REQUIRED_MESSAGE;
  if (form.phone.trim() && !form.phone_country_code) return "Choose a country code for the contact number";
  return null;
}

export const GOOGLE_EMAIL_LOCKED = "This account signs in with Google, so its email can't be changed here.";

const PAGE_SIZE = 10;
type AccessKey = AdminUser["access"];
const ACCESS_FILTERS = Object.keys(ACCESS_LABEL) as AccessKey[];

/** Accounts matching the access filter ("" = all) and the search text (name or email), open employer requests first. */
export function filterUsers(users: AdminUser[], accessFilter: string, query: string): AdminUser[] {
  const q = query.trim().toLowerCase();
  return users
    .filter((u) => (!accessFilter || u.access === accessFilter) && (!q || `${u.name} ${u.email}`.toLowerCase().includes(q)))
    .sort((a, b) => Number(!!b.employer_request_pending) - Number(!!a.employer_request_pending));
}

/** " · 2 employer requests" when any are waiting, else "". */
export function pendingText(users: AdminUser[]): string {
  const n = users.filter((u) => u.employer_request_pending).length;
  return n ? ` · ${n} employer ${n === 1 ? "request" : "requests"} waiting` : "";
}

function SideBadges({ u }: { u: AdminUser }) {
  return (
    <div className="flex flex-wrap gap-1">
      {userSides(u).map((s) => (
        <Badge key={s} tone={s === "seeker" ? "lavender" : "mint"}>
          {SIDE_LABEL[s]}
        </Badge>
      ))}
      {u.employer_request_pending && (
        <Link to={`/admin/users/${u.id}`} className={cn("rounded-full", focusRing)}>
          <Badge tone="butter">Employer request</Badge>
        </Link>
      )}
    </div>
  );
}

const YesNo = ({ on }: { on: boolean }) => <Badge tone={on ? "success" : "neutral"}>{on ? "Yes" : "No"}</Badge>;

/** One access switch: a checkbox with its name and what it does, in a bordered row. */
function AccessOption({ label, hint, checked, disabled, onChange }: { label: string; hint: ReactNode; checked: boolean; disabled?: boolean; onChange: (on: boolean) => void }) {
  return (
    <Checkbox
      className="w-full items-start rounded-lg border border-line p-3 has-[:checked]:border-primary/40 has-[:checked]:bg-primary-soft/40 has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-60 [&>input]:mt-0.5"
      checked={checked}
      disabled={disabled}
      onChange={(e) => onChange(e.target.checked)}
      label={
        <span className="min-w-0">
          <span className="block font-medium text-fg">{label}</span>
          <span className="block text-xs text-muted">{hint}</span>
        </span>
      }
    />
  );
}

/** Add or edit a user, including "Uses Skora as". */
function UserModal({ user, isMe, onClose }: { user: AdminUser | "new"; isMe: boolean; onClose: () => void }) {
  const { createUser, updateUser } = useAuth();
  const isNew = user === "new";
  const [f, setF] = useState<UserForm>(() => (isNew ? NEW_USER : toForm(user)));
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);
  const set = (patch: Partial<UserForm>) => setF((x) => ({ ...x, ...patch }));
  const errRef = useRef<HTMLParagraphElement>(null);

  // The dialog body scrolls; bring a new error into view (it sits above the fields).
  useEffect(() => {
    if (err) errRef.current?.scrollIntoView?.({ block: "nearest" });
  }, [err]);

  const save = async () => {
    const problem = userFormProblem(f, isNew);
    if (problem) return setErr(problem);
    setErr("");
    setSaving(true);
    try {
      if (isNew) {
        const invited = await createUser(invitePayload(f));
        toast(`Invited ${invited.email}. They sign in with Google using this email.`);
      } else {
        const saved = await updateUser(user.id, editPayload(f, user));
        toast(`${saved.name} saved`);
      }
      onClose();
    } catch (e) {
      // 409 on an edit that changed the email: the account is linked to Google, and that email is its identity.
      const emailLocked = !isNew && e instanceof ApiError && e.status === 409 && f.email.trim() !== user.email;
      setErr(emailLocked ? GOOGLE_EMAIL_LOCKED : errorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  const access: [keyof UserForm, string, string, boolean][] = [
    ["is_active", "Is active", "Inactive accounts can't sign in.", isMe],
    ["is_admin", "Is admin", "Full access to every account and both sides.", isMe],
    ["is_member", "Is member", "Paid membership: no trial limit.", false],
  ];

  return (
    <Dialog
      open
      onClose={onClose}
      title={isNew ? "Invite by email" : `Edit ${user.name}`}
      description={
        isNew
          ? "Adds the account now. They sign in with Google using this email; leave the expiry blank for the standard free trial."
          : "Changes apply immediately, including to sessions that are already open."
      }
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={saving} onClick={() => void save()}>
            {isNew ? "Invite user" : "Save changes"}
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        {err && (
          <p ref={errRef} role="alert" className="flex items-start gap-2 rounded-lg border border-danger/25 bg-danger-soft px-3 py-2 text-sm text-danger-fg">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
            {err}
          </p>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="u-n">
              Name {isNew && <span className="font-normal text-muted">(optional)</span>}
            </Label>
            <Input id="u-n" value={f.name} placeholder={isNew ? "Filled from Google if blank" : undefined} onChange={(e) => set({ name: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="u-e">Email</Label>
            <Input id="u-e" type="email" value={f.email} aria-invalid={err === GOOGLE_EMAIL_LOCKED || undefined} onChange={(e) => set({ email: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="u-r">Target role</Label>
            <Input id="u-r" value={f.target_role} onChange={(e) => set({ target_role: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="u-ph">Contact number</Label>
            <div className="flex gap-2">
              <CountryCodeSelect
                aria-label="Country code"
                className="w-28 shrink-0"
                current={isNew ? null : user.phone_country_code}
                value={f.phone_country_code}
                onChange={(e) => set({ phone_country_code: e.target.value })}
              />
              <Input id="u-ph" inputMode="tel" value={f.phone} onChange={(e) => set({ phone: e.target.value })} />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="u-x">Expiry date</Label>
            <Input id="u-x" type="date" value={f.expiry} onChange={(e) => set({ expiry: e.target.value })} />
          </div>
        </div>

        <fieldset className="space-y-2">
          <legend className="mb-2 text-sm font-semibold text-fg">Access (admin only)</legend>
          <div className="grid gap-2 sm:grid-cols-3">
            {access.map(([k, l, h, dis]) => (
              <AccessOption key={k} label={l} hint={h} checked={!!f[k]} disabled={dis} onChange={(on) => set({ [k]: on })} />
            ))}
          </div>
        </fieldset>

        <fieldset className="rounded-lg border border-line bg-subtle/60 p-4">
          <legend className="sr-only">Uses Skora as</legend>
          <p aria-hidden className="text-sm font-semibold text-fg">
            Uses Skora as
          </p>
          <p className="mt-0.5 text-xs text-muted">Choose one or both. The user sees only the side(s) you tick.</p>
          <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2">
            <Checkbox
              label="For job seekers"
              checked={f.is_admin || f.is_job_seeker}
              disabled={f.is_admin}
              onChange={(e) => set({ is_job_seeker: e.target.checked })}
            />
            <Checkbox
              label="For employers"
              checked={f.is_admin || f.is_recruiter}
              disabled={f.is_admin}
              onChange={(e) => set({ is_recruiter: e.target.checked })}
            />
          </div>
          {f.is_admin && <p className="mt-2 text-xs text-muted">Admins always have both.</p>}
        </fieldset>

      </div>
    </Dialog>
  );
}

/** Every account, with invite, edit, delete (not admins) and each user's dashboard. */
export default function AdminUsers() {
  const { user: me, users, loadUsers, deleteUser } = useAuth();
  const [query, setQuery] = useState("");
  const [accessFilter, setAccessFilter] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<AdminUser | "new" | null>(null);
  const [deleting, setDeleting] = useState<AdminUser | null>(null);

  useEffect(() => {
    loadUsers().catch((e) => toast.error(errorMessage(e)));
  }, [loadUsers]);

  const shown = useMemo(() => filterUsers(users, accessFilter, query), [users, accessFilter, query]);
  const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const rows = shown.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);
  const filtering = !!accessFilter || !!query.trim();

  const nonAdmin = users.filter((u) => !u.is_admin);
  const remove = async () => {
    if (!deleting) return;
    try {
      await deleteUser(deleting.id);
      toast(`${deleting.name} deleted`);
      setDeleting(null);
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  return (
    <>
      <PageHeader
        title="User management"
        description={`${users.length} accounts · ${users.filter((u) => u.is_admin).length} admin · ${nonAdmin.filter((u) => userSides(u).includes("seeker")).length} job seekers · ${nonAdmin.filter((u) => userSides(u).includes("employer")).length} employers${pendingText(users)}`}
      />

      <FilterBar
        action={
          <Button onClick={() => setEditing("new")}>
            <UserPlus aria-hidden />
            Invite by email
          </Button>
        }
      >
        <div className="flex items-center gap-2">
          <Label htmlFor="user-access" className="whitespace-nowrap">
            Status:
          </Label>
          <Select
            id="user-access"
            className="flex-1 sm:w-44 sm:flex-none"
            value={accessFilter}
            onChange={(e) => {
              setAccessFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All statuses</option>
            {ACCESS_FILTERS.map((a) => (
              <option key={a} value={a}>
                {ACCESS_LABEL[a]}
              </option>
            ))}
          </Select>
        </div>
        <SearchInput
          className="w-full sm:w-72"
          aria-label="Search name or email"
          placeholder="Search name or email…"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setPage(1);
          }}
        />
      </FilterBar>

      <Card>
        <CardHeader>
          <CardTitle>Accounts</CardTitle>
          <CardDescription>
            Access decides what each person sees: <span className="font-medium text-fg">Job seeker</span> gets the Application Hub and Resume builder,{" "}
            <span className="font-medium text-fg">Employer</span> gets the Hiring dashboard and Talent Match. With only one, the job seekers / employers switch is
            hidden. Admins always have both. Use the <Eye className="inline size-3.5 align-[-2px]" aria-hidden /> eye action to open that user's dashboard.
          </CardDescription>
        </CardHeader>
        <Table className="min-w-[900px]">
          <caption className="sr-only">Accounts</caption>
          <THead>
            <tr>
              <TH>User</TH>
              <TH>Uses as</TH>
              <TH>Is active</TH>
              <TH>Is admin</TH>
              <TH>Is member</TH>
              <TH>Status</TH>
              <TH>Expiry</TH>
              <TH className="text-right">Actions</TH>
            </tr>
          </THead>
          <TBody>
            {rows.map((u) => (
              <TR key={u.id}>
                <TD>
                  <div className="font-semibold text-fg">
                    {u.name}
                    {u.id === me?.id && <span className="font-normal text-muted"> (you)</span>}
                  </div>
                  <div className="font-mono text-xs text-muted">{u.email}</div>
                  {phoneText(u) && <div className="text-xs text-muted">{phoneText(u)}</div>}
                </TD>
                <TD className="min-w-[150px]">
                  <SideBadges u={u} />
                </TD>
                <TD>
                  <YesNo on={u.is_active} />
                </TD>
                <TD>
                  <YesNo on={u.is_admin} />
                </TD>
                <TD>
                  <YesNo on={!!u.is_member} />
                </TD>
                <TD className="whitespace-nowrap">
                  <StatusChip tone={ACCESS_TONE[u.access]}>{ACCESS_LABEL[u.access]}</StatusChip>
                </TD>
                <TD className="whitespace-nowrap text-muted">
                  {u.access === "admin" || u.access === "member" ? "No limit" : u.expiry_date ? formatDate(u.expiry_date) : "—"}
                </TD>
                <TD>
                  <div className="flex flex-nowrap items-center justify-end gap-0.5">
                    <IconAction to={`/admin/users/${u.id}`} label={`View ${u.name}'s dashboard`} tone="primary" icon={<Eye aria-hidden />} />
                    <IconAction onClick={() => setEditing(u)} label={`Edit ${u.name}`} icon={<Pencil aria-hidden />} />
                    <IconAction
                      onClick={() => setDeleting(u)}
                      disabled={u.is_admin}
                      label={u.is_admin ? "Admin accounts can't be deleted" : `Delete ${u.name}`}
                      tone="danger"
                      align="end"
                      icon={<Trash2 aria-hidden />}
                    />
                  </div>
                </TD>
              </TR>
            ))}
            {rows.length === 0 && (
              <tr>
                <TD colSpan={8} className="py-10 text-center text-muted">
                  {users.length === 0 ? "No accounts yet." : "No account matches these filters."}
                </TD>
              </tr>
            )}
          </TBody>
        </Table>
        {shown.length > PAGE_SIZE && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3">
            <p className="text-xs text-muted tabular-nums">
              Showing {(current - 1) * PAGE_SIZE + 1}–{Math.min(current * PAGE_SIZE, shown.length)} of {shown.length} accounts
              {filtering ? " (filtered)" : ""}
            </p>
            <Pagination page={current} pages={pages} onChange={setPage} label="Accounts pages" />
          </div>
        )}
      </Card>

      {editing && <UserModal user={editing} isMe={editing !== "new" && editing.id === me?.id} onClose={() => setEditing(null)} />}
      <Dialog
        open={!!deleting}
        onClose={() => setDeleting(null)}
        title={deleting ? `Delete ${deleting.name}?` : "Delete user?"}
        description={deleting ? `The account ${deleting.email} and its data will be removed. This can't be undone.` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleting(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={() => void remove()}>
              Delete user
            </Button>
          </>
        }
      />
    </>
  );
}
