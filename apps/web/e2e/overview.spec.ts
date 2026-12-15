import { expect, signIn, test, USERS } from "./fixtures";

const AYGUN = USERS.aygun;

test.beforeEach(async ({ page }) => {
  await signIn(page, AYGUN, "/overview");
});

test("the review queue is the page: views with counts, one row per open package", async ({
  page,
}) => {
  const views = page.getByRole("navigation", { name: "Növbə görünüşü" });
  // demo data: 8 open problems = 4 needing a fix + 4 needing review
  await expect(views.locator('[aria-current="page"]')).toContainText("Açıq problemlər8");
  await expect(views.getByRole("link", { name: /Düzəliş tələb edir/ })).toContainText("4");
  await expect(views.getByRole("link", { name: /Yoxlama tələb edir/ })).toContainText("4");
  const table = page.getByRole("table");
  await expect(table.getByRole("row")).toHaveCount(9); // header + 8
  // the oldest problem first; its most useful discrepancy is named in words
  await expect(table.getByRole("row").nth(1)).toContainText("INV-1042");
  await expect(table.getByRole("row").nth(1)).toContainText(/R-001\s*PO çatışmır\s*uyğunsuz/);
  await expect(page.getByRole("button", { name: "Yeni paket" })).toBeVisible();
});

test("views and filters live in the URL; the full list keeps them; rows open the review", async ({
  page,
}) => {
  const views = page.getByRole("navigation", { name: "Növbə görünüşü" });
  await views.getByRole("link", { name: /Düzəliş tələb edir/ }).click();
  await expect(page).toHaveURL(/\/overview\?view=fix$/);
  await expect(page.getByRole("table").getByRole("row")).toHaveCount(5);

  await page.getByRole("combobox", { name: "Müştəri" }).selectOption({ label: "C Restoran Qrupu" });
  await expect(page).toHaveURL(/view=fix&customer_id=/);
  await expect(page.getByRole("table").getByRole("row")).toHaveCount(2);
  await expect(page.getByRole("link", { name: "Bütün filtrlər" })).toHaveAttribute(
    "href",
    /^\/packages\?status=NEEDS_FIX&customer_id=/,
  );

  await page.goBack();
  await expect(page).toHaveURL(/\/overview\?view=fix$/);
  await page.getByRole("table").getByRole("row").nth(1).click();
  await expect(page).toHaveURL(/\/packages\/[0-9a-f-]+$/);
  await expect(page.getByRole("region", { name: "Uyğunsuzluqlar" })).toBeVisible();
});
