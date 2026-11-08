# Local contact expansion: preserve the nine-structure subspace

## Authorized task

Prototype a systematic, finite amplitude-first contact space beyond the nine
registered Dirac tensors, and explicitly establish that it contains the current
nine structures with independent proton/neutron constant and linear-t terms.
Work on the existing bootstrap branch. Do not change experimental inputs,
backgrounds, nuclear matching, search rankings, or historical artifacts. No LLM
API, cluster submission, or new parameter search in this task.

## Construction and scope

- Two distinguishable massive Dirac dark states and a point spin-1/2 nucleon;
  include elastic and both transition directions. Do not impose P, C or CP.
- Generate Lorentz contractions of S, P=i gamma5, V, A, T on the two fermion
  lines, k=p1+p3, ell=p2+p4, q=p1-p3, metric and epsilon.
- Total derivative grade <=2 (nucleon-level d_op<=8). Include s and t dressing
  when the total grade permits. This is not a claim about SM-gauge-invariant EFT.
- Remove only exact tensor permutation/antisymmetry redundancies in the new
  catalog; never remove a term because its numerical norm is small at a sample.
- Record the embedding of every existing generator and every old nine-by-two
  coefficient coordinate. General on-shell/SCT quotient completeness remains a
  separate proof obligation; pointwise rank 16 does not prove local completeness.
- Keep Hermitian species coefficients and existing finite-domain coupled-channel
  tree/cut gates. No claim of full crossing or nonperturbative bootstrap.
- New structures do not enter experimental scoring until their nuclear matching
  is independently validated. Preserve the old adapter and its nine directions.

## Predeclared checks

1. Exact catalog inclusion of all 18 old tensor-by-t-power entries and coefficient
   mapping valid for arbitrary real old coefficients, with explicit units/signs.
2. Full spin matrices, including p/n interference combinations, at generic,
   unequal-mass, threshold/forward and low-velocity points. Independent Weyl
   reference: error <= 2e-13 + 2e-10 * reference norm for normalized amplitudes;
   generic-F reconstruction tolerance 2e-8.
3. Every raw generator maps algebraically to a retained tensor or an exact zero;
   independently check the mapping with Weyl matrices. All failures retained.
4. Numerical rank diagnostics at declared nondegenerate points, with normalized
   columns and relative singular-value threshold 1e-10. Report as diagnostics,
   not symbolic coverage or physical-parameter counting.
5. Explicit tensor-pseudotensor gamma-matrix reference, dimension rescaling,
   inverse-channel Hermiticity and Lorentz transport checks for new structures.
6. Expanded finite models pass the unchanged coupled tree and declared cut checks;
   deliberately excessive coupling and incorrect cut must be rejected. Numerical
   nonconvergence remains distinct from physical rejection.
7. Appropriate targeted regression tests, preserving older logs. Increment the
   evaluator namespace for new construction code; no reuse of old cache entries.

## Deliverables

Finite catalog and schema, machine-readable old-to-new embedding and raw-to-new
relations, independent benchmark, tests, and a report distinguishing implemented,
numerically verified, symbolically established, and still unsupported statements.
All benchmark results carry source hash, evaluator version, synthetic_test tier,
dataset_hash=null and no statistical discovery claim.
