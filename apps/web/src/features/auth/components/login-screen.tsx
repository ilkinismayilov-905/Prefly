"use client";

import { loginText, roleLabel, ui } from "@payproof/api-client/i18n";
import { CheckCircle2, Info } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { LocaleSwitch } from "@/components/locale-switch";
import { PreflyLogo } from "@/components/prefly-logo";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useDevLogin, useDevUsers } from "../queries";

/** Dev auth: pick a demo user (`GET /v1/auth/dev-users`), sign in with `POST /v1/auth/dev-login`. */
export function LoginScreen() {
  const router = useRouter();
  const users = useDevUsers();
  const login = useDevLogin();
  const [picked, setPicked] = useState<string>();

  const submit = () => {
    if (!picked) return;
    login.mutate(picked, {
      onSuccess: ({ user }) => {
        toast.success(loginText.signedInAs(user.full_name));
        router.replace("/");
      },
    });
  };

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 p-6">
      <LocaleSwitch />
      <div className="bg-surface border-border w-full max-w-sm rounded-md border">
        <header className="border-border flex flex-col gap-1 border-b px-5 py-4">
          <span className="flex items-center gap-2">
            <PreflyLogo className="size-6" />
            <h1 className="text-base font-semibold tracking-tight">{loginText.brand}</h1>
            <span className="border-border text-text-3 ml-auto inline-flex items-center gap-1 rounded-sm border px-1.5 text-[11px]">
              <Info aria-hidden className="size-3" />
              {loginText.demoBadge}
            </span>
          </span>
          <p className="text-text-2 text-sm">{loginText.tagline}</p>
        </header>
        <section className="flex flex-col gap-2.5 p-5">
          <h2 id="login-pick" className="text-sm font-semibold">
            {loginText.pickTitle}
          </h2>
          {users.isPending && (
            <p role="status" className="text-text-3">
              {ui.loading}
            </p>
          )}
          {users.isError && (
            <div role="alert" className="flex items-center justify-between gap-3">
              <span className="text-danger">{ui.errorTitle}</span>
              <Button variant="outline" onClick={() => users.refetch()}>
                {ui.retry}
              </Button>
            </div>
          )}
          {users.data && (
            // Native radios: one tab stop, arrow keys, "1 of 3" for screen readers.
            <div role="radiogroup" aria-labelledby="login-pick" className="flex flex-col gap-1.5">
              {users.data.map((u) => (
                <label
                  key={u.id}
                  className={cn(
                    "border-border bg-surface hover:bg-surface-2 relative flex w-full cursor-pointer items-center gap-3 rounded-md border px-3 py-2 transition duration-base ease-base pointer-coarse:min-h-11",
                    "has-checked:border-brand has-checked:bg-brand-50 has-focus-visible:ring-ring has-focus-visible:ring-2",
                  )}
                >
                  <input
                    type="radio"
                    name="demo-user"
                    value={u.id}
                    checked={picked === u.id}
                    onChange={() => setPicked(u.id)}
                    className="sr-only"
                  />
                  <span className="grow">
                    <b className="block text-sm font-medium">{u.full_name}</b>
                    <span className="text-text-3 text-xs">
                      {u.title} · {roleLabel[u.role]}
                    </span>
                  </span>
                  {picked === u.id && <CheckCircle2 aria-hidden className="text-brand size-4" />}
                </label>
              ))}
            </div>
          )}
          <Button
            className="mt-1 pointer-coarse:h-11"
            disabled={!picked || login.isPending}
            onClick={submit}
          >
            {loginText.submit}
          </Button>
          <p className="text-text-3 text-center text-xs">{loginText.noPasswordHint}</p>
        </section>
      </div>
    </main>
  );
}
