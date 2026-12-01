import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { Avatar } from "@/components/Avatar";
import { errorMessage } from "@/lib/api";
import { SIDE_LABEL, sideOfPath, userSides } from "@/lib/sides";
import { useAuth } from "@/store/auth";
import { MODE_HOME, useMode, type Mode } from "@/store/mode";

/** The preview's logo (layers mark + "TechParityAI"). */
export function Logo() {
  return (
    <Link to="/" className="logo">
      <span className="mk">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="m12 2 10 5-10 5L2 7z" />
          <path d="m2 17 10 5 10-5" />
          <path d="m2 12 10 5 10-5" />
        </svg>
      </span>
      <span>
        TechParity<span className="ai">AI</span>
      </span>
    </Link>
  );
}

/** Pages without the app sidebar: the public landing page and sign-in. */
export const isPublicPath = (pathname: string) => ["/", "/login"].includes(pathname);

/** Port of the preview's top bar (renderChrome → #nav). */
export function Navbar() {
  const { user, status, logout } = useAuth();
  const setMode = useMode((s) => s.setMode);
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const sides = userSides(user);
  // Shared pages (home, profile, admin, How we score, Tech Search) belong to neither side: nothing is highlighted.
  const pageSide = sideOfPath(pathname);

  // POST /api/auth/logout clears the httpOnly cookie; if that fails the session is still live, so stay signed in.
  // Home first, so a guarded page doesn't bounce to Login (with a "come back here") as the session clears.
  const signOut = async () => {
    navigate("/");
    try {
      await logout();
    } catch (error) {
      toast.error(`Couldn't sign out: ${errorMessage(error)}`);
    }
  };

  const choose = (next: Mode) => {
    setMode(next);
    navigate(MODE_HOME[next]);
  };

  return (
    <header className="nav gut no-print">
      <div className="wrap">
        <span className="navlogo">
          <Logo />
        </span>
        {!user ? (
          <div className="navr">
            {status !== "unknown" && (
              <Link to="/login" className="btn">
                Sign in
              </Link>
            )}
          </div>
        ) : (
          <>
            <span className="grow" />
            <div className="navr">
              {sides.length === 2 ? (
                <div className="seg" role="group" aria-label="Mode">
                  <button type="button" className={pageSide === "seeker" ? "on" : ""} aria-pressed={pageSide === "seeker"} onClick={() => choose("seeker")}>
                    For job seekers
                  </button>
                  <button
                    type="button"
                    className={pageSide === "employer" ? "on cy" : ""}
                    aria-pressed={pageSide === "employer"}
                    onClick={() => choose("employer")}
                  >
                    For employers
                  </button>
                </div>
              ) : sides[0] ? (
                <span className={`badge ${sides[0] === "seeker" ? "b-indigo" : "b-cyan"}`}>{SIDE_LABEL[sides[0]]}</span>
              ) : null}
              <Link to="/profile" className="who" title={`${user.email} · profile and subscription`}>
                <Avatar user={user} />
                {user.name}
              </Link>
              <button type="button" className="btn ghost sm" onClick={() => void signOut()}>
                Sign out
              </button>
            </div>
          </>
        )}
      </div>
    </header>
  );
}
