import { ArrowLeft, Briefcase, CalendarClock, Check, FileSearch, Gauge, History, ScanSearch, UserX, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { AuditTable } from "@/components/AuditTable";
import { EmptyState, PageHeader } from "@/components/Layout";
import { Button, buttonVariants } from "@/components/ui/button";
import { focusRing } from "@/components/ui/button";
import { Badge, Card, CardDescription, CardHeader, CardTitle, Skeleton, StatCard, StatusChip, type StatTone } from "@/components/ui/primitives";
import { ACCESS_LABEL, ACCESS_TONE, phoneText } from "@/lib/account";
import { ApiError, api, errorMessage } from "@/lib/api";
import { SIDE_LABEL, userSides } from "@/lib/sides";
import type { AdminUser, AdminUserInput, AuditSummary } from "@/lib/types";
import { cn, formatDate, scoreTone, type Tone } from "@/lib/utils";
import { useAuth } from "@/store/auth";

const SCORE_STAT: Record<Tone, StatTone> = { good: "success", fair: "warning", poor: "danger" };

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
        <Link to="/admin/users" className={cn(buttonVariants({ variant: "secondary", size: "sm" }))}>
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
  const [deciding, setDeciding] = useState<"approve" | "decline" | null>(null);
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
  const decide = async (decision: "approve" | "decline") => {
    setDeciding(decision);
    try {
      const saved = await api.decideEmployerRequest(user.id, decision);
      setUser(saved);
      toast.success(decision === "approve" ? `Employer access approved for ${saved.name}` : `Employer access request declined for ${saved.name}`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setDeciding(null);
    }
  };
  const avg = audits.length ? Math.round(audits.reduce((n, a) => n + a.latest.overall, 0) / audits.length) : null;
  const versions = audits.reduce((n, a) => n + a.version_count, 0);
  const avgTone: StatTone = avg === null ? "neutral" : SCORE_STAT[scoreTone(avg)];

  return (
    <div className="space-y-6">
      <Link to="/admin/users" className={`inline-flex items-center gap-1 rounded-sm text-sm font-medium text-muted hover:text-fg ${focusRing}`}>
        <ArrowLeft className="size-4" aria-hidden />
        User management
      </Link>
      <PageHeader
        title={`${user.name}'s dashboard`}
        description={[user.email, phoneText(user), user.target_role].filter(Boolean).join(" · ")}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusChip tone={ACCESS_TONE[user.access]}>{ACCESS_LABEL[user.access]}</StatusChip>
            <StatusChip tone={user.is_active ? "success" : "danger"}>{user.is_active ? "Active" : "Inactive"}</StatusChip>
            {user.expiry_date && user.access !== "admin" && <Badge tone="neutral">Expiry {formatDate(user.expiry_date)}</Badge>}
            {userSides(user).map((side) => (
              <Badge key={side} tone={side === "seeker" ? "lavender" : "mint"}>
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
      {user.employer_request_pending && (
        <Card className="border-warning/40">
          <CardHeader
            actions={
              <div className="flex flex-wrap gap-2">
                <Button size="sm" loading={deciding === "approve"} disabled={deciding !== null} onClick={() => decide("approve")}>
                  <Check aria-hidden />
                  Approve
                </Button>
                <Button variant="secondary" size="sm" loading={deciding === "decline"} disabled={deciding !== null} onClick={() => decide("decline")}>
                  <X aria-hidden />
                  Decline
                </Button>
              </div>
            }
          >
            <CardTitle className="flex items-center gap-2">
              <Briefcase className="size-4" aria-hidden />
              Employer access request
            </CardTitle>
            <CardDescription>
              {user.name} asked on {user.employer_requested_at ? formatDate(user.employer_requested_at) : "–"} to hire for{" "}
              <span className="font-semibold text-fg">{user.employer_company || "a company they didn't name"}</span>. Approving adds the
              employer side (Hiring dashboard, Talent Match, candidate pool) and keeps their job-seeker side.
            </CardDescription>
          </CardHeader>
        </Card>
      )}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard label="Audits" value={audits.length} pastel="lavender" icon={<ScanSearch />} />
        <StatCard label="Avg overall match" value={avg === null ? "–" : `${avg}%`} valueTone={avgTone} pastel="mint" icon={<Gauge />} />
        <StatCard label="Saved versions" value={versions} pastel="sky" icon={<History />} />
        <StatCard label="Last activity" value={user.last_audit_at ? formatDate(user.last_audit_at) : "–"} pastel="rose" icon={<CalendarClock />} />
      </div>
      <Card className="overflow-hidden">
        <CardHeader className="border-b border-line">
          <CardTitle>Audit reports</CardTitle>
          <CardDescription>Every audit {user.name} has run. Open one for the full report.</CardDescription>
        </CardHeader>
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
