import type { Schemas } from "@payproof/api-client";
import { formatDateTime } from "@payproof/api-client/format";
import Link from "next/link";
import { Panel } from "@/components/ui/layout";
import { useAudit } from "@/features/audit";
import { auditorText as t } from "../texts-auditor";

type Event = Schemas["AuditEvent"];

const SHOWN = 5;
// actions the audit log writes for each theme; the log itself is the only source
const CATEGORIES = [
  { key: "corrections", actions: ["field.corrected"] },
  {
    key: "duplicates",
    actions: ["document.duplicate", "package.duplicate_dismissed", "package.duplicate_rejected"],
  },
  {
    key: "rules",
    actions: [
      "company.policy_changed",
      "requirements.applied",
      "requirements.changed",
      "requirements.updated",
      "customer.requirements_approved",
    ],
  },
] as const;

function EventList({ events, heading }: { events: Event[]; heading: string }) {
  return (
    <Panel title={heading}>
      {events.length === 0 ? (
        <p className="text-text-2 text-sm">{t.none}</p>
      ) : (
        <table className="w-full text-sm">
          <caption className="sr-only">{heading}</caption>
          <tbody>
            {events.slice(0, SHOWN).map((e) => (
              <tr key={e.id} className="border-border border-t first:border-t-0">
                <td className="text-text-2 py-1 pr-2 whitespace-nowrap">
                  {formatDateTime(e.created_at)}
                </td>
                <td className="py-1 pr-2">{e.message}</td>
                <td className="text-text-2 py-1 text-right">{e.actor?.full_name ?? t.system}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

/** Auditor view (read-only): the newest audit events, by theme, from the audit log. */
export function AuditorPanel() {
  const audit = useAudit({ q: "", actor: "" });
  const events = audit.data?.items ?? [];
  return (
    <div className="grid gap-3 @3xl:grid-cols-2">
      <p className="text-text-2 text-xs @3xl:col-span-2">
        {t.scope(events.length)}{" "}
        <Link
          href="/audit"
          className="text-brand hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
        >
          {t.openAudit}
        </Link>
      </p>
      <EventList events={events} heading={t.latest} />
      {CATEGORIES.map(({ key, actions }) => (
        <EventList
          key={key}
          heading={t[key]}
          events={events.filter((e) => (actions as readonly string[]).includes(e.action))}
        />
      ))}
      <p className="text-text-3 text-xs">{t.rulesNote}</p>
    </div>
  );
}
