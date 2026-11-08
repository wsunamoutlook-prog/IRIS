# A/B/C: joint structure and coefficient search

This is the operating specification for `dm_discovery.joint_search`. The goal
document was written first in `JOINT_STRUCTURE_COEFFICIENT_SEARCH_GOALS_20261024.md`.
The old contact scripts and `random.md` remain usable. No running cluster job is
converted to this protocol by editing local code.

## What is shared, and what is compared

| Arm | Agent proposes | Parameter evaluator | Feedback |
|---|---|---|---|
| A | Legacy contact support/degree and one numerical seed | Original DE | Legacy summaries and best/latest cards |
| B | Joint support/degree and several complete numerical seeds | DE initialized with those seeds and broad random points | Full point archive, selective success/failure retrieval, measured relationship feedback |
| C | Same joint proposal schema as B | Exact agent-proposed points plus broad random points; no DE | Same memory and relationship mechanism as B |

A also uses the expanded contact catalog. Here A/B/C compare search procedures;
they do not rename the earlier old-nine-versus-expanded theory-space comparison.

The physical signal normalization and background nuisance parameters are still
profiled in **all** arms. In C, “no DE” concerns mass, splitting and the relative
amplitude coefficients. It does not mean the likelihood has no numerical
optimization. Nor does it measure an absolute microscopic coupling independently
of signal normalization and incident abundance.

All three arms use `ContactNuclearEvaluator` and `consistent_gcn_contacts`.
Experimental inputs, unitarity policy, response policy and reward are identical.
Different old nuclear-response versions cannot be pooled into this comparison.
A versus B changes both the proposal prior and memory: it is a package comparison.
B versus C shares policy and feedback, but adaptive histories diverge, and equal
physical-point budgets generally require different numbers of provider calls.
Consequently an equal-point run may put B and C in different warmup phases.
That compares the complete search procedures, not an isolated causal effect of
the optimizer. Report phase/coverage along the curve; a separate fixed-support,
matched-proposal-count ablation is needed to isolate that narrower question.

## Actual theory and numerical scope

The first integration is the expanded spin-1/2 Dirac **contact** adapter:

\[
\mathcal M_N=10^{-8}\,\mathrm{GeV}^{-2}\sum_{\alpha\in S}
\left(c_{\alpha0}^N+c_{\alpha1}^N\frac{-t}{(0.25\,\mathrm{GeV})^2}\right)
\mathcal C_\alpha,\qquad N=p,n.
\]

The current regular catalog has 48 redundant construction coordinates, with
45 eligible in the elastic pilot and 39 in each transition pilot. These are not
48 independent on-shell amplitudes. The certificate is a finite matching test,
not a certificate for every parameter point; actual points still pass the
adapter, matching, population, unitarity and detector/likelihood checks.

- Explicit momentum grade plus twice the dressing degree is at most two.
  Only zero-momentum tensors may have the linear-t coefficient; other tensors
  use degree zero. This is the existing nucleon-level d<=8 contact pilot.
- Each allowed real coefficient independently lies in [-4,4], including signs
  and zero. A selected zero direction counts in proposed support K but not in
  the actual active-term count. Coordinate redundancy remains explicit.
- Mass is 1..100000 GeV and uses log10 coordinates for broad sampling/DE.
- Elastic delta=0. Endothermic fraction f is in (0,1], multiplying the exact
  frozen-halo xenon ceiling, capped at 1000 keV. Exothermic delta is
  `-sinh(f*asinh(200000))` keV, down to -200 MeV. The outgoing mass and all
  physical gates are evaluated at every point; a large allowed box is not a
  blanket validity certificate.
- The same SHM halo and conditional incident fraction remain fixed.
- O3/O12 use the new nuclear response. Missing open Xe124/126 Phi responses
  remain unscored capability gaps. O15, general intrinsic-velocity responses,
  other spins, poles and loops are not newly integrated into this runner.

## One shared graph

```mermaid
flowchart LR
    P[Coverage policy and retrieved memory] --> A[Agent: structure, coefficient batch, hypotheses]
    A --> V[Strict schema and amplitude construction]
    V --> E{Parameter engine}
    E -->|A or B| D[DE]
    E -->|C| C[Evaluate proposed points]
    D --> F[Same physical gates and profiled likelihood]
    C --> F
    F --> M[Point archive, bin feedback, relationship evidence]
    M --> P
```

Every call, proposed point, DE point, physical calculation and profile has a
separate durable record. A typed invalid/unscored point does not stop the next
proposal. An unknown provider/worker outcome stops dispatch so it cannot be
silently retried and billed or counted twice. Resume checks source/config/input
hashes and reads completed work before dispatching anything new.

## Coverage and weights

For B/C, branch scheduling cycles elastic/endo/exo. Each branch first covers all
eligible **single-coordinate** supports once, without using historical winners.
It then visits K=1..M with uniformly sampled supports. Afterward, every fourth
proposal within that branch is forced exploration; exploratory K cycles evenly
and supports are sampled uniformly. Remaining proposals can explicitly choose a
support, draw from learned K/coordinate weights, or revisit a recorded support.
Weights lie in [1e-6,1e6] and cannot override the forced draw. K counts construction support, not the
rank of an independent physical basis or a known number of free observables.

This is deliberate warmup, not immediate exploitation. With 45/39/39 eligible
coordinates there are 123 single-support batches and 123 balanced-K batches
across branches; the exact transition rounds differ because the branches have
different sizes. A 20-round production pilot is **not** a test of mature learned
weights. Mock checks use only three fixture coordinates to exercise every graph
phase quickly, and are labeled accordingly.

Each B/C batch additionally reserves at least 25% broad parameter exploration.
Default C has 8 points: 6 agent points plus 2 broad points. Default B has 25 DE
initial points: the same 6 agent seeds plus 19 broad points, followed by DE.
The quota applies to structural proposals and to the initial/direct point set;
it is not a claim that 25% of all later DE offspring are uniform draws.

## What “learning relations” means

The agent receives complete selected parameters for retrieved points, their raw
q and unchanged regularized reward, status/failure class, and fit summaries.
Retrieval includes good points, poor points, recent points and diverse failures.
All omitted points remain in hash-checked `points/*.json`; omission counts are
visible. The latest scored fit additionally supplies the full per-bin likelihood
contributions and two-dimensional residuals through the existing feedback view.
This is not all previous bin maps pasted into every request.

Before a measurement, the agent can record a hypothesis such as “for this
support, reversing this coefficient increases q”, referring to `batch:a0` and
`batch:a1` or a saved `history:r0001_p0000`. The deterministic reviewer records
the actual differences, changed coordinates, whether it was a single-coordinate
comparison, and supporting evidence hashes. Results are `supported_ordering`,
`contradicted_ordering`, or `inconclusive` (absolute q/reward tolerance 1e-5).
Multivariate changes are explicitly marked; no causal attribution follows.

Missing responses and numerical failures cannot support a physical preference
against that family. Unknown references, equal points and unresolved score
differences do not establish a relationship. This is evidence-backed in-context
adaptation, not updating model weights or proving general physical laws.
Correctness of the plumbing does not guarantee good real-agent reasoning.

## Running local checks

From the repository root, this is offline and uses a mathematical mock:

```sh
.venv/bin/python -m dm_discovery.joint_search --arm C \
  --output benchmarks/my_joint_C_mock --rounds 20 --point-budget 160
```

For an equal-point mock A/B/C check with saved pause/resume/replay evidence:

```sh
.venv/bin/python benchmarks/joint_workflow_checks_20261024.py \
  --output benchmarks/my_joint_mock_comparison
```

Each seed uses A=20 proposals x16 points, B=20x16, C=40x8. The mock heuristic
reads prior parameter points; it is not a real LLM and its scores are not LZ q.

Use `--pause-after-round` to pause at a completed round and add `--resume` with
the **same** arguments/output to continue. Do not change budgets, seeds, source
or inputs in place. Use a new output directory for a new protocol. The summary
reports why execution ended: requested rounds, point budget, proposal budget,
checkpoint pause, or provider/infrastructure failure.

The default is always `--mode mock`. `--mode physical` uses mock proposals with
the real experimental evaluator, and requires a passed current-source full
validation plus `--inventory` pointing at a passed current-source matching
certificate. `--mode claude` additionally requires `--allow-live`, an explicitly
authorized `--credential` path (0600, single ANTHROPIC_API_KEY export), and a
finite `--api-budget`. The existing exact-model Claude transport is reused;
there is no shell/code/tool execution by the provider. No credentials are sent
to worker processes.

The new B/C config permits at most 500 rounds/proposal reservations, with default
20; this is a software ceiling, **not authorization for 500 paid calls**. A keeps
the old 20-round protocol. A later real campaign needs its own approved budget.
The reused Claude transport has a 16384-output-token ceiling. High-K, large
batches may exceed it: use a small batch (e.g. 4) for an initial high-K pilot.
Truncated responses are rejected, not partially scored; high-K live transport
has not been demonstrated by mock tests. Maximum API calls and maximum physical
points are separate caps; runtime counters distinguish them.

`--workers 2` or `--workers 8` parallelizes point calculations; it does not create
multiple agents or permit simultaneous state/memory writers. CPU allocation is
checked. Coordinator CPU time is not reported as total worker CPU cost.

## What this implementation cannot establish

It has not established that C beats B, that memory improves real-agent search,
that physical coefficients are identifiable, or that an anomalous LZ bin is DM.
Those require fixed-input, repeated-seed, equal-point-budget runs, API/CPU costs
reported separately, and comparisons to the preserved nonadaptive random+DE
baseline. Current experimental results remain approximate recasts; global
significance is uncalibrated and `global_pvalue=null`.
