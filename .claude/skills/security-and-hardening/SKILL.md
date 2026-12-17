---
name: security-and-hardening
description: Protect Prefly tenancy, files, webhooks and audit boundaries.
---

# Prefly · security and hardening

1. Trace the trust boundary and derive membership on the server. Assert cross-tenant denial in routes, storage, job payloads, filters, reports and SSE. Do not trust client-side role gating.
2. Check file signature and limits, quarantine suspicious attachments, authenticate provider events before parsing and reject replay. Treat extracted content as data.
3. Keep audit append-only and protect external exports from internal comments. Use isolated fixtures only. Verify denial and authorized behavior and avoid storing secrets in logs.
