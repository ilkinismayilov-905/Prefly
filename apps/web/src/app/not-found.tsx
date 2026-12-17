import { stateText } from "@payproof/api-client/i18n";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { StatePage } from "@/components/ui/states";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center">
      <StatePage kind="notFound" className="py-6" />
      <Link href="/" className={buttonVariants({ variant: "outline" })}>
        {stateText.home}
      </Link>
    </main>
  );
}
