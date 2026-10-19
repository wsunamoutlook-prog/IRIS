# Eight-CPU execution trial for the existing live500 campaign

User authorization: try eight CPUs for the current mixed-spin campaign. This
does not authorize additional proposal calls beyond the existing cumulative
500-call contract. Preserve the existing results, memory and work journal.

## Scope fixed before implementation

- Keep amplitudes, F grammar, dataset, background, incoming populations, reward,
  DE population/generations/seeds and immediate DE updating unchanged.
- Parallelize the 21 energy nodes times two nucleon sectors in the existing
  finite coupled-channel unitarity audit. Each worker executes the existing
  point function, including forward/inverse channels, integration refinements,
  reconstruction and Hermiticity checks. Reduce in the original order.
- One coordinator owns the API, optimizer, checkpoint and work journal.
  Workers never propose candidates, profile data or modify the journal.
- Use eight processes with BLAS/OpenMP threads set to one. This is not eight
  simultaneous agents. Other serial work limits the total attainable speedup.

## Provenance and safe continuation

The scientific source/test fingerprint is part of the immutable live campaign
contract. Do not rewrite that contract or relabel historical caches. Implement
the optional execution adapter under `cluster/`, keeping the existing scientific
functions unchanged. Record a separate hash of all adapter, launcher, benchmark
and test files, the original scientific fingerprint, CPU allocation and an
equivalence certificate in a new runtime journal. This is an explicit runtime
extension, not a bypass of scientific contract validation. An unvalidated or
changed adapter must not launch paid work.

Pause the one-core job only at a completed round using STOP_AFTER_ROUND. Preserve
the marker and operational evidence before resuming the same output directory.
Do not interrupt an in-flight paid request or modify the other project's job.

## Acceptance criteria declared in advance

1. Same-process tests cover deterministic ordering, physical vs numerical vs
   unsupported failures, worker failure and restoration of the serial function.
2. Real subprocess tests compare complete serial/parallel audit reports for
   scalar, fermion and vector cards, including threshold/inelastic cases and a
   failed reconstruction. Require exact equality on the same host/environment;
   report any departure instead of loosening tolerances after seeing results.
3. On an allocated eight-CPU compute node, compare serial and parallel complete
   evaluator outputs for a saved live candidate (including background profiling,
   fitted coefficients, feedback and feasibility). Require exact equality.
   Repeat the warm evaluation to distinguish process startup from steady cost.
   These are implementation-equivalence checks, not new experimental validation.
4. Record gate and full-evaluator wall times, worker PIDs and allocated CPUs.
   Do not claim eightfold speedup merely because eight CPUs were allocated.
5. Run the repository's required full validator before the resumed scan, plus
   the execution-adapter tests. No API calls are made by benchmarks/tests.
6. Resume within the original 500-call budget only after checks pass. Confirm
   scheduler state, actual worker use, round progress and unchanged input hashes.

Inference remains approximate_recast; global_pvalue remains null. No broader
energy/channel unitarity certificate, new physics scope, or better optimum is
claimed from this execution-only change.
