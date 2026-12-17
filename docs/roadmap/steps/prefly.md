# Prefly genişlənmə step-ləri (M6 · Stage 00–16)

Mənbə: `docs/prompts/Prefly-Claude-Master-Plan.md` (bölmə 4). Hər step ayrı branch və ayrı PR-dır; branch `feat/<ID>-<slug>` (kontrakt üçün `contract/<slug>`). Təkrar yoxlama: asılılıq yoxlaması üçün əvvəlki sətir və əvvəlki mərhələnin qəbul şərti standart asılılıqdır. Hər task = bir kiçik commit (hədəf 50–150, max 200 sətir).

Track sahibi: `S` shared · `B` backend (`apps/api`) · `W` web (`apps/web`) · `I` inteqrasiya. `apps/mobile` bu planda yoxdur (responsive web əsasdır). 1C/ERP və ödəniş icrası əhatədən kənardır.

Model marşrutu (`.claude/cloud/routing.md`): **C** = `prefly-critical` (Opus 5.5) domen/təhlükəsizlik hissəsi üçün, **R** = Sonnet parent.

| Stage | Step | Branch | Track | Model | Bitmə şərti (qısa) |
|---|---|---|---|---|---|
| 00 | S-30 roadmap | `feat/S-30-roadmap` | S | R | Step-lər, progress və hazırlıq xəritəsi repoda |
| 00 | I-30 baseline | `feat/I-30-baseline` | I | R | 3 rol smoke, INV-1042/1043 regression, 2 şirkət/2 valyuta izolyasiyası |
| 01 | B-31a tenant-rbac | `feat/B-31a-tenant-rbac` | B | C | Permission matrisi endpoint-lərlə tutuşur; demo giriş yalnız dev |
| 01 | B-31b concurrency | `feat/B-31b-concurrency` | B | C | 409, idempotency replay, paralel sorğuda 1 nəticə |
| 01 | B-31c worker-storage | `feat/B-31c-worker-storage` | B | C | Qısaömürlü link, retry/backoff, köhnə nəticə cari versiyanı əzmir |
| 01 | B-31d audit-events | `feat/B-31d-audit-events` | B | C | Append-only audit, SSE bərpa və dedup, log maskalanması |
| 01 | W-31 live-state | `feat/W-31-live-state` | W | R | Şirkət dəyişəndə keş/SSE sıfırlanır, konfliktdə yeniləmə |
| 02 | S-32 tokens | `feat/S-32-tokens` | S | R | Prefly işıq/tünd tokenləri, lokal şrift, status rəngləri |
| 02 | W-32a shell | `feat/W-32a-shell` | W | R | Yan menyu/drawer, üst panel, AZ/EN və tema |
| 02 | W-32b login | `feat/W-32b-login` | W | R | Desktop/telefon giriş, hallar, demo nişanı |
| 02 | W-32c primitives | `feat/W-32c-primitives` | W | R | Button/form/dialog/toast, cədvəl və hal komponentləri |
| 03 | W-33a queues | `feat/W-33a-queues` | W | R | 6 növbə, reyestr filtrləri, URL vəziyyəti |
| 03 | W-33b navigation | `feat/W-33b-navigation` | W | R | Cmd+K axtarış, bildiriş keçidi |
| 03 | W-33c review | `feat/W-33c-review` | W | R | 55/45 müqayisə və sübut paneli |
| 03 | W-33d corrections | `feat/W-33d-corrections` | W | R | PDF highlight, düzəliş axınları, tarixçə |
| 04 | S-34 customer-contract | `contract/customer-profile` | S | R | Profil/kontakt/tarixçə müqaviləsi + client + MSW |
| 04 | B-34a customer-profile | `feat/B-34a-customer-profile` | B | R | Tenant üzrə profil, arxiv/bərpa, təkrar VÖEN xəbərdarlığı |
| 04 | B-34b rule-versions | `feat/B-34b-rule-versions` | B | C | Qüvvə tarixi, versiya fərqi, təsir önizləməsi, bir dəfə təkrar yoxlama |
| 04 | W-34 customers | `feat/W-34-customers` | W | R | Müştəri reyestri/profil/qaydalar |
| 05 | B-35a identity | `feat/B-35a-identity` | B | C | SHA-256 + müştəri/nömrə identiklik, mümkün oxşarlıq |
| 05 | B-35b dedup-race | `feat/B-35b-dedup-race` | B | C | Paralel yükləmədə DB unikallığı |
| 05 | W-35 duplicate-review | `feat/W-35-duplicate-review` | W | R | Eyni xəbərdarlıq komponenti, yeni versiya yükləmə |
| 06 | S-36 field-evidence | `contract/field-evidence` | S | R | confidence/mənbə/koordinat müqaviləsi |
| 06 | B-36 extraction-quality | `feat/B-36-extraction-quality` | B | C | Sübutsuz faiz yoxdur, kritik sahə review |
| 06 | W-36 field-review | `feat/W-36-field-review` | W | R | Yoxlama tələb edən sahələr filtri |
| 07 | B-37a allocations | `feat/B-37a-allocations` | B | C | Sətir üzrə bölgü modeli, idempotent migration |
| 07 | B-37b matching | `feat/B-37b-matching` | B | C | Çox TS/PO/faktura, qalıq miqdarlar |
| 07 | B-37c reservations | `feat/B-37c-reservations` | B | C | Paralel rezerv, snapshot uyğunlaşması |
| 07 | W-37 split-reconciliation | `feat/W-37-split-reconciliation` | W | R | Bölgü redaktoru |
| 08 | B-38a decisions | `feat/B-38a-decisions` | B | C | APPROVE/RETURN/REJECT jurnalı |
| 08 | B-38b separation | `feat/B-38b-separation` | B | C | Maker-checker siyasəti |
| 08 | W-38 decision-panel | `feat/W-38-decision-panel` | W | R | Qərar paneli |
| 09 | B-39a intake | `feat/B-39a-intake` | B | C | Upload sessiyası, validatorlar, karantin |
| 09 | B-39b classification | `feat/B-39b-classification` | B | C | Təsnifat və qruplaşma |
| 09 | W-39 upload-review | `feat/W-39-upload-review` | W | R | Çoxfayllı yükləmə baxışı |
| 10 | B-40a batch | `feat/B-40a-batch` | B | C | Batch/ZIP təhlükəsizliyi |
| 10 | B-40b batch-recovery | `feat/B-40b-batch-recovery` | B | C | Retry/davam |
| 10 | W-40 import-center | `feat/W-40-import-center` | W | R | İdxal mərkəzi |
| 11 | B-41 metrics | `feat/B-41-metrics` | B | C | Doğru dashboard hesablamaları |
| 11 | W-41a operations | `feat/W-41a-operations` | W | R | Rol dashboard-ları |
| 11 | W-41b drilldown | `feat/W-41b-drilldown` | W | R | Say ↔ siyahı uyğunluğu |
| 12 | B-42 collaboration | `feat/B-42-collaboration` | B | C | Şərh, mention, dedup bildiriş |
| 12 | W-42 discussion | `feat/W-42-discussion` | W | R | Şərh paneli |
| 13 | B-43a inbox | `feat/B-43a-inbox` | B | C | Alias, imza yoxlaması, idempotent qəbul |
| 13 | B-43b mail-processing | `feat/B-43b-mail-processing` | B | C | MIME, karantin, axına ötürmə |
| 13 | W-43 inbox-ui | `feat/W-43-inbox-ui` | W | R | Inbox UI və simulyator |
| 14 | B-44a contracts | `feat/B-44a-contracts` | B | C | Müqavilə sənədi və çıxarış |
| 14 | B-44b rule-proposals | `feat/B-44b-rule-proposals` | B | C | Təklif → versiyalı qayda |
| 14 | W-44 contract-review | `feat/W-44-contract-review` | W | R | Müqavilə baxışı |
| 15 | B-45a receivables | `feat/B-45a-receivables` | B | C | Debitor uçotu, qarşı qeyd |
| 15 | B-45b aging | `feat/B-45b-aging` | B | C | Yaş qrupları, reminder job |
| 15 | W-45 balances | `feat/W-45-balances` | W | R | Qalıq UI |
| 16 | I-46a journeys | `feat/I-46a-journeys` | I | R | Əsas yollar real lokal API ilə |
| 16 | I-46b resilience | `feat/I-46b-resilience` | I | R | Dayanıqlılıq/həcm |
| 16 | W-46 visual-regression | `feat/W-46-visual-regression` | W | R | Screenshot, a11y |
| 16 | I-46c handover | `feat/I-46c-handover` | I | R | Sənədlər və rollback bələdçisi |

Task-lərin dəqiq siyahısı (①②③…) və hər mərhələnin qəbul testləri `docs/prompts/Prefly-Claude-Master-Plan.md` bölmə 4-dədir; step başlayanda həmin sətir commit planına çevrilir. Böyük step-lər `a/b/c` ilə bölünə bilər — bölünmə burada və `docs/progress/prefly.md`-də qeyd olunur.
