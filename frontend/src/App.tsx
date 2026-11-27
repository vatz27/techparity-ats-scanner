import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { Toaster } from "sonner";

import { GuestOnly, RequireAdmin, RequireAuth } from "@/components/guards";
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

const page = (node: ReactNode) => <Suspense fallback={<Skeleton className="h-96 w-full" />}>{node}</Suspense>;
const authed = (node: ReactNode) => <RequireAuth>{page(node)}</RequireAuth>;
const admin = (node: ReactNode) => <RequireAdmin>{page(node)}</RequireAdmin>;

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/login", element: <GuestOnly><Login /></GuestOnly> },
      { path: "/register", element: <GuestOnly><Register /></GuestOnly> },
      { path: "/srs", element: admin(<Srs />) },
      { path: "/profile", element: authed(<Profile />) },
      { path: "/dashboard", element: authed(<Dashboard />) },
      { path: "/audits/new", element: authed(<NewAudit />) },
      { path: "/audits/:id", element: authed(<Report />) },
      { path: "/triage", element: authed(<Triage />) },
      { path: "/tech-search", element: authed(<TechSearch />) },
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
