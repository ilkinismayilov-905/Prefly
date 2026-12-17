---
name: incremental-implementation
description: Ship one reversible Prefly feature slice at a time.
---

# Prefly · incremental implementation

1. Choose the smallest end-to-end behavior with a clear test. Reuse the existing service, hooks, UI primitive or queue before adding another one.
2. Prefer additive migration then backfill then read switch. Keep incomplete external providers disabled. Preserve existing clients and EXPORTED snapshots.
3. Check the staged numstat. Commit the working slice immediately. Stop expanding it once the acceptance test passes. Split over-budget changes before committing.
