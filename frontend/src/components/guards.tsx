import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { Skeleton } from "@/components/ui/primitives";
import { safeNext } from "@/lib/api";
import { useAuth } from "@/store/auth";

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
  const role = useAuth((s) => s.user?.role);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_out") return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (role !== "admin") return <Navigate to="/dashboard" replace state={{ blocked: true }} />;
  return <>{children}</>;
}

/** Login for signed-out visitors only; a signed-in one goes on to where they were heading. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const location = useLocation();
  if (status === "unknown") return <SessionPending />;
  if (status === "signed_in") {
    const from = (location.state as { from?: string } | null)?.from ?? new URLSearchParams(location.search).get("next");
    return <Navigate to={safeNext(from)} replace />;
  }
  return <>{children}</>;
}
