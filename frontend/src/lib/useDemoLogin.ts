import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { api, errorMessage } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import type { AuthProviders } from "@/lib/types";
import { useAuth } from "@/store/auth";

// GET /api/auth/providers is asked once per page load and shared by Login, Home and the SRS page.
let providersRequest: Promise<AuthProviders> | undefined;

export function loadProviders(): Promise<AuthProviders> {
  providersRequest ??= api.providers().catch((error: unknown) => {
    providersRequest = undefined; // ask again next time rather than hide sign-in for good
    throw error;
  });
  return providersRequest;
}

export type ProvidersState = { status: "loading" } | { status: "ready"; data: AuthProviders } | { status: "error"; message: string };

/** The sign-in options the API offers, with a retry for when it couldn't be reached. `enabled` false skips the request. */
export function useProviders(enabled = true): { state: ProvidersState; retry: () => void } {
  const [state, setState] = useState<ProvidersState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!enabled) return;
    let mounted = true;
    loadProviders().then(
      (data) => mounted && setState({ status: "ready", data }),
      (error: unknown) => mounted && setState({ status: "error", message: errorMessage(error) }),
    );
    return () => {
      mounted = false;
    };
  }, [attempt, enabled]);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((n) => n + 1);
  }, []);

  return { state, retry };
}

/** Whether the API allows the dev login (local dev and QA only); a production build, with no demo accounts, never asks. */
export function useDevLogin(enabled = !!DEMO): boolean {
  const { state } = useProviders(enabled);
  return state.status === "ready" && state.data.dev_login;
}

/** FR-AUTH-04: one click signs in as the seeded Demo Admin through the dev login. Off unless the API allows dev login
 * and this is a dev build (which carries the demo accounts). */
export function useDemoLogin() {
  const devLogin = useAuth((s) => s.devLogin);
  const navigate = useNavigate();
  const enabled = useDevLogin() && !!DEMO;
  const [loading, setLoading] = useState(false);

  const run = async () => {
    if (!DEMO) return;
    setLoading(true);
    try {
      const { user } = await devLogin(DEMO.admin.email, DEMO.admin.name);
      toast.success(`Signed in as ${user.name}`);
      navigate("/dashboard");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return { enabled, run, loading };
}
