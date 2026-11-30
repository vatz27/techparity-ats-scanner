import { Fragment } from "react";
import { useLocation, useNavigate } from "react-router-dom";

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
    { to: "/dashboard", label: "Application Hub", match: /^\/(dashboard|audits|triage)(\/|$)|^\/resumes\/\d+\/review/ },
    { to: "/resumes/new", label: "Resume builder", match: /^\/resumes\/(new|\d+\/edit)/ },
    { to: "/tech-search", label: "Tech Search" },
  ],
};

const EMPLOYER: SideSection = {
  title: "Employer",
  items: [
    { to: "/hiring", label: "Hiring dashboard", match: /^\/hiring\/?$|^\/hiring\/jobs\/\d+\/review|^\/hire(\/|$)/ },
    { to: "/hiring/jobs/new", label: "New job opening", match: /^\/hiring\/jobs\/(new|\d+\/edit)/ },
  ],
};

const ADMIN: SideSection = {
  title: "Admin",
  items: [
    { to: "/admin/users", label: "User management" },
    { to: "/admin/settings", label: "Settings" },
    { to: "/srs", label: "SRS" },
  ],
};

/** Sidebar sections for an account: each side it has, then Admin for admins. */
export function sidebarSections(user: Parameters<typeof userSides>[0] & { role?: string }): SideSection[] {
  const sides = userSides(user);
  const out: SideSection[] = [];
  if (sides.includes("seeker")) out.push(SEEKER);
  if (sides.includes("employer")) out.push(EMPLOYER);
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
  const navigate = useNavigate();
  if (!user) return null;
  return (
    <aside className="side no-print" aria-label="App">
      <div className="sidelogo">
        <Logo />
      </div>
      {sidebarSections(user).map((section) => (
        <Fragment key={section.title}>
          <div className="h">{section.title}</div>
          {section.items.map((item) => {
            const on = isItemActive(item, pathname);
            return (
              <button key={item.to} type="button" className={cn("it", on && "on")} aria-current={on ? "page" : undefined} onClick={() => navigate(item.to)}>
                <span>{item.label}</span>
              </button>
            );
          })}
        </Fragment>
      ))}
    </aside>
  );
}
