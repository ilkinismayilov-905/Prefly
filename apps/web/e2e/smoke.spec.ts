import { expect, test } from "./fixtures";

const bodyBg = (page: import("@playwright/test").Page) =>
  page.evaluate(() => getComputedStyle(document.body).backgroundColor);

test("html is Azerbaijani and uses light tokens by default", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/login");
  await expect(page.locator("html")).toHaveAttribute("lang", "az");
  expect(await bodyBg(page)).toBe("rgb(246, 248, 247)"); // --bg light #f6f8f7
});

test("dark tokens follow the OS and data-theme", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/login");
  expect(await bodyBg(page)).toBe("rgb(17, 25, 22)"); // --bg dark #111916
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "light"));
  expect(await bodyBg(page)).toBe("rgb(246, 248, 247)");
});
