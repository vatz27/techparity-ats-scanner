import { RefreshCw, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { useRouteError } from "react-router-dom";

import { SkoraMark } from "@/components/Logo";
import { Button, buttonVariants } from "@/components/ui/button";
import { isNewReleaseError, reloadForNewRelease } from "@/lib/newRelease";

/**
 * The app's error screen, in place of React Router's bare default. A page file missing after a new release reloads
 * once to fetch the new version; anything else gets a calm message with Reload and Go home.
 */
export function RouteError() {
  const error = useRouteError();
  const newRelease = isNewReleaseError(error);
  const [reloading, setReloading] = useState(newRelease);

  useEffect(() => {
    if (newRelease && !reloadForNewRelease()) setReloading(false);
  }, [newRelease]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas px-4">
      <div className="w-full max-w-md space-y-5 rounded-xl border border-line bg-surface p-8 text-center shadow-pop">
        <div className="flex justify-center">
          <SkoraMark size={44} />
        </div>
        {reloading ? (
          <>
            <h1 className="text-xl font-semibold text-fg">Updating to the latest version</h1>
            <p className="text-sm text-muted">Skora was just updated. Loading the new version…</p>
          </>
        ) : (
          <>
            <h1 className="flex items-center justify-center gap-2 text-xl font-semibold text-fg">
              <TriangleAlert className="size-5 text-warning" aria-hidden />
              Something went wrong
            </h1>
            <p className="text-sm text-muted">
              {newRelease
                ? "This page couldn't load. Check your connection, then reload."
                : "This page hit an unexpected error. Reloading usually fixes it; your saved work is safe."}
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              <Button onClick={() => window.location.reload()}>
                <RefreshCw aria-hidden />
                Reload
              </Button>
              <a href="/" className={buttonVariants({ variant: "secondary" })}>
                Go home
              </a>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
