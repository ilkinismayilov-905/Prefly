import type { ApiError, Schemas } from "@payproof/api-client";
import { profileText } from "@payproof/api-client/i18n";
import type { CustomerFields } from "../queries";

type Customer = Schemas["Customer"];
export type Key =
  "name" | "voen" | "external_id" | "contact_name" | "contact_phone" | "finance_email";
export type Values = Record<Key | "payment_term_days", string>;
export type Errors = Partial<Record<keyof Values, string>>;

const t = profileText;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const OPTIONAL: Key[] = ["contact_name", "contact_phone", "finance_email"];

export const initial = (c?: Customer): Values => ({
  name: c?.name ?? "",
  voen: c?.voen ?? "",
  external_id: c?.external_id ?? "",
  contact_name: c?.contact_name ?? "",
  contact_phone: c?.contact_phone ?? "",
  finance_email: c?.finance_email ?? "",
  payment_term_days: c?.payment_term_days == null ? "" : String(c.payment_term_days),
});

export function validate(v: Values): Errors {
  const e: Errors = {};
  const name = v.name.trim();
  if (!name || name.length > 200) e.name = t.errName;
  if (!/^[0-9]{10}$/.test(v.voen.trim())) e.voen = t.errVoen;
  const mail = v.finance_email.trim();
  if (mail && !EMAIL.test(mail)) e.finance_email = t.errEmail;
  const term = v.payment_term_days.trim();
  if (term && !(/^[0-9]{1,3}$/.test(term) && Number(term) <= 365)) e.payment_term_days = t.errTerm;
  return e;
}

/** Create: filled fields only. Edit: changed fields only, a cleared optional field is sent as null. */
export function toBody(v: Values, before: Values, edit: boolean): Partial<CustomerFields> {
  const body: Record<string, string | number | null> = {};
  const texts: Key[] = ["name", "voen", "external_id", ...OPTIONAL];
  for (const k of texts) {
    const now = v[k].trim();
    if (edit ? now === before[k].trim() : !now) continue;
    if (!now && !OPTIONAL.includes(k)) continue; // required / server-generated: never cleared
    body[k] = now || null;
  }
  const term = v.payment_term_days.trim();
  if (edit ? term !== before.payment_term_days.trim() : term) {
    body.payment_term_days = term ? Number(term) : null;
  }
  return body as Partial<CustomerFields>;
}

export const fieldErrors = (e: ApiError) => (e.details.fields ?? {}) as Record<string, unknown>;
export const existingNames = (e: ApiError) =>
  ((e.details.existing ?? []) as { id: string; name: string }[]).map((x) => x.name);
