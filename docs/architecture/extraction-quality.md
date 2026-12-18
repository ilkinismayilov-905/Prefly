# Çıxarış keyfiyyəti (B-36)

Kod: `apps/api/src/payproof/extraction/quality.py` (təmiz, I/O yoxdur), `extraction/shape.py` (tipli yoxlama), `extraction/persist.py`, `services/corrections.py`. Kontrakt: `ExtractedField` (`packages/contracts/openapi.yaml`).

## Hər sahədə nə saxlanılır

| Sahə | Məna |
|---|---|
| `source_type` | `pdf_text` · `ocr` (PDF adapteri skan faylda) · `llm` · `mock` (hazır nəticə, LLM fallback da daxil) · `manual` (insan düzəldib) |
| `adapter_version` | `mock@1`, `pdf_text@1` və ya `<model>@<prompt_version>`. `manual` üçün `null` |
| `confidence` | Həmişə `null` = "Qiymətləndirilməyib" (aşağıya bax) |
| `review_reason` | Yalnız `review_status = REVIEW_REQUIRED` olanda doludur (DB CHECK) |
| `previous_value`, `corrected_by`, `correction_reason` | Son əl düzəlişi: əvvəl göstərilən dəyər, kim, niyə |

## `review_reason`

Kritik sahələr: faktura `po_ref`, `total`, hər sətrin `qty` və `unit_price`. Redaktə olunan sahə sətirləri yalnız PO, `qty` və `unit_price` üçündür. Faktura nömrəsi və tarixi hələ çıxarılmır. Valyutanın mənbə istinadı yoxdur.

| Səbəb | Nə vaxt | Prioritet |
|---|---|---|
| `PROVIDER_ERROR` | AI əlçatmazdır (nəticədə `meta.fallback` var). Bütün sahələr boşdur, heç bir dəyər uydurulmur | 1 |
| `CONTRADICTORY` | Adapter eyni sətri (məhsul kodu) iki dəfə fərqli dəyərlə qaytarıb. Oxunuşlar `raw_value`-da `12 / 15` kimi qalır | 2 |
| `UNREADABLE` | Adapter sahəni oxuya bilməyib, ya da sətir dəyəri yoxdur. PO-nun sadəcə olmaması fakt sayılır və R-001-ə qalır | 3 |
| `MISSING_EVIDENCE` | Dəyər var, amma səhifə + sitat (boş olmayan quote) yoxdur | 4 |

Səbəbi olan sahənin dəyəri qaydalara verilmir: `value = null`, oxunan mətn `raw_value`-da qalır, faktura sətrində də dəyər `NULL` yazılır. Ona görə qayda `UNKNOWN` olur, heç vaxt `PASS` olmur. Sübutsuz `total` da saxlanılmır. Səbəbi olan hər sahə sənəd versiyasını `REVIEW_REQUIRED` edir.

## Niyə `confidence` bu gün `null`-dur

Kalibrasiya yoxdur: etiketlənmiş nümunələrdə ölçülmüş dəqiqlik olmadan istənilən faiz uydurmadır. Modelin öz bildirdiyi ehtimal kalibrasiya deyil, ona görə saxlanılmır və göstərilmir. API sxemi `confidence`-i tipli `None` kimi verir. DB sütunu (`0..1`) gələcək kalibrasiya üçündür.

## Qayda: confidence deterministik nəticəni dəyişmir

Qayda mühərriki `confidence`-i görmür. Yüksək etibarlılıq belə `FAIL` və ya `UNKNOWN` nəticəsini `PASS`-a qaldırmır, qiymət fərqi bloklamağa davam edir. Etibarlılıq yalnız insana hansı sahəyə baxmalı olduğunu göstərə bilər.

## Tipli yoxlama

`validate()` əvvəlcə `shape.check_types` çağırır: mənbə (`mock|pdf|llm`), `meta` (str → str; `llm` üçün `model` və `prompt_version` məcburidir), `Decimal` məbləğlər (float və NaN rədd), `tuple` sətirlər, `bool` imza, səhifə `int` (bool yox), boş olmayan sitat. Səhv çıxış `InvalidExtraction` verir (təkrar cəhd, sonra `FAILED`), mesajda dəyər yoxdur.

## Əl düzəlişi

`correct_field`: səbəb ≥ 5 simvol, köhnə versiya `409`. `previous_value` = əvvəlki dəyər, o yoxdursa oxunan mətn. `source_type = manual`, `adapter_version`, `confidence`, `review_reason` silinir, status `CORRECTED`. Paket versiyası artır, yoxlama təkrarlanır. Audit `details`: `from`, `to`, `reason`, `actor`, `package_version_from`, `package_version`. Orijinal fayl (storage açarı, SHA-256) dəyişmir.
