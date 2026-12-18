# Dublikat və oxşarlıq yoxlaması (B-35)

Kod: `apps/api/src/payproof/domain/duplicates.py`. Bu modul təmizdir (yalnız stdlib), deterministikdir və AI-dən asılı deyil. `classify(new, existing)` yalnız ona verilən namizədləri görür. Tenant filtri çağıran servisin işidir. Başqa müştərinin namizədi heç vaxt uyğun sayılmır.

| Nəticə (`kind`) | Şərt (eyni `customer_id`) | Prioritet |
|---|---|---|
| `exact_conflict` | başqa paketdə eyni SHA-256 **və ya** normallaşdırılmış nömrə eynidir | 1 |
| `possible_similarity` | dəqiq səbəb yoxdur, amma `SAME_PARTIES` **və** `SAME_AMOUNT_AND_DATE` var | 2 |
| `new_version` | eyni `package_id`, fərqli SHA-256, daha böyük `version_no` (konflikt sayılmır) | 3 |
| `none` | yuxarıdakıların heç biri | — |

- Eyni paketə eyni SHA-256 ilə təkrar yükləmə idempotentdir və burada uyğunluq yaratmır. Paket daxilindəki 409 cavabını upload servisi qaytarır.
- `SAME_AMOUNT_CURRENCY` təkbaşına kifayət etmir. Dəqiq konfliktdə yalnız əlavə səbəb kimi göstərilir.
- Pul `Decimal` kimi `0.01`-ə yuvarlaqlaşdırılır və yalnız eyni valyutada müqayisə olunur (AZN ≠ USD). Boş dəyər o ox üzrə heç vaxt uyğunluq vermir.
- Funksiya dəqiq konflikti heç vaxt yumşaltmır. W-35-də istifadəçi səbəb göstərməklə yalnız `possible_similarity`-ni rədd edə bilər.
- Nömrənin normallaşdırma qaydaları və hər birinin yanlış-müsbət riski `normalize_number` docstring-indədir. Xam dəyər həmişə saxlanılır.

## B-35b: servis, iş (job) və endpoint-lər

- `services/duplicates.py` namizədləri yalnız sessiyanın şirkətindən (tenant hook) və eyni müştərinin canlı (silinməmiş) paketlərindən götürür. Identity: nömrə, faktura tarixi, çıxarılmış cəm + valyuta, cari faktura versiyasının SHA-256-sı, paket versiyası. Satıcı/alıcı VÖEN hələ çıxarılmır (`_parties` → `None`), ona görə `possible_similarity` hazırda real məlumatda yaranmır.
- `hard = true`: səbəblərdə `SAME_FILE` və ya `SAME_NUMBER_AND_CUSTOMER` var. Belə uyğunluq rədd edilə bilməz (`409 DUPLICATE_INVOICE`).
- `invoice_number_norm` nömrə yazılan hər yerdə yazılır (paket yaradılması, seed). Yarışın son müdafiəsi unikal indekslərdir (`uq_invoice_packages_live_invoice_number[_norm]`). İndeks pozulanda cavab `409 DUPLICATE_INVOICE` + `details.matches` olur.
- `create_package` işi çıxarışdan sonra dəqiq konflikt taparsa, iş `FAILED / DUPLICATE_INVOICE` ilə bitir və təkrar cəhd edilmir. `details.matches` `jobs.result.error_details`-də saxlanılır, çünki ayrıca sütun yoxdur. Uğursuz işin `result`-u API-də `null` göstərilir. Sonra failure hook yalnız bu işin yaratdığı və hələ `processing` olan paketi soft-delete edir, versiyalarını `FAILED` edir və faylları storage-dan silir. Bundan sonra `package.duplicate_rejected` audit hadisəsi yazılır. Hook idempotentdir. Paralel yaradılmada köhnə paket qalır: hələ emal olunan daha yeni paket namizəd sayılmır.
- Yeni versiya yükləyəndə (`extract_document`) başqa paketlə eyni fayl rədd edilmir. Bu hal yalnız `GET /duplicates`-də `hard` kimi görünür.
