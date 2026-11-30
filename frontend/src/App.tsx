import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { Toaster } from "sonner";

import { GuestOnly, RequireAdmin, RequireAuth, RequireEmployer, RequireSeeker } from "@/components/guards";
import { Layout } from "@/components/Layout";
import { Skeleton } from "@/components/ui/primitives";
import Home from "@/pages/Home";
import Login from "@/pages/Login";
import NotFound from "@/pages/NotFound";
import Register from "@/pages/Register";
import { useAuth } from "@/store/auth";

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

const page = (node: ReactNode) => <Suspense fallback={<Skeleton className="h-96 w-full" />}>{node}</Suspense>;
const authed = (node: ReactNode) => <RequireAuth>{page(node)}</RequireAuth>;
const admin = (node: ReactNode) => <RequireAdmin>{page(node)}</RequireAdmin>;
const seeker = (node: ReactNode) => <RequireSeeker>{page(node)}</RequireSeeker>;
const employer = (node: ReactNode) => <RequireEmployer>{page(node)}</RequireEmployer>;

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/login", element: <GuestOnly><Login /></GuestOnly> },
      { path: "/register", element: <GuestOnly><Register /></GuestOnly> },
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
]);

export default function App() {
  const refreshMe = useAuth((s) => s.refreshMe);

  // Re-check the stored session on startup: picks up role or status changes and expires stale tokens.
  useEffect(() => {
    refreshMe().catch(() => undefined);
  }, [refreshMe]);

  return (
    <>
      <RouterProvider router={router} />
      <Toaster theme="dark" richColors position="top-right" closeButton />
    </>
  );
}
