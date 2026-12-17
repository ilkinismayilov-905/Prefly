---
name: playwright-cli
description: Exercise Prefly with the repo-pinned Playwright runner.
---

# Prefly · playwright cli

1. Use pnpm --filter web exec playwright --version and the existing apps/web/e2e suite. Run pnpm --filter web e2e with a targeted spec, then the affected suite. Avoid global CLI dependencies.
2. Use accessible locators, fresh contexts for each demo role and condition-based waits. Check denial as well as visible actions. Test both themes, both locales and tablet breakpoints.
3. Run pnpm --filter web e2e:stack only against isolated seeded services. Keep synthetic failure traces local. Verify actual rendered outcomes and report untested paths.
