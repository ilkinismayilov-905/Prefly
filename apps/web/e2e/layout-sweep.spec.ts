import { expect, signIn, test, USERS } from "./fixtures";

// W-46: no page scrolls sideways at the widths the product is used at, in both colour schemes.
const PATHS = [
  "/overview",
  "/packages",
  "/packages/INV-1042",
  "/tasks",
  "/rules",
  "/audit",
  "/receivables",
  "/imports",
  "/customers",
];
const WIDTHS = [1440, 1024, 768, 390];

for (const scheme of ["light", "dark"] as const) {
  test.describe(`${scheme} mode`, () => {
    test.use({ colorScheme: scheme });

    for (const width of WIDTHS)
      test(`no horizontal overflow at ${width}px`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 });
        // layout only: the live stream is not under test, and a sweep outlasts its reconnects
        await page.route("**/v1/events**", (r) =>
          r.fulfill({ status: 200, contentType: "text/event-stream", body: ": ok\n\n" }),
        );
        for (const path of PATHS) {
          await signIn(page, USERS.aygun, path);
          await expect(page.getByRole("heading", { level: 1 }).first(), path).toBeVisible();
          await expect(page.locator('[aria-busy="true"], [data-slot="skeleton"]')).toHaveCount(0);
          const over = await page.evaluate(
            () => document.documentElement.scrollWidth - window.innerWidth,
          );
          expect(over, `${path} at ${width}px overflows by ${over}px`).toBeLessThanOrEqual(0);
        }
      });
  });
}
