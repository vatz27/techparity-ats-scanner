import { CircleHelp, CircleUserRound, LogOut, Menu, Moon, PanelLeft, Sun } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { Avatar } from "@/components/Avatar";
import { buttonVariants, focusRing } from "@/components/ui/button";
import { Badge } from "@/components/ui/primitives";
import { popoverPanel } from "@/components/ui/page";
import { pastelChip } from "@/components/ui/pastel";
import { SIDE_LABEL, sideOfPath, userSides } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { MODE_HOME, useMode, type Mode } from "@/store/mode";
import { toggleSidebar, useShell } from "@/store/shell";
import { useTheme } from "@/store/theme";

import { Logo } from "./Logo";
import { pageSection, pageTitle } from "./Sidebar";
import { useSignOut } from "./useSignOut";

export { Logo };

/** Pages without the app sidebar: the public landing page and sign-in. */
export const isPublicPath = (pathname: string) => ["/", "/login"].includes(pathname);

const iconBtn = `inline-flex size-9 items-center justify-center rounded-md text-muted transition-colors hover:bg-subtle hover:text-fg ${focusRing}`;

/** Light/dark switch; the choice is remembered (store/theme.ts). */
export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const dark = theme === "dark";
  return (
    <button type="button" className={iconBtn} onClick={toggle} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} title={dark ? "Light theme" : "Dark theme"}>
      {dark ? <Sun className="size-[18px]" aria-hidden /> : <Moon className="size-[18px]" aria-hidden />}
    </button>
  );
}

/** Job seeker / Employer switch for accounts with both sides (store/mode.ts); a plain badge for one side. */
function ModeSwitch() {
  const user = useAuth((s) => s.user);
  const setMode = useMode((s) => s.setMode);
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const sides = userSides(user);
  // Shared pages (home, profile, admin, How we score, Tech Search) belong to neither side: nothing is highlighted.
  const pageSide = sideOfPath(pathname);

  const choose = (next: Mode) => {
    setMode(next);
    navigate(MODE_HOME[next]);
  };

  if (sides.length === 1 && sides[0]) return <Badge tone={sides[0] === "seeker" ? "lavender" : "mint"}>{SIDE_LABEL[sides[0]]}</Badge>;
  if (sides.length !== 2) return null;
  const segment = (side: Mode, short: string, full: string) => {
    const on = pageSide === side;
    return (
      <button
        type="button"
        aria-pressed={on}
        onClick={() => choose(side)}
        className={cn(
          "rounded-full px-3 py-1 text-xs font-semibold transition-colors",
          focusRing,
          on ? cn(pastelChip[side === "seeker" ? "lavender" : "mint"], "shadow-card") : "text-muted hover:text-fg",
        )}
      >
        <span className="sm:hidden">{short}</span>
        <span className="hidden sm:inline">{full}</span>
      </button>
    );
  };
  return (
    <div role="group" aria-label="Mode" className="inline-flex rounded-full border border-line bg-subtle p-0.5">
      {segment("seeker", "Job seeker", "For job seekers")}
      {segment("employer", "Employer", "For employers")}
    </div>
  );
}

/** Avatar button with the account's name, email, profile link and sign out. */
function UserMenu() {
  const user = useAuth((s) => s.user);
  const signOut = useSignOut();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const { pathname } = useLocation();

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      ref.current?.querySelector<HTMLButtonElement>("button")?.focus();
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!user) return null;
  const item = `flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-sm text-body hover:bg-subtle hover:text-fg hover:no-underline ${focusRing}`;
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${user.name}`}
        onClick={() => setOpen((o) => !o)}
        className={cn("flex items-center gap-2 rounded-full p-0.5 pr-0.5 hover:bg-subtle md:pr-3", focusRing)}
      >
        <Avatar user={user} size="sm" className="size-8" />
        <span className="hidden max-w-[10rem] truncate text-sm font-medium text-fg md:inline">{user.name}</span>
      </button>
      {open && (
        <div role="menu" aria-label="Account" className={cn(popoverPanel, "w-64")}>
          <div className="border-b border-line px-2.5 pb-2.5 pt-1.5">
            <p className="truncate text-sm font-semibold text-fg">{user.name}</p>
            <p className="truncate text-xs text-muted">{user.email}</p>
          </div>
          <div className="pt-1.5">
            <Link role="menuitem" to="/profile" className={item}>
              <CircleUserRound className="size-4 text-muted" aria-hidden />
              Profile and subscription
            </Link>
            <Link role="menuitem" to="/how-we-score" className={item}>
              <CircleHelp className="size-4 text-muted" aria-hidden />
              How we score
            </Link>
            <button role="menuitem" type="button" className={item} onClick={() => void signOut()}>
              <LogOut className="size-4 text-muted" aria-hidden />
              Sign out
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

/** Current page title, after its sidebar group's pastel chip (e.g. a mint "Employer" chip on the Hiring dashboard). */
function PageTitle({ pathname }: { pathname: string }) {
  const section = pageSection(pathname);
  const Icon = section?.icon;
  return (
    <div className="hidden min-w-0 items-center gap-2.5 sm:flex">
      {section && Icon && (
        <span className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold", pastelChip[section.tone])}>
          <Icon className="size-3.5" aria-hidden />
          {section.title}
        </span>
      )}
      <p className="min-w-0 truncate text-[15px] font-semibold text-fg">{pageTitle(pathname)}</p>
    </div>
  );
}

/** The slim top bar: sidebar toggle and page title on app pages (the logo on public pages), then mode, theme, account. */
export function Navbar({ withSidebar }: { withSidebar: boolean }) {
  const { user, status } = useAuth();
  const { pathname } = useLocation();
  const drawerOpen = useShell((s) => s.drawerOpen);

  return (
    <header className="no-print sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-line bg-surface/95 px-4 backdrop-blur supports-[backdrop-filter]:bg-surface/85 lg:px-6">
      {withSidebar ? (
        <>
          <button type="button" className={cn(iconBtn, "lg:hidden")} onClick={toggleSidebar} aria-label="Open menu" aria-controls="app-sidebar" aria-expanded={drawerOpen}>
            <Menu className="size-5" aria-hidden />
          </button>
          <button
            type="button"
            className={cn(iconBtn, "hidden lg:inline-flex")}
            onClick={toggleSidebar}
            aria-label="Toggle sidebar"
            aria-controls="app-sidebar"
            aria-keyshortcuts="Meta+B Control+B"
            title="Toggle sidebar (⌘B)"
          >
            <PanelLeft className="size-[18px]" aria-hidden />
          </button>
          <span className="hidden h-5 w-px bg-line sm:block" aria-hidden />
          <PageTitle pathname={pathname} />
        </>
      ) : (
        <Logo nameFromSm={!!user} />
      )}
      <span className="flex-1" />
      <div className="flex items-center gap-1.5 sm:gap-2.5">
        {user && <ModeSwitch />}
        <ThemeToggle />
        {user ? (
          <UserMenu />
        ) : (
          status !== "unknown" && (
            <Link to="/login" className={buttonVariants({ size: "sm" })}>
              Sign in
            </Link>
          )
        )}
      </div>
    </header>
  );
}
