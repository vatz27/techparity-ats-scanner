import type { ReactNode } from "react";
import { Outlet } from "react-router-dom";

import { AccessBanner } from "./AccessBanner";
import { HelpChat } from "./HelpChat";
import { Navbar } from "./Navbar";

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-indigo-600 px-3 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <Navbar />
      <AccessBanner />
      <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <Outlet />
      </main>
      <HelpChat />
      <footer className="no-print border-t border-slate-800 py-6 text-center text-xs text-slate-500">
        TechParity AI Audit Suite v2.0 · Deterministic scan engine, no data sent to third parties
      </footer>
    </div>
  );
}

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
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-slate-800 pb-5">
      <div className="min-w-0 space-y-1">
        <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">{title}</h1>
        {description && <p className="text-sm text-slate-400">{description}</p>}
      </div>
      {actions && <div className="no-print flex flex-wrap items-center gap-2">{actions}</div>}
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
