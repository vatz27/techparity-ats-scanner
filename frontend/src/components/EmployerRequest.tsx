import { Clock } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import type { User } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

export const REQUEST_SENT_MESSAGE = "Request sent. An administrator will review it.";

/** Why the company can't be sent yet, or null. */
export function companyProblem(company: string): string | null {
  return company.trim().length < 2 ? "Enter the company you hire for" : null;
}

/** An open request: when it was sent and for which company. */
export function EmployerRequestPending({ user }: { user: User }) {
  return (
    <div role="status" className="flex items-start gap-3 rounded-lg border border-line bg-subtle p-4 text-left">
      <Clock className="mt-0.5 size-5 shrink-0 text-muted" aria-hidden />
      <div className="space-y-1 text-sm">
        <p className="font-semibold text-fg">Employer access is waiting for approval</p>
        <p className="text-body">
          You asked on {user.employer_requested_at ? formatDate(user.employer_requested_at) : "a recent day"}
          {user.employer_company ? ` for ${user.employer_company}` : ""}. An administrator has been emailed and will
          approve or decline it. Employer pages open as soon as it's approved.
        </p>
      </div>
    </div>
  );
}

/** Asks for employer access: the company goes to the administrators, who approve or decline it. */
export function EmployerRequestForm({ onSent }: { onSent?: (user: User) => void }) {
  const requestEmployerAccess = useAuth((s) => s.requestEmployerAccess);
  const [company, setCompany] = useState("");
  const [sending, setSending] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const problem = companyProblem(company);
    if (problem) {
      toast.error(problem);
      return;
    }
    setSending(true);
    try {
      const user = await requestEmployerAccess(company.trim());
      toast.success(REQUEST_SENT_MESSAGE);
      onSent?.(user);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setSending(false);
    }
  };

  return (
    <form className="flex flex-col gap-2 text-left sm:flex-row sm:items-end" onSubmit={submit}>
      <div className="min-w-0 flex-1 space-y-1.5">
        <Label htmlFor="employer-company">Company you hire for</Label>
        <Input
          id="employer-company"
          required
          minLength={2}
          maxLength={160}
          autoComplete="organization"
          placeholder="e.g. Contoso Pvt Ltd"
          value={company}
          onChange={(e) => setCompany(e.target.value)}
        />
      </div>
      <Button type="submit" loading={sending}>
        Request employer access
      </Button>
    </form>
  );
}
