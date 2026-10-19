# Running the finite-domain hard gate

The active unified evaluator is 0.21.1. The original scattering, detector and
background models are retained; the unitarity acceptance policy and feedback
contract have changed. Old runs cannot be resumed with this source. Their
artifacts remain historical evidence, not silently reclassified results.

The three-round campaign was completed and independently replayed under 0.21.0.
The 0.21.1 correction keeps distinct scalar/vector transition species in two
channel blocks even at equal masses, checks inverse angular reconstruction,
and prioritizes physical failure witnesses in bounded memory. All campaign
candidates have nonzero splitting. Finalists are re-evaluated in a fresh
`postfix_verification` directory; the original run is not resumed under changed
source or overwritten.

`UnifiedConfig.unitarity` owns the checked energy nodes and minimal channel
hypothesis. It is sent to the proposer, hashed in the run/physics contracts,
and cannot be changed through a candidate or a DE coordinate. The default is
10 keV--500 MeV above the heavier free-nucleon two-body threshold, 11 base nodes
plus 10 geometric midpoints. It is neither recoil energy nor an all-energy
certificate. Transition diagonal elastic blocks vanish at tree level by an
explicit run hypothesis. Additional channels require new physical input and
are not certified. See UNITARITY_HARD_GATE_GOALS_20261018.md.

The agent chooses active spin structures, F expressions, physical branch and
continuous coordinate bounds. DE optimizes those coordinates. The nuisance
profiler handles the fixed experimental likelihood and overall amplitude,
restricted to its unitarity-feasible normalization interval. A fixed-particle
prediction has no adjustable rescue factor.

Only status `scored` with a finite reward can win. `physical_rejection`,
`numerical_unresolved` and `unsupported_physics` are distinct and unscored.
The DE objective uses an internal 1e100 sentinel to reject infeasible points;
it is never a likelihood, physical exclusion strength or saved reward.
Structured `failure` witnesses, `outcome_counts`, `unitarity_summary` and
`normalization_cap` enter the next round's memory. Feedback does not train
provider weights. Every new proposal must pass the gate again.

Validate before a new run:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

The completed campaign uses assistant-authored JSON and the existing
`assistant_file` provider, not a paid model or an autonomous live-API experiment.
For a new assistant-guided run, use a fresh output directory:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery unified-agent \
  --config configs/unitarity_hard_s0_20261018.json \
  --output benchmarks/unitarity_hard_new_s0
```

It pauses with `contexts/round_1.json`. Supply a proposal matching its round and
memory hash, then resume with `--resume --proposal /absolute/path/proposal.json`.
Do not reuse a proposal from another run. Real API calls remain opt-in and require
the user's provider/model and finite budget authorization; none were made here.

For the delivered bounded three-spin run, this command reads the results:

```sh
.venv/bin/python benchmarks/unitarity_campaign_20261018.py --show
```

The primary 500 MeV gate and separately labeled 1 GeV continuation diagnostic
must not be conflated. A finite-node pass is not a full S-matrix proof, a
validation of high-q nucleon/nuclear physics, or an experimental discovery.
