import type { Schemas } from "@payproof/api-client";
import { ApproverPanel } from "./approver-panel";
import { AuditorPanel } from "./auditor-panel";
import { BlockedPanel } from "./blocked-panel";
import { OperatorPanel } from "./operator-panel";
import { RiskFlagsPanel } from "./risk-flags-panel";

/** The role's own block above the queue; the role comes from the server's permissions. */
export function RolePanel({
  dashboard: d,
  userId,
  role,
}: {
  dashboard: Schemas["Dashboard"];
  userId: string;
  role: "operator" | "approver" | "auditor";
}) {
  if (role === "approver")
    return (
      <>
        <ApproverPanel
          readyCount={d.status_counts.READY_FOR_APPROVAL}
          readyAmounts={d.ready_amounts}
          processing={d.metrics?.timings.processing}
        />
        {d.metrics && <BlockedPanel blocked={d.metrics.blocked} />}
      </>
    );
  if (role === "auditor")
    return (
      <>
        <AuditorPanel />
        <RiskFlagsPanel ruleCounts={d.rule_counts} approvals={d.recent_approvals} />
      </>
    );
  return <OperatorPanel userId={userId} overdue={d.metrics?.overdue_tasks} />;
}
