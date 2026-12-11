# DM Discovery — amplitude-first scattering

DM Discovery searches dark matter–nucleon scattering amplitudes and fits their recoil spectra to LZ data using an approximate likelihood.

[Browse all 346,500 dark matter parameter points, model cards, and top-ten rankings](docs/releases/sm200-c313/README.md)

## Repository guide

| To find | Start here |
| --- | --- |
| Interpretation of the published point tables | [SM200 results summary](docs/releases/sm200-results-C313.md) |
| Analysis code and reproduction instructions | [Python package](src/dm_discovery/) · [Run configurations](configs/) · [Offline release checks](release/README.md) |
| Earlier searches and delivery records | [Campaign history](docs/README_HISTORY_THROUGH_20261107.md) · [LZ and nuclear-response delivery manifests](docs/archive/delivery-manifests/) |

Resolve relative paths in archived manifests from the repository root.

## Search campaign

The release includes the configurations for two stages of the `gpt-6.2-astra` continuation on OSCAR, covering C262 through C461. Arm A completed its baseline run after 200 rounds. Arm C exhausted its initial budget of 200,000 parameter attempts at C231. Astra continued from C232, bringing the cumulative count to 221,003 attempts by C261. The next 200 rounds were allocated in two stages, C262–C311 (50 rounds) and C312–C461 (150 rounds). Each valid dark matter proposal uses 750 model-proposed points and 250 points for broad exploration. Together the two stages allow up to 200,000 additional parameter attempts, for a cumulative limit of 421,003.

Starting at C241, the model receives the highest-scoring points by both `q` and `reward` for each combination of background and matched null hypothesis, along with selected points from earlier rounds. The actual C241 input contained 24 historical points and all 2,869 diagnostic bins. The cluster retains the original per-round records and SQLite checkpoints. Physics evaluations use `deterministic-evaluator-0.30.1`. The [release notes](release/README.md) give offline verification commands for a clean checkout, deployment records, and timestamped run logs.

## Historical cluster snapshot — November 9, 2026

**At 00:25:23 CST on November 9, both arms had resumed from their migrated checkpoints.** All 367 regression checks passed locally and on the cluster. The inputs to A94 and C47 matched those reconstructed from the original checkpoints exactly, and the scientific data matched the preflight check. C47 retained all 2,869 diagnostic bins in an input of 286,095 bytes, within the 300,000-byte limit. Its proposal contained invalid fields, so the run charged the round to the budget and skipped it. C48 then received a valid response. At the time of the snapshot, A94 had evaluated 183 of 400 points and C48 had evaluated 76 of 1,000.

The score history shown to the model had an explicit size limit and used a reversible encoding for repeated content. The run retained the original history, the full record of class coverage, the structures already tested, and the physical constraints. The 200-call limit and all previously charged usage carried over. Validation job `8654020` and migration job `8654292` completed successfully. The search job IDs at that time were `8654293` (A) and `8654294` (C).

The table counts completed rounds only. The [context repair report](docs/AC_SM200_CONTEXT_BUDGET_REPORT_20261108.md), [restart verification](benchmarks/AC_SM200_context_budget_20261108/live_context_repair_verified_20261109T062243Z.json), and [snapshot record](benchmarks/AC_SM200_context_budget_20261108/context_budget_v2_status_20261109T062538Z.json) document the migration and the two rounds then in progress.

| Search arm | Completed rounds | Parameter attempts in completed rounds | Best round | Best q |
|---|---:|---:|---:|---:|
| A — agent-proposed structures, 400-point differential evolution | 93 | 34,000 | 75 | 10.388241173843653 |
| C — 750 model-proposed points and 250 broad exploration points | 47 | 40,000 | 42 | 9.118293228415041 |

At the original A93 and C46 checkpoints, the best points were A75 and C42. A75 described exothermic Dirac dark matter with a mass of 595 GeV and a splitting of −172.02006177882527 keV. C42 described endothermic spin-1 dark matter with a mass of 360 GeV and a splitting of +313.40464511250144 keV. Both used `dm_plus_background / reference`. The [checkpoint records](benchmarks/AC_SM200_20261103/closed_best_A75_C42_20261108T052832Z.json) contain the full candidates, score breakdowns, and provenance. The [cluster status log](docs/AC_SM200_CLUSTER_STATUS_20261103.md) tracks the campaign over time. Here `q` measures the improvement in fit relative to the matched null hypothesis under the specified likelihood. A global significance or discovery claim requires further calibration.

## Search scope and run policy

- The search covers a finite set of contact interactions, scalar exchanges in the t-channel, and coherent combinations of the two for dark matter of spin 0, 1/2, or 1.
- The 54 classes organize the structures that the search considers. Each class can contain many amplitudes, and the classification covers only the specified search space.
- After initial coverage, at least 25% of proposals are reserved for structural exploration. Arm A uses 400 differential-evolution points per dark matter structure. Arm C uses 750 distinct points specified by the model and 250 points selected by the program for broad exploration.
- Numerically unresolved points are recorded without scores. These points and invalid proposals for which a response was received count against the budget and are skipped. An unrecognized infrastructure failure stops the run. Earlier results and budget charges are retained.
- The inference tier for these data is `approximate_recast`, with `global_pvalue=null`. Reproducing the full official two-dimensional likelihood and establishing a general ultraviolet completion remain open.

See the [physics documentation](docs/PHYSICS.md) for the physical scope. The [SM200 campaign specification](docs/AC_SM200_CLUSTER_GOAL_20261103.md) and [proposal handling report](docs/AC_SM200_PROPOSAL_SKIP_REPORT_20261106.md) describe the run protocol and document its repairs. The [historical README](docs/README_HISTORY_THROUGH_20261107.md) covers earlier entry points, results, and development records. Its status reports and test counts apply to the dates given there.

## Installation and validation

The project requires Git LFS, Python 3.12 for the main environment, and Python 3.10 for the separate WimPyDD environment. Run the following commands from the repository root. The Git LFS step downloads the large public data archives and EFT2024 response arrays needed for validation.

```bash
git lfs install --local
git lfs pull
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock -r requirements-validation.lock
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
python3.10 -m venv .venv-wimpydd
.venv-wimpydd/bin/python -m pip install -r requirements-wimpydd.lock
.venv/bin/python -m dm_discovery doctor
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

The run protocol passed 367 regression checks locally and on the cluster, and the C47/C48 restart was verified during the live run. The full set of 1,976 physics checks ran on the cluster on November 5, 2026. Later deployments reused those results after verifying the source, inputs, and environment. For verification on a new checkout, use the commands above and consult the [release checks](release/README.md).

| Component | SHA-256 |
|---|---|
| Physics source | `d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3` |
| Dataset | `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e` |

Credentials, virtual environments, caches, and runtime databases are excluded from version control. Third-party data and software retain their original licenses.
