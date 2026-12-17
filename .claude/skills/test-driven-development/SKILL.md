---
name: test-driven-development
description: Test Prefly rules, money and workflows before implementing them.
---

# Prefly · test driven development

1. Use Superpowers TDD once if loaded. Add a failing example at the narrowest boundary. Confirm it fails for the intended reason, then implement and refactor while green.
2. Cover PASS, FAIL, UNKNOWN and NOT_APPLICABLE separately for rules. For money, include decimal precision, mismatched currencies, rounding and partial quantities.
3. Use two tenants for access checks and real local transactions for races. Pair each regression test with its fix, then run the owning track suite.
