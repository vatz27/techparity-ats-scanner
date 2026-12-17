import { Briefcase } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { toast } from "sonner";

import { EmployerRequestForm, EmployerRequestPending } from "@/components/EmployerRequest";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { safeNext } from "@/lib/api";
import { hasSide, homeFor, type Side } from "@/lib/sides";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

export const WRONG_SIDE_MESSAGE = "That page isn't available for this account";
export const ADMIN_ONLY_MESSAGE = "That page is for administrators only";

/** Shown while the first /api/auth/me is in flight, so nobody sees Login flash before their session is found. */
export function SessionPending() {
  return (
    <div role="status" aria-label="Checking your session" className="mx-auto max-w-3xl space-y-4 py-8">
      <Skeleton className="h-8 w-1/3" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

/** FR-AUTH-05: signed-out users go to Login and come back where they were heading. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_out") return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}

/** FR-AUTH-05: /admin/* is blocked for standard users. The API enforces the same rule. */
export function RequireAdmin({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const user = useAuth((s) => s.user);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_out" || !user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (user.role !== "admin") return <AdminOnly />;
  return <>{children}</>;
}

/** Sends a signed-in non-admin who opened an /admin page (or the SRS) to their own home, with a toast. */
function AdminOnly() {
  const user = useAuth((s) => s.user);
  const mode = useMode((s) => s.mode);
  useEffect(() => {
    toast.error(ADMIN_ONLY_MESSAGE, { id: "admin-only" });
  }, []);
  return <Navigate to={homeFor(user, mode)} replace />;
}

/** Sends a signed-in user who opened the other side's page to their own home, with a toast. */
function WrongSide() {
  const user = useAuth((s) => s.user);
  const mode = useMode((s) => s.mode);
  useEffect(() => {
    toast.error(WRONG_SIDE_MESSAGE, { id: "wrong-side" });
  }, []);
  return <Navigate to={homeFor(user, mode)} replace />;
}

function RequireSide({ side, children }: { side: Side; children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const user = useAuth((s) => s.user);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_out" || !user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (!hasSide(user, side)) return <WrongSide />;
  return <>{children}</>;
}

/** Job-seeker pages (Application Hub, Resume builder, audits): `is_job_seeker` or admin. */
export function RequireSeeker({ children }: { children: ReactNode }) {
  return <RequireSide side="seeker">{children}</RequireSide>;
}

/** Employer pages (Hiring dashboard, jobs, Talent Match, pool): `is_recruiter` or admin. Anyone else sees what the
 * employer side is and how to get it, instead of a bounce. */
export function RequireRecruiter({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const user = useAuth((s) => s.user);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_out" || !user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (!hasSide(user, "employer")) return <RecruiterUpsell />;
  return <>{children}</>;
}

export function RecruiterUpsell() {
  const user = useAuth((s) => s.user);
  const mode = useMode((s) => s.mode);
  return (
    <section
      aria-labelledby="recruiter-upsell-heading"
      className="mx-auto max-w-xl space-y-4 rounded-lg border border-line bg-surface p-6 text-center shadow-card"
    >
      <span className="mx-auto flex size-12 items-center justify-center rounded-full bg-primary-soft text-primary-soft-fg">
        <Briefcase className="size-6" aria-hidden />
      </span>
      <h1 id="recruiter-upsell-heading" className="text-xl font-semibold text-fg">
        This page is for employer accounts
      </h1>
      <p className="text-sm text-body">
        Employers open jobs, review their job descriptions, and rank the resumes they received against one job with
        Talent Match. Every score links to the resume line behind it, Talent Match hides names by default, and nobody
        is rejected automatically.
      </p>
      {user?.employer_request_pending ? (
        <EmployerRequestPending user={user} />
      ) : (
        <>
          <p className="text-sm text-muted">
            Tell us the company you hire for. An administrator approves employer access. Job seekers and employers use
            separate accounts, so asking turns this account into an employer account.
          </p>
          <EmployerRequestForm />
        </>
      )}
      <div className="flex flex-wrap justify-center gap-2">
        <Link to="/profile?plans=employer#membership" className={buttonVariants({ variant: "secondary", size: "sm" })}>
          See the employer plan
        </Link>
        {hasSide(user, "seeker") && (
          <Link to={homeFor(user, mode)} className={buttonVariants({ variant: "ghost", size: "sm" })}>
            Back to my dashboard
          </Link>
        )}
      </div>
    </section>
  );
}

/** Login for signed-out visitors only; a signed-in one goes on to where they were heading, else their home. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const user = useAuth((s) => s.user);
  const mode = useMode((s) => s.mode);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_in" && user) {
    const from = (location.state as { from?: string } | null)?.from ?? new URLSearchParams(location.search).get("next");
    const home = homeFor(user, mode);
    return <Navigate to={from ? safeNext(from, home) : home} replace />;
  }
  return <>{children}</>;
}
