# Status maşınları

Sənəd, yoxlama, tapşırıq və paket statusları **ayrıdır** — bir `status` sütununda birləşdirilmir.

## Sənəd versiyası
```
UPLOADED → PROCESSING → EXTRACTED
                      → REVIEW_REQUIRED   (kritik sahə oxunmadı)
                      → FAILED            (texniki xəta; biznes FAIL deyil)
```

## Faktura paketi (törədilir)
```
PROCESSING → NEEDS_REVIEW ⇄ NEEDS_FIX → READY_FOR_APPROVAL → APPROVED_READY → EXPORTED
                 ▲                              │                  │              │
                 └──────── yeni versiya / qayda dəyişikliyi ───────┴──────────────┘
```
- Yeni versiya və ya qayda dəyişikliyi istənilən statusdan paketi yenidən yoxlamaya qaytarır; cari təsdiq `valid=false` olur.
- `EXPORTED` = həmin versiyanın paketi yüklənib. Göndərildi/qəbul edildi demək deyil. `PAID` yoxdur.

## Tapşırıq
```
OPEN ──(icraya götür)──► IN_PROGRESS ──(yoxlamaya göndər)──► SUBMITTED_FOR_RECHECK
  │                          ▲                                      │
  │                          └────── qayda hələ keçmir (sistem) ────┤
  └──────── qayda keçdi (sistem, istənilən açıq statusdan) ─────────┴──► RESOLVED
```
- `RESOLVED`-u yalnız sistem qoyur. İstifadəçi `PATCH` ilə `RESOLVED` göndərə bilməz → `422`.
- Ləğv: tapşırıq silinir (soft), audit qeydi yazılır; yoxlama nəticəsi dəyişmir.

## Təsdiq qaydaları
| Şərt | Nəticə |
|---|---|
| İstifadəçi rolu `approver` deyil | 403 |
| Status `READY_FOR_APPROVAL` deyil | 409 `PACKAGE_NOT_READY` |
| `expected_version` cari versiya deyil | 409 `VERSION_CONFLICT` |
| Eyni versiya artıq təsdiqlənib | 200, mövcud təsdiq qaytarılır (yeni audit yoxdur) |
| `expected_requirement_set_version` cari qayda dəsti deyil | 409 `VERSION_CONFLICT` (istifadəçi görmədiyi qayda versiyasını təsdiqləyə bilməz) |

Yoxlama ardıcıllığı: 403 → 409 `VERSION_CONFLICT` → (cari versiya + cari qayda dəsti üçün etibarlı təsdiq varsa) 200 mövcud → 403 `SEPARATION_OF_DUTIES` (maker-checker aktivdirsə) → 409 `PACKAGE_NOT_READY` → 200 yeni. Təkrar sorğu `Idempotency-Key`-dən asılı olmayaraq eyni cavabı alır.

### Maker-checker (B-38b)
Şirkət siyasəti `companies.maker_checker` (default **deaktiv** — davranış dəyişmir). Yalnız admin dəyişir (`PATCH /v1/company/policy`, `MANAGE_COMPANY_POLICY`); hər real dəyişiklik bir `company.policy_changed` audit hadisəsidir (actor, köhnə → yeni). Aktiv olanda təsdiq `403 FORBIDDEN`, `details.reason = SEPARATION_OF_DUTIES`, `details.involvement`:
- `PREPARER` — paketin sahibi (`owner_id`) və ya `package.created` hadisəsinin actor-u;
- `CRITICAL_CHANGE` — **cari versiyada** `field.corrected`, `link.confirmed|order_added|order_removed`, `document.uploaded`, `signature.reviewed` edən, və ya cari versiyanı yaradan `decision.resubmitted` (v−1-də yazılır) actor-u.
Sistem hərəkətləri (actor yoxdur) və müştəri qayda dəsti dəyişikliyi sayılmır. Yoxlama paket kilidi altında, siyasət şirkət sətrinin share-lock-u ilə oxunur — siyasət dəyişikliyi ilə təsdiq üst-üstə düşmür.

### Yarışlar (B-38b ③)
Qərar, ixrac, qayda dəyişikliyi və siyasət dəyişikliyi paket (və şirkət) sətri kilidi ilə növbələnir; hər ardıcıllıqda bir nəticə: köhnə versiyaya sorğu 409, rədd edilmiş/təsdiqlənməmiş versiya ixrac olunmur, təkrar yeni hadisə yaratmır. Qayda dəyişikliyi kilidi gözləyərkən ixrac olunmuş cari versiyanı artıq yeniləmir (kilid alındıqdan sonra ixrac yenidən yoxlanır).

## Qərar jurnalı (B-38a)
`package_decisions` append-only-dir (trigger UPDATE/DELETE-i rədd edir). Hər qərar paket versiyası + qayda dəsti versiyasına bağlıdır; **versiyaya bir qərar** (APPROVE, RETURN_FOR_REVISION və ya REJECT) — paket sətri kilidi + `uq_package_decisions_effective`.

| Hal | Nəticə |
|---|---|
| RETURN_FOR_REVISION | Paket `NEEDS_FIX`; yeni versiyalarda da (qayda dəyişikliyi daxil) açıq qalır — avtomatik yoxlama bağlamır. Yalnız `resubmit` (RESUBMIT qeydi + yeni versiya + yoxlama) bağlayır |
| REJECT | Həmin versiya `NEEDS_FIX`: təsdiq və ixrac 409, rezerv azad olunur. Yeni versiya yenidən qərar ala bilər |
| Eyni versiyaya eyni qərar təkrar | 200, mövcud qeyd (yeni audit yoxdur) |
| Eyni versiyaya başqa qərar (təsdiqlənmiş versiyanı rədd daxil) | 409 `PACKAGE_NOT_READY`, `details.decision` |

Yoxlama ardıcıllığı: 403 → 422 (səbəb/iş ≥5, son tarix keçmişdə deyil, məsul şirkət üzvü) → 409 `VERSION_CONFLICT` → 200 mövcud → 409 `PACKAGE_NOT_READY` → 200 yeni.

## İxrac qaydaları
| Şərt | Nəticə |
|---|---|
| Status `APPROVED_READY` deyil və cari versiya ixrac edilməyib | 409 |
| Cari versiya artıq ixrac edilib | 200, mövcud ixrac qaytarılır (yeni audit yoxdur) |
| Faktura seçilməyib | 422 (faktura məcburidir) |

Yoxlama ardıcıllığı: 403 → 409 `VERSION_CONFLICT` → (cari versiya ixrac edilibsə) 200 mövcud → 409 `PACKAGE_NOT_READY` → 422 `INVOICE_REQUIRED` → 200 yeni.
