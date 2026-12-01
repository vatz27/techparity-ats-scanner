import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { CountryCodeSelect } from "@/components/PhoneFields";
import { Modal, fmtD } from "@/components/pv";
import { ACCESS_LABEL, dateInputValue, endOfDayIso, phoneText } from "@/lib/account";
import { ApiError, errorMessage } from "@/lib/api";
import { SIDES_REQUIRED_MESSAGE, sidesError, userSides } from "@/lib/sides";
import type { AdminUser, AdminUserCreate, AdminUserInput } from "@/lib/types";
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

/** Preview sideBadges(). */
function SideBadges({ u }: { u: Parameters<typeof userSides>[0] }) {
  return (
    <>
      {userSides(u).map((s) => (
        <span key={s} className={`badge ${s === "seeker" ? "b-indigo" : "b-cyan"}`} style={{ margin: "0 4px 4px 0" }}>
          {s === "seeker" ? "Job seeker" : "Employer"}
        </span>
      ))}
    </>
  );
}

const YesNo = ({ on }: { on: boolean }) => <span className={`badge ${on ? "b-good" : ""}`}>{on ? "Yes" : "No"}</span>;

/** Port of the preview's userModal(): add or edit a user, including "Uses TechParity as". */
function UserModal({ user, isMe, onClose }: { user: AdminUser | "new"; isMe: boolean; onClose: () => void }) {
  const { createUser, updateUser } = useAuth();
  const isNew = user === "new";
  const [f, setF] = useState<UserForm>(() => (isNew ? NEW_USER : toForm(user)));
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);
  const set = (patch: Partial<UserForm>) => setF((x) => ({ ...x, ...patch }));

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
    <Modal open onClose={onClose}>
      <h3>{isNew ? "Invite by email" : `Edit ${user.name}`}</h3>
      <p className="cd">
        {isNew
          ? "Adds the account now. They sign in with Google using this email; leave the expiry blank for the standard free trial."
          : "Changes apply immediately, including to sessions that are already open."}
      </p>
      <div className="g2" style={{ marginTop: 14 }}>
        <div className="fld">
          <label className="lbl" htmlFor="u-n">
            Name {isNew && "(optional)"}
          </label>
          <input className="inp" id="u-n" value={f.name} placeholder={isNew ? "Filled from Google if blank" : undefined} onChange={(e) => set({ name: e.target.value })} />
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="u-e">
            Email
          </label>
          <input className="inp" id="u-e" type="email" value={f.email} onChange={(e) => set({ email: e.target.value })} />
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="u-r">
            Target role
          </label>
          <input className="inp" id="u-r" value={f.target_role} onChange={(e) => set({ target_role: e.target.value })} />
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="u-ph">
            Contact number
          </label>
          <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
            <CountryCodeSelect
              aria-label="Country code"
              className="sel"
              style={{ width: 120 }}
              current={isNew ? null : user.phone_country_code}
              value={f.phone_country_code}
              onChange={(e) => set({ phone_country_code: e.target.value })}
            />
            <input className="inp" id="u-ph" inputMode="tel" value={f.phone} onChange={(e) => set({ phone: e.target.value })} />
          </div>
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="u-x">
            Expiry date
          </label>
          <input className="inp" id="u-x" type="date" value={f.expiry} onChange={(e) => set({ expiry: e.target.value })} />
        </div>
      </div>
      <p className="lbl" style={{ marginTop: 16 }}>
        Access (admin only)
      </p>
      <div className="g3">
        {access.map(([k, l, h, dis]) => (
          <label key={k} className="entry sw" style={{ alignItems: "flex-start", ...(dis ? { opacity: 0.6 } : {}) }}>
            <input type="checkbox" checked={!!f[k]} disabled={dis} onChange={(e) => set({ [k]: e.target.checked })} />
            <span>
              <b style={{ color: "#fff" }}>{l}</b>
              <span className="xs muted" style={{ display: "block" }}>
                {h}
              </span>
            </span>
          </label>
        ))}
      </div>
      <div className="entry" style={{ marginTop: 14 }}>
        <b style={{ color: "#fff" }}>Uses TechParity as</b>
        <p className="xs muted" style={{ margin: "2px 0 10px" }}>
          Choose one or both. The user sees only the side(s) you tick.
        </p>
        <div className="row" style={{ gap: 22 }}>
          <label className="sw">
            <input type="checkbox" checked={f.is_admin || f.is_job_seeker} disabled={f.is_admin} onChange={(e) => set({ is_job_seeker: e.target.checked })} />
            For job seekers
          </label>
          <label className="sw">
            <input type="checkbox" checked={f.is_admin || f.is_recruiter} disabled={f.is_admin} onChange={(e) => set({ is_recruiter: e.target.checked })} />
            For employers
          </label>
        </div>
        <p className="xs muted" style={{ margin: "8px 0 0" }}>
          {f.is_admin ? "Admins always have both." : ""}
        </p>
      </div>
      {err && (
        <div className="rosebox" style={{ marginTop: 12 }} role="alert">
          {err}
        </div>
      )}
      <div className="row end" style={{ marginTop: 16 }}>
        <button type="button" className="btn out" onClick={onClose}>
          Cancel
        </button>
        <button type="button" className="btn" disabled={saving} onClick={() => void save()}>
          {isNew ? "Invite user" : "Save changes"}
        </button>
      </div>
    </Modal>
  );
}

/** Port of the preview's V.users: every account, with add, edit, delete (not admins) and each user's dashboard. */
export default function AdminUsers() {
  const { user: me, users, loadUsers, deleteUser } = useAuth();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<AdminUser | "new" | null>(null);
  const [deleting, setDeleting] = useState<AdminUser | null>(null);

  useEffect(() => {
    loadUsers().catch((e) => toast.error(errorMessage(e)));
  }, [loadUsers]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? users.filter((u) => `${u.name} ${u.email}`.toLowerCase().includes(q)) : users;
  }, [users, query]);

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
        description={`${users.length} accounts · ${users.filter((u) => u.is_admin).length} admin · ${nonAdmin.filter((u) => userSides(u).includes("seeker")).length} job seekers · ${nonAdmin.filter((u) => userSides(u).includes("employer")).length} employers`}
        actions={
          <>
            <input className="inp" style={{ width: 220 }} placeholder="Search name or email" aria-label="Search" value={query} onChange={(e) => setQuery(e.target.value)} />
            <button type="button" className="btn" onClick={() => setEditing("new")}>
              Invite by email
            </button>
          </>
        }
      />
      <div className="card sx">
        <table className="tbl">
          <thead>
            <tr>
              <th>User</th>
              <th>Access</th>
              <th>Is active</th>
              <th>Is admin</th>
              <th>Is member</th>
              <th>Status</th>
              <th>Expiry</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((u) => (
              <tr key={u.id}>
                <td>
                  <b style={{ color: "#fff" }}>
                    {u.name}
                    {u.id === me?.id ? " (you)" : ""}
                  </b>
                  <div className="xs mono muted">{u.email}</div>
                  {phoneText(u) && <div className="xs muted">{phoneText(u)}</div>}
                </td>
                <td style={{ minWidth: 150 }}>
                  <SideBadges u={u} />
                </td>
                <td>
                  <YesNo on={u.is_active} />
                </td>
                <td>
                  <YesNo on={u.is_admin} />
                </td>
                <td>
                  <YesNo on={!!u.is_member} />
                </td>
                <td>
                  <span className={`badge ${u.access === "admin" ? "b-indigo" : u.access === "member" ? "b-good" : u.access === "expired" ? "b-poor" : "b-cyan"}`}>
                    {ACCESS_LABEL[u.access]}
                  </span>
                </td>
                <td className="small">{u.access === "admin" || u.access === "member" ? "No limit" : fmtD(u.expiry_date) || "—"}</td>
                <td>
                  <div className="row" style={{ gap: 2, flexWrap: "nowrap" }}>
                    <button type="button" className="btn ghost sm ic" title="View this user's dashboard" aria-label={`View dashboard of ${u.name}`} onClick={() => navigate(`/admin/users/${u.id}`)}>
                      👁
                    </button>
                    <button type="button" className="btn ghost sm ic" title="Edit" aria-label={`Edit ${u.name}`} onClick={() => setEditing(u)}>
                      ✎
                    </button>
                    <button
                      type="button"
                      className="btn ghost sm ic"
                      title={u.is_admin ? "Admin accounts can't be deleted" : "Delete"}
                      aria-label={`Delete ${u.name}`}
                      disabled={u.is_admin}
                      style={{ color: "var(--poor)" }}
                      onClick={() => setDeleting(u)}
                    >
                      🗑
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {shown.length === 0 && (
              <tr>
                <td colSpan={8} className="muted" style={{ textAlign: "center", padding: 24 }}>
                  No account matches “{query}”.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="xs muted" style={{ marginTop: 10 }}>
        Access decides what each person sees: <b>Job seeker</b> gets the Application Hub and Resume builder, <b>Employer</b> gets the Hiring dashboard and Talent
        Match. With only one, the job seekers / employers switch is hidden. Admins always have both. Use 👁 to open that user's dashboard.
      </p>

      {editing && <UserModal user={editing} isMe={editing !== "new" && editing.id === me?.id} onClose={() => setEditing(null)} />}
      <Modal open={!!deleting} onClose={() => setDeleting(null)}>
        {deleting && (
          <>
            <h3>Delete {deleting.name}?</h3>
            <p className="cd">The account {deleting.email} and its data will be removed. This can't be undone.</p>
            <div className="row end" style={{ marginTop: 16 }}>
              <button type="button" className="btn out" onClick={() => setDeleting(null)}>
                Cancel
              </button>
              <button type="button" className="btn danger" onClick={() => void remove()}>
                Delete user
              </button>
            </div>
          </>
        )}
      </Modal>
    </>
  );
}
