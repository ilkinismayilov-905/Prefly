# Progress — Prefly genişlənmə (Stage 00–16)

Step təfərrüatları: `docs/roadmap/steps/prefly.md` · Plan: `docs/prompts/Prefly-Claude-Master-Plan.md`
Status: ⬜ başlanmayıb · 🟡 icrada · ✅ bitib (**GitHub-da MERGED**) · 🚧 bloklanıb

"Lokal hazır" ilə "GitHub-da MERGED" fərqlidir; ✅ yalnız merge təsdiqlənəndən sonra qoyulur.

| Stage | Step | Status | PR | Qeyd |
|---|---|---|---|---|
| 00 | S-30 | ✅ | [#81](https://github.com/ilkinismayilov-905/Prefly/pull/81) | merge `9f90dbd` |
| 00 | I-30 | ✅ | [#82](https://github.com/ilkinismayilov-905/Prefly/pull/82) | merge `e449f1d`; `feat/I-30-baseline`. Əsas xətt (Postgres 16 lokal + moto S3, Docker yoxdur): `uv run pytest` 660 keçdi / 1 uğursuz (`test_storage::test_put_get_and_signed_link` — moto imzalı linki tətbiq etmir, MinIO ilə yoxlanmayıb). Yeni: `test_role_smoke`, `test_inv_1043_regression`, `test_baseline_isolation` |
| 01 | B-31a | ✅ | [#83](https://github.com/ilkinismayilov-905/Prefly/pull/83) | merge `c54be8c`; `feat/B-31a-tenant-rbac`. Tələb olunan model: prefly-critical (Opus 5.5); faktiki model metadata-da görünmür → məlum deyil. Tam suite 690 keçdi / 1 məlum moto uğursuzluğu. Düzəliş: başqa şirkətin sətirlərini göstərən job həmişə FAILED olur (əvvəl RUNNING qalırdı). Açıq risk: dev rejimində readonly də demo sıfırlaya bilir; xam `text()` SQL tenant mühafizəsindən kənardır |
| 01 | B-31b | ✅ | [#84](https://github.com/ilkinismayilov-905/Prefly/pull/84) | merge `3c09b76`; `feat/B-31b-concurrency`. Tələb olunan model: prefly-critical (Opus 5.5); faktiki model məlum deyil. Suite 710 keçdi / 1 məlum moto uğursuzluğu. Düzəlişlər: idempotency açarı istifadəçiyə bağlandı (başqa istifadəçi 422 `IDEMPOTENCY_KEY_REUSED`), ixrac təkrarı sonrakı versiyada da ilk cavabı qaytarır, paket yaratmada fayl adı/növü fingerprint-ə daxil. Açıq risk: açar şirkət+endpoint üzrə unikal qalır (istifadəçi üzrə unikallıq migrasiya tələb edir), açarların müddəti bitmir, deploy-dan əvvəlki sorğuların təkrarı 422 alır |
| 01 | B-31c | ✅ | [#85](https://github.com/ilkinismayilov-905/Prefly/pull/85) | merge `ae74dfe`; `feat/B-31c-worker-storage`. Tələb olunan model: prefly-critical (Opus 5.5); faktiki model məlum deyil. Suite 727 keçdi / 1 məlum moto uğursuzluğu. Düzəlişlər: tükənmiş job növbəni dayandırırdı (`ck_jobs_attempts_range`); DB yazma xətasında worker `PendingRollbackError` ilə çökürdü; ikiqat çatdırılma unikal xəta verirdi; köhnə versiyanın nəticəsi cari versiyanı əzirdi; uğursuz yükləmədən yetim obyekt qalırdı. Yeni: `JOB_TIMEOUT_S` (300 s), daimi xətalar dərhal FAILED. **Açıq:** icazəli retry endpoint-i kontrakt dəyişikliyi tələb edir (kontraktda yoxdur, əlavə edilməyib); `package_create.py`-də yetim obyekt problemi qalır; storage qatında şirkət yoxlaması yoxdur (qorunma tenant-filtrli API axtarışlarındadır); timeout sorğu ortasında rollback-i pozarsa job 10 dəq stale reclaim ilə azad olur |
| 01 | B-31d | ✅ | [#86](https://github.com/ilkinismayilov-905/Prefly/pull/86) | merge `13dd773`; `feat/B-31d-audit-events`. Tələb olunan model: prefly-critical (Opus 5.5); faktiki model məlum deyil. Suite 753 keçdi / 1 məlum moto uğursuzluğu. Migrasiya `0018` (NOT VALID CHECK-lər: korrelyasiya ID məcburi, paket+versiya cütlüyü; downgrade 0017 təsdiqlənib; 0013 trigger-i saxlanır). SSE `Last-Event-ID` replay (şirkət daxilində, ≤100 hadisə, dedup). Log maskalanması (`redact`). Kontrakt/ADR mətni [#87](https://github.com/ilkinismayilov-905/Prefly/pull/87) ilə düzəldildi (merge `9176fd0`). **Açıq:** superuser trigger-i `session_replication_role=replica` ilə keçə bilər; 0018-dən əvvəlki sətirlərdə NULL korrelyasiya ID ola bilər |
| 01 | W-31 | ✅ | [#88](https://github.com/ilkinismayilov-905/Prefly/pull/88) | merge `c38ad28`; `feat/W-31-live-state` (Sonnet, kritik agent yox). Hesab dəyişəndə canlı axın bağlanıb yenisi açılır, səhifə vəziyyəti (dialoq/forma) sıfırlanır (`key={userId}`); 409 sonrası qərar təkrar göndərilmir (test); axın kəsiləndə banner + "İndi yenilə" + bərpa toast-ı. Web unit 300 keçdi. **Açıq:** emal gedişi göstəricisi yeni əlavə edilməyib (mövcud PROCESSING vəziyyəti qalır); Playwright e2e yalnız CI-da |
| 02 | S-32 | ✅ | [#89](https://github.com/ilkinismayilov-905/Prefly/pull/89) (`3405089`) | `feat/S-32-tokens` (Sonnet). Prefly palitrası (`prefly/design.css`-dən xəritələnmiş işıq/tünd dəyərlər + `--hover`, `--nav-bg`, `--primary`); mətn/status cütləri AA ≥ 4.5:1 testlə; Geist Variable lokal (`next/font/local`, OFL lisenziyası), AZ simvolları və `tnum` `fontTools` ilə yoxlanıb; fokus tokenləri. Web unit 300 keçdi, `next build` uğurlu. **Açıq:** brauzerdə vizual yoxlama yoxdur (W-32a/W-46); `--av-*`/`--paper-*` tokenləri Prefly-də ayrıca dizayn almayıb — köhnə dəyərlər saxlanıb |
| 02 | W-32a | ✅ | [#90](https://github.com/ilkinismayilov-905/Prefly/pull/90) (`4e44eee`) | `feat/W-32a-shell` (Sonnet). Tünd yaşıl rail (226/72 px, Prefly işarəsi), 68 px topbar (şirkət çipi, mobil brend), işıq/tünd/sistem seçimi (`prefly.theme`, ilk boyadan əvvəl `data-theme`); AZ/EN əvvəldən var idi. Web unit + `pnpm typecheck` + lint təmiz; e2e 70/70 (CI rejimi, production build); 1440/390 işıq/tünd ekran görüntüləri baxıldı |
| 02 | W-32b | ✅ | [#92](https://github.com/ilkinismayilov-905/Prefly/pull/92) (`53639fd`) | `feat/W-32b-login` (Sonnet; e2e spec: prefly-routine, scout: Explore — `prefly-scout` bu sessiyada yüklənməmişdi). Desktop brend paneli + radio seçim, 850 px altında yığcam giriş, "hesab seçin" işarəsi, giriş xətası/təkrar cəhd. Web unit 11 (auth), lint/typecheck təmiz, e2e 74/74 production build-də (dəstə daxil login 3). Observed model: məlum deyil. **Açıq:** demo reset təsdiqi və çıxış əvvəlki ekranlardadır, bu step-də dəyişmədi |
| 02 | W-32c | 🟡 | | `feat/W-32c-primitives` (Sonnet; `StatePage` + testi: prefly-routine, scout: Explore). 403/404/409/429/offline/xəta mətnləri (az/en), `StatePage`, `QueryError` (ApiError → vəziyyət), `app/not-found`, `app/error`, offline banner, paylaşılan `FilterPanel` və `CompactList` (paket filtrində istifadə olunur). Web unit 330, api-client 136, lint/typecheck təmiz. Observed model: məlum deyil. **Açıq:** `QueryError` mövcud ekranlara hələ qoşulmayıb (hər ekran öz xəta bloku saxlayır); `CompactList` queue-list-ə tətbiq olunmayıb; 403/429 üçün e2e yoxdur |
| 03 | W-33a … W-33d | ⬜ | | |
| 04 | S-34, B-34a, B-34b, W-34 | ⬜ | | |
| 05 | B-35a, B-35b, W-35 | ⬜ | | |
| 06 | S-36, B-36, W-36 | ⬜ | | |
| 07 | B-37a … B-37c, W-37 | ⬜ | | |
| 08 | B-38a, B-38b, W-38 | ⬜ | | |
| 09 | B-39a, B-39b, W-39 | ⬜ | | |
| 10 | B-40a, B-40b, W-40 | ⬜ | | |
| 11 | B-41, W-41a, W-41b | ⬜ | | |
| 12 | B-42, W-42 | ⬜ | | |
| 13 | B-43a, B-43b, W-43 | ⬜ | | |
| 14 | B-44a, B-44b, W-44 | ⬜ | | |
| 15 | B-45a, B-45b, W-45 | ⬜ | | |
| 16 | I-46a … I-46c, W-46 | ⬜ | | |

## Model qeydi
İstənilən: ana sessiya Sonnet, kritik hissə `prefly-critical` (Opus 5.5). Faktiki icra olunan model yalnız task metadata-da görünəndə yazılır; görünmürsə "məlum deyil".
