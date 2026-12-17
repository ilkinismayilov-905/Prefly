---
name: performance-optimization
description: Measure and reduce Prefly queue, API and UI latency.
---

# Prefly · performance optimization

1. Establish a reproducible synthetic baseline with input size, timing, query count, failure rate and peak memory. Compare the same workload before and after.
2. Inspect N+1 queries, stable ordering, indexes, queue contention, repeated PDF renders and duplicate requests. Change one measured bottleneck at a time.
3. Retest correctness under tenant filtering, parallel updates and retries. Report actual p95 and sample size when measured. Do not invent benchmark values.
