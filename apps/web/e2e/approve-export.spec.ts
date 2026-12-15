import { expect, type Page, signIn, test, type User, USERS } from "./fixtures";

const AYGUN = USERS.aygun;
const RESAD = USERS.resad;
const INV_1038 = "/packages/INV-1038";

async function open(page: Page, token: User, path: string) {
  await signIn(page, token, path);
  await expect(page.getByRole("region", { name: "Uyğunsuzluqlar" })).toBeVisible();
}

test("an operator cannot approve: no approve button, the package waits for the approver", async ({
  page,
}) => {
  await open(page, AYGUN, INV_1038);
  await expect(page.getByText("Təsdiqçinin qərarını gözləyir")).toBeVisible();
  await expect(page.getByRole("button", { name: "Təsdiqlə" })).toHaveCount(0);
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("approver: approve → ready to send; export → manifest; re-download creates no new export", async ({
  page,
}) => {
  await open(page, RESAD, INV_1038);
  await page.getByRole("button", { name: "Təsdiqlə" }).click();
  const dialog = page.getByRole("dialog", { name: "INV-1038 paketini təsdiqlə" });
  await dialog.getByRole("button", { name: "Təsdiqlə" }).click();
  await expect(dialog.getByRole("alert")).toHaveText("Təsdiqdən əvvəl bu qeydi işarələyin.");
  await dialog.getByRole("checkbox").check();
  await dialog.getByRole("button", { name: "Təsdiqlə" }).click();
  await expect(dialog).toBeHidden();
  await expect(
    page.getByRole("region", { name: /-lik faktura paketi göndərilməyə hazırdır$/ }),
  ).toBeVisible();

  await page.getByRole("button", { name: "İxrac et" }).click();
  const exp = page.getByRole("dialog", { name: "INV-1038: ixrac paketi" });
  const zip = page.waitForEvent("download");
  await exp.getByRole("button", { name: "İxrac et və manifesti yüklə" }).click();
  expect((await zip).suggestedFilename()).toMatch(/^Prefly_INV-1038_v\d+\.zip$/);
  await expect(page.getByText(/INV-1038 v\d+ ixrac edildi\. Manifest yükləndi\./)).toBeVisible();

  const again = page.waitForEvent("download");
  await page.getByRole("button", { name: "Manifesti yenidən yüklə" }).click();
  await again;
  await expect(page.getByText(/yeni audit hadisəsi yaradılmadı/)).toBeVisible();
});
