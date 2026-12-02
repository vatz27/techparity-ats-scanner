import { useEffect } from "react";
import { Link, Outlet, ScrollRestoration, useLocation } from "react-router-dom";

import { hasSide, sideOfPath } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";
import { toggleSidebar, useShell } from "@/store/shell";

import { AccessBanner } from "./AccessBanner";
import { HelpChat, hasRightRail } from "./HelpChat";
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

/** The app shell: sidebar (signed-in app pages), top bar, trial banner, main content, footer and the help button. */
export function Layout() {
  const user = useAuth((s) => s.user);
  const { pathname, hash, key } = useLocation();
  const { mode, setMode } = useMode();
  const { collapsed, drawerOpen, setDrawerOpen } = useShell();

  // ScrollRestoration starts each new page at the top (and restores it on Back); a #hash link scrolls to its target.
  useEffect(() => scrollToHash(hash), [hash, key]);
  const withSidebar = !!user && !isPublicPath(pathname);

  // Opening a page of one side makes that side the current mode (switch highlight, "home" links).
  useEffect(() => {
    const side = sideOfPath(pathname);
    if (side && side !== mode && hasSide(user, side)) setMode(side);
  }, [pathname, mode, setMode, user]);

  // A new page closes the phone drawer.
  useEffect(() => setDrawerOpen(false), [pathname, setDrawerOpen]);

  // Cmd/Ctrl+B toggles the sidebar, except while typing (the rich-text editor uses Ctrl+B for bold); Esc closes the drawer.
  useEffect(() => {
    if (!withSidebar) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && useShell.getState().drawerOpen) setDrawerOpen(false);
      if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey || e.key.toLowerCase() !== "b" || isTyping(e.target)) return;
      e.preventDefault();
      toggleSidebar();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [withSidebar, setDrawerOpen]);

  return (
    <div className="min-h-screen bg-canvas text-body">
      <a
        href="#main"
        className="sr-only z-[60] rounded-md bg-primary px-3 py-2 text-primary-fg focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      {withSidebar && <Sidebar />}
      {withSidebar && drawerOpen && <div aria-hidden className="fixed inset-0 z-40 bg-overlay/40 lg:hidden" onClick={() => setDrawerOpen(false)} />}
      <div className={cn("flex min-h-screen min-w-0 flex-col transition-[padding] duration-200", withSidebar && (collapsed ? "lg:pl-16" : "lg:pl-64"))}>
        <Navbar withSidebar={withSidebar} />
        <AccessBanner />
        <main id="main" className="flex-1 px-4 pb-28 pt-6 lg:px-8 lg:pt-8">
          <div className="mx-auto w-full max-w-[1280px]">
            <Outlet />
          </div>
        </main>
        <footer className="no-print border-t border-line px-4 py-4 text-center text-xs text-muted">
          TechParity Audit Suite v2.0 ·{" "}
          <Link to="/how-we-score" className="text-link">
            How we score
          </Link>
        </footer>
      </div>
      <HelpChat avoidRail={hasRightRail(pathname)} contentStart={withSidebar ? (collapsed ? "collapsed" : "sidebar") : "edge"} />
      <ScrollRestoration />
    </div>
  );
}

/** True when a key press is going into a text field or an editable area. */
function isTyping(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

export { EmptyState, PageHeader } from "./ui/page";
