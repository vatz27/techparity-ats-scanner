import {
  Briefcase,
  BriefcaseBusiness,
  ChevronDown,
  CircleHelp,
  CircleUserRound,
  FilePen,
  FileText,
  LayoutDashboard,
  ListChecks,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  ScanSearch,
  SearchCode,
  Settings,
  ShieldCheck,
  SquarePen,
  Target,
  UserRound,
  Users,
  UsersRound,
  Wrench,
  X,
  type LucideIcon,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";

import { focusRing } from "@/components/ui/button";
import { pastelChip, pastelStrip, type Pastel } from "@/components/ui/pastel";
import { isPendingEmployer, userSides } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useShell } from "@/store/shell";

import { Logo } from "./Logo";
import { useSignOut } from "./useSignOut";

export interface SideItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** extra paths that also light this item up */
  match?: RegExp;
}

export interface SideSection {
  title: string;
  icon: LucideIcon;
  /** The group's pastel identity: icon chip, active pill, sub-item rail, top-bar chip. */
  tone: Pastel;
  items: SideItem[];
}

const SEEKER: SideSection = {
  title: "Job seeker",
  icon: UserRound,
  tone: "lavender",
  items: [
    { to: "/dashboard", label: "Application Hub", icon: LayoutDashboard, match: /^\/(dashboard|audits\/\d+)(\/|$)|^\/resumes\/\d+\/review/ },
    { to: "/audits/new", label: "New audit", icon: ScanSearch },
    { to: "/triage", label: "Triage", icon: ListChecks },
    { to: "/resumes/new", label: "Resume builder", icon: FilePen, match: /^\/resumes\/(new|\d+\/edit)/ },
    { to: "/openings", label: "Job openings", icon: BriefcaseBusiness },
  ],
};

const EMPLOYER: SideSection = {
  title: "Employer",
  icon: Briefcase,
  tone: "mint",
  items: [
    { to: "/hiring", label: "Hiring dashboard", icon: LayoutDashboard, match: /^\/hiring\/?$|^\/hiring\/jobs\/\d+\/review/ },
    { to: "/hiring/jobs/new", label: "New job opening", icon: SquarePen, match: /^\/hiring\/jobs\/(new|\d+\/edit)/ },
    { to: "/hire", label: "Talent Match", icon: Target, match: /^\/hire\/?$/ },
    { to: "/hire/candidates", label: "Candidate pool", icon: UsersRound },
  ],
};

/** Shared tools, for every signed-in account whatever its side. */
const TOOLS: SideSection = {
  title: "Tools",
  icon: Wrench,
  tone: "peach",
  items: [{ to: "/tech-search", label: "Tech Search", icon: SearchCode }],
};

const ADMIN: SideSection = {
  title: "Admin",
  icon: ShieldCheck,
  tone: "rose",
  items: [
    { to: "/admin/users", label: "User management", icon: Users },
    { to: "/admin/settings", label: "Settings", icon: Settings },
    { to: "/srs", label: "SRS", icon: FileText },
  ],
};

/** Sidebar sections for an account: each side it has, the shared tools, then Admin for admins. */
export function sidebarSections(user: Parameters<typeof userSides>[0] & { role?: string }): SideSection[] {
  const sides = userSides(user);
  const out: SideSection[] = [];
  if (sides.includes("seeker")) out.push(SEEKER);
  if (sides.includes("employer") || isPendingEmployer(user)) out.push(EMPLOYER);
  if (sides.length > 0) out.push(TOOLS);
  if (user?.is_admin || user?.role === "admin") out.push(ADMIN);
  return out;
}

export function isItemActive(item: SideItem, pathname: string): boolean {
  if (item.match) return item.match.test(pathname);
  return pathname === item.to || pathname.startsWith(`${item.to}/`);
}

/** Pages that aren't a sidebar item, or are a nested page of one, by their own name. */
const PAGE_TITLES: [RegExp, string][] = [
  [/^\/profile\/?$/, "Profile"],
  [/^\/how-we-score\/?$/, "How we score"],
  [/^\/resumes\/\d+\/review/, "Resume review"],
  [/^\/resumes\/\d+\/edit/, "Edit resume"],
  [/^\/audits\/\d+/, "Audit report"],
  [/^\/openings\/\d+/, "Job opening"],
  [/^\/hiring\/jobs\/\d+\/review/, "Job description review"],
  [/^\/hiring\/jobs\/\d+\/edit/, "Edit job opening"],
  [/^\/admin\/users\/\d+/, "User details"],
];

/** The sidebar group a route belongs to (its pastel chip shows in the top bar); null for shared pages. */
export function pageSection(pathname: string): SideSection | null {
  return [SEEKER, EMPLOYER, TOOLS, ADMIN].find((s) => s.items.some((i) => isItemActive(i, pathname))) ?? null;
}

/** The top bar's title for a route. */
export function pageTitle(pathname: string): string {
  const named = PAGE_TITLES.find(([re]) => re.test(pathname));
  if (named) return named[1];
  const item = [SEEKER, EMPLOYER, TOOLS, ADMIN].flatMap((s) => s.items).find((i) => isItemActive(i, pathname));
  return item?.label ?? "Skora";
}

const rowBase = `flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${focusRing}`;

/** The app sidebar for the signed-in user. */
export function Sidebar() {
  const user = useAuth((s) => s.user);
  const { pathname } = useLocation();
  if (!user) return null;
  return <SidebarView sections={sidebarSections(user)} pathname={pathname} />;
}

/**
 * Brand, grouped navigation (each group folds), and the footer links. Docked on a desktop, where it can fold to an
 * icon rail (Cmd/Ctrl+B); a drawer below lg.
 */
export function SidebarView({ sections, pathname }: { sections: SideSection[]; pathname: string }) {
  const { collapsed, drawerOpen, closedGroups, toggleCollapsed, setDrawerOpen, toggleGroup } = useShell();
  const signOut = useSignOut();
  const close = () => setDrawerOpen(false);
  // Rail = icons only, desktop only; the drawer always shows labels.
  const rail = collapsed;
  const label = cn("truncate", rail && "lg:sr-only");

  return (
    <aside
      id="app-sidebar"
      aria-label="App"
      className={cn(
        "no-print fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-line bg-surface transition-[transform,width] duration-200",
        rail ? "lg:w-16" : "lg:w-64",
        drawerOpen ? "translate-x-0 shadow-pop" : "max-lg:invisible max-lg:-translate-x-full",
      )}
    >
      <div className={cn("flex h-14 shrink-0 items-center justify-between gap-2 border-b border-line px-4", rail && "lg:justify-center lg:px-0")}>
        <Logo compact={rail} />
        <button type="button" onClick={close} aria-label="Close menu" className={cn("rounded-md p-1.5 text-muted hover:bg-subtle hover:text-fg lg:hidden", focusRing)}>
          <X className="size-5" aria-hidden />
        </button>
      </div>

      <nav aria-label="Main" className={cn("flex-1 space-y-1 overflow-y-auto px-3 py-3", rail && "lg:px-2")}>
        {sections.map((section, index) => {
          const open = !closedGroups.includes(section.title);
          const listId = `nav-group-${section.title.toLowerCase().replace(/\s+/g, "-")}`;
          const SectionIcon = section.icon;
          const hasActive = section.items.some((i) => isItemActive(i, pathname));
          return (
            <div key={section.title} className={cn(rail && index > 0 && "lg:border-t lg:border-line lg:pt-1")}>
              <button
                type="button"
                aria-expanded={open}
                aria-controls={listId}
                onClick={() => toggleGroup(section.title)}
                className={cn(rowBase, "px-2 text-fg hover:bg-subtle", hasActive && "font-semibold", rail && "lg:hidden")}
              >
                <span className={cn("flex size-7 shrink-0 items-center justify-center rounded-md", pastelChip[section.tone])}>
                  <SectionIcon className="size-4" aria-hidden />
                </span>
                <span className="flex-1 truncate text-left">{section.title}</span>
                <ChevronDown className={cn("size-4 shrink-0 text-muted transition-transform", open && "rotate-180")} aria-hidden />
              </button>
              {/* The rail always lists every item, whatever the fold state. */}
              <ul
                id={listId}
                hidden={!open}
                className={cn("mb-1 ml-[21px] mt-0.5 space-y-0.5 border-l-2 pl-2", pastelStrip[section.tone], rail && "lg:!block lg:ml-0 lg:border-0 lg:pl-0")}
              >
                {section.items.map((item) => {
                  const on = isItemActive(item, pathname);
                  const ItemIcon = item.icon;
                  // Real links, so an item can be opened in a new tab.
                  return (
                    <li key={item.to}>
                      <Link
                        to={item.to}
                        onClick={close}
                        title={rail ? item.label : undefined}
                        aria-current={on ? "page" : undefined}
                        className={cn(
                          rowBase,
                          "py-1.5 hover:no-underline",
                          rail && "lg:justify-center lg:px-0 lg:py-2",
                          on ? cn("font-semibold", pastelChip[section.tone]) : "text-body hover:bg-subtle hover:text-fg",
                        )}
                      >
                        <ItemIcon className="size-4 shrink-0" aria-hidden />
                        <span className={label}>{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>

      <div className={cn("shrink-0 space-y-0.5 border-t border-line px-3 py-3", rail && "lg:px-2")}>
        {(
          [
            ["/how-we-score", "How we score", CircleHelp],
            ["/profile", "Profile and settings", CircleUserRound],
          ] as const
        ).map(([to, text, Icon]) => {
          const on = pathname === to;
          return (
            <Link
              key={to}
              to={to}
              onClick={close}
              title={rail ? text : undefined}
              aria-current={on ? "page" : undefined}
              className={cn(
                rowBase,
                "py-1.5 hover:no-underline",
                rail && "lg:justify-center lg:px-0",
                on ? "bg-primary-soft text-primary-soft-fg" : "text-body hover:bg-subtle hover:text-fg",
              )}
            >
              <Icon className="size-4 shrink-0" aria-hidden />
              <span className={label}>{text}</span>
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => void signOut()}
          title={rail ? "Sign out" : undefined}
          className={cn(rowBase, "py-1.5 text-body hover:bg-subtle hover:text-fg", rail && "lg:justify-center lg:px-0")}
        >
          <LogOut className="size-4 shrink-0" aria-hidden />
          <span className={label}>Sign out</span>
        </button>
        <button
          type="button"
          onClick={toggleCollapsed}
          aria-label={rail ? "Expand sidebar" : "Collapse sidebar"}
          aria-keyshortcuts="Meta+B Control+B"
          title={rail ? "Expand sidebar (⌘B)" : undefined}
          className={cn(
            rowBase,
            "mt-2 hidden border border-dashed border-line py-1.5 text-xs text-muted hover:bg-subtle hover:text-fg lg:flex",
            rail && "lg:justify-center lg:border-0 lg:px-0",
          )}
        >
          {rail ? <PanelLeftOpen className="size-4 shrink-0" aria-hidden /> : <PanelLeftClose className="size-4 shrink-0" aria-hidden />}
          <span className={label}>
            Collapse sidebar <kbd className="ml-1 rounded border border-line bg-subtle px-1 font-sans text-[11px]">⌘B</kbd>
          </span>
        </button>
      </div>
    </aside>
  );
}
