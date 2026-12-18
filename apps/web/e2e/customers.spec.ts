import { expect, signIn, test, USERS } from "./fixtures";

test("the registry lists customers, searches by name and keeps the term in the URL", async ({
  page,
}) => {
  await signIn(page, USERS.aygun, "/overview");
  await expect(page.getByRole("heading", { name: "İcmal" })).toBeVisible(); // hydrated
  await page.getByRole("link", { name: "Müştərilər", exact: true }).click();
  await expect(page).toHaveURL(/\/customers$/);
  await expect(page.getByRole("heading", { name: "Müştərilər", level: 1 })).toBeVisible();
  await expect(page.getByText(/^\d+ müştəri$/)).toBeVisible();

  await page.getByRole("searchbox", { name: "Müştəri axtar" }).fill("zzzz-yoxdur");
  await expect(page).toHaveURL(/q=zzzz-yoxdur/);
  await expect(page.getByText("Müştəri tapılmadı")).toBeVisible();

  await page.getByRole("searchbox", { name: "Müştəri axtar" }).fill("");
  await expect(page.getByText(/^\d+ müştəri$/)).toBeVisible();
});
