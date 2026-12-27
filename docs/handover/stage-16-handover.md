# Təhvil sənədi — Stage 16 (I-46c)

Bu sənəd Prefly-nin mövcud vəziyyətini təhvil verir: rol matrisi, konfiqurasiya, işlətmə və geri qaytarma qaydaları, funksiya → test → PR → məhdudiyyət xəritəsi. Məlumatlar sintetikdir. Hər iddia koddan və ya progress faylından götürülüb; yoxlanılmayan şey "yoxlanmayıb" kimi yazılıb.

## 1. Rol matrisi (`apps/api/src/payproof/domain/permissions.py`)

Səlahiyyət **serverdə** yoxlanır; UI yalnız düymələri gizlədir. Hər route üçün rol cədvəli `tests/api/test_permission_matrix.py`-dədir və yeni endpoint avtomatik tələb olunur.

| İcazə | Operator | Təsdiqçi | Admin | Auditor (`READONLY`) | Icraçı (`ASSIGNEE`) |
|---|:-:|:-:|:-:|:-:|:-:|
| `VIEW` | ✅ | ✅ | ✅ | ✅ | — |
| `EDIT_PACKAGE` (yükləmə, düzəliş, əlaqə, imza) | ✅ | ✅ | ✅ | — | — |
| `MANAGE_TASKS` | ✅ | ✅ | ✅ | — | — |
| `MANAGE_CUSTOMERS` | ✅ | ✅ | ✅ | — | — |
| `MANAGE_REQUIREMENTS` (müştəri qaydaları) | — | ✅ | ✅ | — | — |
| `APPROVE_PACKAGE` | — | ✅ | — | — | — |
| `EXPORT_PACKAGE` | ✅ | ✅ | ✅ | — | — |
| `DELETE_PACKAGE` (heç vaxt təsdiqlənməyən) | ✅ | — | ✅ | — | — |
| `MANAGE_COMPANY_POLICY` (maker-checker) | — | — | ✅ | — | — |
| `COMMENT` | ✅ | ✅ | ✅ | — | — |
| `MODERATE_COMMENTS` | — | ✅ | ✅ | — | — |
| `MANAGE_RECEIVABLES` (ödəniş, geri qaytarma, xatırlatma önizləməsi) | — | ✅ | ✅ | — | — |

`ASSIGNEE` daxil ola bilmir (ADR-0008). Admin təsdiq etmir: dörd göz qaydası təsdiqçidə qalır.

## 2. Konfiqurasiya və "feature flag"-lar

Ayrıca feature-flag sistemi **yoxdur**. Davranışı dəyişən real düymələr bunlardır (`apps/api/src/payproof/core/settings.py`, `.env.example`):

| Düymə | Dəyər | Təsiri |
|---|---|---|
| `ENV` | `dev` / `test` / `prod` (defolt yoxdur) | `dev`-də demo sıfırlama endpoint-i açıqdır; `prod`-da yoxdur |
| `AI_PROVIDER` | `mock` (defolt) / `pdf` / `llm` | Çıxarış mənbəyi. `llm` üçün `AI_API_KEY` lazımdır; yoxdursa sahələr `UNKNOWN` olur (heç vaxt `PASS` yox) |
| `AI_TIMEOUT_S`, `JOB_TIMEOUT_S` | 60 / 300 | AI cəhdi və worker job limiti |
| `IMPORT_MAX_BATCH_ITEMS`, `IMPORT_MAX_OPEN_ITEMS`, `IMPORT_PARALLELISM` | 200 / 1000 / 4 | Kütləvi idxal limitləri (şirkət üzrə) |
| Şirkət siyasəti (maker-checker) | UI/API ilə, `MANAGE_COMPANY_POLICY` | Eyni şəxsin hazırlayıb təsdiqləməsini bağlayır |
| Gələn poçt alias-ı `active` | DB | Alias söndürülsə hadisə `UNKNOWN_ALIAS` ilə rədd edilir |
| Xatırlatma göndərişi | **söndürülü** (`send_enabled: false`) | Yalnız önizləmə; heç nə göndərilmir və saxlanmır |

Test konfiqurasiyası: `uv run pytest` lokal Postgres 16 və S3 uyğun xidmət (MinIO və ya moto) tələb edir; test DB-si `<db>_test` ayrıca yaradılır, dev məlumatına toxunmur. `tests/conftest.py` testlərdə `ai_api_key`-i boşaldır — testlər real Claude-a çıxmır. Həcm ölçüsü yalnız `PAYPROOF_VOLUME=1` ilə işləyir (`PAYPROOF_VOLUME_N` sətir sayı, defolt 2000).

## 3. Təkrar emal (heç nəyi dublikat etmədən)

| Hal | Əmr / endpoint | Zəmanət |
|---|---|---|
| Gələn poçt yenidən emal | `POST /v1/inbox/messages/{id}/reprocess` | Eyni mesaj təkrar daxil olsa `DUPLICATE` qayıdır, yeni sətir yaranmır |
| Uğursuz idxal elementləri | `POST /v1/import-batches/{id}/retry-failed` | Paralel iki sorğu bir dəfə növbəyə qoyur (`test_import_recovery_parallel`) |
| Təsdiq / ixrac təkrarı | eyni `Idempotency-Key` və ya eyni cari versiya | Yeni hadisə yaranmır; köhnə versiya `409` |
| Migrasiya təkrarı | `make migrate` | Dəyişmir (`test_resilience_migrations`) |
| Seed təkrarı | `make seed` | Dəyişmir; `RESET=1` hamısını təmizləyir |

## 4. Müşahidə

- Loglar JSON-dur, hər sorğuda `X-Correlation-ID`; **sənəd mətni loglara yazılmır**.
- `GET /health` canlılıq yoxlaması.
- Audit append-only-dir; auditor paket üzrə `GET /v1/packages/{id}/audit` ilə oxuyur (`test_journey_decision_export`).
- Canlı yeniləmə: SSE `GET /v1/events` (`Last-Event-ID` ilə davam; `test_events_api`).

## 5. Geri qaytarma bələdçisi

1. **Kod:** problemli PR-i `git revert -m 1 <merge-sha>` ilə geri qaytarın (yeni PR). `main`-ə birbaşa yazılmır.
2. **Konteyner:** əvvəlki image teqinə qayıdın (`api`, `worker`, `web`). Miqrasiya əvvəlcə image-dən sonra geri alınır.
3. **Miqrasiya:** `uv run alembic downgrade -1` — 45 miqrasiyanın hamısında `downgrade()` var, amma **real verilənli DB-də əvvəl surət üzərində sınayın**: append-only audit və dəyişməz cədvəllər trigger-lərlə qorunur; məlumat itirən downgrade-i əllə təsdiqləyin.
4. **Davranış söndürmə:** `AI_PROVIDER=mock` (AI problemi), poçt alias-ını `inactive` (poçt axını), maker-checker siyasəti (təsdiq axını). Xatırlatma göndərişi zatən söndürülüdür.
5. **Demo:** istifadəçi menyusu → "Demo məlumatlarını sıfırla" (yalnız `ENV=dev`) və ya `make seed RESET=1`.
6. Geri qaytarmadan sonra: `make test`, `GET /health`, bir paketin audit tarixçəsi.

## 6. Funksiya → test → PR → məhdudiyyət

PR nömrələrinin tam siyahısı `docs/progress/prefly.md`-dədir; burada əsas test fayllarına keçid verilir.

| Funksiya | Əsas testlər | Məhdudiyyət |
|---|---|---|
| Qayda mühərriki (R-001…R-007), `UNKNOWN` heç vaxt `PASS` | `tests/domain`, `tests/golden`, `test_journey_partial_delivery` (R-006, [#191](https://github.com/ilkinismayilov-905/Prefly/pull/191)) | Qismən təhvil P0-da avtomatik qəbul edilmir |
| Təsdiq / ixrac / audit zənciri | `test_approval_api`, `test_journey_decision_export` ([#189](https://github.com/ilkinismayilov-905/Prefly/pull/189)), `test_decision_races` | İxrac faylı sintetikdir; ERP inteqrasiyası yoxdur |
| Dublikat qorunması | `test_duplicates_parallel`, `test_duplicates_batch_vs_upload` ([#189](https://github.com/ilkinismayilov-905/Prefly/pull/189)) | Son söz DB unikal indeksindədir |
| Kütləvi idxal | `test_import_process`, `test_import_recovery*` | Şirkət limitləri (bax §2) |
| Gələn poçt | `test_inbox_service`, `test_mail_process*` | Real provayder/poçt qoşulması aktivləşdirmə addımıdır (`docs/architecture/inbox-activation.md`) |
| Debitor borcu: ledger, geri qaytarma | `test_receivable*`, web `ledger.test.tsx` ([#185](https://github.com/ilkinismayilov-905/Prefly/pull/185)) | Ödəniş yalnız qeyd olunur; bank inteqrasiyası yoxdur |
| Debitor hesabatı + CSV | `test_receivable_report` ([#186](https://github.com/ilkinismayilov-905/Prefly/pull/186)), web ([#187](https://github.com/ilkinismayilov-905/Prefly/pull/187)) | Mock hesabatı yalnız UNPAID/sabit son tarix göstərir |
| Xatırlatma önizləməsi | `test_reminder_preview` ([#188](https://github.com/ilkinismayilov-905/Prefly/pull/188)) | Göndərilmir; xarici göndəriş söndürülüdür |
| Davamlılıq: boş DB, migrasiya/seed təkrarı | `test_resilience_migrations` ([#192](https://github.com/ilkinismayilov-905/Prefly/pull/192)) | — |
| Storage xətası, AI timeout, worker bərpası | `test_upload_service` (`fail_put`), `test_llm_extraction`, `test_job_queue`, `test_runner`, `test_import_resume` | Real S3/Claude kəsilməsi sınanmayıb, fake ilə modelləşdirilib |
| SSE reconnect | `test_events_api` (`Last-Event-ID`) | Mock rejimdə uzun gözləmədə axın `ERR_CONNECTION_REFUSED` yazır — ayrıca araşdırılmalı |
| Həcm | `test_volume_baseline` (opt-in) | Əvvəl siyahı p95 xətti idi (2014 sətir ≈ 806 ms, lokal). Sütunlara əsaslanan filtr/sıralamada (müştəri, məsul, tarix; sort: nömrə, müştəri, tarix, yenilənmə, məsul) DB tərəfli səhifələmə ilə ≈ 88 ms. Status, `issue`, mətn axtarışı və törəmə sahə sıralaması (status, məbləğ, bloklayan, problem yaşı) hələ yaddaşdadır |
| Səhifə düzümü və əlçatanlıq | `e2e/layout-sweep.spec.ts`, `e2e/a11y.spec.ts` ([#193](https://github.com/ilkinismayilov-905/Prefly/pull/193)) | Vizual snapshot müqayisəsi yoxdur; yalnız overflow + axe. EN dil yoxlaması əlavə edilməyib |
| Mobil təsdiqçi PWA | ayrı repo | Bu repoda test yoxdur |

## 7. Bilinən boşluqlar

- `docs/progress/prefly.md`-də Stage 13 (B-43b) və Stage 14 sətirləri 🟡 qalıb, kod isə `main`-dədir; ✅ qoymazdan əvvəl GitHub-da MERGED təsdiqlənməlidir.
- Real-stack Playwright lokalda repo-pinned brauzerlə uyğun gəlmir (CI-də işləyir); lokal yoxlama üçün müvəqqəti konfiqla preinstalled Chromium işlədilib.
- Real inteqrasiyalar (poçt provayderi, bank, ERP, real Claude) aktivləşdirmə addımlarıdır; bu mərhələdə heç biri qoşulmayıb, tag/deploy edilməyib.
