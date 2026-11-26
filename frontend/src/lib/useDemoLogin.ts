import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { api, errorMessage } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import { useAuth } from "@/store/auth";

// The demo accounts exist only when the API runs with SEED_DEMO_DATA=true, which /api/health reports. Asked once, and
// never by a production build, which has no demo accounts to offer.
let demoMode: Promise<boolean> | undefined;

function loadDemoMode(): Promise<boolean> {
  if (!DEMO) return Promise.resolve(false);
  demoMode ??= api.health().then(
    (health) => health.demo_mode,
    () => {
      demoMode = undefined; // ask again next time rather than hide demo sign-in for good
      return false;
    },
  );
  return demoMode;
}

/** Whether to show the demo accounts: a dev build talking to an API in demo mode. */
export function useDemoMode(): boolean {
  const [enabled, setEnabled] = useState(false);
  useEffect(() => {
    let mounted = true;
    void loadDemoMode().then((on) => mounted && setEnabled(on));
    return () => {
      mounted = false;
    };
  }, []);
  return enabled;
}

/** FR-AUTH-04: one click signs in as the seeded Demo Admin. `enabled` stays false unless useDemoMode is on. */
export function useDemoLogin() {
  const login = useAuth((s) => s.login);
  const navigate = useNavigate();
  const enabled = useDemoMode();
  const [loading, setLoading] = useState(false);

  const run = async () => {
    if (!DEMO) return;
    setLoading(true);
    try {
      const user = await login(DEMO.admin, DEMO.password);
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
