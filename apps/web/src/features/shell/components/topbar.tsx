"use client";

import { loginText, searchText, shellText } from "@payproof/api-client/i18n";
import { Menu, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState, type FormEvent, type Ref } from "react";
import { PreflyLogo } from "@/components/prefly-logo";
import { useMe } from "@/features/auth";
import { NotificationBell } from "@/features/notifications";
import { CommandPalette, useQuickSearchShortcut } from "@/features/search";
import { UserMenu } from "./user-menu";

const iconButton =
  "text-text-2 hover:bg-surface-2 hover:text-text focus-visible:ring-ring inline-grid size-10 shrink-0 pointer-coarse:size-11 place-items-center rounded-md outline-none focus-visible:ring-2 disabled:opacity-50";

export function Topbar({
  onOpenNav,
  navOpen = false,
  menuButtonRef,
}: {
  onOpenNav: () => void;
  navOpen?: boolean;
  /** The drawer returns focus here when it closes. */
  menuButtonRef?: Ref<HTMLButtonElement>;
}) {
  const router = useRouter();
  const company = useMe().data?.company.name;
  const [paletteOpen, setPaletteOpen] = useState(false);
  useQuickSearchShortcut(useCallback(() => setPaletteOpen((v) => !v), []));

  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const q = String(new FormData(event.currentTarget).get("q") ?? "").trim();
    router.push(q ? `/packages?q=${encodeURIComponent(q)}` : "/packages");
  };

  return (
    <header className="bg-surface border-border flex h-topbar shrink-0 items-center gap-3 border-b px-3 md:px-5">
      <button
        ref={menuButtonRef}
        type="button"
        aria-label={shellText.openMenu}
        aria-haspopup="dialog"
        aria-expanded={navOpen}
        onClick={onOpenNav}
        className={`${iconButton} md:hidden`}
      >
        <Menu aria-hidden className="size-5" />
      </button>
      <Link
        href="/overview"
        className="focus-visible:ring-ring flex shrink-0 items-center gap-2 rounded-md pointer-coarse:min-h-11 text-base font-semibold tracking-tight outline-none focus-visible:ring-2 md:hidden"
      >
        <PreflyLogo className="size-6" />
        <span className="max-md:sr-only">{loginText.brand}</span>
      </Link>
      {company && (
        <span className="text-text-2 max-w-48 shrink-0 truncate text-sm font-semibold max-lg:hidden">
          {company}
        </span>
      )}
      <span
        title={shellText.demoTagTitle}
        className="border-border text-text-3 shrink-0 rounded-sm border px-1.5 text-[11px] max-md:hidden"
      >
        {shellText.demoTag}
      </span>

      <form role="search" onSubmit={search} className="mx-auto w-full max-w-md min-w-0">
        <label className="border-border-strong bg-surface focus-within:ring-ring flex h-8 items-center gap-2 rounded-md border px-2.5 text-sm pointer-coarse:h-11 focus-within:ring-2">
          <Search aria-hidden className="text-text-3 size-4 shrink-0" />
          <span className="sr-only">{shellText.searchLabel}</span>
          <input
            type="search"
            name="q"
            maxLength={100}
            autoComplete="off"
            placeholder={shellText.searchPlaceholder}
            className="placeholder:text-text-3 h-full w-full min-w-0 bg-transparent outline-none"
          />
        </label>
      </form>

      <button
        type="button"
        aria-label={searchText.open}
        aria-haspopup="dialog"
        onClick={() => setPaletteOpen(true)}
        className={`${iconButton} max-md:hidden`}
      >
        <Search aria-hidden className="size-5" />
      </button>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
      <NotificationBell className={iconButton} />
      <UserMenu />
    </header>
  );
}
