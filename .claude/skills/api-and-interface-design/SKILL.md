---
name: api-and-interface-design
description: Design Prefly HTTP contracts and shared clients.
---

# Prefly · api and interface design

1. Start at packages/contracts/openapi.yaml. Preserve tenant identity from membership, string money plus currency, optional additive fields and version conflict semantics.
2. Write a request/response and denial case, including replay and stale version behavior for writes. Keep FastAPI routers thin and domain decisions in services.
3. Run pnpm contracts:lint and pnpm --filter @payproof/api-client generate. Sync mocks and the changelog. Run drift tests in apps/api before merging a changed endpoint.
