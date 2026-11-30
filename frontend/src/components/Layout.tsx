import { useEffect, type ReactNode } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";

import { hasSide, sideOfPath } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

import { AccessBanner } from "./AccessBanner";
import { HelpChat } from "./HelpChat";
import { isPublicPath, Navbar } from "./Navbar";
import { Sidebar } from "./Sidebar";

/** Port of the preview's page chrome: sidebar (signed-in app pages), top bar, main .wrap, footer. */
export function Layout() {
  const user = useAuth((s) => s.user);
  const { pathname } = useLocation();
  const { mode, setMode } = useMode();
  const noside = !user || isPublicPath(pathname);

  // Opening a page of one side makes that side the current mode (switch highlight, "home" links).
  useEffect(() => {
    const side = sideOfPath(pathname);
    if (side && side !== mode && hasSide(user, side)) setMode(side);
  }, [pathname, mode, setMode, user]);

  return (
    <div className={cn("app-shell", noside && "noside")}>
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-indigo-600 px-3 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      {!noside && <Sidebar />}
      <Navbar />
      <AccessBanner />
      <main id="main" className="gut">
        <div className="wrap">
          <Outlet />
        </div>
      </main>
      <footer className="ft gut no-print">
        TechParity AI Audit Suite v2.0 · <Link to="/how-we-score">How we score</Link>
      </footer>
      <HelpChat />
    </div>
  );
}

/** The preview's page header (`PH`): title, subtitle and actions over a bottom border. */
export function PageHeader({
  title,
  description,
  actions,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="ph">
      <div>
        <h1>{title}</h1>
        {description && <p className="cd">{description}</p>}
      </div>
      {actions && <div className="row no-print">{actions}</div>}
    </div>
  );
}

export function EmptyState({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-slate-700 px-6 py-14 text-center">
      <div className="flex size-12 items-center justify-center rounded-full bg-slate-800 text-indigo-300 [&_svg]:size-6">{icon}</div>
      <h2 className="text-base font-semibold text-white">{title}</h2>
      <p className="max-w-md text-sm text-slate-400">{body}</p>
      {action}
    </div>
  );
}
