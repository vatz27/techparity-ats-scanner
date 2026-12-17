import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom";
import { Toaster } from "sonner";

import { GuestOnly, RequireAdmin, RequireAuth, RequireRecruiter, RequireSeeker } from "@/components/guards";
import { Layout } from "@/components/Layout";
import { RouteError } from "@/components/RouteError";
import { Skeleton } from "@/components/ui/primitives";
import Home from "@/pages/Home";
import Login from "@/pages/Login";
import NotFound from "@/pages/NotFound";
import { useAuth } from "@/store/auth";
import { useTheme } from "@/store/theme";

// Signed-in pages load on demand, so the landing page doesn't ship Recharts.
const Dashboard = lazy(() => import("@/pages/Dashboard"));
const NewAudit = lazy(() => import("@/pages/NewAudit"));
const Report = lazy(() => import("@/pages/Report"));
const TechSearch = lazy(() => import("@/pages/TechSearch"));
const Triage = lazy(() => import("@/pages/Triage"));
const AdminUsers = lazy(() => import("@/pages/AdminUsers"));
const AdminUserDetail = lazy(() => import("@/pages/AdminUserDetail"));
const AdminSettings = lazy(() => import("@/pages/AdminSettings"));
const Profile = lazy(() => import("@/pages/Profile"));
const Srs = lazy(() => import("@/pages/Srs"));
const TalentMatch = lazy(() => import("@/pages/TalentMatch"));
const TalentPool = lazy(() => import("@/pages/TalentPool"));
const HowWeScore = lazy(() => import("@/pages/HowWeScore"));
const ResumeBuilder = lazy(() => import("@/pages/ResumeBuilder"));
const ResumeReview = lazy(() => import("@/pages/ResumeReview"));
const HiringDashboard = lazy(() => import("@/pages/HiringDashboard"));
const JobOpening = lazy(() => import("@/pages/JobOpening"));
const JobReview = lazy(() => import("@/pages/JobReview"));
const Openings = lazy(() => import("@/pages/Openings"));
const Opening = lazy(() => import("@/pages/Opening"));

const page = (node: ReactNode) => <Suspense fallback={<Skeleton className="h-96 w-full" />}>{node}</Suspense>;
const authed = (node: ReactNode) => <RequireAuth>{page(node)}</RequireAuth>;
const admin = (node: ReactNode) => <RequireAdmin>{page(node)}</RequireAdmin>;
const seeker = (node: ReactNode) => <RequireSeeker>{page(node)}</RequireSeeker>;
const employer = (node: ReactNode) => <RequireRecruiter>{page(node)}</RequireRecruiter>;

// React Router v7 behaviour now, which also silences its upgrade warnings in the console.
const ROUTER_FUTURE = {
  v7_relativeSplatPath: true,
  v7_fetcherPersist: true,
  v7_normalizeFormMethod: true,
  v7_partialHydration: true,
  v7_skipActionErrorRevalidation: true,
} as const;

const router = createBrowserRouter([
  {
    element: <Layout />,
    errorElement: <RouteError />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/login", element: <GuestOnly><Login /></GuestOnly> },
      // Accounts are created by the first Google sign-in; old sign-up links land on Login.
      { path: "/register", element: <Navigate to="/login" replace /> },
      { path: "/how-we-score", element: page(<HowWeScore />) },
      { path: "/srs", element: admin(<Srs />) },
      { path: "/profile", element: authed(<Profile />) },
      // Job seeker side
      { path: "/dashboard", element: seeker(<Dashboard />) },
      { path: "/resumes/new", element: seeker(<ResumeBuilder />) },
      { path: "/resumes/:id/edit", element: seeker(<ResumeBuilder />) },
      { path: "/resumes/:id/review", element: seeker(<ResumeReview />) },
      { path: "/audits/new", element: seeker(<NewAudit />) },
      { path: "/audits/:id", element: seeker(<Report />) },
      { path: "/triage", element: seeker(<Triage />) },
      { path: "/openings", element: seeker(<Openings />) },
      { path: "/openings/:id", element: seeker(<Opening />) },
      { path: "/tech-search", element: authed(<TechSearch />) },
      // Employer side
      { path: "/hiring", element: employer(<HiringDashboard />) },
      { path: "/hiring/jobs/new", element: employer(<JobOpening />) },
      { path: "/hiring/jobs/:id/edit", element: employer(<JobOpening />) },
      { path: "/hiring/jobs/:id/review", element: employer(<JobReview />) },
      { path: "/hire", element: employer(<TalentMatch />) },
      { path: "/hire/candidates", element: employer(<TalentPool />) },
      // Admin
      { path: "/admin/users", element: admin(<AdminUsers />) },
      { path: "/admin/users/:id", element: admin(<AdminUserDetail />) },
      { path: "/admin/settings", element: admin(<AdminSettings />) },
      { path: "*", element: <NotFound /> },
    ],
  },
], { future: ROUTER_FUTURE });

export default function App() {
  const refreshMe = useAuth((s) => s.refreshMe);
  const theme = useTheme((s) => s.theme);

  // Ask the API whose session cookie this is on startup (the guards wait for the answer) and whenever the tab regains
  // focus: picks up role, membership or trial changes an admin made meanwhile, and sessions that ended elsewhere.
  useEffect(() => {
    const refresh = () => void refreshMe();
    refresh();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, [refreshMe]);

  return (
    <>
      <RouterProvider router={router} future={{ v7_startTransition: true }} />
      <Toaster
        theme={theme}
        richColors
        position="top-right"
        closeButton
        offset={68}
        toastOptions={{ style: { fontFamily: "inherit", borderRadius: "10px" } }}
      />
    </>
  );
}
