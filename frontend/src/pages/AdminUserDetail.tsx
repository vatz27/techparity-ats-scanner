import { ArrowLeft, Briefcase, FileSearch, UserX } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { AuditTable } from "@/components/AuditTable";
import { EmptyState, PageHeader } from "@/components/Layout";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { ACCESS_LABEL, ACCESS_TONE, phoneText } from "@/lib/account";
import { ApiError, api, errorMessage } from "@/lib/api";
import { SIDE_LABEL, userSides } from "@/lib/sides";
import type { AdminUser, AdminUserInput, AuditSummary } from "@/lib/types";
import { formatDate, scoreTone, toneText } from "@/lib/utils";
import { useAuth } from "@/store/auth";

/** Why a user couldn't be shown: an unknown id, or the error the API gave. */
export function loadProblem(error: unknown): string {
  if (error instanceof ApiError && error.status === 404) return "There's no user with this id. They may have been deleted.";
  return errorMessage(error);
}

/** Shown instead of the page when the user can't be loaded, with a way back. */
export function UserLoadFailed({ message }: { message: string }) {
  return (
    <EmptyState
      heading="h1"
      icon={<UserX />}
      title="User not found"
      body={message}
      action={
        <Link to="/admin/users" className={buttonVariants({ variant: "secondary", size: "sm" })}>
          <ArrowLeft aria-hidden />
          Back to User management
        </Link>
      }
    />
  );
}

/** One user's dashboard as an admin sees it: their account and every audit, each opening the full report. */
export default function AdminUserDetail() {
  const id = Number(useParams().id);
  const [user, setUser] = useState<AdminUser | null>(null);
  const [audits, setAudits] = useState<AuditSummary[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [savingRecruiter, setSavingRecruiter] = useState(false);
  const updateUser = useAuth((s) => s.updateUser);

  useEffect(() => {
    setProblem(null);
    Promise.all([api.getUser(id), api.userAudits(id)])
      .then(([u, a]) => {
        setUser(u);
        setAudits(a);
      })
      .catch((error) => setProblem(loadProblem(error)));
  }, [id]);

  if (problem) return <UserLoadFailed message={problem} />;
  if (!user || !audits) return <Skeleton className="h-96 w-full" />;

  // Same admin update endpoint as the is_admin / is_member toggles in User management.
  const toggleRecruiter = async () => {
    setSavingRecruiter(true);
    try {
      const change: AdminUserInput & { is_recruiter: boolean } = { is_recruiter: !user.is_recruiter };
      const saved = await updateUser(user.id, change);
      setUser(saved);
      toast.success(saved.is_recruiter ? `Employer access turned on for ${saved.name}` : `Employer access turned off for ${saved.name}`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setSavingRecruiter(false);
    }
  };
  const avg = audits.length ? Math.round(audits.reduce((n, a) => n + a.latest.overall, 0) / audits.length) : null;
  const versions = audits.reduce((n, a) => n + a.version_count, 0);
  const stats = [
    { label: "Audits", value: String(audits.length), tone: "text-white" },
    { label: "Avg overall match", value: avg === null ? "-" : `${avg}%`, tone: avg === null ? "text-white" : toneText[scoreTone(avg)] },
    { label: "Saved versions", value: String(versions), tone: "text-indigo-300" },
    { label: "Last activity", value: user.last_audit_at ? formatDate(user.last_audit_at) : "-", tone: "text-white" },
  ];

  return (
    <div className="space-y-6">
      <Link to="/admin/users" className="inline-flex items-center gap-1 text-sm text-slate-400 hover:text-white">
        <ArrowLeft className="size-4" aria-hidden />
        User management
      </Link>
      <PageHeader
        title={`${user.name}'s dashboard`}
        description={[user.email, phoneText(user), user.target_role].filter(Boolean).join(" · ")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Badge tone={ACCESS_TONE[user.access]}>{ACCESS_LABEL[user.access]}</Badge>
            <Badge tone={user.is_active ? "good" : "poor"}>{user.is_active ? "Active" : "Inactive"}</Badge>
            {user.expiry_date && user.access !== "admin" && <Badge tone="neutral">Expiry {formatDate(user.expiry_date)}</Badge>}
            {userSides(user).map((side) => (
              <Badge key={side} tone="indigo">
                {SIDE_LABEL[side]}
              </Badge>
            ))}
            {!user.is_admin && (
              <Button variant="secondary" size="sm" loading={savingRecruiter} onClick={toggleRecruiter} aria-pressed={!!user.is_recruiter}>
                <Briefcase aria-hidden />
                {user.is_recruiter ? "Turn off employer access" : "Turn on employer access"}
              </Button>
            )}
          </div>
        }
      />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label} className="p-4">
            <p className="text-xs font-semibold text-slate-400">{s.label}</p>
            <p className={`mt-1 text-2xl font-bold ${s.tone}`}>{s.value}</p>
          </Card>
        ))}
      </div>
      <Card className="overflow-hidden">
        <div className="border-b border-border px-5 py-4 font-semibold text-white">Audit reports</div>
        {audits.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={<FileSearch />} title="No audits yet" body={`${user.name} hasn't run an audit.`} />
          </div>
        ) : (
          <AuditTable audits={audits} caption={`${user.name}'s audit reports`} />
        )}
      </Card>
    </div>
  );
}
