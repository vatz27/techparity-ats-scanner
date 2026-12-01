import { useEffect, type ReactNode } from "react";
import { Link, Outlet, ScrollRestoration, useLocation } from "react-router-dom";

import { hasSide, sideOfPath } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

import { AccessBanner } from "./AccessBanner";
import { HelpChat } from "./HelpChat";
import { isPublicPath, Navbar } from "./Navbar";
import { Sidebar } from "./Sidebar";

const HASH_TRIES = 20;
const HASH_RETRY_MS = 100;

/** Scrolls to the element a #hash names, retrying briefly while a lazy page renders it. Returns a cancel function. */
export function scrollToHash(hash: string, find: (id: string) => { scrollIntoView: () => void } | null = (id) => document.getElementById(id)) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  if (!hash || hash === "#") return () => undefined;
  const id = decodeURIComponent(hash.slice(1));
  let tries = 0;
  const attempt = () => {
    const target = find(id);
    if (target) target.scrollIntoView();
    else if (tries++ < HASH_TRIES) timer = setTimeout(attempt, HASH_RETRY_MS);
  };
  attempt();
  return () => clearTimeout(timer);
}

/** Port of the preview's page chrome: sidebar (signed-in app pages), top bar, main .wrap, footer. */
export function Layout() {
  const user = useAuth((s) => s.user);
  const { pathname, hash, key } = useLocation();
  const { mode, setMode } = useMode();

  // ScrollRestoration starts each new page at the top (and restores it on Back); a #hash link scrolls to its target.
  useEffect(() => scrollToHash(hash), [hash, key]);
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
      <ScrollRestoration />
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

export function EmptyState({
  icon,
  title,
  body,
  action,
  heading: Heading = "h2",
}: {
  icon: ReactNode;
  title: string;
  body: string;
  action?: ReactNode;
  /** h1 when the empty state is the whole page (404). */
  heading?: "h1" | "h2";
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-slate-700 px-6 py-14 text-center">
      <div className="flex size-12 items-center justify-center rounded-full bg-slate-800 text-indigo-300 [&_svg]:size-6">{icon}</div>
      <Heading className="text-base font-semibold text-white">{title}</Heading>
      <p className="max-w-md text-sm text-slate-400">{body}</p>
      {action}
    </div>
  );
}
