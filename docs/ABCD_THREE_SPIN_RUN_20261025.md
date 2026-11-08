# C-primary three-spin search protocol

This is a new comparison protocol. Historical A/B/C/D checkpoints, rankings and
the running cluster D job are not migrated. The common entry point is
`python -m dm_discovery.multi_spin_search`; C is the default and the default
mode is offline mock. Real APIs require explicit flags and a private credential.

## What the four methods do

| Arm | Structure and polynomial degree | Continuous amplitude parameters | Feedback |
|---|---|---|---|
| A | Agent; original Bernoulli-support exploration control | One agent seed, then DE | Compact recent/best history |
| B | Agent with cardinality/support weights | Multiple agent seeds, then DE | Layered feedback and exact compact output decoding |
| **C (primary)** | Agent with cardinality/support weights | Explicit agent parameter batches, **no amplitude-parameter DE** | Same layered feedback as B; exact compact output decoding |
| D | Precommitted random support and degrees | Random seed/population, then DE | No provider, no fit history or learned weights enter its sampler |

All methods maximize the same profiled likelihood statistic q. Complexity and
reward are retained as diagnostics. Each method still profiles signal strength
and background nuisance parameters; “no DE” in C does not remove that necessary
inner likelihood optimization. These modes are orchestration options within
one evaluator, not four different physics models.

Default comparison: 100 proposals and 10,000 allocated point slots per arm.
C supplies 75 points and the coordinator supplies 25 broad points per proposal.
B supplies 18 seeds in a 25-point initial population with 7 broad draws, followed
by three DE generations. A/D use one seed in that population. All DE arms fill
an early-stopped allocation with independent broad points. Invalid proposals
and precommitted empty supports are logged; they do not become fictitious
evaluations. Count allocated, attempted, scored and failed points separately.

## Spins and allocation

Each proposal has one declared external spin sector. Different spins are
alternative hypotheses, not coherently interfering components of one amplitude.
The shared CPU pool can have up to eight workers. No permanent 2/3/3 CPU split
is used. Equal resources mean equal allocated parameter-point slots; actual CPU
cost can differ between spins. Summed per-point wall times are recorded as a
cost diagnostic; they are not a measurement of per-spin CPU utilization.

The first 72 proposals cycle scalar/fermion/vector: 24 per spin, with elastic,
endothermic and exothermic branches interleaved. Cardinality strata interleave
single and multiple structures. From proposal 73, B/C may return an optional
`allocation_update` with three positive bounded weights, a reason, and references
to scored points from at least two spins. It affects future exploitation only.
One of every four post-startup proposals is forced exploration, and these rotate
evenly over the three spins. Thus an extreme weight cannot remove a spin; the
long-run exploration share per spin is at least 1/12. A and D stay balanced.
Allocation weights are not posterior probabilities or evidence for a spin.

## Amplitude and F scope

The native covariant construction is

`M_N = (10^-8 GeV^-2) sum_alpha [c_alpha0^N + c_alpha1^N x] C_alpha`,

with `x=-t/(0.25 GeV)^2`, real independent p/n coefficients in [-4,4], and
per-entry derivative limits. Generic tensor ranks 4/16/36 are distinct from
redundant regular construction counts. Scalar and vector covariants carry the
existing mass/reference normalizations, giving [M]=0. The overall coupling is
profiled subject to the same hard unitarity cap as the old evaluator.

The full registered catalogs contain 7 scalar, 48 Dirac and 52 vector entries.
The vector list contains 16 regular constructions plus 36 Hermitian chart
directions. Scalar/vector envelopes extend to native d<=12 where needed;
Dirac regular contacts are d<=8. These are **not equally complete EFT truncations**.
They reuse the existing complex-scalar/vector and real-coefficient Dirac
elastic/transition sectors; they do not complete real-vector, Majorana, all
complex transition phases, arbitrary s dependence, poles or loops.

The finite per-entry branch inventory is a prerequisite for physical runs.
The primary sampler's available elementary sets are:

| Spin | Registered | Finite elastic matching passed | Finite endo passed | Finite exo passed |
|---|---:|---:|---:|---:|
| 0 | 7 | 6 | 6 | 6 |
| 1/2 | 48 | 45 | 39 | 39 |
| 1 | 52 | 32 | 24 | 24 |

These counts are witnesses at m=1000 GeV and delta=0,+/-100 keV, not a proof
throughout the mass box or a count of independent theories. Entries without a
passing witness remain in the registry and appear as capability gaps. They are
masked from the primary scoring sampler, not excluded by physics. Correlated
combinations involving masked entries may require a separate construction study.
Each admitted combination is rechecked at its actual parameters. Missing
Xe124/126 Phi responses, higher currents, failed matching, unresolved partial
waves and failed nuisance convergence remain distinct outcomes with null q.

Mass is log sampled on [1,100000] GeV. Elastic delta is zero. Endothermic delta
uses a fraction of the exact necessary halo/Xe threshold, capped at 1 MeV.
Exothermic delta uses an asinh coordinate down to -200 MeV. The outer box is not
a promise of validated scoring at every point: nuclear/response domains,
NR truncation, incoming-state population and unitarity are still enforced.

## Response version

The new default is `eft2024_moments`, constructed from pinned public NEST commit
541b6430dae6ea289cf110c99f174a9187f7fdee and its EFT2024 detector parameters.
All affected signal NR, ordinary ER, EC, MSSI, neutron and atmospheric-neutrino
templates are rebuilt together. Event counts and auxiliary measurements are
unchanged. `legacy_moments` is an explicit control. Input hashes and versioned
artifacts prevent mixing new kernels with old backgrounds or resuming an old run.

This remains a moment-based conditional recast. Public NEST does not supply
the full selected event-level response, exceptional ER/EC tail law, or all
selection/background covariance. The fixed anomalous-cell ER-band diagnostic
still fails the historical 0.5-sigma agreement criterion: about -8.27 versus the
paper's -6.7. Do not call this an official likelihood reproduction. Detector
updates do not fix all nuclear-response or background uncertainties.
The stored true-recoil grid reaches 700 keV; NR response above 330 keV is an
extrapolation of the public model, not a newly calibrated high-energy response.

## Commands

Run from `/Users/sunwenrong/Desktop/AI WIMP/dm_discovery` with `.venv/bin/python`.
This finite smoke command makes **zero real API calls**:

```sh
.venv/bin/python -m dm_discovery.multi_spin_search --arm C --mode mock \
  --rounds 6 --point-budget 48 --batch-size 8 --population 8 --generations 0 \
  --workers 8 --output benchmarks/three_spin_C_smoke_next
```

For the validated fixed-source physical interface, first run:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/three_spin_joint_inventory_20261025.py \
  --workers 4 --output benchmarks/three_spin_inventory_next
```

Then select `--mode physical --inventory benchmarks/three_spin_inventory_next`
for scripted offline proposals through the real evaluator, or an explicitly
authorized live provider with `--mode claude --allow-live --credential PATH`.
`--mode physical` is **not** real AI. Do not put keys in this repository or shell
command arguments. A new 100-proposal live campaign has not been launched by this
update. D rejects any provider and never consumes an API call.

Resume with the exact same arguments/output plus `--resume`. Source, response,
configuration, inventory or provider changes require a new run directory.
All results remain `approximate_recast` (mock: `synthetic_test`), with
`global_pvalue=null`. No old random-search calibration is borrowed by C.
