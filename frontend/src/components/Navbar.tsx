import { FileText, Layers, LogOut, Menu, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { Avatar } from "@/components/Avatar";
import { Button, buttonVariants } from "@/components/ui/button";
import { errorMessage } from "@/lib/api";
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
  const { user, status, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const links = user ? APP_LINKS.filter((l) => !l.admin || user.role === "admin") : [];

  // POST /api/auth/logout clears the httpOnly cookie; if that fails the session is still live, so stay signed in.
  // Home first, so a guarded page doesn't bounce to Login (with a "come back here") as the session clears.
  const signOut = async () => {
    setSigningOut(true);
    setOpen(false);
    navigate("/");
    try {
      await logout();
    } catch (error) {
      toast.error(`Couldn't sign out: ${errorMessage(error)}`);
    } finally {
      setSigningOut(false);
    }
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
                <Avatar user={user} />
                <span className="truncate">{user.name}</span>
              </NavLink>
              <Button variant="ghost" size="sm" loading={signingOut} onClick={signOut}>
                {!signingOut && <LogOut aria-hidden />}
                Sign out
              </Button>
            </>
          ) : status === "unknown" ? (
            <span className="h-9 w-24 animate-pulse rounded-md bg-slate-800/70" aria-hidden />
          ) : (
            <Link to="/login" className={buttonVariants({ size: "sm" })}>
              Sign in
            </Link>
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
              <span className="inline-flex items-center gap-2">
                <Avatar user={user} />
                My profile
              </span>
            </NavLink>
          )}
          {user ? (
            <Button variant="ghost" className="justify-start" loading={signingOut} onClick={signOut}>
              {!signingOut && <LogOut aria-hidden />}
              Sign out ({user.name})
            </Button>
          ) : (
            status === "signed_out" && (
              <NavLink to="/login" className={linkClass} onClick={() => setOpen(false)}>
                Sign in
              </NavLink>
            )
          )}
        </nav>
      )}
    </header>
  );
}
