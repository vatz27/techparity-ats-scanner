import { AlertTriangle, Briefcase, KeyRound, Loader2, LockKeyhole, RefreshCw, Search } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { SkoraMark } from "@/components/Logo";
import { Button, focusRing } from "@/components/ui/button";
import { Card, Input, Label, Skeleton } from "@/components/ui/primitives";
import { errorMessage, safeNext, signInUrl } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import type { AuthProvider } from "@/lib/types";
import { homeFor, rememberSignUpSide, SIDE_HOME, sideOfPath, type Side } from "@/lib/sides";
import { cn } from "@/lib/utils";
import { useProviders, type ProvidersState } from "@/lib/useDemoLogin";
import { useAuth } from "@/store/auth";
import { useMode } from "@/store/mode";

const SIGN_IN_FAILED = "Sign-in didn't complete. Please try again.";

/** The ?error= codes the API's sign-in callback redirects back with. */
const SIGN_IN_ERRORS: Record<string, string> = {
  cancelled: "Sign-in was cancelled. Try again whenever you're ready.",
  unverified_email: "Your Google account's email address isn't verified yet. Verify it with Google, then try again.",
  inactive: "This account is inactive. Ask an administrator to reactivate it.",
  failed: SIGN_IN_FAILED,
  not_configured: "Google sign-in isn't configured on this server yet. Ask an administrator to set it up.",
};

/** Friendly text for a sign-in error code; null when there is none. Unknown codes get the generic message. */
export function signInErrorMessage(code: string | null): string | null {
  if (!code) return null;
  return SIGN_IN_ERRORS[code] ?? SIGN_IN_FAILED;
}

/** Google's "G" mark, inline so the button needs no external image. */
function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="size-5 shrink-0" aria-hidden focusable="false">
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
      <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
      <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
    </svg>
  );
}

/** "Continue with <provider>": a full-page navigation to the API, which sends the browser on to the provider. */
function ProviderButton({ provider, next, side }: { provider: AuthProvider; next: string; side: Side }) {
  const [leaving, setLeaving] = useState(false);
  const google = provider.id === "google";
  const go = () => {
    setLeaving(true);
    rememberSignUpSide(side);
    const target = landingFor(side, next);
    // No target: the API picks the landing from the account's side (employer-only accounts go to /hiring).
    window.location.assign(target ? signInUrl(provider, target) : provider.login_url);
  };
  return (
    <button
      type="button"
      onClick={go}
      disabled={leaving}
      aria-busy={leaving || undefined}
      className={
        google
          ? `flex h-11 w-full items-center justify-center gap-3 rounded-full border border-[#747775] bg-white px-4 text-sm font-medium text-[#1f1f1f] shadow-card transition-colors hover:bg-[#f2f2f2] disabled:opacity-70 ${focusRing}`
          : `flex h-11 w-full items-center justify-center gap-3 rounded-full border border-line-strong bg-surface px-4 text-sm font-semibold text-fg transition-colors hover:bg-subtle disabled:opacity-70 ${focusRing}`
      }
    >
      {leaving ? <Loader2 className="size-5 animate-spin" aria-hidden /> : google ? <GoogleMark /> : <KeyRound className="size-5" aria-hidden />}
      Continue with {provider.name}
    </button>
  );
}

/** Local dev and QA only: sign in as any email, no provider. The API refuses it unless dev login is on. */
function DevLoginForm({ onSignIn }: { onSignIn: (email: string, name: string) => Promise<void> }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const address = email.trim();
    if (!/^\S+@\S+\.\S+$/.test(address)) {
      setError("Enter an email address");
      return;
    }
    setError(null);
    setBusy(true);
    try {
      await onSignIn(address, name.trim() || address.split("@")[0]!);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="dev-login-heading" className="space-y-4">
      <div className="relative text-center text-xs font-medium text-warning-fg">
        <span id="dev-login-heading" className="relative z-10 bg-surface px-2">
          Dev login (local only)
        </span>
        <span className="absolute inset-x-0 top-1/2 h-px bg-line" aria-hidden />
      </div>
      <form className="space-y-3 rounded-lg border border-dashed border-warning/40 bg-warning-soft/40 p-4" onSubmit={submit} noValidate>
        <p className="text-xs text-muted">For local development and QA. The API only accepts it when dev login is turned on.</p>
        <div className="space-y-1.5">
          <Label htmlFor="dev-email">Email</Label>
          <Input id="dev-email" type="email" autoComplete="off" value={email} aria-invalid={!!error} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="dev-name">Name</Label>
          <Input id="dev-name" autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        {DEMO && (
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Seeded demo accounts">
            {DEMO.accounts.map((account) => (
              <button
                key={account.email}
                type="button"
                title={`${account.role}. ${account.state}`}
                className={`max-w-full truncate rounded-md border border-line-strong bg-surface px-2 py-1 font-mono text-[11px] text-body transition-colors hover:bg-subtle hover:text-fg ${focusRing}`}
                onClick={() => {
                  setEmail(account.email);
                  setName(account.name);
                }}
              >
                {account.email}
              </button>
            ))}
          </div>
        )}
        {error && (
          <p role="alert" className="text-xs text-danger-fg">
            {error}
          </p>
        )}
        <Button type="submit" variant="secondary" className="w-full" loading={busy}>
          Dev sign in
        </Button>
      </form>
    </section>
  );
}

function Providers({ state, next, side, onRetry }: { state: ProvidersState; next: string; side: Side; onRetry: () => void }) {
  if (state.status === "loading") return <Skeleton className="h-12 w-full" aria-label="Loading sign-in options" />;
  if (state.status === "error")
    return (
      <div className="space-y-3 rounded-lg border border-line bg-subtle p-4 text-sm text-body">
        <p>{state.message}</p>
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RefreshCw aria-hidden />
          Try again
        </Button>
      </div>
    );
  if (state.data.providers.length === 0)
    return (
      <div className="space-y-1 rounded-lg border border-line bg-subtle p-4 text-sm">
        <p className="font-semibold text-fg">Sign-in isn't set up yet</p>
        <p className="text-muted">
          No sign-in provider is configured on this server. An administrator needs to add the Google sign-in credentials to the
          API's settings, then reload this page.
        </p>
      </div>
    );
  return (
    <div className="space-y-3">
      {state.data.providers.map((provider) => (
        <ProviderButton key={provider.id} provider={provider} next={next} side={side} />
      ))}
    </div>
  );
}

const SIDE_CHOICES: { side: Side; label: string; hint: string; icon: typeof Search }[] = [
  { side: "seeker", label: "I'm looking for a job", hint: "Scan your resume, find openings", icon: Search },
  { side: "employer", label: "I'm hiring", hint: "Post jobs, rank applicants", icon: Briefcase },
];

/** The side a sign-in starts on: the side of the page the visitor was heading to, else job seeker. */
export function initialSide(next: string): Side {
  return sideOfPath(next.split("?")[0] ?? "") ?? "seeker";
}

/** Where a sign-in should land: the page asked for, unless it belongs to the other side; else, for "I'm hiring", the
 * Hiring pages (they show a job seeker how to switch). "" lets the API pick the account's own home. */
export function landingFor(side: Side, next: string): string {
  const nextSide = sideOfPath(next.split("?")[0] ?? "");
  if (next && (nextSide === null || nextSide === side)) return next;
  return side === "employer" ? SIDE_HOME.employer : "";
}

/** Job seeker | employer, asked before the provider: they use separate accounts. */
function SidePicker({ value, onChange }: { value: Side; onChange: (side: Side) => void }) {
  return (
    <div role="radiogroup" aria-label="How will you use Skora?" className="grid grid-cols-2 gap-2">
      {SIDE_CHOICES.map(({ side, label, hint, icon: Icon }) => {
        const on = value === side;
        return (
          <button
            key={side}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(side)}
            className={cn(
              "flex flex-col items-center gap-1 rounded-lg border p-3 text-center transition-colors",
              focusRing,
              on ? "border-primary bg-primary-soft text-primary-soft-fg" : "border-line bg-surface text-body hover:bg-subtle",
            )}
          >
            <Icon className="size-5" aria-hidden />
            <span className="text-sm font-semibold">{label}</span>
            <span className="text-xs text-muted">{hint}</span>
          </button>
        );
      })}
    </div>
  );
}

/** The same-site page the user asked to come back to, or "" when none (or an unsafe one) was given. */
export function requestedNext(raw: string | null | undefined): string {
  return safeNext(raw, "");
}

/** Where a dev sign-in lands, as the Google sign-in does: a new account gets the welcome step first, carrying the
 * page it asked for; otherwise the asked-for page, else the account's home. */
export function devLanding(created: boolean, next: string, home: string): string {
  if (created) return next ? `/profile?welcome=1&next=${encodeURIComponent(next)}` : "/profile?welcome=1";
  return next || home;
}

export interface LoginViewProps {
  providers: ProvidersState;
  /** The ?error= code from a failed sign-in, if any. */
  error: string | null;
  /** Where to land after signing in; empty when nothing was asked for (the account's home then). */
  next: string;
  onRetry: () => void;
  /** `landing` is where to go after signing in ("" for the account's home), as for the provider buttons. */
  onDevSignIn: (email: string, name: string, landing: string) => Promise<void>;
}

export function LoginView({ providers, error, next, onRetry, onDevSignIn }: LoginViewProps) {
  const message = signInErrorMessage(error);
  const [side, setSide] = useState<Side>(() => initialSide(next));
  return (
    <div className="mx-auto max-w-md py-6 sm:py-12">
      <Card className="relative space-y-6 overflow-hidden p-6 shadow-pop sm:p-8">
        <div aria-hidden className="brand-stripe absolute inset-x-0 top-0 h-1" />
        <div className="flex flex-col items-center gap-3 text-center">
          <SkoraMark size={52} />
          <div className="space-y-1">
            <h1 className="text-2xl font-semibold tracking-tight text-fg">Sign in to Skora</h1>
            <p className="text-sm text-muted">
              New here? Continuing creates your account, with a free trial to start. Job seekers and employers use separate
              accounts.
            </p>
          </div>
        </div>
        {message && (
          <p role="alert" className="flex items-start gap-2 rounded-lg border border-danger/25 bg-danger-soft px-3 py-2 text-sm text-danger-fg">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
            {message}
          </p>
        )}
        <SidePicker value={side} onChange={setSide} />
        <Providers state={providers} next={next} side={side} onRetry={onRetry} />
        <p className="flex items-center justify-center gap-1.5 text-center text-xs text-muted">
          <LockKeyhole className="size-3.5 shrink-0" aria-hidden />
          We only read your name, email address and profile photo.
        </p>
        {providers.status === "ready" && providers.data.dev_login && (
          <DevLoginForm
            onSignIn={(email, name) => {
              rememberSignUpSide(side);
              return onDevSignIn(email, name, landingFor(side, next));
            }}
          />
        )}
      </Card>
    </div>
  );
}

export default function Login() {
  const location = useLocation();
  const navigate = useNavigate();
  const devLogin = useAuth((s) => s.devLogin);
  const { state, retry } = useProviders();
  const params = new URLSearchParams(location.search);
  const next = requestedNext((location.state as { from?: string } | null)?.from ?? params.get("next"));

  const onDevSignIn = async (email: string, name: string, landing: string) => {
    const { user, created } = await devLogin(email, name);
    toast.success(`Signed in as ${user.name}`);
    navigate(devLanding(created, landing, homeFor(user, useMode.getState().mode)), { replace: true });
  };

  return <LoginView providers={state} error={params.get("error")} next={next} onRetry={retry} onDevSignIn={onDevSignIn} />;
}
