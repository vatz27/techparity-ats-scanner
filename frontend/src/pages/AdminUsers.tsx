import { useEffect, useState } from "react";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { errorMessage } from "@/lib/api";
import type { User } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { useAuth } from "@/store/auth";

/** FR-ADM-01: activate and deactivate accounts. The API applies it to the next request, including open sessions. */
export default function AdminUsers() {
  const { user: me, users, loadUsers, setUserActive } = useAuth();
  const [loaded, setLoaded] = useState(false);
  const [pending, setPending] = useState<number | null>(null);

  useEffect(() => {
    loadUsers()
      .then(() => setLoaded(true))
      .catch((error) => toast.error(errorMessage(error)));
  }, [loadUsers]);

  const toggle = async (user: User) => {
    setPending(user.id);
    try {
      const updated = await setUserActive(user.id, !user.is_active);
      toast.success(`${updated.name} is now ${updated.is_active ? "active" : "inactive"}`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setPending(null);
    }
  };

  const active = users.filter((u) => u.is_active).length;

  return (
    <div>
      <PageHeader
        title="User management"
        description={loaded ? `${users.length} accounts · ${active} active · ${users.length - active} inactive` : "Loading accounts…"}
      />
      <Card className="overflow-hidden">
        {!loaded ? (
          <div className="space-y-3 p-5">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-10" />
            ))}
          </div>
        ) : (
          <Table>
            <caption className="sr-only">All accounts</caption>
            <THead>
              <tr>
                <TH>Name</TH>
                <TH>Email</TH>
                <TH>Role</TH>
                <TH>Status</TH>
                <TH>Joined</TH>
                <TH className="text-right">Action</TH>
              </tr>
            </THead>
            <TBody>
              {users.map((user) => {
                const isMe = user.id === me?.id;
                return (
                  <TR key={user.id}>
                    <TD className="font-medium text-white">
                      {user.name}
                      {isMe && <span className="ml-2 text-xs text-slate-500">(you)</span>}
                      {user.target_role && <p className="text-xs font-normal text-slate-500">{user.target_role}</p>}
                    </TD>
                    <TD className="font-mono text-xs">{user.email}</TD>
                    <TD>
                      <Badge tone={user.role === "admin" ? "indigo" : "neutral"}>
                        {user.role === "admin" ? "Administrator" : "Standard user"}
                      </Badge>
                    </TD>
                    <TD>
                      <Badge tone={user.is_active ? "good" : "poor"}>{user.is_active ? "Active" : "Inactive"}</Badge>
                    </TD>
                    <TD className="whitespace-nowrap">{formatDate(user.created_at)}</TD>
                    <TD className="text-right">
                      <Button
                        size="sm"
                        variant={user.is_active ? "outline" : "success"}
                        disabled={isMe}
                        title={isMe ? "You can't deactivate your own account" : undefined}
                        loading={pending === user.id}
                        onClick={() => toggle(user)}
                      >
                        {user.is_active ? "Deactivate" : "Activate"}
                        <span className="sr-only"> {user.name}</span>
                      </Button>
                    </TD>
                  </TR>
                );
              })}
            </TBody>
          </Table>
        )}
      </Card>
    </div>
  );
}
