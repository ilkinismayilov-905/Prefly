# Prefly — mövcud hazırlıq xəritəsi (S-30 ③)

Baza: `main` @ `4559d35` (2026-12-17). Yoxlama üsulu: kod/test/migrasiya fayllarının axtarışı (`grep`, `ls`); testlər bu commitdə **yenidən işlədilməyib** — "hazır" yalnız fayl və mövcud test sübutudur, S-30 üçün icra olunmuş test iddiası deyil.
Qiymət: **H** hazır · **Q** qismən · **Ç** çatışmır.

| Stage | Sahə | Qiymət | Sübut (yol) | Boşluq |
|---|---|---|---|---|
| 00 | Əsas axın, 3 rol smoke | Q | `apps/web/e2e/{smoke,inv-1042-flow,permissions}.spec.ts`, `apps/api/tests/integration/test_flow_inv1042.py` | INV-1043 PO fərqi regression və 2 şirkət/2 valyuta/eyni nömrəli iki alıcı seed izolyasiyası ayrıca yoxlanmalı (I-30) |
| 01 | Tenant izolyasiyası | Q | `company_id` 41 mənbə faylında; `tests/api/test_tenant_isolation.py` | Permission matrisi ↔ endpoint tutuşdurması, job/fayl link yoxlamaları (B-31a) |
| 01 | Versiya/idempotency | Q | `expected_version` (13 fayl), `Idempotency-Key` (6 fayl), `tests/integration/{test_idempotency,test_versioning,test_approval_parallel}.py` | Fingerprint/replay və paralel sınaq boşluqları (B-31b) |
| 01 | Worker/storage | Q | `worker/queue.py` (`SKIP LOCKED`), `storage/s3.py` (presigned, `LINK_TTL`), `tests/integration/{test_worker,test_job_queue,test_storage}.py` | Backoff/timeout siyasəti, yarımçıq yükləmə təmizlənməsi (B-31c) |
| 01 | Audit və SSE | Q | `migrations/versions/0013_audit_events.py`, `api/events.py`, `realtime/`, `tests/integration/{test_audit_service,test_realtime_hub,test_events_publish}.py`, `test_no_document_text_in_logs.py` | DB səviyyəsində append-only qoruma, reconnect bərpası (B-31d) |
| 02 | Dizayn sistemi | Q | `packages/design-tokens`, `apps/web/src/features/shell`, brend `feat/brand-prefly` | Yeni Prefly tokenləri/shell/login (`docs/product/prototype/Prefly.html` əsasında) |
| 03 | Növbələr/review | Q | `features/dashboard`, `features/packages`, `features/package-detail` | 6 növbə, Cmd+K axtarışı (kodda yoxdur; `metaKey`/`ctrlKey` yalnız cədvəl keçidlərində modifikator yoxlamasıdır), 55/45 sticky sübut, PDF highlight |
| 04 | Müştəri profili/qayda | Q | `api/customers.py`, `features/customers`, migrasiya `0003_customers`, `test_requirements_service.py` | Profil/kontakt/VÖEN, arxiv, qayda qüvvə tarixi və təsir önizləməsi |
| 05 | Dublikat | Q | `ErrorCode.DUPLICATE_FILE/INVOICE` (`core/errors.py`, `services/upload.py`, `services/package_create.py`) | Normallaşdırma, "mümkün oxşarlıq", DB yarış testi |
| 06 | Çıxarış sübutu | Q | `schemas/detail.py` (`bbox`), `extraction/`, `tests/services/test_*extraction*.py`, `tests/fixtures/ai-eval` | Nullable confidence, adapter versiyası, kalibrasiya və review qapısı |
| 07 | Hissəvi təhvil | Ç | — (`allocation` axtarışı 0 nəticə) | Tam model/migrasiya/mühərrik |
| 08 | Qərar jurnalı | Q | Təsdiq: `api/approval.py`, `tests/api/test_approval_api.py` | `RETURN_FOR_REVISION`/`REJECT` yoxdur; maker-checker siyasəti yoxdur |
| 09 | Smart Upload | Q | `services/upload.py`, `features/packages` yeni paket formu | Sessiya, magic bytes, karantin, təsnifat, çoxfayl UI |
| 10 | Bulk/ZIP | Ç | — | Hamısı |
| 11 | Dashboard | Q | `tests/integration/test_dashboard.py`, `features/dashboard` | Valyuta/zona/owner ayrımı, drilldown |
| 12 | Şərh/mention | Ç | — (yalnız bildirişlər: `api/notifications.py`) | Hamısı |
| 13 | E-poçt qəbulu | Ç | — | Hamısı |
| 14 | Müqavilə analizi | Ç | — | Hamısı |
| 15 | Debitor uçotu | Ç | — (`PAID` statusu qəsdən yoxdur) | Hamısı |
| 16 | Yekun yoxlama | Q | `.github/workflows/ci.yml` (`ci`, `web-e2e`, `web-e2e-real`, `web-e2e-stack`), `apps/web/e2e/a11y.spec.ts` | Vizual regression, həcm ölçüsü, handover |

Qeyd: `apps/mobile` qovluğunda yalnız `CLAUDE.md` var (mobil kod ayrıca repodadır). 1C/ERP əhatədən kənardır; `external_id` yalnız passiv sahə kimi saxlanır (3 mənbə faylı).
