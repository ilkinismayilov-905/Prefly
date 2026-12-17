import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { Providers } from "./providers";

// Geist (OFL) is served from our own origin, never a CDN. The variable font covers Latin and
// Latin Extended (ə Ə ı İ ö ü ç ş ğ) and tabular figures; tokens.css puts it first in --font.
const geist = localFont({
  src: "../../../../packages/design-tokens/fonts/Geist-Variable.woff2",
  variable: "--font-geist",
  weight: "100 900",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Prefly",
  applicationName: "Prefly",
  // static server metadata (always rendered before the client picks a language): both languages
  description:
    "Fakturanı sifariş və təhvil sənədləri ilə tutuşdurun · Match invoices with orders and delivery notes",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="az" className={geist.variable}>
      {/* Tailwind preflight sets its own font stack; the token stack (Geist, then system fonts) goes on body. */}
      <body className="bg-bg text-text font-sans text-md antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
