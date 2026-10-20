# Optional F-family reflection and registration

The new configuration is
`configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json`.
It keeps 500 proposal/API slots, 500 maximum DE points per candidate, eight shared
workers, the quarter-exploration policy, and the frozen data/background. It adds
`family_reflection=every20` and at most 24 separately journaled family validations.
The prepared Slurm script points to it; it has not been deployed or submitted.
Existing configurations retain `family_reflection=off` by default. Changed source,
grammar or configuration requires a new campaign, not migration of paused work.

## Exact schedule

Round 21 sees results from rounds 1--20 and may return one optional reflection
with its ordinary proposal. Round 41 reviews 21--40, and so on through round 481.
These are proposal rounds, including rejected proposals, not DE parameter points.
There are 24 opportunities inside 500 calls. No extra call is made after round
500. Null or an explicit decline is legitimate; there is no quota of new families.
The final incomplete window is still available in saved history.

The context contains window outcome counts, coordinate boundary diagnostics,
ordinary fit/failure memory, available complete 2D residual/bin contributions,
prior extension decisions, and the current registry. A rationale must cite past
rounds and at least one round in the new twenty-round window. These citations
establish provenance, not that a scientific interpretation is correct.

The provider sees detailed metadata for the newest eight registered families,
formula annotations capped at 200 characters with explicit truncation flags, and
the complete list of registry IDs. All definitions and validation evidence stay
in immutable local memory. Score-selected older parents still carry their fitted
construction. This bounds registry growth without dropping 2D bin feedback or
forgetting older families in backend validation.

## What an executable proposal means

The agent returns `reflection_json`, a data-only `FamilyReflection` JSON string.
It specifies `decision`, `reason`, `evidence_rounds`, an explanatory `formula`,
`analytic_class`, and `construction_json` or explicit `required_support`.
The explanatory formula is an annotation; the construction is authoritative.

`construction_json` contains a `FamilyDefinition`:

- An ordinary native amplitude candidate in `template_json`. This still has the
  full amplitude sum, native spin tensors, finite F expression trees, and optional
  already registered on-shell exchange/loop constructions. It is not a Lagrangian.
- One to eight bounded **dimensionless** parameters. Linear or positive log10
  coordinates are allowed. Seeds and bounds have absolute value at most 1e6.
- Two to 32 bindings from native F coefficient leaves or dimensionless registered
  three-point vertex couplings to finite polynomials in
  those parameters. Operations are constants, parameter references, sums,
  products and nonnegative integer powers; degree <=4 and <=64 nodes per binding.
  Exact rational arithmetic removes algebraically cancelled parameter dependence.
- At least one effective parameter must affect more than one target coefficient;
  independently selectable coefficients are already ordinary native proposals.

For example, on any compatible native spin direction, the agent can construct

\[
 F_p(x)=1+a x,\qquad F_n(x)=r+r a x=rF_p(x),
 \qquad x=-t/\Lambda_{\rm ref}^{2}.
\]

Bind the proton slope to `a`, the neutron intercept to `r`, and the neutron slope
to `a*r`. DE optimizes `a,r` while retaining the identity at every trial. The same
mechanism can link different spin directions, imaginary transition coefficients
where native species rules allow them, and higher polynomial compositions within
the native truncation. Dimensional factors and the definition of x/y remain in
the native amplitude. For example, an existing scalar pole can share a parameter
between its declared dark, proton and neutron three-point vertices; its residue
remains factorized and its propagator is unchanged. Native mass/splitting or registered exchange parameters can
retain their existing DE coordinates; these bindings cannot alter their units.

A shape with a movable zero is another constructible example:
`F_p=g*(x-x0)`, `F_n=r*g*(x-x0)`. Its four native coefficient leaves are
`-g*x0`, `g`, `-r*g*x0`, `r*g`; the agent proposes the family and DE varies the
declared subset of `g,x0,r` without losing the shared zero. The ordinary native
dimension/species rules still apply, and a profiled overall normalization can
make an additional overall `g` redundant. This is an example of an available
construction, not a fitted new result or a required search menu.

This adds a **correlated-family search representation**, not new analytic
primitives. The resulting amplitudes were expressible in the underlying native
engine; the new mechanism lets the agent propose and preserve relations between
their free coefficients and reuse them. It does not newly implement arbitrary
logs, exponentials, denominators, loop integrals, UV theories, or a complete
contact module. A genuinely unimplemented analytic function can be proposed with
`analytic_class=new_primitive`; it remains `pending_support` until a deterministic
construction, stable evaluation, matching and relevant benchmarks exist.
No arbitrary function is approximated by a polynomial and silently called exact.

## Admission checks and scientific limits

Before registration, the backend checks the finite schema, declared analytic
class, existing native species/truncation constraints, units by construction,
coefficient correlations and duplicate-family signature. It compares the exact
Fraction compiler with a separate 80-digit recursive coefficient interpreter.
It compares complete spin matrices, not just spin-summed squares, at three
parameter probes and nine CM points for each of p/n: 54 matrix comparisons.
The preset relative tolerance is 2e-11; exact zero is not arbitrarily clipped.
Both matrix routes share the existing native spin/physics routines, so this is
compiler validation, not independent nuclear or detector validation.

The seed also runs actual existing free-nucleon matching, population and the
configured hard coupled-channel unitarity audit. Numerical ambiguity, unsupported
physics and a physical rejection are separately reported. Those finite checks
are not a proof that every parameter in the declared box passes every gate.
Every later DE point still undergoes native validity, kinematics, lifetime,
matching, nuclear/response eligibility, fitted-normalization unitarity and profile
checks. Registration by itself produces no experimental score. The same frozen
finite-energy unitarity domain remains in force, not an all-channel UV guarantee.

Each validation reserves its own `family_validation` ledger item before work.
Unknown interrupted work is not automatically retried. At most three parameter
probes, 54 matrix comparisons and one seed physics audit are used per admitted
validation attempt; this is separate from DE, likelihood and API counters.

## Later use and novelty

Registration enters immutable memory at the end of its round. It is available
only in subsequent contexts, via `family_candidates` with the registry ID,
parameter names/values, a subset to optimize and a rationale. First use belongs
in an assigned exploration slot: a registration at round 21 can normally first
enter at round 25, unless the existing allocation policy assigns an earlier extra
exploration slot. An exploitation slot must retain its selected parent's family.
The stored native
template and bounds are rechecked; a provider cannot authorize its own runtime,
edit the registered family, or add independent coordinates that break a binding.
Score-selected parents retain fitted correlated parameter values on later rounds.

The first actually evaluated use can satisfy an exploration slot as
`new_registered_family`. It is counted separately from a new native A/F support
and an unvisited mass/splitting cell. Proposed, declined, invalid, redundant,
pending, registered, evaluated and scored are separate quantities. Merely
registering a family does not pay the 25% quota. An unsupported evaluated point
is an attempted exploration, not successful physics or a discovery.

The family novelty signature conservatively uses native support and the incidence
and degree of shared parameters. Names, seeds, numeric coefficient changes and
interval changes do not create novelty. This intentionally undercounts some
different correlations and is not a quotient by all on-shell identities. Native
term indices and AST leaf positions are omitted from the incidence signature so
simple reorderings do not purchase a new-family slot. There is no claim of
counting physically independent theories.

The reward receives no novelty bonus. The complexity charge counts at least the
native coefficient targets released by a macro, preventing cheaper scores by
packaging many coefficients into one parameter. It remains the stated search
prior, not AIC/BIC or Bayesian model evidence. Adaptive-family search requires
its own statistical calibration; `global_pvalue` stays null.

## Local replay

```bash
.venv/bin/python benchmarks/f_family_reflection_20261019.py \
  --output logs/f_family_reflection_20261019/replay_next
```

This executes 65 scripted proposals with a mathematical objective, eight workers,
one DE generation, a real native seed registration check, and parallel/serial and
resume comparisons. It makes no API requests or experimental fits. The fixture
registers one composition, uses it later, preserves an unsupported log proposal,
and deliberately declines a third opportunity. These are scripted mechanics,
not evidence of a live agent's scientific reasoning or an improved LZ fit.

Artifacts: `family_reflections/round_N.json`, `work/family_validation/*.json`,
ordinary round/memory/checkpoint files, `summary.json/family_extensions`, and
`summary.json/search_allocation`. The registry is reconstructed from committed
memory, with content hashes checked against persisted source/config contracts.
