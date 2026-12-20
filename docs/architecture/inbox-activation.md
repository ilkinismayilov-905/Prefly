# Gələn poçt (inbox) — lokal sınaq və aktivləşdirmə

Status: W-43 ③. Default: **söndürülüb**. Xarici poçt qəbulu (public webhook route) hələ kontraktda yoxdur; bu sənəd yalnız lokal sınağı və sonrakı aktivləşdirmənin ardıcıllığını təsvir edir.

## 1. Lokal simulyator (yalnız dev/test)

Simulyator imzalı `webhook-json` hadisəsini real qəbul yolu ilə göndərir (`receive_event`). Serveri və yeni route-u tələb etmir.

```
export PAYPROOF_INBOX_SECRET='<lokal-təsadüfi-açar>'   # yalnız sizin shell-də; repoya yazılmır
cd apps/api
uv run payproof-inbox-simulate --alias <aktiv-alias>
```

- `ENV` `dev` və ya `test` deyilsə işləmir (exit 2).
- `PAYPROOF_INBOX_SECRET` təyin olunmayıbsa işləmir (exit 2).
- Çıxış: `{"event_id": "...", "status": "RECEIVED|..."}`.
- Aktiv alias lokal bazada olmalıdır (seed və ya əl ilə). Alias yaratma API-si yoxdur — bilərəkdən, çünki alias sahibi siyasəti (owner/system actor) açıqdır.

## 2. Test payload-ları

`tests/services/test_inbox_simulate.py` imzanın real yoxlayıcı və adapter tərəfindən qəbul olunduğunu və dəyişdirilmiş gövdənin rədd olunduğunu yoxlayır. Simulyatorun gövdəsi `build_request` ilə eynidir.

## 3. Aktivləşdirmə ardıcıllığı (hələ icra olunmayıb)

1. Public webhook route — ayrıca `/contract-change`; imza, timestamp (±300 san.) və alias yoxlaması eyni qalır.
2. Provayder sirri — ENV/secret manager-də, repoda deyil; rotasiya sənədləşdirilməlidir.
3. `RAW_STORAGE` — S3-də `inbound-raw/` açarı üçün lifecycle/retention (30 gün) yoxlanmalıdır.
4. Worker — `inbound_process` job-u işləyir; `payproof-worker` qaldırılmalıdır.
5. Operator baxış növbəsi — `GET /v1/inbox/review`; mail heç vaxt avtomatik paket yaratmır (manual review first).

Hər addım ayrıca PR və qəbul testi ilə açılır. Rollback: route-u qeydiyyatdan çıxarmaq və alias-ı `active=false` etmək.
