"use client";

import { packagesText } from "@payproof/api-client/i18n";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useCan } from "@/features/auth";
import { screenText } from "@/features/upload-review/texts-screen";
import { NewPackageDialog } from "./new-package-dialog";

/**
 * Header action; shown only to roles that may upload (the server checks again). The simple form is
 * the fallback of the multi-file upload, so the list also links to it (`multiFileLink`).
 */
export function NewPackageButton({ multiFileLink = false }: { multiFileLink?: boolean }) {
  const [open, setOpen] = useState(false);
  if (!useCan("EDIT_PACKAGE")) return null;
  return (
    <>
      {multiFileLink && (
        <Button asChild size="lg" variant="outline">
          <Link href="/packages/new">{screenText.title}</Link>
        </Button>
      )}
      <Button size="lg" onClick={() => setOpen(true)}>
        <Plus aria-hidden />
        {packagesText.newPackage}
      </Button>
      {open && <NewPackageDialog open onOpenChange={setOpen} />}
    </>
  );
}
