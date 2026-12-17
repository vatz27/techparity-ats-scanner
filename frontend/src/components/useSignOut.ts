import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { errorMessage } from "@/lib/api";
import { useAuth } from "@/store/auth";

/** Sign out: POST /api/auth/logout clears the httpOnly cookie; if that fails the session is still live, so stay signed in.
 * Home first, so a guarded page doesn't bounce to Login (with a "come back here") as the session clears. */
export function useSignOut() {
  const logout = useAuth((s) => s.logout);
  const navigate = useNavigate();
  return async () => {
    navigate("/");
    try {
      await logout();
    } catch (error) {
      toast.error(`Couldn't sign out: ${errorMessage(error)}`);
    }
  };
}
