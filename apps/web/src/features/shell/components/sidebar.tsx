"use client";

import {
  ChevronLeft,
  ChevronRight,
  FileUp,
  History,
  LayoutGrid,
  ListChecks,
  Package,
  Plug,
  Scale,
  Wallet,
  Users,
  FileText,
  type LucideIcon,
} from "lucide-react";
import { loginText, navText, shellText } from "@payproof/api-client/i18n";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { toast } from "sonner";
import { PreflyLogo } from "@/components/prefly-logo";
import { useCan, useMe } from "@/features/auth";
import { useOpenTaskCount } from "@/features/tasks";
import { cn } from "@/lib/utils";

// functions, not constants: labels are read at render so they follow the language
const nav = (): { href: string; label: string; icon: LucideIcon }[] => [
  { href: "/overview", label: shellText.nav.overview, icon: LayoutGrid },
  { href: "/packages", label: shellText.nav.packages, icon: Package },
  { href: "/imports", label: shellText.nav.imports, icon: FileUp },
  { href: "/tasks", label: shellText.nav.tasks, icon: ListChecks },
  { href: "/receivables", label: shellText.nav.receivables, icon: Wallet },
  { href: "/customers", label: shellText.nav.customers, icon: Users },
  { href: "/rules", label: shellText.nav.rules, icon: Scale },
  { href: "/audit", label: shellText.nav.audit, icon: History },
];
const soon = (): { label: string; icon: LucideIcon }[] => [
  { label: shellText.soon.erp, icon: Plug },
  { label: shellText.soon.contracts, icon: FileText },
];

const item = (collapsed: boolean) =>
  cn(
    "text-nav-text hover:bg-nav-text/10 flex min-h-10 w-full pointer-coarse:min-h-11 items-center gap-2.5 rounded-md px-3 text-sm font-medium transition duration-base ease-base",
    "focus-visible:ring-nav-text outline-none focus-visible:ring-2",
    "aria-[current=page]:bg-nav-text/15 aria-[current=page]:shadow-[inset_3px_0_0_var(--nav-text)]",
    collapsed && "justify-center px-0",
  );
const label = (collapsed: boolean) => (collapsed ? "sr-only" : "truncate");

interface Props {
  collapsed: boolean;
  /** Omitted in the mobile drawer, which is never collapsed. */
  onToggleCollapse?: () => void;
  /** The drawer closes itself after a navigation. */
  onNavigate?: () => void;
}

export function Sidebar({ collapsed, onToggleCollapse, onNavigate }: Props) {
  const pathname = usePathname();
  const openTasks = useOpenTaskCount().data;
  const company = useMe().data?.company.name;
  const canImport = useCan("EDIT_PACKAGE"); // the auditor does not see imports (server: 403)

  return (
    <nav
      aria-label={shellText.navLabel}
      className="nav-rail bg-nav text-nav-text flex h-full flex-col gap-px overflow-x-hidden overflow-y-auto p-3"
    >
      {onToggleCollapse && (
        // the rail carries the brand on desktop; below md the top bar does
        <Link
          href="/overview"
          title={loginText.brand}
          className={cn(item(collapsed), "mb-3 min-h-12 text-base font-semibold tracking-tight")}
        >
          <PreflyLogo className="size-7 shrink-0" />
          <span className={label(collapsed)}>{loginText.brand}</span>
        </Link>
      )}
      {nav()
        .filter(({ href }) => href !== "/imports" || canImport)
        .map(({ href, label: text, icon: Icon }) => {
          const current = pathname === href || pathname.startsWith(`${href}/`);
          const count = href === "/tasks" ? openTasks : undefined;
          return (
            <Link
              key={href}
              href={href}
              title={text}
              aria-current={current ? "page" : undefined}
              onClick={onNavigate}
              className={item(collapsed)}
            >
              <Icon aria-hidden className="size-4 shrink-0" />
              <span className={label(collapsed)}>{text}</span>
              {/* part of the name ("Tapşırıqlar 6 açıq"): the visible text stays inside it (WCAG 2.5.3) */}
              {!!count && (
                <>
                  {" "}
                  <span
                    className={
                      collapsed
                        ? "sr-only"
                        : "bg-nav-text/15 ml-auto rounded-sm px-1.5 text-[11px] font-semibold tabular-nums"
                    }
                  >
                    {count}
                  </span>{" "}
                  <span className="sr-only">{navText.open}</span>
                </>
              )}
            </Link>
          );
        })}

      <div
        className={cn(
          "text-nav-text/70 px-3 pt-4 pb-1 text-[11px] font-medium",
          collapsed && "sr-only",
        )}
      >
        {shellText.soonSection}
      </div>
      {soon().map(({ label: text, icon: Icon }) => (
        <button
          key={text}
          type="button"
          title={shellText.soonTitle(text)}
          onClick={() => toast.info(shellText.soonToast(text))}
          className={cn(item(collapsed), "text-nav-text/80 font-normal")}
        >
          <Icon aria-hidden className="size-4 shrink-0" />
          <span className={label(collapsed)}>{text}</span>
          <span className={cn("text-nav-text/70 ml-auto text-[10px]", collapsed && "sr-only")}>
            P1
          </span>
        </button>
      ))}

      {!collapsed && (
        <p className="border-nav-text/20 text-nav-text/80 mt-auto border-t px-3 pt-2 text-[11px] leading-snug">
          <b className="text-nav-text font-medium">{company}</b>
          <br />
          {shellText.demoNote}
        </p>
      )}
      {onToggleCollapse && (
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? shellText.expand : shellText.collapse}
          aria-expanded={!collapsed}
          title={collapsed ? shellText.expandShort : shellText.collapseShort}
          className={cn(item(collapsed), collapsed ? "mt-auto" : "mt-2")}
        >
          {collapsed ? (
            <ChevronRight aria-hidden className="size-4" />
          ) : (
            <ChevronLeft aria-hidden className="size-4" />
          )}
          <span aria-hidden className={label(collapsed)}>
            {shellText.collapse}
          </span>
        </button>
      )}
    </nav>
  );
}
