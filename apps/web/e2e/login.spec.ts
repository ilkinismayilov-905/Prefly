import { expect, test } from "./fixtures";

const HINT = "Davam etmək üçün hesab seçin.";

test.describe("login screen", () => {
  test("desktop: brand panel, hint and submit state", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/login");

    const aside = page.getByRole("complementary", { name: "Prefly haqqında" });
    await expect(aside).toBeVisible();
    await expect(aside.getByText("Prefly").first()).toBeVisible();
    await expect(aside.getByText("Faktura paketlərinin hazırlığı və təsdiqi")).toBeVisible();
    await expect(
      page.getByRole("heading", { level: 1, name: "Demo hesabını seçin" }),
    ).toBeVisible();

    const submit = page.getByRole("button", { name: "Daxil ol" });
    await expect(page.getByText(HINT)).toBeVisible();
    await expect(submit).toBeDisabled();

    await page.getByText("Aygün Məmmədova").click(); // label: the radio is visually hidden
    await expect(page.getByRole("radio", { name: /Aygün Məmmədova/ })).toBeChecked();
    await expect(page.getByText(HINT)).toHaveCount(0);
    await expect(submit).toBeEnabled();
  });

  test("mobile: no aside, no horizontal overflow, tap-sized button", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/login");

    await expect(
      page.getByRole("heading", { level: 1, name: "Demo hesabını seçin" }),
    ).toBeVisible();
    await expect(page.getByRole("complementary", { name: "Prefly haqqında" })).toBeHidden();
    await expect(page.getByText("Sintetik məlumatlarla demo")).toBeVisible();

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    );
    expect(overflow).toBe(true);

    const box = await page.getByRole("button", { name: "Daxil ol" }).boundingBox();
    expect(box).not.toBeNull();
    expect(box!.height).toBeGreaterThanOrEqual(44);
  });

  test("keyboard: arrow keys move the checked radio", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/login");

    const group = page.getByRole("radiogroup", { name: "Demo hesabını seçin" });
    const radios = group.getByRole("radio");
    await page.keyboard.press("Tab");
    await expect(radios.first()).toBeFocused();

    await page.keyboard.press("ArrowDown");
    const checked = group.getByRole("radio", { checked: true });
    await expect(checked).toHaveCount(1);
    await expect(checked).toBeFocused();
    const first = await checked.getAttribute("value");

    await page.keyboard.press("ArrowDown");
    await expect(checked).toHaveCount(1);
    expect(await checked.getAttribute("value")).not.toBe(first);
  });
});
