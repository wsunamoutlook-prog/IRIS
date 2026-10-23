# Indexed F16 search: implementation and limits

The new policy is `f16_uniform_adaptive`. It proposes generic indexed spin-1/2
directions, without choosing named interactions. Existing scalar/vector and
legacy search policies are preserved; this change does not rerun their fits.

## What is sampled

For N=p,n, in the existing normalized generic chart,

\[
\mathcal M_N=\sum_{a=1}^{16}F_a^N\mathcal A_a,\qquad
F_a^N=z_aG\sum_{r=0}^{d_a^N}c_{ar}^Nx^r,\quad
x=-t/(0.25\,\mathrm{GeV})^2,\quad G=10^{-8}\,\mathrm{GeV}^{-2}.
\]

During uniform slots, all sixteen z_a are independently Bernoulli(1/2).
The same z_a controls the proton/neutron pair; their polynomial degrees and
coefficients are independent. Degrees are uniform on 0..8 and coefficients
uniform on [-4,4]. The config can change the finite degree/coefficient limits.
No support-size cap, historical candidate, or PS/PP/etc. menu enters this draw.
DE optimizes every coefficient of every active function. A degree here is the
polynomial degree in x, not the mass dimension of a local operator.

This gives equal probability to all 65,536 masks, **not** equal probability to
each support size. The active count is Binomial(16,1/2), mean eight. Only
697/65,536 (~1.064%) of masks have at most three active directions. At the
default degree range the expected number of free F coefficients is 80, before
mass and splitting. Existing 500-point DE budgets remain finite screenings,
not convergence/optimality certificates in this larger space. Equal coordinate
priors also do not mean equal physical cross-section priors: tensor norms,
velocity orders and coordinate-dependent complexity costs differ.

The all-zero draw is retained as a null proposal, with no discovery reward and
no DE or signal-physics calls. Other failed draws remain in history. There is
no hidden resampling until a desired or computable structure appears.

Mass seeds are log-uniform on 1..100000 GeV; the elastic/endo/exo branches have
equal seed probabilities. Existing transformed splitting intervals and
conditional incoming population are used. This is not a Higgsino abundance
calculation. All original kinematic, matching, normalization and coupled-channel
unitarity gates still apply to fitted candidates.

## Learning and exploration

The first 32 attempts use the uniform distribution. Afterwards the first slot
of each group of four returns to the complete uniform prior; missing scored
feedback causes additional uniform slots. Uniform draws are allowed to repeat:
conditioning on novelty would change their distribution.

For n feasible scored candidates from this run, the adaptation strength is
alpha=n/(n+32). Reward weights are proportional to exp[(R-Rmax)/2]. Activation
and polynomial-degree frequencies use these weights, mixed with the original
prior by alpha. Adaptive coefficient seeds can inherit fitted polynomial shapes
with bounded noise. All coefficients remain free under DE. These are search
heuristics, not posterior probabilities or causal evidence for individual A_a.

Only `status=scored` with finite reward and the current policy audit enters
this learning state. Numerical failures, unsupported physics and physical
rejections have separate records, not invented finite exclusion scores. The
state is rebuilt from full current-run history before provider-view compaction.
Checkpoint/resume preserves the draw and budget exactly.

The coordinator implements this empirical adaptation. A compact
`use_policy_candidate=true` response materializes its recorded draw locally;
the provider cannot substitute a favorite structure or freeze coefficients.
The current LLM interface accepts/interprets the draw; **the LLM is not itself
choosing the mask/functions in this policy, and its prose does not train the
sampling distribution**. This implementation is statistical reward adaptation,
not LLM fine-tuning or proof of live-agent reasoning quality. The saved config
uses mock with zero API budget. No paid run was made.

## Physics scope that has NOT been completed by this policy change

The polynomial sampler is a finite real t-dependent coordinate subspace. It
does not prove completeness of the finite local-contact module. In particular,
normal local amplitudes can need correlated rational coordinates in this chart;
generic rank sixteen alone does not put them into this polynomial subspace.
No new arbitrary rational denominators, physical poles or loop cuts are
invented. Existing registered pole/loop and family-extension paths remain
available in the legacy grammar/policy; they are not automatically mixed into
this independent-polynomial mode. General s dependence, complex transition
functions and all missing nuclear currents are not completed here.

Some draws can consequently be generated and evaluated as spin amplitudes but
cannot receive a nuclear/likelihood score. They stay unsupported, and remain
eligible in future uniform draws. This is a coverage limitation, not exclusion
of those theories. The data and background hashes are unchanged in
`logs/f16_policy_20261022/frozen_input_contract.json`; physical inference remains
`approximate_recast`, with `global_pvalue=null`.

## Verification

Targeted proposal/graph/API/parallel regression: **89 passed**. This includes
eleven new tests: distribution and independence checks; all sixteen active with
545 DE coordinates at degree 16; numerical polynomial-to-spin-matrix checks;
reward adaptation and direction-permutation symmetry; failed-status separation;
tamper/frozen-coordinate rejection; exact resume; null draws; continued search
after invalid output; eight-worker equivalence; and the compact API response via
an offline transport. Fixture scores are synthetic and are not LZ results.

Full repository validation: **1322 passed, zero failed/skipped**, in 921.29 s.
The source hash is
`65b756b391efcdaf6e658a085231ce8480525ce6c3b0d5d366504fe2faac55d2`.
No new candidate ranking or experimental fit is implied by these checks.

The bounded sampler diagnostic generated 20,000 masks: direction activation
frequencies were 0.4970..0.5082 and mean support was 8.01985. Forty actual
amplitude cards were materialized, covering all sixteen directions, with
27..133 DE parameters. They were not fitted to LZ. Empty-history slots after
warmup correctly fell back to uniform sampling.

The 48 fixed single-direction probes at m=1000 GeV and delta=0,+/-350 keV gave
45 passed leading free-nucleon checks and three unsupported results. In each
branch, A_1..A_15 passed those checks, while **A_16 requires the missing
higher-velocity nuclear currents** (the compiler identifies U_vv/U_vcross or
v^2 terms). This is not a full nuclear or unitarity validation and does not
certify arbitrary mixtures, parameters, or higher-degree functions.

An active A_16 currently prevents this compiler from scoring the proposed
signal. Its prior remains 1/2 in uniform slots, so roughly half of those draws
will expose this existing gap. Do not remove A_16 to inflate a success rate.
Reward adaptation is conditional on the evaluable subset and can therefore
favor computable coordinates; this selection effect is not evidence against
unsupported physics. Retaining uniform slots does not repair the missing
response. Closing this gap is necessary before calling a long full-16 LZ
campaign a broadly scored search.

- Goals: `docs/F16_UNIFORM_ADAPTIVE_GOALS_20261022.md`
- Implementation: `src/dm_discovery/f16_policy.py`
- Config: `configs/f16_uniform_adaptive_mock_20261022.json`
- Targeted test evidence: `logs/f16_policy_20261022/targeted.xml`
- Full validation: `logs/f16_policy_20261022/validation_summary.json`
- Bounded probe: `benchmarks/f16_policy_checks_20261022/summary.json`

Reproduce the bounded diagnostic (no API or data fitting), after full validation:

```sh
.venv/bin/python benchmarks/f16_policy_checks_20261022.py --output benchmarks/f16_policy_checks_next
```

The config contains 40 mock proposal slots, 500 DE points per non-null candidate,
and eight workers. It was prepared, not launched as an experimental campaign.
