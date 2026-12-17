import { Link } from "react-router-dom";

import { useAuth } from "@/store/auth";

/** Where an expired trial goes to see the plans (Profile's membership section). */
export const PLANS_PATH = "/profile#membership";

/** Whether new scans, uploads and re-scans are allowed. Until /me answers this is true, so nothing flickers disabled;
 * the API still refuses with a 402 when the trial has ended. */
export const useCanScan = () => useAuth((s) => s.user?.can_scan ?? true);

/** Shown next to a disabled scan action when the trial has ended. */
export function ScanLockedNote({ className }: { className?: string }) {
  return (
    <p role="note" className={className}>
      Your free trial has ended, so new scans and uploads are paused. Your saved reports are still here.{" "}
      <Link to={PLANS_PATH}>See membership plans</Link>
    </p>
  );
}
