import { Clock, Crown } from "lucide-react";
import { Link } from "react-router-dom";

import { daysLeft } from "@/lib/account";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

const WARN_DAYS = 2;

/** Under the navbar: the trial has ended (read-only until membership) or ends within WARN_DAYS. */
export function AccessBanner() {
  const user = useAuth((s) => s.user);
  if (!user || (user.access !== "expired" && user.access !== "trial")) return null;
  const left = daysLeft(user);
  if (user.access === "trial" && (left === null || left > WARN_DAYS)) return null;
  const expired = user.access === "expired";
  return (
    <div
      role="status"
      className={
        "no-print border-b px-4 py-2 text-center text-sm " +
        (expired ? "border-rose-900 bg-rose-950/60 text-rose-100" : "border-amber-900 bg-amber-950/50 text-amber-100")
      }
    >
      <span className="inline-flex flex-wrap items-center justify-center gap-x-2 gap-y-1">
        {expired ? <Crown className="size-4 text-amber-300" aria-hidden /> : <Clock className="size-4" aria-hidden />}
        {expired
          ? `Your free trial ended on ${formatDate(user.expiry_date!)}. Your saved reports are still here; new scans need a membership.`
          : `Your free trial ends ${left === 0 ? "today" : `in ${left} ${left === 1 ? "day" : "days"}`}.`}
        <Link to="/profile#membership" className="font-semibold underline underline-offset-2">
          See membership plans
        </Link>
      </span>
    </div>
  );
}
