# Prefly · Antigravity ilə iş

**Əsas seçim** Mac-da aşağıdakı skriptlə Haiku və Prefly qaydaları əsasında `/goal` sessiyası aç. Brauzerdən idarə etmək üçün Remote Control-u seç. Claude və Antigravity eyni maşında işləyir. Mac açıq və internetə bağlı qalmalıdır. Eyni işi ikinci Claude Cloud sessiyasında başlatma.

## Haiku-nun rolu

Haiku planlaşdırır, tapşırıq verir, nəticəni yoxlayır və Git əməliyyatlarını aparır. Testləri də, kiçik düzəlişləri də icraçı yazır. Uğursuz testdən sonra eyni faylı `dispatch` əmrinə `--revise` ilə ver. Bu seçim yalnız həmin branch və HEAD-də routerin tətbiq etdiyi, sonra dəyişdirilməmiş və stage edilməmiş nəticəni qəbul edir.

Claude Code 2.1.345+ istifadə et. `start.sh` sessiya boyu, `/prefly-agy` isə əmrin qüvvədə olduğu müddətdə alət çağırışlarını yoxlayır. Model məlum olmayanda da məhdudiyyət tətbiq edilir. Qayda birbaşa redaktələri və icazəli siyahıdan kənar Bash əmrlərini bloklayır. Bu yoxlama OS səviyyəsində izolyasiya vermir. Əvvəldən açıq sessiyada təkcə `/goal` yazmaq yoxlamanı yükləmir. Yenilənmiş nüsxədə bir aktiv koordinator saxla.

## Mac-da ilk işə salma

Əvvəlki sessiyanın son addımı və PR-ı saxladığını yoxla. Terminalda bu əmrləri çalışdır. Artıq ayrıca təmiz nüsxən varsa, birbaşa həmin qovluqdan son əmri işə sal.

```bash
git clone https://github.com/ilkinismayilov-905/Prefly.git "$HOME/Projects/Prefly-AGY" &&
cd "$HOME/Projects/Prefly-AGY" &&
bash .claude/antigravity/start.sh --remote
```

- `agy`, `claude`, `gh`, Git, Python 3.9+, Node 22+, pnpm və uv tələb olunur. Yerli testlər üçün Docker Desktop-u aç. Skript lazım gəlsə hesab girişlərini interaktiv açır. Google-da Antigravity planın olan şəxsi hesabı seç. GitHub-da Prefly-yə yazma icazəsi, Claude-da abunə girişi lazımdır. Girişləri və Remote Control sorğusunu özün təsdiqlə.
- Giriş kodunu, OAuth faylını və ya açarı çatda paylaşma. Bu rejim Gemini API açarı tələb etmir. Girişlərdən sonra skript `main`-i yalnız fast-forward ilə yeniləyir, lazım gəlsə asılılıqları quraşdırır və Claude-u Haiku ilə başladır. İcra dərhal başlaya bilər. Terminalda `◎ /goal active` göstəricisini yoxla. Mövcud sessiya üçün aşağıdakı əmri istifadə et.
- Brauzer olmadan işləmək üçün `--local` seç. Növbəti sessiyada `cd "$HOME/Projects/Prefly-AGY" && bash .claude/antigravity/start.sh --remote` kifayətdir. Çirkli iş ağacını sıfırlama. Əvvəlcə yarımçıq işi və sahibini yoxla.
- Əl ilə hazırlıq üçün `pnpm install --frozen-lockfile`, `(cd apps/api && uv sync --locked --python 3.12)`, `pnpm --filter web exec playwright install chromium` istifadə olunur. Repo hook-ları üçün təmiz nüsxədə `git config --local core.hooksPath .githooks` işlət.

## Mövcud sessiyada davam

İş yarımçıq dayanıbsa, həmin Claude Code sessiyasında `/goal` ilə vəziyyəti yoxla. Aktiv hədəf yoxdursa, aşağıdakı bir sətri Claude Code-a göndər. İkinci koordinator açma.

```text
/goal Follow .claude/commands/prefly-agy.md in this session, Haiku coordinating only. Delegate every edit including tests and fixes to Antigravity first. Haiku never writes code. Finish the Prefly master plan through Stage 16. Use the earliest unmet acceptance criterion, including gaps in closed stages. Complete one small tested slice at a time, decide in-scope choices autonomously and continue after merges. Size or stage boundaries alone never block work. Show merged PRs, required CI results, verified acceptance evidence and updated progress through I-46c. Respect stop requests, permissions and all plan safeguards. If no eligible work remains due to a concrete external blocker, report evidence and the resume point without claiming completion.
```

[`/goal`](https://code.claude.com/docs/en/goal) hər cavabdan sonra nəticəni qiymətləndirir və əlavə token sərf edir. İcazə rejimini dəyişmir. Təkcə `/prefly-agy` yazmaq hədəfi aktivləşdirmir. Hədəf mümkün sayılmadıqda və ya müdaxilə tələb edən xətada silinə bilər. Hədəfi ləğv etmək üçün `/goal clear` yaz.

## Ayrı Cloud maşını

Mac-dakı Google girişi uzaq maşına keçmir. Yalnız özünün etibar etdiyin, giriş üçün ayrıca şəxsi terminalı olan və şəbəkəsi Google xidmətlərinə çıxan mühitdə hesabı qoş. Başqasının istifadə etdiyi maşına şəxsi OAuth məlumatlarını yazma.

1. Google CLI-ni quraşdırmaq üçün repo daxilində `bash .claude/antigravity/provision.sh --install` işlədirlər. Bu, Google-un rəsmi installer-ini yalnız agy yoxdursa endirib işlədir. CLI-ni quraşdırmaq abunəliyi aktivləşdirmir.
2. Hesabını həmin maşının şəxsi terminalında `agy login --no-browser` ilə qoş. Kod yalnız həmin terminala daxil edilir. Şəxsi terminal yoxdursa yuxarıdakı Mac variantını seç. Cloud sessiyasında token köçürmə və açıq şəbəkə tuneli yaratma.
3. Repo kökündə `python3 -B .claude/antigravity/route.py doctor` işlət. Claude-da ana modeli Haiku seç və `/prefly-agy` göndər. Başqa model məcbur edilərsə ayrıca Haiku agenti istifadə olunur. Hesab siyasəti Haiku-nu bloklayırsa bunu operator həll etməlidir.

## İstifadəyə nəzarət

| Tapşırıq | Üstünlük verilən model |
| --- | --- |
| Koordinasiya, test əmrləri və Git | Claude Haiku |
| İcazə, imza, audit, pul, miqrasiya | Gemini Neon High |
| Adi backend və API | Gemini Carbon Medium |
| Web və komponentlər | Gemini Hydrogen Medium |
| Rutin testlər | Gemini Helium Low |
| Kiçik mətnlər və axtarış | Gemini Flash, sonra Argon |

Seçimlər layihə üçün müəyyən olunub. Real seçim `agy models` siyahısına görə dəyişə bilər. Yalnız seçilmiş mənbə faylları müvəqqəti qovluğa köçürülür. Antigravity həmin faylları və tapşırıq mətnini emal edə bilər. Yalnız ictimai kod və sintetik məlumat seç. CLI-nin terminal, MCP və veb alətlərinə qadağa qoyulur. Qlobal lokal əlavələri etibarlı saxla. Müvəqqəti qovluq ayrıca virtual maşın deyil.

- `agy usage` Google hesabının kvotasını göstərir. Əlavə Google kreditləri üçün router hər çağırışda `useG1Credits=false` verir. Haiku və Claude agentləri Claude istifadəsinə daxildir.
- `python3 -B .claude/antigravity/route.py doctor` model siyahısını yoxlayır. Real cavab sınağı üçün `python3 -B .claude/antigravity/route.py probe small` bir qısa sorğu sərf edir.
- Təsdiqlənmiş kvota xətasında router çıxış kodu 20 qaytarır. Haiku həmin tapşırığı Sonnet və ya Opus 5.5-ə ötürür. Claude avtomatik davamı Agent alətinə və hesab icazələrinə bağlıdır. Lokal iş nüsxəsi altı saat təkrar Google sorğularını saxlayır. Bu, Google-un kvota yenilənmə vaxtı deyil. Kvota bərpa olunandan sonra `python3 -B .claude/antigravity/route.py reset` ilə yalnız lokal gözləməni sil və yeni sessiya aç.
- Kod 21 giriş, alət, format və ya digər xətadır. Xətanın səbəbini düzəlt. Qeyri-müəyyən 429 avtomatik ödənişli keçid yaratmır.
- Offline yoxlama üçün `python3 -B -m unittest discover -s .claude/antigravity` istifadə et. [İcra qaydaları](policy.md), [Google CLI](https://antigravity.google/docs/cli/headless/), [Remote Control](https://code.claude.com/docs/en/remote-control).
