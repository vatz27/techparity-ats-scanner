import { CircleUserRound, FileText, Layers, LogOut, Menu, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";

import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

interface NavItem {
  to: string;
  label: string;
  admin?: boolean;
}

const APP_LINKS: NavItem[] = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/audits/new", label: "New Audit" },
  { to: "/triage", label: "Triage" },
  { to: "/tech-search", label: "Tech Search" },
  { to: "/admin/users", label: "User management", admin: true },
  { to: "/admin/settings", label: "Settings", admin: true },
];

const linkClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    "rounded-md px-3 py-2 text-sm font-medium transition-colors",
    isActive ? "bg-slate-800 text-white" : "text-slate-300 hover:bg-slate-800/70 hover:text-white",
  );

export function Logo() {
  return (
    <Link to="/" className="flex items-center gap-3 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
      <span className="flex size-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-lg shadow-indigo-500/30">
        <Layers className="size-5" aria-hidden />
      </span>
      <span className="text-lg font-bold tracking-tight text-white">
        TechParity<span className="text-indigo-400">AI</span>
      </span>
    </Link>
  );
}

export function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const links = user ? APP_LINKS.filter((l) => !l.admin || user.role === "admin") : [];

  const signOut = () => {
    logout();
    setOpen(false);
    navigate("/");
  };

  const navLinks = (
    <>
      {links.map((link) => (
        <NavLink key={link.to} to={link.to} className={linkClass} onClick={() => setOpen(false)}>
          {link.label}
        </NavLink>
      ))}
      {user?.role === "admin" && (
        <NavLink to="/srs" className={linkClass} onClick={() => setOpen(false)}>
          <span className="inline-flex items-center gap-1.5">
            <FileText className="size-4" aria-hidden />
            SRS
          </span>
        </NavLink>
      )}
    </>
  );

  return (
    <header className="no-print sticky top-0 z-40 border-b border-slate-800 bg-slate-950/85 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Logo />
        <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
          {navLinks}
        </nav>
        <div className="hidden items-center gap-3 md:flex">
          {user ? (
            <>
              <NavLink
                to="/profile"
                title={`${user.email} · profile and subscription`}
                className={({ isActive }) =>
                  cn(
                    "inline-flex max-w-[200px] items-center gap-1.5 rounded-md px-2 py-1.5 text-sm transition-colors",
                    isActive ? "bg-slate-800 text-white" : "text-slate-300 hover:bg-slate-800/70 hover:text-white",
                  )
                }
              >
                <CircleUserRound className="size-4 shrink-0" aria-hidden />
                <span className="truncate">{user.name}</span>
              </NavLink>
              <Button variant="ghost" size="sm" onClick={signOut}>
                <LogOut aria-hidden />
                Sign out
              </Button>
            </>
          ) : (
            <>
              <Link to="/login" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                Log in
              </Link>
              <Link to="/register" className={buttonVariants({ size: "sm" })}>
                Sign up
              </Link>
            </>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="md:hidden"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <X /> : <Menu />}
        </Button>
      </div>
      {open && (
        <nav aria-label="Mobile" className="flex flex-col gap-1 border-t border-slate-800 px-4 py-3 md:hidden">
          {navLinks}
          {user && (
            <NavLink to="/profile" className={linkClass} onClick={() => setOpen(false)}>
              My profile
            </NavLink>
          )}
          {user ? (
            <Button variant="ghost" className="justify-start" onClick={signOut}>
              <LogOut aria-hidden />
              Sign out ({user.name})
            </Button>
          ) : (
            <>
              <NavLink to="/login" className={linkClass} onClick={() => setOpen(false)}>
                Log in
              </NavLink>
              <NavLink to="/register" className={linkClass} onClick={() => setOpen(false)}>
                Sign up
              </NavLink>
            </>
          )}
        </nav>
      )}
    </header>
  );
}
