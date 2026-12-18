import { expect, signIn, test, USERS } from "./fixtures";

test("INV-1047: the review filter keeps the unread field; Enter on a source cell opens the evidence", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page, USERS.aygun, "/packages/INV-1047");

  const panel = page.getByRole("region", { name: "Müqayisə" });
  const table = panel.getByRole("table", { name: "Müqayisə: faktura · sifariş · təhvil" });
  await expect(table.getByText("oxunmur").first()).toBeVisible();
  const before = await table.getByRole("rowheader").count();

  await panel.getByRole("checkbox", { name: "Yalnız yoxlama tələb edən sahələr" }).check();
  await expect(page).toHaveURL(/review=1/);
  const rows = table.getByRole("rowheader");
  await expect(rows).toHaveCount(1);
  expect(before).toBeGreaterThan(1);
  await expect(rows.first()).toContainText("Sifariş № (PO)");

  // keyboard: the cell itself is focusable and Enter opens the source
  const cell = table.getByRole("cell", { name: /oxunmur/ }).first();
  await cell.focus();
  await expect(cell).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("region", { name: "Mənbə sübutu" })).toBeVisible();

  await panel.getByRole("checkbox", { name: "Yalnız yoxlama tələb edən sahələr" }).uncheck();
  await expect(page).not.toHaveURL(/review=1/);
  expect(await table.getByRole("rowheader").count()).toBe(before);
});
