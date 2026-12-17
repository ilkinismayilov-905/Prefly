import { expect, signIn, test, USERS } from "./fixtures";

test("Ctrl+K opens the quick search, Enter opens the invoice, Esc closes it", async ({ page }) => {
  await signIn(page, USERS.aygun, "/overview");
  await expect(page.getByRole("heading", { name: "İcmal" })).toBeVisible(); // hydrated
  await page.keyboard.press("Control+k");
  const dialog = page.getByRole("dialog", { name: "Sürətli axtarış" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("combobox")).toBeFocused();

  await dialog.getByRole("combobox").fill("INV-1042");
  const option = dialog.getByRole("option", { name: /INV-1042/ });
  await expect(option).toBeVisible();
  await expect(option).toContainText(/versiya \d+/); // told apart by customer, date, version, ID
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/packages\/[0-9a-f-]{36}$/);
  await expect(dialog).toBeHidden();

  await page.getByRole("button", { name: "Sürətli axtarış (Ctrl K)" }).click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
});
