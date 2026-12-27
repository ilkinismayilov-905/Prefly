# Prefly

> Find the document issue before it becomes a payment delay.

Prefly (əvvəlki adı PayProof) B2B satış fakturasını müştərinin sifarişi və təhvil sənədi ilə tutuşdurur, ödənişi ləngidə bilən sənəd problemlərini mənbə sübutu ilə göstərir, düzəlişi məsul şəxsə yönləndirir və hazır paketi insan təsdiqindən sonra ixrac edir.

**Status:** MVP (P0) — demo hazırdır. Bütün demo məlumatları sintetikdir.

## Komponentlər
| | Texnologiya | İstifadəçi |
|---|---|---|
| `apps/api` | Python 3.12, FastAPI, PostgreSQL, S3 (MinIO) | — |
| `apps/web` | Next.js, TypeScript, Tailwind, shadcn/ui | Maliyyə komandası (operator, təsdiqçi, auditor) |
| `apps/mobile` | Next.js PWA (mobil-first) | Təsdiqçi (status + təsdiq) |
| `packages/*` | API müqaviləsi, generasiya olunan client, mock-lar, dizayn tokenləri | — |

## Başlamaq
1. `docs/00-START-HERE.md` — kim nəyi oxuyur, necə başlanır.
2. Alətlər: Node 22+, pnpm 9+, [uv](https://docs.astral.sh/uv/), Docker, git, Claude Code.
3. `./scripts/setup.sh` — git hook-larını aktivləşdirir və alətləri yoxlayır.
4. Claude Code-u repo kökündə açın və `/next-step shared` yazın.

### Lokal infrastruktur
`make up` PostgreSQL 16 və MinIO-nu qaldırır və `payproof-docs` bucket-ini yaradır; `make down` dayandırır (məlumat `.data/`-da qalır), `make logs`, `make psql`.
- Postgres: `localhost:5432`, MinIO API: `localhost:9000`, konsol: http://localhost:9001 (giriş: `S3_ACCESS_KEY` / `S3_SECRET_KEY`).
- Port məşğuldursa `.env`-də `POSTGRES_PORT`, `MINIO_PORT`, `MINIO_CONSOLE_PORT`-u dəyişin və `DATABASE_URL` / `S3_ENDPOINT_URL`-u uyğunlaşdırın.

`make demo` bütün stack-i konteynerlərdə qaldırır (postgres, minio, api, worker, web), miqrasiya və seed edir: veb http://localhost:3000, API http://localhost:8000/docs. Mobil tətbiq ayrı repo-dadır və öz README-si ilə `:3001`-də bu API-yə qoşulur. Real stack-də e2e: `make demo`, sonra `pnpm --filter web e2e:stack`.

## Demo
1. `make demo` (bir dəfə internetlə — image-lər qurulur; sonra internetsiz işləyir, `AI_PROVIDER=mock`).
2. http://localhost:3000 → demo istifadəçi seçin: **Aygün Məmmədova** (operator), **Rəşad Əliyev** (təsdiqçi), **Kamran Babayev** (yalnız baxış).
3. Ssenari: [`docs/product/demo-script.md`](docs/product/demo-script.md) — 13 addım (INV-1042: sifariş əlaqəsi → düzəliş → təsdiq → ixrac → audit), hazır cavablar və **Nə real, nə simulyasiyadır** cədvəli.
4. Sıfırlama: istifadəçi menyusu → **Demo məlumatlarını sıfırla** (yalnız `ENV=dev`, < 3 s) və ya `make seed RESET=1`.

Qısa: qayda mühərriki, versiya/təsdiq/ixrac məntiqi, audit, canlı yeniləmələr realdır; məlumatlar sintetikdir, lokal demoda çıxarış mock-dur (hosted demo — `render.yaml` — real Claude çıxarışı ilə, `AI_PROVIDER=llm`), giriş demo istifadəçi seçimidir, bank/e-poçt/ERP inteqrasiyası yoxdur.

## Sənədlər
- Məhsul: `docs/product/` (brif, prototip, komanda bələdçisi PDF)
- Arxitektura: `docs/architecture/`
- Mühəndislik qaydaları: `docs/engineering/`
- Roadmap və step-lər: `docs/roadmap/`
- Prompt-lar: `docs/prompts/`
- Progress: `docs/progress/`
- Təhvil (rol matrisi, konfiqurasiya, rollback, funksiya→test xəritəsi): `docs/handover/stage-16-handover.md`

## Prototip
`docs/product/prototype/payproof-prototype.html` faylını brauzerdə açın — internetsiz işləyir, veb və mobil görünüşləri, 13 addımlı demo bələdçisi var. Implementasiyada ekranlar, mətnlər, statuslar və demo dataset buradan götürülür.
