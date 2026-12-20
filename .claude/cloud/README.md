# Prefly-ni Claude Code Cloud-da başlat

## Antigravity rejimi

**İlkin seçim** [Haiku və Antigravity](../antigravity/README.md) ilə `/prefly-agy` işlət. Mac-dakı Google abunəliyini brauzerdən istifadə etmək üçün `bash .claude/antigravity/start.sh --remote` seç. Uzaq Cloud maşınında ayrıca giriş tələb olunur. Bu rejim əvvəlki Sonnet bölgüsünü əvəz edir. Yalnız bir sessiya başlat.

## Yalnız Claude ilə alternativ

[Claude Code](https://claude.ai/code) daxilində yalnız `ilkinismayilov-905/Prefly` reposunu seç. Project-dən kənar yeni Cloud sessiyası aç. Başlanğıc branch `main`, ana model **Sonnet** olsun. Superpowers hesabda aktivdirsə ikinci nüsxə quraşdırma.

İşə başlamaq və ya yarımçıq işi davam etdirmək üçün aşağıdakı əmri göndər.

```text
/prefly-start
```

Slash əmri görünmürsə eyni tapşırığı adi mesajla ver.

```text
.claude/commands/prefly-start.md faylını oxu və oradakı göstərişləri indi icra et. Mövcud PR-ları və son bitmiş addımı yoxla, ilk yarımçıq taskdan davam et.
```

## Paralel iş

Eyni planı paralel agentlərlə davam etdirmək üçün Sonnet sessiyasında `/prefly-swarm` göndər. Yalnız bir başlanğıc əmri seç. Əvvəlki sessiya hələ işləyirsə, ikinci sessiyada eyni işi başlatma. Aktiv sessiyada cari taskı commit etdikdən sonra yeni qaydaları oxumasını istə. Əmr görünmürsə, aşağıdakı mətni göndər.

```text
.claude/commands/prefly-swarm.md faylını oxu və indi icra et. GitHub-da son merge edilmiş addımı təsdiqlə, qaldığın yerdən davam et.
```

Sonnet işi bölür, bir dəfəyə ən çox iki köməkçi agent işlədir. Kritik məntiq Opus 5.5-ə verilir. Müstəqil iş yoxdursa addım ardıcıl icra olunur. Yalnız əsas sessiya commit, PR və merge edir.

## Nə baş verir

- [Başlanğıc əmri](../commands/prefly-start.md) [tam planı](../../docs/prompts/Prefly-Claude-Master-Plan.md) açır. 1C və digər ERP bağlantıları əhatədən kənardır. Dizayn istinadı [Prefly.html](../../docs/product/prototype/Prefly.html) və eyni qovluqdakı `prefly/` fayllarıdır. GitHub HTML-in mənbəyini göstərir. Prototipi checkout daxilində brauzerlə aç.
- [Model bölgüsü](routing.md) üzrə vacib işləri Opus 5.5 agenti, rutin işləri Sonnet görür. Hesabın model məhdudiyyətləri tətbiq oluna bilər. Hər addımda faktiki model görünürsə onu qeyd et. 15 layihə təlimatı yalnız uyğun tapşırıqlar üçün yüklənir.
- Startup hook-u Cloud checkout-da pnpm, uv, repo hook-ları və Chromium-u hazırlayır. Lokalda avtomatik işləmir. Yarımçıq quraşdırmada `bash .claude/cloud/bootstrap.sh --check` və `bash .claude/cloud/bootstrap.sh --install` istifadə olunur. Token, canlı bazaya giriş və ya .env faylı lazım deyil.
- Docker tələb edən sınaqlar üçün `bash .claude/cloud/bootstrap.sh --services` lokal Postgres və müvəqqəti MinIO başladır. MinIO yenidən yaradılarkən məlumatı saxlamır. Testlərdə yalnız izolə olunmuş ünvanlar, sintetik məlumat və mock AI istifadə et. Heç vaxt production açarlarını köçürmə.
- Paket registrlərinə, Chromium CDN-inə və Docker image-lərinə çıxış məhdud ola bilər. Bloklanan hostu və təsirlənən testi qeyd et. Yoxlamanı keçilmiş sayma. Mühitin ümumi təhlükəsizlik siyasətini zəiflətmə.
- [GitHub proseduru](github.md) kiçik commit, ayrıca PR və yoxlanmış merge tələb edir. GitHub tətbiqinin yazma icazəsi və məcburi insan təsdiqi kimi şərtləri saxla. İş başlatmaq üçün ayrıca PR açmağa ehtiyac yoxdur.

Sessiya limiti bitərsə yeni sessiyada həmin əmri yenidən ver. Hər PR-da növbəti taskı progress sənədində saxla ki, yeni sessiya itmiş lokal fayldan asılı olmasın.
