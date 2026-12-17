import { useEffect, useState } from "react";

import { initials } from "@/lib/account";
import { cn } from "@/lib/utils";
import type { User } from "@/lib/types";

const SIZES = { sm: "size-7 text-[11px]", md: "size-10 text-sm", lg: "size-16 text-xl" } as const;

/** The Google profile photo, or the person's initials when there is none or it fails to load. Decorative: the name is
 * always shown or labelled next to it. */
export function Avatar({ user, size = "sm", className }: { user: Pick<User, "name" | "email" | "avatar_url">; size?: keyof typeof SIZES; className?: string }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [user.avatar_url]);
  const box = cn("inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full", SIZES[size], className);

  if (user.avatar_url && !failed)
    return (
      <img
        src={user.avatar_url}
        alt=""
        // Google's photo host refuses some requests that carry a Referer; sending none also keeps our URLs private.
        referrerPolicy="no-referrer"
        className={cn(box, "object-cover")}
        onError={() => setFailed(true)}
      />
    );
  return (
    <span aria-hidden className={cn(box, "bg-primary-soft font-semibold text-primary-soft-fg")}>
      {initials(user.name, user.email)}
    </span>
  );
}
