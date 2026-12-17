---
name: frontend-ui-engineering
description: Build accessible responsive Next.js workflows for Prefly.
---

# Prefly · frontend ui engineering

1. Keep pages thin. Reuse apps/web/src/features, shadcn primitives, shared tokens, TanStack Query and the generated client. Keep query keys scoped to tenant and role.
2. Add AZ/EN strings, error recovery, empty and stale states. Preserve URL filters and scroll after returning. Use semantic tables, focus restoration and keyboard-accessible dialogs.
3. Verify at 320, 390, 768, 1024 and 1440 px. Keep numeric columns aligned and test long AZ labels at 200% zoom.
