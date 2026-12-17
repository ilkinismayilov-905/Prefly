import { expect, REAL, signIn, test, USERS } from "./fixtures";

const AYGUN = USERS.aygun;
const INV_1044 = "INV-1044";
const SOURCE = "Mənbəyə bax: KY-10 Vahid qiymət (Faktura)";
const LINE = "Kərə yağı 82%, 10 kq blok — 50 blok × 110,00";

test("INV-1044: the price cell is highlighted; its evidence shows beside the discrepancy", async ({
  page,
}) => {
  await signIn(page, AYGUN, `/packages/${INV_1044}`);

  const table = page.getByRole("table", { name: "Müqayisə: faktura · sifariş · təhvil" });
  const price = table.getByRole("cell", { name: /^110,00 AZN.*uyğunsuz/ });
  await expect(price).toBeVisible();
  await expect(price).toHaveCSS("background-color", "rgb(255, 240, 237)"); // --danger-bg #fff0ed

  // desktop: the source opens in the pane next to the list, not in a dialog
  await page
    .getByRole("region", { name: "Müqayisə" })
    .getByRole("button", { name: SOURCE })
    .click();
  const pane = page.getByRole("region", { name: "Mənbə sübutu" });
  await expect(pane).toContainText(/Faktura · .+ · v1 · Səhifə 1/);
  await expect(pane.getByRole("blockquote")).toContainText("50 blok × 110,00");
  // the real seed has no coordinates for this line (and stand-in PDFs): page and quote only
  if (!REAL) await expect(pane.locator("mark")).toHaveText(LINE);
  await expect(page.getByRole("dialog")).toHaveCount(0);

  // the full view is one click away and gives focus back
  const full = pane.getByRole("button", { name: "Tam ekranda aç" });
  await full.click();
  const dialog = page.getByRole("dialog", { name: /^Faktura · .+ · v1$/ });
  await expect(dialog.getByRole("blockquote")).toContainText("50 blok × 110,00");
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(full).toBeFocused();
});

test.describe("phone", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("INV-1044: the issue's source opens the page in a dialog", async ({ page }) => {
    await signIn(page, AYGUN, `/packages/${INV_1044}`);
    const issues = page.getByRole("region", { name: "Uyğunsuzluqlar" });
    const open = issues.getByRole("button", { name: SOURCE });
    await open.click();
    const dialog = page.getByRole("dialog", { name: /^Faktura · .+ · v1$/ });
    await expect(dialog.getByRole("blockquote")).toContainText("50 blok × 110,00");
    if (!REAL) await expect(dialog.locator("mark")).toHaveText(LINE);
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(open).toBeFocused();
  });
});

test("the evidence pane zooms, and sends the reviewer back to the field they came from", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page, AYGUN, `/packages/${INV_1044}`);
  const source = page
    .getByRole("region", { name: "Müqayisə" })
    .getByRole("button", { name: SOURCE });
  await source.click();
  const pane = page.getByRole("region", { name: "Mənbə sübutu" });

  await pane.getByRole("button", { name: "Böyüt" }).click();
  await expect(pane.getByRole("button", { name: "Miqyas 125%" })).toBeVisible();
  await pane.getByRole("button", { name: "Miqyas 125%" }).click(); // reset
  await expect(pane.getByRole("button", { name: "Miqyas 100%" })).toBeVisible();

  await pane.getByRole("button", { name: "Sahəyə qayıt" }).click();
  await expect(source).toBeFocused();
});
