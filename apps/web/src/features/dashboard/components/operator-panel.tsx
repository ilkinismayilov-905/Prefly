import type { Schemas } from "@payproof/api-client";
import Link from "next/link";
import { Panel } from "@/components/ui/layout";
import type { DashFilters } from "../filters";
import { operatorLinks } from "../operator-links";
import { operatorText as t } from "../texts-operator";

type Overdue = Schemas["DashboardMetrics"]["overdue_tasks"];

/** Operator view: a list of links into the registries; the counts shown come from the server. */
export function OperatorPanel({
  userId,
  overdue,
  filters,
}: {
  userId: string;
  overdue?: Overdue;
  filters?: DashFilters;
}) {
  const links = operatorLinks(userId, filters);
  const items = [
    { href: links.mine, label: t.mine, hint: t.mineHint },
    { href: links.fix, label: t.fix, hint: t.fixHint },
    { href: links.recent, label: t.recent, hint: t.recentHint },
    { href: links.overdue, label: t.overdue, hint: t.overdueHint },
  ];
  return (
    <Panel title={t.title}>
      <ul className="grid gap-2 @2xl:grid-cols-2">
        {items.map(({ href, label, hint }) => (
          <li key={href} className="border-border rounded-md border p-2">
            <Link
              href={href}
              className="text-brand text-sm font-medium underline-offset-2 hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
            >
              {label}
            </Link>
            <p className="text-text-2 mt-0.5 text-xs">{hint}</p>
            {href === links.overdue && overdue && (
              <p className="mt-0.5 text-xs">
                {overdue.task_count > 0
                  ? t.overdueCount(overdue.task_count, overdue.package_count)
                  : t.overdueNone}
              </p>
            )}
          </li>
        ))}
      </ul>
    </Panel>
  );
}
