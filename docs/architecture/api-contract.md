# API müqaviləsi — konvensiyalar və endpoint-lər

Həqiqət mənbəyi: `packages/contracts/openapi.yaml` (S-04). Bu sənəd onun qaydalarını izah edir. Müqavilə dəyişikliyi yalnız `/contract-change` prosesi ilə.

## Konvensiyalar
- Prefiks `/v1`. JSON, `snake_case` sahələr. TS client-də də `snake_case` saxlanılır (çevirmə yoxdur — sadəlik).
- Auth: `Authorization: Bearer <JWT>`. Tenant JWT-dəki üzvlükdən; body-də `company_id` qəbul edilmir.
- Pul: `{"amount": "12000.00", "currency": "AZN"}` — **string**. Miqdar: string (`"800"`).
- Vaxt: ISO 8601 UTC (`2026-11-03T09:12:00Z`); tarix: `2026-11-03`.
- Siyahılar: cursor pagination — `?limit=50&cursor=…` → `{"items": [...], "next_cursor": null}`. Filtr və sıralama query parametrləri ilə (`status`, `customer_id`, `owner_id`, `issue`, `from`, `to`, `q`, `sort=-updated_at`).
- Versiyanı dəyişən sorğularda body-də `expected_version` → uyğun deyilsə `409 VERSION_CONFLICT`.
- Approve, export, upload: `Idempotency-Key` header-i (UUID). Təkrar sorğu əvvəlki cavabı qaytarır.
- Uzun iş: `202 Accepted` + `{"job_id": …}` → `GET /v1/jobs/{id}`.
- Dil: `Accept-Language: az | en` (default `az`; `en-GB`, q-siyahıları qəbul olunur, başqa dil → `az`). İstifadəçiyə görünən mətnlər bu dildə qaytarılır; kodlar, enum-lar və saxlanmış audit mesajları dəyişmir. Cavablarda `Vary: Accept-Language`.

## Xəta formatı
```json
{ "error": { "code": "VERSION_CONFLICT", "message": "Paket v3-ə yenilənib; səhifəni yeniləyin.", "details": {} } }
```
| HTTP | code nümunələri |
|---|---|
| 400/422 | `VALIDATION_ERROR` (400 — formatı yanlış body), `TASK_STATUS_NOT_ALLOWED`, `INVOICE_REQUIRED`, `IDEMPOTENCY_KEY_REUSED` (eyni açar, fərqli body) |
| 401 | `UNAUTHENTICATED` |
| 403 | `FORBIDDEN` (rol icazəsi yoxdur) |
| 404 | `NOT_FOUND` (başqa tenant-ın obyekti də 404 qaytarır, 403 yox) |
| 409 | `VERSION_CONFLICT`, `PACKAGE_NOT_READY`, `PACKAGE_NOT_DELETABLE`, `TASK_ALREADY_OPEN`, `DUPLICATE_FILE`, `DUPLICATE_INVOICE`, `IDEMPOTENCY_IN_PROGRESS` |
| 413/415 | `FILE_TOO_LARGE`, `UNSUPPORTED_FILE_TYPE` |
| 429 | `RATE_LIMITED` (yükləmə, paket yaratma, dev-login; `Retry-After` header-i, `details.retry_after` saniyə) |

`message` Azərbaycan dilindədir və UI-də göstərilə bilər.

## Endpoint-lər (P0)
| Metod və yol | Məqsəd | Rol | Step |
|---|---|---|---|
| `GET /v1/auth/dev-users` | Dev-login seçimi üçün demo istifadəçilər (yalnız `ENV=dev`) | — | B-10 |
| `POST /v1/auth/dev-login` | Demo istifadəçi üçün JWT (yalnız `ENV=dev`) | — | B-10 |
| `GET /v1/me` | Cari istifadəçi, rol, səlahiyyətlər | hamı | B-10 |
| `GET /v1/company/policy` | Şirkətin nəzarət siyasəti (`maker_checker`, default `false`) | hamı | B-38b |
| `PATCH /v1/company/policy` | Siyasəti dəyişmək; hər dəyişiklik `company.policy_changed` auditi | admin (`MANAGE_COMPANY_POLICY`) | B-38b |
| `GET /v1/users` | Şirkət üzvləri (məsul / sahib / filtr seçimi; `?assignable=true`) | hamı | B-10 |
| `GET /v1/dashboard` | KPI-lər, valyuta üzrə məbləğ, problem növləri, yaş; `listPackages` filtrləri və `metrics` (B-41: owner, gün, bloklanmış dəyər / ölçülə bilən fərq, müddətlər, gecikmiş tapşırıq, problemli müştəri) | hamı | B-11, B-41 |
| `GET /v1/packages` | Siyahı + filtr + sıralama | hamı | B-11 |
| `POST /v1/packages` | Yeni paket (sənəd dəsti ilə) | operator, approver | B-24 |
| `GET /v1/packages/{id}` | Detal: versiya, sənədlər, müqayisə, yoxlamalar, tapşırıqlar | hamı | B-11 |
| `DELETE /v1/packages/{id}` | Heç vaxt təsdiqlənməmiş paketi silmək | operator | B-24 |
| `POST /v1/packages/{id}/documents` | Sənəd yükləmək (multipart) → job; `additional=true` paketə ikinci/üçüncü `order` və ya `delivery` sənədi əlavə edir (faktura üçün 422) | operator, approver | B-13, S-37 |
| `POST /v1/documents/{id}/versions` | Yeni sənəd versiyası → job | operator, approver | B-13 |
| `POST /v1/upload-sessions` | Müvəqqəti yükləmə sessiyası (çağıranın, 24 saat); hələ paket sənədi deyil | operator, approver (`EDIT_PACKAGE`) | B-39a |
| `GET /v1/upload-sessions/{id}/files` | Sessiyanın faylları və skan vəziyyəti (yalnız metadata) | sessiyanın sahibi | B-39a |
| `POST /v1/upload-sessions/{id}/files` | 1–20 fayl (multipart `files`); hər fayl `CLEAN` / `QUARANTINED` / `REJECTED` + `reason`; yalnız `CLEAN` saxlanılır | sessiyanın sahibi | B-39a |
| `DELETE /v1/upload-sessions/{id}/files/{file_id}` | Faylı sessiyadan silmək (saxlanmış nüsxə də silinir) | sessiyanın sahibi | B-39a |
| `POST /v1/upload-sessions/{id}/classify` | `CLEAN` faylları təsnif et (ad + mətn başlığı; AI yalnız təklif edir; siqnal yoxdursa `UNKNOWN`) → `UploadProposal` | sessiyanın sahibi | B-39b |
| `GET /v1/upload-sessions/{id}/proposal` | Qruplaşdırma təklifi: hər faktura ayrı qrup, sübut (PO, VÖEN, ad, AI), çatışmayanlar (`CREATE` / `APPROVAL`) | sessiyanın sahibi | B-39b |
| `PUT /v1/upload-sessions/{id}/files/{file_id}/kind` | Növü əl ilə təyin et (audit); paketə ötürülmüş fayl → 409 `ALREADY_CONFIRMED` | sessiyanın sahibi | B-39b |
| `POST /v1/upload-sessions/{id}/groups` | Bir qrupu təsdiqlə → mövcud `createPackage` xətti (202 `JobAccepted`); faktura faylı üzrə idempotent | sessiyanın sahibi | B-39b |
| `POST /v1/import-batches` | Kütləvi idxal: 1–20 fayl/ZIP (multipart `customer_id`, `owner_id`, `files`) → `ImportBatch` (201); təhlükəli ZIP bütövlükdə bir `FAILED` element; kvota → 422 `BATCH_TOO_LARGE` \| `TENANT_QUOTA` | operator, approver, admin (`EDIT_PACKAGE`) | B-40a |
| `POST /v1/upload-sessions/{id}/import-batches` | Sessiyanın fayllarından batch (`customer_id`, `owner_id`) | sessiyanın sahibi | B-40a |
| `GET /v1/import-batches` | Şirkətin batch-ləri (yenidən köhnəyə, `limit`/`cursor`), sayğaclar elementlərdən hesablanır | `EDIT_PACKAGE` | B-40a |
| `GET /v1/import-batches/{id}` | Bir batch: sayğaclar + hər elementin statusu (`QUEUED`…`CANCELLED`) və səbəbi; idxal heç vaxt təsdiq/ixrac etmir | `EDIT_PACKAGE` | B-40a |
| `POST /v1/import-batches/{id}/retry-failed` | Yalnız `FAILED` + `PROCESSING_ERROR`, faylı saxlanan (TTL 7 gün), < 3 cəhd elementləri yenidən `QUEUED`; uğurlu/dublikat/rədd edilmiş heç vaxt təkrarlanmır, ikinci paket yaranmır → `ImportBatch` (200) | `EDIT_PACKAGE` | B-40b |
| `POST /v1/import-batches/{id}/cancel-unstarted` | `QUEUED` → `CANCELLED`; `PROCESSING` toxunulmur; idempotent → `ImportBatch` (200) | `EDIT_PACKAGE` | B-40b |
| `GET /v1/import-batches/{id}/error-report` | Paket olmayan elementlər: kod, mesaj, cəhd, `retriable`, növə görə saylar (`ImportErrorReport`); `format=csv` — formula inyeksiyasına qarşı (`=`,`+`,`-`,`@`, tab, CR → `'`), sənəd mətni yoxdur | `EDIT_PACKAGE` | B-40b |
| `GET /v1/documents/versions/{id}/file` | Qısa ömürlü (5 dəq) imzalı link | hamı | B-13 |
| `GET /v1/jobs/{id}` | Emal vəziyyəti | hamı | B-14 |
| `GET /v1/packages/{id}/match-candidates` | Sifariş namizədləri + səbəb | hamı | B-16 |
| `POST /v1/packages/{id}/matches` | Sifariş əlaqəsini təsdiqləmək; `mode` = `replace` (default, əsas sifariş) · `add` (əlavə sifariş) · `remove` (əlavə sifarişi çıxarmaq; əsas sifariş → 422) | operator, approver | B-16, S-37 |
| `GET /v1/packages/{id}/allocations` | Bağlı sifarişlərin hər sətri üzrə sifariş / qəbul / əvvəl fakturalanmış / cari ayrılmış / qalıq miqdar (string, 3 onluq) — yalnız oxu | hamı | S-37 |
| `PATCH /v1/fields/{id}` | Çıxarışı mənbəyə əsasən düzəltmək (səbəb məcburi) | operator, approver | B-18 |
| `POST /v1/packages/{id}/signature-review` | İmzanın vizual mövcudluğunu qeyd etmək | operator, approver | B-17 |
| `POST /v1/packages/{id}/validate` | Cari versiya üzrə yoxlama | operator, approver | B-17 |
| `GET /v1/tasks` · `POST /v1/packages/{id}/tasks` · `PATCH /v1/tasks/{id}` · `DELETE /v1/tasks/{id}` | Tapşırıqlar | yazmaq: operator, approver | B-19 |
| `POST /v1/packages/{id}/approve` | Cari versiyanı təsdiqləmək | **approver** | B-20 |
| `POST /v1/packages/{id}/return-for-revision` | Cari versiyanı düzəlişə qaytarmaq: səbəb (≥5), məsul (şirkət üzvü), tələb olunan iş (≥5), son tarix (bu gün və ya sonra). Paket `resubmit`-ə qədər `NEEDS_FIX` qalır — avtomatik yoxlama qaytarmanı bağlamır | **approver** | B-38a |
| `POST /v1/packages/{id}/reject` | Cari versiyanı rədd etmək (səbəb ≥5): həmin versiya təsdiqlənmir, ixrac edilmir, rezerv azad olunur | **approver** | B-38a |
| `POST /v1/packages/{id}/resubmit` | Qaytarılmış paketi düzəlişdən sonra yenidən təqdim etmək → yeni versiya + təkrar yoxlama | operator, approver | B-38a |
| `GET /v1/packages/{id}/decisions` | Qərar jurnalı (APPROVE, RETURN_FOR_REVISION, REJECT, RESUBMIT) — bütün versiyalar, köhnədən yeniyə; append-only | hamı | B-38a |
| `POST /v1/packages/{id}/export` | Seçilmiş sənədlərlə ixrac (manifest + zip) | operator, approver | B-21 |
| `GET /v1/packages/{id}/internal-report` | Daxili yoxlama hesabatı | hamı | B-21 |
| `GET /v1/exports/{id}/download` | Mövcud ixracın zip-i üçün yeni qısa ömürlü link | hamı | B-21 |
| `GET /v1/packages/{id}/audit` · `GET /v1/audit` (`?format=csv`) | Audit | hamı | B-12 |
| `GET /v1/customers` · `GET/POST /v1/customers/{id}/requirements` | Qayda dəstləri | yazmaq: **approver** | B-22 |
| `POST /v1/customers` · `PATCH /v1/customers/{id}` · `POST …/archive` · `POST …/restore` · `GET …/history` | Müştəri profili (dublikat VÖEN → 409 `DUPLICATE_VOEN`, arxivlənmiş → 409 `CUSTOMER_ARCHIVED`) | yazmaq: `MANAGE_CUSTOMERS` | S-34, B-34a |
| `POST /v1/customers/{id}/requirements/preview` | Tələb dəyişikliyinin təsiri (diff + təsirlənən paketlər), yazmır | `MANAGE_REQUIREMENTS` | S-34, B-34b |
| `GET /v1/notifications` · `POST /v1/notifications/{id}/read` · `POST /v1/notifications/read-all` | Bildirişlər; `kind` (`GENERAL` \| `MENTION`) + `link` (paket, versiya, hədəf, `comment-<id>` anchor). MENTION yalnız oxunan anda hələ çatdırıla bilirsə görünür (paketə baxış icazəsi, paket silinməyib, şərh gizlədilməyib) | hamı | B-23, B-42 |
| `GET /v1/inbox/review` · `POST /v1/inbox/messages/{id}/reprocess` | Poçt baxış növbəsi (`NEEDS_REVIEW` və `FAILED`, şirkətə görə; paket yaratmır). Yenidən emal yalnız `FAILED` üçün (digərləri 409); saxlanmış xam mail istifadə olunur, audit `mail.reprocess_requested` | `EDIT_PACKAGE` (`VIEW`-dan fərqli: operator və təsdiqçi, oxucu yox) | B-43b |
| `GET /v1/packages/{id}/comments` · `POST /v1/packages/{id}/comments` · `PATCH /v1/comments/{id}` · `POST /v1/comments/{id}/hide` · `GET /v1/packages/{id}/mention-candidates` | Daxili şərhlər (paket, versiya, problem, tapşırıq; cavablar; redaktə tarixçəsi; silinmə yox — gizlətmə). Mention yalnız ID ilə; icazəsiz/başqa şirkət → 422 `MENTION_NOT_ALLOWED`. Şərh paketi, versiyanı, statusu, təsdiqi dəyişmir; ixraca düşmür | oxu: `VIEW`; yazmaq: `COMMENT`; başqasınınkını gizlətmək: `MODERATE_COMMENTS` | B-42 |
| `GET /v1/events` | Canlı hadisə axını (`text/event-stream`, ID-only `LiveEvent`, 15 s heartbeat; ADR-0010) | hamı | B-12b |
| `POST /v1/demo/reset` | Demo məlumatı sıfırlamaq (yalnız `ENV=dev`) | — | I-02 |

## Paket detalı cavabının forması (qısa)
```json
{
  "id": "…", "invoice_number": "INV-1042", "version": 4, "status": "READY_FOR_APPROVAL",
  "customer": {"id": "…", "name": "B Mağazalar Şəbəkəsi"},
  "total": {"amount": "12000.00", "currency": "AZN"},
  "requirement_set": {"version": 2, "require_po": true, "require_delivery": true, "require_signature": true},
  "link": {"confirmed": true, "order_po": "PO-381", "method": "human", "candidates": []},
  "documents": [{"type": "invoice", "current": {"version_no": 2, "file_name": "…", "status": "EXTRACTED"}, "history": [...]}],
  "comparison": {"rows": [...]},
  "checks": [{"rule_id": "R-001", "outcome": "PASS", "cascade": false, "message": "…", "evidence": [{"document_version_id": "…", "page": 1, "quote": "…", "bbox": null}], "fix_hint": null}],
  "summary": {"pass": 9, "fail": 0, "unknown": 0, "not_applicable": 0, "blocking": []},
  "current_approval": {"approver": "…", "at": "…", "version": 4} ,
  "tasks": [...], "permissions": {"can_approve": false, "can_export": true, "can_edit": true}
}
```
`permissions` UI üçün ipucudur; server hər sorğuda yenidən yoxlayır.

**Çoxsənədli paket (S-37, 0.8.0).** `link.order_id` əsas sifarişdir (köhnə istehlakçılar üçün dəyişmir); `link.orders` bütün bağlı sifarişləri əsas sifariş birinci olmaqla verir (optional — köhnə server göndərmir). Bir paketdə bir faktura, bir neçə sifariş və təhvil sənədi ola bilər; `documents` siyahısı onsuz da massivdir. Qaydalar (R-002…R-009) bütün bağlı sifarişləri və hər təhvil sənədinin cari versiyasını birləşmiş snapshot kimi oxuyur; uyğunsuzluq (fərqli valyuta, vahid, qiymət, alıcı, oxunmamış PO) yalnız `UNKNOWN`/`FAIL` verə bilər. Təsdiq anında rezerv yenidən yoxlanır; artıq sığmırsa mövcud `409 PACKAGE_NOT_READY` (`details.allocation`) qaytarılır — yeni xəta kodu yoxdur. Bölgü redaktəsi (`PUT …/allocations`) bu versiyada yoxdur: bölgü sənədlərdən və sifariş əlaqələrindən yaranır; split redaktoru (W-37) üçün ayrıca kontrakt dəyişikliyi ediləcək.

## Canlı hadisələr — `GET /v1/events` (ADR-0010)
- `Authorization: Bearer` header-i ilə (fetch əsaslı klient; token query string-də qəbul edilmir). Tenant yalnız JWT-dən.
- Cavab `text/event-stream`; hər hadisə `id: <event_id>`, `event: <type>`, `data: <LiveEvent JSON>`. Hər 15 s `: ping`.
- `LiveEvent`: `{event_id, company_id, type, package_id, package_version, actor_id, at}` — biznes məlumatı yoxdur; `package_id`/`package_version` paketə aid olmayan hadisədə, `actor_id` sistem əməliyyatında `null`. `type` siyahısı müqavilədədir (S-09).
- `Last-Event-ID` qəbul edilir, P0-da replay yoxdur — klient (yenidən) qoşulanda bütün keşi invalidate edir.
- Hadisə yalnız tranzaksiya commit olunandan sonra çıxır. `401` → klient axını dayandırır və girişə yönləndirir.
