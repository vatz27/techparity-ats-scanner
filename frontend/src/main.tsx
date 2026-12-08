import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import "./index.css";
import { reloadForNewRelease } from "./lib/newRelease";

// A page file from an older release is gone (the tab was opened before a deploy): reload once for the new one.
// No preventDefault(): with it, Vite resolves the failed import to undefined and React.lazy crashes on it, flashing the
// generic error screen. Without it the failure reaches RouteError, which shows "Updating" while this reload happens.
window.addEventListener("vite:preloadError", () => {
  reloadForNewRelease();
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
