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
