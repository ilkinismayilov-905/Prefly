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

test("a customer is added, warned about a duplicate VÖEN, archived and restored", async ({
  page,
}) => {
  const voen = String(Math.floor(1_000_000_000 + Math.random() * 8_999_999_999));
  await signIn(page, USERS.aygun, "/customers");
  await expect(page.getByRole("heading", { name: "Müştərilər", level: 1 })).toBeVisible();

  const add = async (name: string) => {
    await page.getByRole("button", { name: "Müştəri əlavə et" }).click();
    const dialog = page.getByRole("dialog", { name: "Yeni müştəri" });
    await dialog.getByLabel("Ad", { exact: true }).fill(name);
    await dialog.getByLabel("VÖEN", { exact: true }).fill(voen);
    await dialog.getByRole("button", { name: "Saxla" }).click();
  };

  await add("E2E Birinci MMC");
  await expect(page).toHaveURL(/\/customers\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { name: "E2E Birinci MMC", level: 1 })).toBeVisible();

  await page
    .getByRole("link", { name: /Müştərilər/ })
    .first()
    .click();
  await add("E2E İkinci MMC");
  const duplicate = page.getByRole("alertdialog", { name: "Bu VÖEN ilə müştəri artıq var" });
  await expect(duplicate).toContainText("E2E Birinci MMC");
  await duplicate.getByRole("button", { name: "Yenə də saxla" }).click();
  await expect(page.getByRole("heading", { name: "E2E İkinci MMC", level: 1 })).toBeVisible();

  await page.getByRole("button", { name: "Arxivə göndər" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Arxivə göndər" }).click();
  await expect(page.getByText("Bu müştəri arxivdədir.", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Profili dəyiş" })).toBeHidden();

  await page.getByRole("button", { name: "Bərpa et" }).click();
  await expect(page.getByRole("button", { name: "Profili dəyiş" })).toBeVisible();
});
