import { mockIds } from "@payproof/mocks";
import { screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { usePackageList } from "@/features/packages";
import { renderHookWithQuery, renderWithQuery } from "@/test/render";
import { PackageDetailScreen } from "./package-detail-screen";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));
const PKG_1042 = mockIds.pkg("pkg_1042");

test("loading, then breadcrumb and header with the package's key facts", async () => {
  renderWithQuery(<PackageDetailScreen id={PKG_1042} />);
  expect(screen.getByRole("status")).toHaveTextContent("Yüklənir…");
  expect(await screen.findByRole("heading", { level: 1, name: "INV-1042" })).toBeInTheDocument();
  const crumb = screen.getByRole("navigation", { name: "Yol" });
  expect(within(crumb).getByRole("link", { name: "Faktura paketləri" })).toHaveAttribute(
    "href",
    "/packages",
  );
  expect(crumb).toHaveTextContent("INV-1042");
  const meta = within(screen.getByLabelText("Paket məlumatları"));
  const fact = (term: string) => meta.getByText(term, { selector: "dt" }).nextElementSibling;
  expect(fact("Müştəri")).toHaveTextContent("B Mağazalar Şəbəkəsi");
  expect(fact("Məbləğ")).toHaveTextContent("12.000,00 AZN");
  expect(fact("Tarix")).toHaveTextContent(/^\d{2}\.\d{2}\.\d{4}$/);
  expect(fact("Qayda dəsti")).toHaveTextContent(/^v\d+$/);
  expect(fact("Məsul")).toHaveTextContent("Aygün Məmmədova");
  expect(screen.getByText(/^Paket v\d+$/)).toBeInTheDocument();
  // why it cannot go forward, named in the header itself
  expect(screen.getByText("Bloklayır:").parentElement).toHaveTextContent(/R-001 .+\(uyğunsuz\)/);
});

test("a missing package says so and leads back to the list", async () => {
  renderWithQuery(<PackageDetailScreen id="0193a000-0000-7000-8002-000000009999" />);
  expect(await screen.findByRole("heading", { name: "Paket tapılmadı" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Paketlərə qayıt" })).toHaveAttribute(
    "href",
    "/packages",
  );
});

test("discrepancies come first, then the full comparison and the documents", async () => {
  renderWithQuery(<PackageDetailScreen id={PKG_1042} />);
  const docs = await screen.findByRole("region", { name: "Sənədlər və versiyalar" });
  const regions = within(docs.parentElement!).getAllByRole("region");
  expect(
    regions.map((r) => r.getAttribute("aria-labelledby") && r.querySelector("h2")?.textContent),
  ).toEqual(["Uyğunsuzluqlar", "Müqayisə", "Bölgü: sətir üzrə qalıq", "Sənədlər və versiyalar"]);
});

test("PROCESSING: only the banner and history, no results yet", async () => {
  const list = renderHookWithQuery(() => usePackageList({ status: ["PROCESSING"] }));
  await waitFor(() => expect(list.result.current.data?.items.length).toBeGreaterThan(0));
  renderWithQuery(<PackageDetailScreen id={list.result.current.data!.items[0]!.id} />);
  await screen.findByRole("region", { name: "Fəaliyyət tarixçəsi" });
  expect(screen.queryByRole("region", { name: "Sənədlər və versiyalar" })).toBeNull();
});

test("INV-1042: the order choice opens from the open issue and from the banner", async () => {
  const { default: userEvent } = await import("@testing-library/user-event");
  renderWithQuery(<PackageDetailScreen id={PKG_1042} />);
  const issues = await screen.findByRole("region", { name: "Uyğunsuzluqlar" });
  await userEvent.click(within(issues).getByRole("button", { name: /R-002/, expanded: false }));
  await userEvent.click(within(issues).getByRole("button", { name: "Sifarişi seç" }));
  expect(
    await screen.findByRole("dialog", { name: "INV-1042: sifarişi seçin və təsdiqləyin" }),
  ).toBeInTheDocument();
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await userEvent.click(screen.getByRole("button", { name: "Bax və təsdiqlə" }));
  expect(
    await screen.findByRole("dialog", { name: "INV-1042: sifarişi seçin və təsdiqləyin" }),
  ).toBeInTheDocument();
});

test("readonly (Kamran): the same package, with nothing to act on", async () => {
  setToken(`mock.${mockIds.user("u5")}`);
  renderWithQuery(<PackageDetailScreen id={PKG_1042} />);
  const issues = await screen.findByRole("region", { name: "Uyğunsuzluqlar" });
  expect(await screen.findByText("Yalnız baxış")).toBeInTheDocument();
  expect(within(issues).getAllByRole("button", { name: /^Mənbəyə bax/ }).length).toBeGreaterThan(0);
  for (const name of ["Bax və təsdiqlə", "Sifarişi seç", "Yenidən yoxla", "Tapşırıq yarat"])
    expect(screen.queryByRole("button", { name })).toBeNull();
  expect(screen.queryByRole("button", { name: /yüklə/i })).toBeNull();
});
