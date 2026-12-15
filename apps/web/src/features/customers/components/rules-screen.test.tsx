import { mockIds } from "@payproof/mocks";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { RulesScreen } from "./rules-screen";

const toast = vi.hoisted(() => ({ success: vi.fn(), warning: vi.fn(), error: vi.fn() }));
vi.mock("sonner", () => ({ toast }));
const nav = vi.hoisted(() => ({ search: "" }));
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(nav.search) }));
beforeEach(() => {
  Object.values(toast).forEach((f) => f.mockReset());
  nav.search = "";
});

const card = (name: string) => screen.findByRole("region", { name });
const as = (user: string, customer?: string) => {
  if (customer) nav.search = `customer=${mockIds.customer(customer)}`;
  setToken(`mock.${mockIds.user(user)}`);
  renderWithQuery(<RulesScreen />);
};

test("customers are listed with their rules in words; the URL picks the one shown", async () => {
  as("u2", "c1");
  const b = await card("B Mağazalar Şəbəkəsi");
  const list = screen.getByRole("navigation", { name: "Müştərilər" });
  const current = within(list).getByRole("link", { current: "page" });
  expect(current).toHaveTextContent("B Mağazalar Şəbəkəsi");
  expect(current).toHaveTextContent(/v2 · PO · Təhvil · İmza · ±0,01/);
  expect(within(list).getAllByRole("link")[1]).toHaveAttribute(
    "href",
    `/rules?customer=${mockIds.customer("c2")}`,
  );
  expect(within(b).getByText("Qayda dəsti v2")).toBeInTheDocument();
  expect(within(b).getByRole("switch", { name: /imza tələb olunur/ })).toBeChecked();
  expect(screen.queryByRole("heading", { name: "Müqavilədən qayda namizədi" })).toBeNull();
});

test("approver: the coverage follows the form, a diff and the impact precede the save", async () => {
  as("u2", "c2");
  const c = await card("C Restoran Qrupu");
  const save = within(c).getByRole("button", { name: "Yeni versiya kimi təsdiqlə" });
  const tol = within(c).getByLabelText(/toleransı/);
  await userEvent.clear(tol);
  await userEvent.type(tol, "1,50");
  await userEvent.click(save);
  expect(within(c).getByText("Düzgün məbləğ yazın (0,00 – 1,00).")).toBeInTheDocument();
  expect(within(c).getByText("Ən azı 10 simvolla səbəb yazın.")).toBeInTheDocument();

  await userEvent.click(within(c).getByRole("button", { name: "0,01" }));
  await userEvent.type(within(c).getByLabelText(/əsaslandırılması/), "Müştərinin məktubu, 07.11");
  await userEvent.click(save);
  expect(toast.warning).toHaveBeenCalledWith("Dəyişiklik yoxdur — yeni versiya yaradılmadı.");

  const r008 = () => within(c).getByRole("row", { name: /R-008/ });
  expect(r008()).toHaveTextContent("Tətbiq olunmur");
  await userEvent.click(within(c).getByRole("switch", { name: /imza tələb olunur/ }));
  expect(r008()).not.toHaveTextContent("Tətbiq olunmur");
  expect(c).toHaveTextContent("İmza tələbi:Tələb olunmurTələb olunur");
  expect(
    await within(c).findByText(/yenidən yoxlanacaq|yenidən yoxlanacaq paketi yoxdur/),
  ).toBeInTheDocument();

  await userEvent.click(save);
  const dialog = await screen.findByRole("alertdialog", {
    name: "C Restoran Qrupu: qayda dəsti v2 təsdiqlənsin?",
  });
  await userEvent.click(within(dialog).getByRole("button", { name: "Yeni versiya kimi təsdiqlə" }));
  await waitFor(() =>
    expect(toast.success).toHaveBeenCalledWith(
      "C Restoran Qrupu: qayda dəsti v2 təsdiqləndi. Əlaqəli paketlər yenidən yoxlandı.",
    ),
  );
  expect(within(await card("C Restoran Qrupu")).getByText("Qayda dəsti v2")).toBeInTheDocument();
});

test.each([
  ["operator", "u1"],
  ["readonly", "u5"],
])("%s: the rules are shown in words — no switches, no save", async (_role, user) => {
  as(user, "c1");
  const b = await card("B Mağazalar Şəbəkəsi");
  expect(
    within(b).getByText(
      "Qaydaları yalnız təsdiqçi dəyişə bilər — siz cari qayda dəstinə baxırsınız.",
    ),
  ).toBeInTheDocument();
  expect(within(b).queryByRole("switch")).toBeNull();
  expect(within(b).queryByRole("button", { name: "Yeni versiya kimi təsdiqlə" })).toBeNull();
  expect(within(b).queryByLabelText(/əsaslandırılması/)).toBeNull();
  expect(within(b).getAllByText("Tələb olunur").length).toBeGreaterThan(1);
  expect(within(b).getByRole("row", { name: /R-008/ })).toHaveTextContent("Yoxlanır");
});
