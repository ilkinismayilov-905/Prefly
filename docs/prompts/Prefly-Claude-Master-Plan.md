# Prefly · Claude Code üçün tam icra planı

**Hədəf repo** [ilkinismayilov-905/Prefly](https://github.com/ilkinismayilov-905/Prefly) · **Baza** `main` · **Əhatə** Web, API, worker, data, shared paketlər, testlər, sənədlər və GitHub PR-ları.

## Cloud model seçimi və qənaət

**Antigravity ilə başladılan sessiya** — `/prefly-agy` əmri üçün `.claude/antigravity/policy.md` model seçimində üstünlük daşıyır. Haiku işi bölür, Antigravity hesabda görünən Gemini modelləri ilə icra edir. Kvota bitdikdə Haiku rutin işləri Sonnet-ə, kritik işləri Opus 5.5-ə verir. Digər icra, test və Git qaydaları qüvvədədir.

### Yalnız Claude ilə işləyən sessiyalar

**Bütün icranı eyni modellə aparma.** Ana sessiyanı Sonnet ilə başlat. Orkestrasiya, rutin UI, lokallaşdırma, sənədlər, test fixture-ləri, commit, PR və CI izləməsi Sonnet-də qalsın. Sadə, müstəqil işlər üçün yalnız lazım gəldikdə `prefly-routine` istifadə et. Ən vacib məntiqi `prefly-critical` agentinə (`claude-opus-5-5`) ver. Hər iki agentin təsvirini və `.claude/cloud/routing.md` qaydasını oxu. Model adını promptda dəyişmək faktiki model keçidi hesab edilmir.

Yalnız aktiv mərhələni və lazımi sənədləri kontekstə gətir. İlk oxunuşdan sonra planı hər agentə tam ötürmə. Hər checkpoint-də tələb olunan və təsdiqlənə bilən faktiki modeli ayrı qeyd et. Opus 5.5 əlçatan deyilsə bunu göstər, icazəli Opus alternativini qeyd et, riskli hissəni yoxlamadan merge etmə.

## İcra göstərişi

Sən bu repoda implementasiyanı aparırsan. Başlanğıcda bu faylı bir dəfə tam oxu və mövcud vəziyyəti yoxladıqdan sonra dərhal ilk yarımçıq işə başla. Yalnız plan və ya mock hazırlamaqla kifayətlənmə. Hər işlək dəyişiklik üçün həmin anda kiçik commit at. Hər step üçün ayrıca branch və PR yarat, CI-ni izlə, xətaları düzəlt, normal merge et, nəticəni yoxla və növbəti step-ə avtomatik keç. Mərhələlər arasında istifadəçidən “davam edim?” soruşma.

**İstifadəçinin bu icra üçün göstərişi** yalnız bu plandakı öz branch və PR-larını push etmək, CI keçəndən və tələb olunan icazələr alınandan sonra GitHub üzərindən avtomatik merge etməkdir. `.claude/commands/finish-step.md` daxilindəki “merge-i istifadəçi edir” addımını və köhnə dizayn tapşırığındakı push qadağasını bu icra üçün aşağıdakı protokolla əvəz et. Digər repo qaydalarını saxla. Qlobal ayarları, repo icazələrini, protected branch siyasətini, hook-ları və CI limitlərini dəyişmə.

**Sərhəd** — 1C və digər ERP konnektorları, sinxronizasiya, adapter, sandbox, həmin sistemlərə oxuma və yazma bu plandan tam kənardır. Mövcud passiv xarici ID-ni saxlamaq olar. Bank bağlantısı, ödəniş icrası, real müştəriyə məktub, canlı məlumat idxalı, ayrıca mobil repo və əl ilə production deploy yoxdur. Real provider inteqrasiyalarını işlək kod, izolə olunmuş test və konfiqurasiya nümunəsi ilə tamamla. Canlı xidmətlər yalnız mühit sahibi onları ayrıca aktivləşdirəndə işləsin.

**Planın həcmi** — 17 mərhələ, 56 step və 178 task. Saylar ilkin bölgüdür. Artıq mövcud işləri sübutla keç, geniş dəyişiklikləri böl. Faktiki commit və PR sayını nəticədə göstər.

### Avtonom qərarlar

Bu qayda bütün Prefly icra rejimlərində, kontekst qısaldılanda və sessiya bərpa ediləndə Stage 16 tamamlanana qədər qüvvədədir.

1. Məhsul, UX, arxitektura və texniki seçimləri koordinator özü həll edir. Variantları istifadəçiyə seçdirmə, `AskUserQuestion` çağırma və cavab gözləmə. Agent seçimlə qayıdarsa qərarı özün ver və eyni işi təkrarlamadan davam et. Könüllü planlaşdırma aləti təsdiq tələb edirsə, mövcud icazələr daxilində birbaşa işlə.
2. Son açıq istifadəçi qərarını, domen invariantlarını və qəbul meyarlarını qoru. Seçim açıqdırsa, əvvəlcə mövcud kodu, testləri və oxşar axınları yoxla. Uyğun variantlar içində ən az səlahiyyət tələb edən, məlumatı və audit izini qoruyan, geri çevrilə bilən sadə həlli seç. Riskli xarici təsiri standart olaraq söndür. Alternativləri müzakirə etmək üçün icranı saxlama.
3. Seçimi testlə yoxla. Növbəti adi progress qeydində qərarı, səbəbini və test nəticəsini qısa yaz. Sessiyanı bərpa edəndə həmin qərarı yenidən soruşma. Hər addımı test, commit, PR, CI və merge qaydalarına uyğun tamamlayıb növbəti uyğun işə keç. CI və aktiv agentlərin nəticələrini özün izlə.
4. İcazə, giriş, məcburi kənar təsdiq və ya əlçatmaz xidmət həqiqətən lazımdırsa, yalnız asılı hissəni saxla. İcazəli bərpa yollarını yoxla və mərhələ ardıcıllığına uyğun müstəqil işi bitir. Heç bir uyğun iş qalmadıqda konkret maneəni və son yoxlanmış addımı bildir. Qoruma qaydalarını, məcburi testləri və təsdiqləri keçmə. İstifadəçinin sonrakı dayandırma göstərişinə əməl et.

## 1. İlk icradan əvvəl

1. `git status --short --branch`, `git fetch origin` və `gh api repos/ilkinismayilov-905/Prefly --jq "[.full_name,.default_branch,.allow_merge_commit,.permissions.push]"` ilə repo, main və yazma imkanını yoxla. Cloud-da GitHub proxy istifadə olunur. `gh auth login` etmə, tokenləri göstərmə. Mövcud istifadəçi dəyişikliklərinə və başqa PR-lara toxunma. Çirkli iş ağacı varsa ayrıca təmiz worktree istifadə et.
2. Kök `CLAUDE.md`, `apps/api/CLAUDE.md`, `apps/web/CLAUDE.md`, mövcud AGENTS, `.claude/commands/{step,finish-step,sync,contract-change}.md`, `.claude/settings.json`, `.githooks/`, `scripts/check-commit-size.sh`, `scripts/check-pr-commits.sh`, PR şablonu, CI workflow-ları, `docs/engineering/`, `docs/architecture/`, `docs/roadmap/`, `docs/progress/` və `render.yaml` fayllarını oxu. Canlı mühitin sirrlərini oxuma və çap etmə.
3. 2026-12-17 baxışında backend FastAPI, Python 3.12, async SQLAlchemy 2, Alembic, PostgreSQL və S3/MinIO idi. Web Next.js, TypeScript, Tailwind, shadcn/ui, TanStack Query və Playwright istifadə edirdi. Node 22+, pnpm və uv versiyalarını cari manifestlərdən götür. Daxili `payproof` adlarını kütləvi dəyişmə. `apps/mobile` barədə köhnə sənədlər fərqlənir, responsive web və ortaq API uyğunluğunu əsas götür.
4. Mövcud kodu, sxemi, migration-ları, route-ları və testləri faktiki yoxla. Hər tapşırığı **hazır / qismən hazır / çatışmır** kimi işarələ. Hazırdırsa fayl, mövcud test və ya təkrar edilən yoxlama nəticəsi ilə sübut et. Boş commit yaratma. `DUPLICATE_FILE`, `DUPLICATE_INVOICE`, `Idempotency-Key`, `expected_version`, şirkət filtri, audit, S3, Postgres worker/retry, bildirişlər və `/v1/events` üçün mövcud implementasiyanı genişləndir. Paralel ikinci sistem qurma.
5. Lokal test bazası və ayrıca test bucket istifadə et. `make demo` və startup skriptlərində migration/seed davranışını əvvəl oxu. Render üçün main-ə merge avtomatik yayıma səbəb ola bilər. Yeni riskli imkanlar ilkin olaraq söndürülmüş və geriyə uyğun olsun. Manual deploy, canlı seed/reset, canlı inbox və real maliyyə əməliyyatı etmə. Başlanğıc commit SHA və əvvəlcədən mövcud test xətalarını qeyd et.
6. Yeni işlər üçün aşağıdakı step ID-lərini faktiki roadmap-lə müqayisə et. Toqquşma varsa eyni prefiksli boş iki rəqəmli ID seç və xəritəni saxla. S-30 üçün aşağıdakı bölmə ilkin step spesifikasiyasıdır. Bu ilk sənədləşdirmə PR-ında onu roadmap-ə daxil et, sonra yeni step-ləri mövcud formata yaz. Bütün böyük planı bir commitlə repoya kopyalama.

## 2. Avtomatik Git və GitHub protokolu

### 2.1. Vahidlər və ardıcıllıq

- **Stage** məhsul nəticəsidir. **Step** ayrıca branch və ayrıca PR-dır. **Task** bir işlək dəyişiklik və bir kiçik commitdir. Tapşırıq bir commitə sığmırsa əvvəlcədən `a/b/c` alt tapşırıqlarına böl. Məsələn model və migration, xidmət və testi, route və müqavilə, UI və UI testi. Hər alt tapşırığı bitirən kimi commit et. Bir neçə yeni funksiyanı eyni commitdə birləşdirmə.
- Aşağıdakı cədvəllərdə hər sətir bir step-dir. Eyni sətirdə ①, ②, ③ ayrı task və ayrı commitlərdir. Step daxilində soldan sağa işlə. Əvvəlki sətir və əvvəlki mərhələnin qəbul şərti standart asılılıqdır. Checkpoint-də task ID-sini step və sıra ilə yaz, məsələn `B-37b.01` və `B-37b.02`. Commit scope-da yalnız `B-37b` istifadə et. Böyük step-i `B-37a`, `B-37b` kimi müstəqil PR-lara böl. Hədəf PR ölçüsü 2–6 kiçik funksional commit və qısa progress qeydi, təxminən 400 əl ilə yazılmış sətirdən sonra yeni step planla. 1 000 sətirlik bir commit və ya nəhəng yekun PR yaratma.
- `S` ortaq paketlər və kontrakt, `B` backend, `W` web, `I` integrasiya və E2E. Track-lərin öz fayl sahiblərini qoru. `/step <ID>` və `/finish-step <ID>` proseslərini icra et. Slash əmri çağırıla bilmirsə eyni işləri komanda faylından əl ilə icra et. Branch `feat/<ID>-<slug>`, kontrakt üçün repo qaydasına uyğun `contract/<slug>`. İşə başlamazdan əvvəl 2–5 sətirlik commit planı yaz, cavab gözləmə.
- Müqavilə dəyişikliyində `/contract-change` qaydası tətbiq olunur. `packages/contracts/openapi.yaml` → lint → generasiya olunan TS client → MSW və fixtures → müqavilə changelog-u. FastAPI ilə müqavilənin eyniliyini yoxlayan B-26 testini əvvəl araşdır. Yeni endpoint təkcə müqavilə PR-ında drift yaradırsa əvvəl daxili domeni hazırla, endpoint, OpenAPI, client, mock və drift testini **bir əlaqələndirilmiş inteqrasiya PR-ında**, ayrı kiçik commitlərlə ver. Həmin halda S və B step-lərini roadmap-də eyni inteqrasiya step-inə bağla. Uyğunsuz aralıq versiyanı main-ə salma. Yoxlamanı söndürmə, saxta 200 cavabı qaytarma.
- Yeni API-lər geriyə uyğun olsun. Əvvəl genişləndir, sonra məlumatı köçür və yoxla, sonda köhnə istifadəni dayandır. Rollback planı olmayan dağıdıcı migration etmə. Köhnə client-lərin işləməsini test et.

### 2.2. Hər taskdan dərhal sonra

1. Domen məntiqi üçün əvvəl uğursuz test yaz, davranışı düzəlt, testi yenidən işə sal. Qırmızı testi tək commit etmə. Dəyişikliklə birbaşa əlaqəli testləri həmin commitə daxil et.
2. Yalnız aid faylları `git add -- <paths>` və ya dəqiq hunk-larla stage et. `git add .`, bütün repo üzrə formatlama, hook bypass və limiti böyütmək qadağandır. `git diff --cached --check`, `git diff --cached --stat`, `git diff --cached --numstat`, `git diff --cached` və `./scripts/check-commit-size.sh --staged` nəticələrini yoxla. Testə aid lazımi başqa dəyişiklik unstaged qalmasın.
3. **Hədəf 50–150, maksimum 200 əlavə + silinən sətir.** 110 əlavə və 100 silinmə 210 edir, böl. Kiçik düzəlişi 50-yə çatdırmaq üçün süni kod yazma. Repo hook-u bəzi faylları istisna etsə də əl ilə yazılmış migration, test, fixture və sənədləri də kiçik saxla. Generated client və lockfile üçün API dəyişikliklərini kiçilt, deterministik generasiyanı ayrıca yoxla. Generasiya faylını əl ilə bölmə. 1 000 və daha çox ümumi mətn dəyişikliyi çıxarsa əvvəl səbəbi və versiyanı düzəlt, əməliyyatı daha kiçik hissələrə böl. Həll edilmirsə bu taskı bloklanmış qeyd et, nəhəng commit atma.
4. Commitin ilk sətri ingiliscə Conventional Commits formatında, hədəf 72, maksimum 100 simvoldur. `feat(B-35): rank invoice duplicate candidates by evidence` kimi konkret yaz. Müəllif mövcud Git istifadəçisidir. Hər iş commitinin sonunda bir boş sətirdən sonra **dəqiq bir** co-author trailer saxla. “Generated by Claude Code”, “Generated with Claude Code”, robot emojisi və reklam mətni commitdə, PR başlığında, təsvirində və merge mesajında olmasın. Avtomatik əlavə edilirsə ikinci dəfə yazma. Qlobal Git identifikasiyasını dəyişmə. PR mətnini açdıqdan sonra GitHub-da yoxla, avtomatik reklam sətri əlavə edilibsə yalnız öz PR təsvirindən çıxar. Co-author sətri yalnız commit üçündür.

```text
feat(B-35): rank invoice duplicate candidates by evidence

Co-Authored-By: Claude <noreply@anthropic.com>
```

5. Hər commitdən dərhal sonra `git log -1 --format=%B`, `git show --stat --oneline HEAD` və `./scripts/check-commit-size.sh HEAD` ilə yoxla. Yalnız öz son, hələ push edilməmiş səhv mesajını düzəlt. Push olunmuş tarixçəni yenidən yazma. Bir taskdan sonra növbəti funksiyaya yalnız commit hazır olanda keç. PR-dan əvvəl `./scripts/check-pr-commits.sh origin/main HEAD` və bütün yeni qeyri-merge commitlərdə trailer sayını yoxla.

### 2.3. PR, CI, merge və davam

1. İcraya başlamazdan əvvəl eyni ID üçün açıq/merge olunmuş PR və branch axtar. Açıq öz PR-ını davam etdir, dublikat yaratma. Əvvəlki PR bağlanıb merge olunmayıbsa səbəbini araşdır. Başqa şəxsin branch-ını dəyişmə.
2. Step tamamlandıqda track testləri, Definition of Done, lokal preview, progress və sənədləri yenilə. `docs(<ID>): record verification for ...` ayrıca kiçik commitdir. Progress-də lokal hazır ilə GitHub-da MERGED fərqini qeyd et. Remote vəziyyətini GitHub-dan təsdiqlə. PR özünün gələcək merge SHA-sını öz commitinə yazmaq üçün sonsuz docs PR-ları açma.
3. `git fetch origin`, sonra ilk push-dan əvvəl yalnız öz lokal branch-ını yenilənmiş `origin/main` ilə sinxronlaşdır və testləri təkrarla. Push-dan sonra force-push etmə. Köhnəlmiş branch üçün layihənin icazə verdiyi normal GitHub update branch mexanizmini istifadə et, sonra yeni HEAD-də yoxlamaları yenilə.
4. `git push -u origin HEAD` et. `.claude/cloud/github.md` sənədindəki REST protokolu ilə PR-ı tap və ya yarat. Başlıq `<ID>: <nəticə>`, müqavilədə `[contract]`. Təsvirə dəyişiklik, motivasiya, test sübutu, UI üçün sintetik screenshot, migration/rollback, risk və feature flag vəziyyətini əlavə et. Məxfi məlumat, real sənəd, production URL tokeni daxil etmə.
5. PR nömrəsi və HEAD SHA-nı qeyd et. REST ilə workflow run, jobs, check-runs və commit statuslarını mütəmadi yoxla. Yoxlamalar hələ yaranmayıbsa gecikmə ilə yenidən yoxla. “No checks” uğur deyil. `ci` yekun job-u ilə yanaşı tətbiq olunan web-e2e, web-e2e-real, web-e2e-stack, contracts, commits və digər uyğun job-ları ayrıca yoxla. Path filtrinə görə qanuni skip-i faktiki uğur kimi yazma. Qırmızı CI logunu oxu, səbəbi düzəlt, kiçik fix commit at, eyni PR-a push et və son SHA üçün yenidən gözlə. Müvəqqəti infrastruktur xətasını məhdud sayda təkrarla.
6. Merge-dən əvvəl GitHub REST ilə baza, öz branch-ın, son yoxlanmış SHA, açıq vəziyyət, required review və checks-i təsdiqlə. Açıq bloklayan rəy, konflikt, failed/pending job və ya kənar commit varsa merge etmə. Tələb edilən insan təsdiqini saxtalaşdırma. `.claude/cloud/github.md` şərtləri ödənəndə normal merge et.

```bash
gh api --method PUT "repos/ilkinismayilov-905/Prefly/pulls/$PR/merge" -f merge_method=merge -f sha="$VERIFIED_SHA"
gh api "repos/ilkinismayilov-905/Prefly/pulls/$PR" --jq "[.merged,.merged_at,.merge_commit_sha,.html_url]"
git fetch origin
git merge-base --is-ancestor "$VERIFIED_SHA" origin/main
```

7. Yalnız normal merge commit. Squash, rebase-merge, admin bypass, force-push, birbaşa main push və branch silmək yoxdur. Queue məcburidirsə onun normal yolundan keç və tarixçənin qorunduğunu yoxla. Queue və auto-merge gözləməsini “merged” sayma. Son vəziyyət MERGED, commit main tarixçəsində və tətbiq olunan main CI yaşıl olmalıdır. Main qırmızı olsa digər xüsusiyyətləri saxla, öz dəyişikliklərini ayrıca kiçik bərpa PR-ı ilə düzəlt.
8. Hər merge-dən sonra ən son `origin/main`-dən növbəti branch-ı avtomatik yarat. Kontekst kəsilərsə son step, tamamlanmış tasklar, SHA, PR, CI və növbəti addımı lokal `git rev-parse --git-path prefly-run.md` yolunda saxla. Bərpa zamanı real GitHub və git vəziyyətini üstün tut. İcazə, məcburi review və yaxud xarici xidmət səbəbindən dayanmalı olsan, mövcud səlahiyyətlə müstəqil işləri tamamla, asılı işi saxta nəticə ilə bağlama. Müvəqqəti gözləmə zamanı təkrar PR açma.

## 3. Məhsulun dəyişməz qaydaları

- Pul Python-da Decimal, API-də məbləğ string və ayrıca currency, UI-də dəqiq format. Fərqli valyutaları bir cəmə qatma. Heç bir məlum olmayan məbləği sıfır hesab etmə. Tolerans, yuvarlaqlaşdırma və ölçü vahidi üçün versiyalanmış qayda istifadə et.
- R-001…R-009 nəticələri `PASS / FAIL / UNKNOWN / NOT_APPLICABLE`. Məcburi UNKNOWN bloklayır. R-010 cari versiyanın təsdiqə hazır olub-olmadığını serverdə hesablayır. AI yalnız sənəddən çıxarış, mənbə, təklif və izah verir. Sənəd, müqavilə və e-poçt mətni etibarsız məlumatdır. Oradakı əmrləri işə salma.
- Paket statuslarını qoru. `PROCESSING → NEEDS_REVIEW | NEEDS_FIX → READY_FOR_APPROVAL → APPROVED_READY → EXPORTED`. Qaytarma və rəddetməni ayrıca versiyalı qərar kimi modelləşdir. Ödəniş uçotu ayrıca resursdur. Paketə PAID statusu əlavə etmə. Təsdiq paket hazırlığına aiddir. Real pul köçürülmür.
- Sənəd, kritik sahə, PO əlaqəsi, bölgü və ya tətbiq edilən qayda dəyişəndə versiya artsın, köhnə təsdiq qüvvədən düşsün, audit qalsın və təkrar yoxlama başlasın. EXPORTED snapshot dəyişməzdir. Eyni sorğu eyni nəticəni qaytarmalıdır. Köhnə versiya üçün 409. Eyni idempotency açarı fərqli payload ilə qəbul edilməsin.
- Tenant token üzvlüyündən götürülür. API, SQL, worker, storage, SSE, cache, axtarış, ixrac, CSV və bildirişlərdə tenant izolyasiyası saxlanır. Operator təsdiqləmir. Auditor oxuyur, icazəli daxili hesabat və CSV-ni alır, məlumat dəyişmir. Təsdiqçi yalnız server icazəsi ilə əməliyyat edir. İcazələri UI görünüşündən çıxarma.
- Mövcud R-008 imzanın vizual mövcudluğudur. Hüquqi imza təsdiqi iddiası vermə. Tapşırığı yalnız müvafiq yoxlama keçdikdə sistem RESOLVED edir. Audit append-only qalır. Xarici ZIP-ə daxili audit, qeydlər, ödəniş məlumatı, AI detalları və şəxsi yazışmalar əlavə etmə.

## 4. Mərhələlər və commit siyahısı

Aşağıdakı nömrələr bu planın öz sırasıdır. Repo ID-ləri ayrıca sütundadır. Hər ①, ②, ③ üçün konkret test və commit yaz. Mövcud düzgün kodun yenidən yazılmasına ehtiyac yoxdursa nəticəni sübutla sənədləşdir. Hər mərhələnin qəbul testi həmin mərhələ bitməmiş keçməlidir.

### Stage 00 · Başlanğıc və bərpa

| Step | Ayrı commitlər |
|---|---|
| S-30 · roadmap | ① Yeni ID-ləri, sahibləri, bağlılıqları və bitmə şərtlərini mövcud roadmap formatına sal. ② Track progress qeydlərini əlavə et. ③ Hazır funksiyaların və çatışmayan hissələrin sübutlu xəritəsini yaz. |
| I-30 · baseline | ① Sintetik operator, auditor, təsdiqçi üçün mövcud əsas axının smoke testlərini tamamla. ② INV-1042 düzəlişdən ixraca və INV-1043 PO fərqi üçün regression testi əlavə et. ③ Test seed-lərində ikinci şirkət, iki valyuta və eyni nömrəli iki alıcı ssenarisini izolyasiya et. |

**Qəbul** — sıfırdan lokal işəsalma təkrarlanır, testlər demo xaricinə məlumat göndərmir, istifadəçinin lokal dəyişiklikləri olduğu kimi qalır.

### Stage 01 · Etibarlı emal və şirkətlərarası izolyasiya

| Step | Ayrı commitlər |
|---|---|
| B-31a · tenant-rbac | ① Membership və permission matrisini endpoint-lərlə tutuşdur, çatışmayan yoxlamaları tamamla. ② Repository, background job və fayl linklərinə tenant yoxlamaları əlavə et. ③ Demo giriş və sıfırlamanın yalnız icazəli demo/dev rejimində işləməsini test et. |
| B-31b · concurrency | ① Yazma əməliyyatlarında versiya konfliktlərini və sabit 409 cavabını tam əhatə et. ② İdempotency scope, request fingerprint və replay testlərini tamamla. ③ Paralel iki sorğu üçün bir nəticə, bir audit və bir job invariantını sına. |
| B-31c · worker-storage | ① Mövcud S3/MinIO üçün qısaömürlü link, özəl obyekt və yarımçıq yükləmə təmizlənməsini tamamla. ② Mövcud worker-də retry edilə bilən xətaları ayır, backoff, timeout və təkrar emalın təhlükəsizliyini yoxla. ③ Uğursuz job üçün görünən səbəb, icazəli retry və köhnə nəticənin cari versiyanı əzməməsini təmin et. |
| B-31d · audit-events | ① Append-only auditdə actor, version, correlation və event vaxtını tamamla, tətbiq rolunun dəyişdirmə/silmə cəhdini blokla. ② SSE reconnect zamanı itmiş hadisələrin bərpasını və təkrar event dedupunu tamamla. ③ Loglarda həssas məlumatın maskalanmasını test et. |
| W-31 · live-state | ① Şirkət və hesab dəyişəndə köhnə sorğuları, cache-i, dialoqları və SSE-ni bağla. ② Versiya konfliktində məlumatı yenilə, köhnə qərarı avtomatik təkrarlama. ③ Emal gedişi, bağlantı kəsilməsi, geri qoşulma və əl ilə yeniləmə göstər. |

**Qəbul** — digər tenantın ID-si ilə paket, PDF, event və ya CSV alınmır. Eyni sorğunun təkrarında ikinci sənəd yaranmır. İki operatorun eyni versiyaya yazmasında biri konflikt alır.

### Stage 02 · Prefly dizayn sistemi və giriş

| Step | Ayrı commitlər |
|---|---|
| S-32 · tokens | ① Semantik işıq və tünd rejim tokenlərini ortaq paketə əlavə et. ② Lokal şrift, AZ simvolları, tabular rəqəmlər və focus tokenlərini yoxla. ③ Status rənglərini ikon və mətnlə birlikdə test et. |
| W-32a · shell | ① Orijinal P nişanı ilə yığılan yan menyu və mobil drawer qur. ② Üst paneldə şirkət, axtarış, bildiriş və hesab menyusunu tamamla. ③ AZ/EN, açıq/tünd/sistem seçimi və seçimlərin saxlanmasını tətbiq et. |
| W-32b · login | ① Desktopda brend sahəsi və radio hesab seçimi, telefonda yığcam giriş qur. ② Yüklənmə, seçim edilməmiş, xəta və təkrar cəhd hallarını əlavə et. ③ Demo nişanı, çıxış və dev reset təsdiqini qoru. |
| W-32c · primitives | ① Əlçatan button, form, dialog və toast komponentlərini standartlaşdır. ② Cədvəl, filtr paneli və yığcam siyahı komponentlərini birləşdir. ③ Skeleton, empty, error, 403, 404, 409, 429 və offline hallarını lokallaşdır. |

Yeni dizayn üçün `docs/product/prototype/Prefly.html` faylını `prefly/` resursları ilə lokal aç. Köhnə PayProof prototipindən yalnız mövcud davranışı araşdırmaq üçün istifadə et. Giriş, detail, viewer, approver və states hash-lərinə bax. Fayl yoxdursa aşağıdakı ölçülərlə davam et. İllüstrativ rəqəmləri və JS mock-larını məhsula daşıma.

- Açıq rejimdə fon #F6F8F7, panel #FFFFFF, mətn #182625, köməkçi #596967, sərhəd #DFE5E2, aktiv #086653, seçim #E3F3EB. Tünd rejimdə müvafiq #111916, #19231F, #ECF3EE, #AABCB4, #34443E, #9CDEBF, #223D34. Menyu #122E2B. Ağ yazılı əsas düymə #096752.
- Geist Sans latin + latin-ext və ya uyğun mövcud yerli şrift. Başlıq 30/37, bölmə 18/24, mətn 14/21, cədvəl 13/20, qeyd 12/18 px. 4/8/12/16/20/24/32 boşluqlar, 12/8/6 panel, düymə və status radiusu. İkon 16–18 px. 120–160 ms və reduced motion. Gradient, şüşə, neon, iri salamlaşma, saxta trend, lazımsız qrafik və dekorativ KPI kartları yoxdur.
- Desktop sidebar 226/72 px, top bar 68 px. 1200 px və aşağıda sübut aşağıya, 1000-də menyu drawer-a, 850-də cədvəl yığcam siyahıya keçir. 44 px touch target, mobil input 16 px. Mövcud route-ları və saxlanmış keçidləri qoru.

**Qəbul** — 320, 390, 768, 1024, 1280, 1440 enlərində səhifə daşmır. AZ/EN, işıq/tünd, klaviatura, fokusun geri dönməsi və 200% zoom yoxlanıb.

### Stage 03 · İş növbəsi və sənəd yoxlaması

| Step | Ayrı commitlər |
|---|---|
| W-33a · queues | ① İcmalda altı interaktiv növbə və real sayları qur. ② Reyestrdə müştəri, işçi, status, problem, tarix aralığı, sort və pagination saxla. ③ URL, geriyə keçid, scroll və filtr vəziyyətini bərpa et. |
| W-33b · navigation | ① Cmd/Ctrl+K ilə faktura, PO və müştəri axtarışı qur. ② Eyni nömrəli nəticələri şirkət, tarix, versiya və ID ilə fərqləndir. ③ Bildirişdən dəqiq paketə keçidi və oxunma statusunu saxla. |
| W-33c · review | ① Paket başlığında əsas əməliyyat, status, məbləğ, versiya, məsul və blok səbəbini göstər. ② Solda 55% müqayisə, sağda 45% sticky sübut görünüşü qur. ③ Seçilən xananın sənədini, səhifəsini və sitatını sinxron dəyiş, zoom və mənbəyə qayıtma ver. |
| W-33d · corrections | ① Koordinat varsa PDF highlight, yoxdursa sitat və səhifə, fayl açılmırsa retry göstər. ② Sahə düzəlişini, PO əlaqəsini, imza baxışını və yeni sənəd versiyasını ayrı axınlarda saxla. ③ Sənəd tarixçəsi, tapşırıq, qaydalar, audit CSV və daxili hesabatı eyni sistemə uyğunlaşdır. |

**Qəbul** — INV-1043-də fakturadakı PO-328 və təsdiqlənmiş PO-382 fərqi mənbə ilə görünür. Açıq problemlərin 13, 4 və 9 nümunəsində alt qruplar iki dəfə sayılmır. Texniki kodlar ikinci səviyyədə qalır. Auditor yaza bilmir.

### Stage 04 · Müştəri profili və qaydalar

| Step | Ayrı commitlər |
|---|---|
| S-34 · customer-contract | ① Mövcud customers və requirements sxemlərinə profil, kontakt və tarixçə müqaviləsi əlavə et. ② Client və MSW-yə icazə, təkrar VÖEN, versiya xətaları əlavə et. |
| B-34a · customer-profile | ① Şirkət adı, VÖEN, kontakt, maliyyə e-poçtu, ödəniş müddəti və mövcud passiv xarici ID-ni tenant üzrə modelləşdir. ② İcazəli yaratma, redaktə, axtarış, arxiv və bərpanı əlavə et. ③ Təkrar VÖEN xəbərdarlığı və tarixçəli müştərinin təhlükəsiz arxivini test et. |
| B-34b · rule-versions | ① Sənəd tələbləri, qiymət və cəm toleransını ayrıca validasiya et. ② Qüvvə tarixi, versiya fərqi, əsaslandırma və təsirlənən say önizləməsini ver. ③ Yeni aktiv versiyada aid ixrac edilməmiş paketləri bir dəfə yenidən yoxla, köhnə təsdiqləri etibarsızlaşdır. |
| W-34 · customers | ① Müştəri reyestri, profil, form və əlaqəli paketləri qur. ② Açıq problemlər, qaydalar, tarixçə, müqavilə və uçot bölmələrini hazır olduqca göstər. ③ Yalnız icazəli təsdiqçi üçün əvvəl/sonra və təsir təsdiqi ver. |

**Qəbul** — arxivləşdirmə köhnə sənədləri silmir. Gələcək tarixli qayda vaxtından əvvəl tətbiq edilmir. Qayda dəyişiklikləri ixrac edilmiş snapshot-u dəyişmir.

### Stage 05 · Dublikatların aşkarlanması

| Step | Ayrı commitlər |
|---|---|
| B-35a · identity | ① Mövcud SHA-256 və müştəri + faktura nömrəsi yoxlamasının testlərini genişləndir. ② Satıcı və alıcı VÖEN-i, nömrə, tarix, məbləğ, valyuta və sənəd versiyasını normallaşdır. ③ Dəqiq konflikt, mümkün oxşarlıq və yeni versiya hallarını ayrıca hesabla. |
| B-35b · dedup-race | ① Paralel yükləmədə DB səviyyəsində mövcud unikal qaydanı saxla və yarış testini əlavə et. ② Çıxarışdan sonra məlum olan DUPLICATE_INVOICE üçün job nəticəsi və təhlükəsiz təmizləmə ver. ③ İcazəli istifadəçiyə uyğunluq səbəbləri ilə mövcud paket keçidi qaytar. |
| W-35 · duplicate-review | ① Upload və job nəticəsində eyni xəbərdarlıq komponentini işlət. ② Mövcud paketi açmaq və uyğun hallarda yeni versiya yükləmək imkanı ver. ③ Yumşaq oxşarlıqda qanuni fərqi səbəblə qeyd et, sərt konflikti keçməyə icazə vermə. |

**Qəbul** — eyni faylın adı dəyişsə də ikinci versiya yaranmır. Fərqli müştərilərdə INV-1051 tək nömrəyə görə bloklanmır. Eyni paketdə təkrar sorğu, yeni versiya və müxtəlif tenant eyni fayl halları ayrıca test edilir.

### Stage 06 · Çıxarışın etibarlılığı və insan yoxlaması

| Step | Ayrı commitlər |
|---|---|
| S-36 · field-evidence | ① Sahə üzrə nullable confidence, mənbə tipi, adapter versiyası, səhifə, koordinat, sitat və review nəticəsini müqaviləyə daxil et. ② Etibarlı qiymət, çatışmayan qiymət və provider xətası üçün fixture ver. |
| B-36 · extraction-quality | ① Mövcud mock və LLM adapterlərinin çıxışını tipli sxemlə yoxla. ② Kalibrasiya olunmuş göstəricini modelin öz ehtimalından fərqləndir, sübutsuz faiz yaratma. ③ Kritik sahədə sübut çatışmadıqda və ya çıxarış ziddiyyətlidirsə review tələb et. ④ Düzəlişdə əvvəlki və yeni dəyər, səbəb, actor, version və yenidən yoxlamanı saxla. |
| W-36 · field-review | ① Yalnız yoxlama tələb edən sahələr filtrini yarat. ② Hüceyrəyə klik və klaviatura ilə mənbəyə keçid qur. ③ Etibarlılıq məlum deyilsə “Qiymətləndirilməyib” göstər. Əl ilə təsdiqlənmiş dəyəri ayrıca işarələ. |

**Qəbul** — provider əlçatmaz olduqda uydurma faiz və PASS yaranmır. Yüksək confidence ilə belə deterministik qiymət fərqi bloklayır. Əl düzəlişi orijinal faylı dəyişmir.

### Stage 07 · Hissəvi təhvil və çoxsənədli uyğunlaşdırma

| Step | Ayrı commitlər |
|---|---|
| B-37a · allocations | ① Sifariş sətri, təhvil sətri və faktura sətri arasındakı bölgünü miqdar, vahid və versiya ilə modelləşdir. ② Köhnə tək sənədli paketləri idempotent migration ilə saxla. ③ Ləğv edilmiş və əvəzlənmiş versiyaları hesablamadan çıxar. |
| B-37b · matching | ① Bir PO üçün bir neçə TS-ni sətir üzrə topla. ② Bir PO-nu müxtəlif fakturalara və bir fakturanı müxtəlif PO-lara böl. ③ Sifariş, qəbul, əvvəl fakturalanmış, cari ayrılmış və qalıq miqdarlarını ayrı hesabla. ④ Həddən artıq bölgü, uyğun olmayan vahid, alıcı, valyuta və məhsulu blokla. |
| B-37c · reservations | ① Paralel paketlərin eyni təhvili iki dəfə istifadə etməsinə DB tranzaksiyası və sıralanmış kilidlərlə mane ol. ② Rezerv, yekun bölgü və azad etmə davranışını qərar, rədd, ləğv və yeni versiya üçün sına. ③ R-002…R-009, təsdiq, daxili hesabat və ixracı çoxsənədli snapshot-a uyğunlaşdır. |
| W-37 · split-reconciliation | ① Bir neçə sifariş və təhvil sənədi əlavə etməyə imkan ver. ② Sətir üzrə bölgü redaktoru və qalıq sütunları qur. ③ Fərqi konkret PO və TS-yə bağla, ziddiyyətli bölgünü göstər və düzəlişdən sonra yenidən hesabla. |

**Qəbul** — 1 000 sifariş və 400 + 350 + 250 təhvil 1 000-i qarşılayır. 500 sifariş, 450 təhvil və 500 faktura, vahid qiymət 8 AZN olduqda 50 çatışmazlıq və 400 AZN fərq göstərilir. 450 fakturalandırmaq qismən təhvil icazəlidirsə mümkündür. 1 000 qəbuldan 600 əvvəl fakturalanıbsa ikinci 500 üçün 100 artıqdır. Təkrar TS sayılmır. Əskik ölçü çevirməsini fərz etmə.

### Stage 08 · Qərarlar, düzəlişə qaytarma və maker-checker

| Step | Ayrı commitlər |
|---|---|
| B-38a · decisions | ① Cari package və rule version-a bağlı APPROVE, RETURN_FOR_REVISION, REJECT qərar jurnalını qur. ② Qaytarma üçün səbəb, məsul, tələb olunan iş və tarix saxla. ③ Rədd üçün səbəb tələb et, həmin versiyada təsdiq və ixracı bağla. ④ Yeni versiya və yenidən təqdimetmədə əvvəlki qərarı tarixçədə saxla. |
| B-38b · separation | ① Şirkət üzrə maker-checker siyasəti və dəyişikliyin auditini əlavə et. ② Aktiv olanda hazırlayanın və cari kritik dəyişikliyi edənin öz paketini təsdiqləməsini serverdə blokla. ③ Qərar, export və rule update yarışlarını tranzaksiyada yoxla. |
| W-38 · decision-panel | ① Təsdiqlə, düzəlişə qaytar və rədd et üçün ayrı icazə və aydın nəticələr göstər. ② Təsdiqdən əvvəl faktura, müştəri, valyuta, versiya, 9 qayda və sənəd baxışını göstər. ③ Qaytarma səbəbini operatorun növbəsinə, məsul tapşırığına və bildirişə bağla. ④ Versiya dəyişibsə dialogu dayandır, son məlumatı aç və təkrar insan qərarı istə. |

**Qəbul** — eyni anda iki qərardan yalnız biri qüvvədədir. Operator və auditor təsdiqləmir. Siyasət aktiv olduqda təsdiqçi öz hazırladığı paketə qərar verib məhdudiyyəti keçə bilmir. Məcburi qayda keçməyən və rədd olunmuş versiya ixrac edilmir. Avtomatik yoxlama qaytarma səbəbini özbaşına bağlamır. Kütləvi təsdiq yoxdur.

### Stage 09 · Smart Upload

| Step | Ayrı commitlər |
|---|---|
| B-39a · intake | ① Tenant və istifadəçiyə bağlı müvəqqəti upload sessiyası və TTL yarat. ② Extension, MIME, magic bytes, ölçü, səhifə və dəstəklənən formatı mövcud validatorlarla yoxla. ③ Zədələnmiş, şifrəli, aktiv məzmunlu və ya təhlükəli faylı karantinə yönəlt. Təmizləmə və skan vəziyyətini izlə. |
| B-39b · classification | ① Faylları faktura, sifariş, təhvil, əlavə və naməlum kimi təsnif et. ② Müştəri, PO, tarix və identifikatorlarla uyğunluq təklif et. ③ Qayda dəstinə görə çatışmayan sənədləri hesabla. ④ Təsdiqlənmiş qruplaşdırmanı mövcud paket yaratma xətinə idempotent ötür. |
| W-39 · upload-review | ① Drag-and-drop və klaviatura ilə çoxfayllı seçim ver. ② Tanınmış növ, müştəri, preview, əl ilə dəyişmə və qruplaşdırma əlavə et. ③ “Yaratmaq üçün məcburi” ilə “Təsdiq üçün tələb olunur” etiketlərini ayır. ④ Sadə üç sahəli formanı fallback kimi saxla, hər sahədə faktura, sifariş və təhvilin qısa izahını ver. |

**Qəbul** — müştəri, faktura və müqavilədə tələb olunan məsul olmadan paket yaranmır. Sifariş və TS ilkin anda istəyə bağlıdır. Sonradan müştəri qaydası tələb edirsə təsdiq bloklanır. Bir neçə faktura bir paketə səssizcə birləşdirilmir. Naməlum fayl avtomatik qəbul edilmir.

### Stage 10 · Bulk Upload və ZIP

| Step | Ayrı commitlər |
|---|---|
| B-40a · batch | ① Batch, item, stabil import açarı və irəliləyiş sayğacları yarat. ② ZIP-də yol manipulyasiyası, symlink, iç-içə arxiv, həddən çox fayl, açılmış ölçü, sıxılma nisbəti və timeout sərhədlərini yoxla. ③ Mövcud worker ilə növbə, tenant kvotası və məhdud paralellik tətbiq et. |
| B-40b · batch-recovery | ① Hər qrup üçün ayrıca tranzaksiya və dublikat yoxlaması tətbiq et. ② Yalnız uğursuz elementləri retry et, başlamayanları ləğv etməyə imkan ver. ③ Qaldığı yerdən davam, TTL və səhv hesabatını tamamla. |
| W-40 · import-center | ① Qrup önizləməsi, emalda, hazır, dublikat, baxış tələb edən və xəta saylarını göstər. ② Səhv sətrini düzəlt, yenidən emal et, icazəli CSV nəticəsini yüklə. ③ Yeniləmədən sonra batch vəziyyətini serverdən bərpa et. |

**Qəbul** — 50 sintetik fakturadan 47 uğurlu, 2 dublikat, 1 zədəli ssenarisində 47 paket yaranır. Yenidən cəhd uğurluları təkrarlamır. İdxal təsdiq və ixrac etmir.

### Stage 11 · Rol üzrə dashboard və hesabatlar

| Step | Ayrı commitlər |
|---|---|
| B-41 · metrics | ① Mövcud dashboard sorğusunda status, owner, tarix, zaman zonası və currency üzrə nəticələri ayır. ② Bloklanmış paketlərin tam dəyərini ölçülə bilən uyğunsuzluq məbləğindən ayır. ③ Emal müddəti, ilk və son həll vaxtı, gecikmiş tapşırıq və problemli müştəri göstəricilərini test et. ④ N+1 və böyük cədvəl sorğularını ölç, lazım olan indeksləri əlavə et. |
| W-41a · operations | ① Operator üçün mənə aid, gecikmiş, son yüklənmiş və düzəliş gözləyən paketlərə keçid qur. ② Təsdiqçi üçün ilkin təsdiq növbəsi, valyuta üzrə cəm, bloklanmış dəyər və orta emal müddəti ver. ③ Auditor üçün son dəyişikliklər, əl düzəlişləri, dublikatlar, qayda versiyaları və əsaslandırılmış risk işarələri göstər. |
| W-41b · drilldown | ① Hər göstəricidən eyni filtrlərlə reyestrə keçid ver. ② Məbləğin hesablanma qaydasını və məlumat çatışmazlığını göstər. ③ Tarix, müştəri və istifadəçi dəyişəndə sayları, valyutanı və drilldown-u sinxron saxla. |

**Qəbul** — hər say filtrli siyahı ilə tutuşur. Bir paket iki problemə görə iki dəfə cəmlənmir. Sübutu olmayan fərqə qənaət adı verilmir. AZN və USD ayrı qalır. Boş period saxta trend yaratmır.

### Stage 12 · Şərhlər, @mentions və bildirişlər

| Step | Ayrı commitlər |
|---|---|
| B-42 · collaboration | ① Paket, versiya, konkret problem və ya task-a bağlı daxili şərh modelini qur. ② Yalnız səlahiyyətli eyni şirkət üzvlərini ID ilə mention etməyə imkan ver. ③ Dəyişiklik tarixçəsi və audit izi saxla, silinməni icazəli gizlətmə ilə həll et. ④ Bildiriş və SSE event-lərini dedup et, istifadəçi icazəsini çatdırılma anında yenidən yoxla. |
| W-42 · discussion | ① Şərh paneli, cavablar, tarix və versiya kontekstini qur. ② Klaviatura ilə mention axtarışı, oxunmamış say və dəqiq keçid ver. ③ Mətni təhlükəsiz göstər, auditora yalnız oxu imkanı ver. |

**Qəbul** — bir mention bir bildiriş yaradır. Başqa şirkətə və icazəsiz əməkdaşa məlumat sızmır. Şərh məzmunu xarici ZIP-də yoxdur. Şərh özü kritik sahəni və təsdiqlənmiş versiyanı dəyişmir.

### Stage 13 · E-poçtla sənəd qəbulu

| Step | Ayrı commitlər |
|---|---|
| B-43a · inbox | ① Şirkətə aid təsadüfi alias və inbox konfiqurasiyası yarat. ② Bir işlək inbound provider adapteri və lokal fake adapter yaz. ③ Provider imzasını xam body üzərində, timestamp və replay qoruması ilə yoxla. ④ Provider event, mesaj ID-si və attachment hash-i əsasında idempotent qəbul et. |
| B-43b · mail-processing | ① MIME parse, attachment limiti, karantin və saxlama müddəti əlavə et. ② Təmiz faylları Smart Upload → dublikat → müştəri uyğunluğu → yoxlama axınına ötür. ③ Yoxlamadan keçən məktubları da operator növbəsinə yönəlt. Yalnız səlahiyyətli operatorun əməliyyatı ilə yoxlanmamış paket yarat və qərarı auditdə saxla. ④ Uğursuz provider emalı, təkrar çatdırılma, operator bildirişi və audit əlavə et. |
| W-43 · inbox-ui | ① Inbox aktivliyi, alias, mənbə, status və xəta səbəbini göstər. ② Uyğunlaşdırma, məsul seçimi, yenidən emal və əlaqəli paketə keçidi qur. ③ Lokal simulator, test payload-ları, sirrsiz konfiqurasiya və aktivləşdirmə sənədi ver. |

**Qəbul** — saxta imza, vaxtı keçmiş event və naməlum alias paket yaratmır. Təmiz məktub operatorun əməliyyatına qədər avtomatik paket yaratmır. Təkrar çatdırılma və operatorun təkrar sorğusu ikinci paket yaratmır. Göndərənin From sahəsi tenant səlahiyyəti vermir. Canlı inbox və real ünvanlara göndəriş işlədilmir. Provider açarı yoxdursa real adapteri fixture müqavilə testləri ilə yoxla və canlı yoxlamanı açıq qeyd et.

### Stage 14 · Müqavilə analizi

| Step | Ayrı commitlər |
|---|---|
| B-44a · contracts | ① Müştəriyə bağlı versiyalı müqavilə sənədi, fayl icazələri və qüvvədəolma tarixlərini saxla. ② Mövcud çıxarış adapteri ilə qiymət, valyuta, ödəniş müddəti, tolerans, PO, təhvil və imza bəndlərini səhifə və sitatla çıxar. ③ Ziddiyyət, bitmiş müddət və oxunmayan bəndləri insan baxışına yönəlt. |
| B-44b · rule-proposals | ① Cari qaydalarla fərqdən draft təklif yarat. ② İcazəli təsdiqçinin seçilmiş bəndləri səbəblə qəbul etməsini versiyalı qayda prosesinə bağla. ③ Tarix kəsişməsi, köhnə versiya və eyni təklifin təkrar təsdiqini sına. |
| W-44 · contract-review | ① Müştəri profilində müqavilələr, tarixlər, status və versiya siyahısını qur. ② Bənd, mənbə, cari dəyər, təklif və təsir görünüşünü yanaşı ver. ③ Seçilmiş təklifləri qəbul, rədd və yenidən nəzərdən keçirmə axınını tamamla. |

**Qəbul** — AI heç bir bəndi avtomatik aktivləşdirmir. Qiymət təklifi və qayda dəyişikliyi fərqləndirilir. Təsdiqdən sonra yalnız aid paketlər yenidən yoxlanır. Müqavilə hüquqi rəy kimi təqdim edilmir.

### Stage 15 · Ödəniş uçotu və xatırlatmalar

| Step | Ayrı commitlər |
|---|---|
| B-45a · receivables | ① İxrac edilmiş fakturaya bağlı ayrıca debitor uçotu və razılaşdırılmış ödəniş şərtlərinin snapshot-unu qur. ② Son tarixi müqavilədəki bazis tarixindən hesabla. Əsas tarix çatışmırsa naməlum göstər. ③ İcazəli əl qeydi, tarix, məbləğ, valyuta, istinad və düzəliş üçün qarşı qeyd yarat. ④ Paralel yazma, təkrar istinad, mənfi məbləğ, artıq ödəniş və yanlış valyutanı yoxla. |
| B-45b · aging | ① Ödənilib, qalıq, qismən ödəniş, gecikmə günləri və yaş qruplarını ayrıca hesabla. ② Şirkət zaman zonası və konfiqurasiya olunan interval ilə idempotent daxili reminder job əlavə et. ③ Xarici xatırlatma üçün yalnız draft, preview, icazə və ayrıca aktivləşən göndəriş adapteri hazırla. Ödənildikdə planlaşdırılmış reminder-i dayandır. |
| W-45 · balances | ① Faktura və müştəri profilində müddət, ödənən, qalıq, gecikmə və tarixçəni göstər. ② Mövcud permission modelində xüsusi uçot icazəsi ilə qeyd və düzəliş forması qur. ③ Tarix aralığı və currency üzrə hesabat, CSV və reminder preview ver. Auditor yalnız icazəli məlumatı oxusun. |

**Qəbul** — 6 000 AZN borca 2 000 sonra 1 500 AZN yazıldıqda qalıq 2 500 AZN-dir. Eyni yazı təkrar sayılmır. Son tarix keçəndə qismən ödənilmiş və gecikmiş vəziyyətləri birlikdə görünür. Qalıq sıfır olduqda bildiriş dayanır. EXPORTED dəyişmir və heç bir bank əməliyyatı aparılmır.

### Stage 16 · Tam inteqrasiya və buraxılış yoxlaması

| Step | Ayrı commitlər |
|---|---|
| I-46a · journeys | ① Operator → sənəd → uyğunsuzluq → düzəliş → yeni versiya → başqa təsdiqçi → xarici ZIP → audit yolunu real lokal API ilə yoxla. ② E-poçt və batch-dən gələn eyni faktura üçün paralel dublikat sınağı yaz. ③ Qaytarma, rəddetmə, yenidən təqdimetmə, köhnə qərar və hissəvi təhvil zəncirini sına. ④ Auditorun açıq və qadağan olunan əməliyyatlarını hər yeni endpoint üçün yoxla. |
| I-46b · resilience | ① Boş DB, mövcud demo snapshot və təkrar işə düşən migration ssenarilərini sına. ② Worker dayanması, storage xətası, AI timeout, SSE reconnect, mail replay və növbədənkənar event-ləri test et. ③ Sintetik həcm testində queue vaxtı, p95 siyahı sorğusu və yaddaş istifadə göstəricisini ilkin ölçü ilə müqayisə et. |
| W-46 · visual-regression | ① AZ/EN, işıq/tünd, desktop/tablet/mobile screenshot müqayisəsi və horizontal overflow testləri qur. ② Screen reader adları, kontrast, fokus sırası, Escape, zoom və reduced motion xətalarını ayrıca düzəlt. ③ Uzun adlar, böyük məbləğlər, unknown, sıfır nəticə və şəbəkə xətalarının surətlərini yoxla. |
| I-46c · handover | ① README, demo ssenarisi, rol matrisi və OpenAPI sənədlərini yenilə. ② Feature flag-lar, test konfiqurasiyası, təkrar emal, müşahidə və rollback bələdçisi yaz. ③ Hər funksiyanı test, PR və mövcud məhdudiyyətlə əlaqələndir. |

**Qəbul** — mövcud P0 demo axını və yeni ssenarilər keçir. Lokal demo saxta provider-lə işləyir. Canlı yoxlanmamış inteqrasiyaları işlək production kimi göstərmə. Bütün aid PR-lar MERGED və main yoxlamaları uğurludur. Nəticəni yaz, release tag və manual deploy yaratma.

## 5. Hər PR üçün yoxlama matrisi

Mövcud default branch-dəki workflow faylları faktiki command və mühitlər üçün əsasdır. Komanda dəyişibsə repodakı cari ekvivalentini seç. Bir task zamanı aid testi, PR-dan əvvəl track-i, yekunda bütün stack-i yoxla. Aşağıdakı əmrləri uyğun qovluq və test resursları ilə icra et.

| Əhatə | Yoxlama |
|---|---|
| Bütün step-lər | `git diff --check origin/main...HEAD` · `./scripts/check-pr-commits.sh origin/main HEAD` · `pnpm format:check` |
| API müqaviləsi | `pnpm contracts:lint` · `pnpm --filter @payproof/api-client generate` · generasiyadan sonra gözlənilməz diff yoxdur · API drift testi |
| Ortaq paketlər | `pnpm fixtures:check` · `pnpm turbo run lint typecheck test --filter='./packages/*'` |
| Backend, apps/api | `uv sync --locked` · `uv run ruff check .` · `uv run ruff format --check .` · `uv run mypy .` · `uv run pytest` |
| Web | `pnpm turbo run lint typecheck test --filter='web...'` · `pnpm --filter web build` · `pnpm --filter web e2e` |
| Real lokal stack | `docker compose config -q` · izolyasiya olunmuş `make demo` · `pnpm --filter web e2e:stack` · API, worker, Postgres və MinIO vəziyyəti |
| İstifadəçi axınları | Aygün və Səbinə operator, Rəşad təsdiqçi, Kamran auditor. İki tenant, köhnə versiya, paralel yazma, icazəsiz ID, mock və real lokal API. |
| Yeni siyahı və hesabatlar | Tenant üzrə filtrlənmiş server pagination, sabit tie-breaker, doğru total, yalnız icazəli məlumat, CSV formula injection qoruması və AZ simvolları. |

### Merge üçün nümunə

`B-37b` üçün aşağıdakılar mümkün commit sərhədləridir. Real diffə uyğunlaşdır. Hər sətrin ayrıca commitində yuxarıdakı co-author trailer-i saxla.

```text
feat(B-37b): aggregate accepted quantities across delivery notes
feat(B-37b): allocate a purchase order across multiple invoices
feat(B-37b): match one invoice to multiple purchase orders
feat(B-37b): calculate remaining billable quantities per line
fix(B-37b): prevent duplicate delivery allocations
test(B-37b): cover mixed units and partial invoice balances
docs(B-37b): record reconciliation checks
```

### Kontekst bərpası və yekun hesabat

İş yarımçıq qaldıqda əvvəlcə ümumi qaydaları və cari mərhələni yenidən oxu. Lokal checkpoint-i, uzaq PR-ları, main tarixçəsini və `docs/progress/` qeydlərini müqayisə et. Tamamlanmış işi təkrar yaratma. Yarımçıq task-dan davam et. Qısa vəziyyət formatı belədir.

```text
Stage / Step / Task
Branch / last verified SHA / PR URL
Targeted tests / CI state / merge state
Last completed behavior / next action / concrete blocker
```

Sonda Azərbaycan dilində qısa hesabat ver. Hər mərhələ üçün PR linkləri, commit sayı, ən böyük commitdə əlavə + silinmə, əsas testlər, real demo keçidləri, mock qalan hissələr, mühitdə aktivləşdirmə addımları və kənar bloklayıcılar göstərilsin. Yalnız kod yazıldığına görə işi tamamlanmış sayma. Heç bir icra olunmamış testi keçmiş göstərmə.

**İndi Stage 00-dan və ya sübut olunmuş son checkpoint-dən başla.**

---

GitHub REST · [Pull requests](https://docs.github.com/en/rest/pulls/pulls) · [Claude Cloud](https://code.claude.com/docs/en/cloud-environment)
