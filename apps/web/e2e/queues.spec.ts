import { expect, signIn, test, USERS } from "./fixtures";

const VIEWS = [
  "Açıq problemlər",
  "Düzəliş tələb edir",
  "Yoxlama tələb edir",
  "Təsdiq gözləyir",
  "Göndərilməyə hazır",
  "Emal olunur",
];

test.beforeEach(async ({ page }) => {
  await signIn(page, USERS.aygun, "/overview");
});

test("the queue navigation always shows six views, each ending with its count", async ({
  page,
}) => {
  const links = page.getByRole("navigation", { name: "Növbə görünüşü" }).getByRole("link");
  await expect(links).toHaveCount(6);
  for (const [i, name] of VIEWS.entries()) {
    const link = links.nth(i);
    await expect(link).toHaveAccessibleName(new RegExp(`^${name}`));
    await expect(link).toHaveAccessibleName(/\d+$/);
  }
});

test("Back returns to the previous queue view and its current marker", async ({ page }) => {
  const nav = page.getByRole("navigation", { name: "Növbə görünüşü" });
  const current = nav.locator('[aria-current="page"]');
  await expect(current).toHaveAccessibleName(/^Açıq problemlər/);
  const before = new URL(page.url()).searchParams.get("view");

  await nav.getByRole("link", { name: /^Düzəliş tələb edir/ }).click();
  await expect(page).toHaveURL(/[?&]view=fix(&|$)/);
  await expect(current).toHaveAccessibleName(/^Düzəliş tələb edir/);

  await page.goBack();
  expect(new URL(page.url()).searchParams.get("view")).toBe(before);
  await expect(current).toHaveAccessibleName(/^Açıq problemlər/);
});

test("a package filter survives Back, Forward and reload", async ({ page }) => {
  await page.goto("/packages");
  const status = page.getByRole("combobox", { name: "Status" });
  const value = await status
    .locator("option")
    .evaluateAll((os) => (os as HTMLOptionElement[]).map((o) => o.value).find((v) => v !== ""));
  expect(value).toBeTruthy();
  await status.selectOption(value as string);
  await expect(page).toHaveURL(/status=/);

  await page.goBack();
  await expect(status).toHaveValue("");
  await page.goForward();
  await expect(page).toHaveURL(/status=/);
  await expect(status).toHaveValue(value as string);

  await page.reload();
  await expect(status).toHaveValue(value as string);
});
