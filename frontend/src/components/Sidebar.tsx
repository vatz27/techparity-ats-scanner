import { Fragment } from "react";
import { Link, useLocation } from "react-router-dom";

import { Logo } from "@/components/Navbar";
import { userSides } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

export interface SideItem {
  to: string;
  label: string;
  /** extra paths that also light this item up */
  match?: RegExp;
}

export interface SideSection {
  title: string;
  items: SideItem[];
}

const SEEKER: SideSection = {
  title: "Job seeker",
  items: [
    { to: "/dashboard", label: "Application Hub", match: /^\/(dashboard|audits\/\d+)(\/|$)|^\/resumes\/\d+\/review/ },
    { to: "/audits/new", label: "New audit" },
    { to: "/triage", label: "Triage" },
    { to: "/resumes/new", label: "Resume builder", match: /^\/resumes\/(new|\d+\/edit)/ },
    { to: "/openings", label: "Job openings" },
  ],
};

const EMPLOYER: SideSection = {
  title: "Employer",
  items: [
    { to: "/hiring", label: "Hiring dashboard", match: /^\/hiring\/?$|^\/hiring\/jobs\/\d+\/review/ },
    { to: "/hiring/jobs/new", label: "New job opening", match: /^\/hiring\/jobs\/(new|\d+\/edit)/ },
    { to: "/hire", label: "Talent Match", match: /^\/hire\/?$/ },
    { to: "/hire/candidates", label: "Candidate pool" },
  ],
};

/** Shared tools, for every signed-in account whatever its side. */
const TOOLS: SideSection = {
  title: "Tools",
  items: [{ to: "/tech-search", label: "Tech Search" }],
};

const ADMIN: SideSection = {
  title: "Admin",
  items: [
    { to: "/admin/users", label: "User management" },
    { to: "/admin/settings", label: "Settings" },
    { to: "/srs", label: "SRS" },
  ],
};

/** Sidebar sections for an account: each side it has, the shared tools, then Admin for admins. */
export function sidebarSections(user: Parameters<typeof userSides>[0] & { role?: string }): SideSection[] {
  const sides = userSides(user);
  const out: SideSection[] = [];
  if (sides.includes("seeker")) out.push(SEEKER);
  if (sides.includes("employer")) out.push(EMPLOYER);
  if (sides.length > 0) out.push(TOOLS);
  if (user?.is_admin || user?.role === "admin") out.push(ADMIN);
  return out;
}

export function isItemActive(item: SideItem, pathname: string): boolean {
  if (item.match) return item.match.test(pathname);
  return pathname === item.to || pathname.startsWith(`${item.to}/`);
}

/** Port of the preview's sidebar (renderChrome → #pbar): logo, then each side's items, then Admin. */
export function Sidebar() {
  const user = useAuth((s) => s.user);
  const { pathname } = useLocation();
  if (!user) return null;
  return <SidebarView sections={sidebarSections(user)} pathname={pathname} />;
}

export function SidebarView({ sections, pathname }: { sections: SideSection[]; pathname: string }) {
  return (
    <aside className="side no-print" aria-label="App">
      <div className="sidelogo">
        <Logo />
      </div>
      {sections.map((section) => (
        <Fragment key={section.title}>
          <div className="h">{section.title}</div>
          {section.items.map((item) => {
            const on = isItemActive(item, pathname);
            // Real links, so an item can be opened in a new tab. Inline: the global a:hover underline stays off.
            return (
              <Link key={item.to} to={item.to} className={cn("it", on && "on")} style={{ textDecoration: "none" }} aria-current={on ? "page" : undefined}>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </Fragment>
      ))}
    </aside>
  );
}
