# Use the allocated CPUs for validation

The current 8-CPU validation job launches ordinary serial pytest. Its process
uses approximately one CPU; the production parameter evaluator already has an
8-process pool. Change validation scheduling, not physics, test tolerances,
search policy, data, background, unitarity or paid-call/parameter budgets.

Use pinned pytest-xdist to distribute independent tests over the explicitly
allocated CPU count. Run test files that themselves create worker pools in a
separate serial pytest phase, with their internal pools retaining the allocation.
Keep BLAS/OpenMP at one thread per worker. Do not use node-wide auto CPU detection
on a shared cluster. Reject a requested worker count above the allocation.

Stream test output and record selected/completed node IDs, worker use and phase
durations. Merge both phases without skipping or duplicating tests. Worker
crashes, incomplete coverage and source changes invalidate the result. Preserve
timestamped reports and publish a passed summary only after all phases succeed.

Test serial/parallel equivalence and failure handling locally before replacing
the queued cluster validation. Preserve the interrupted old validation report
and old campaign checkpoints. Requeue dependent C search under its original
caps, 8 CPUs and 72-hour limit after the new validation succeeds. Observe actual
worker CPU activity; do not promise an eightfold speedup or continuous full
utilization during serial setup, final remaining tests or API latency.
