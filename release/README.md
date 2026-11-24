# Astra continuation from C231

The `gpt-6.2-astra` stage inherits the C231 archive and checkpoint. The parent
closed at 231 proposals after using its 200,000 parameter attempts. The new
stage covers C232–C261 inclusive. Each valid dark-matter proposal evaluates
750 model-selected points and 250 exploration points. Thirty such proposals
can use at most 30,000 of the 100,000 additional attempts authorized for this
stage. The archived A baseline completed 200 proposals and 73,200 parameter
attempts. See the [authorization](../benchmarks/AC_SM200_Astra_20261123/authorization.json)
and the [dated observation](current_campaign.json).

The C241 update bounds the history presented to the model. It keeps q and
reward leaders separately for each background and paired null, and retains
the complete latest diagnostics. The deployed C241 request used 24 history
points and all 2,869 diagnostic bins. The immutable C231 journal, live SQLite
checkpoint and provider responses reside on OSCAR. Continuing that particular
run requires those records. The files below suffice for offline verification.

| Component | Source or receipt |
| --- | --- |
| C250 parent and memory migration | [C250 implementation](../cluster/ac_sm200_c250.py) · [parent preparation](../benchmarks/AC_SM200_C250_20261117/retrieved_proofs_20261117T205109Z/c250_known_history_20261117/preparation_passed.json) |
| Initial Astra stage | [provider adapter](../benchmarks/AC_SM200_Astra_20261123/astra_provider.py) · [warm start](../benchmarks/AC_SM200_Astra_20261123/warm_start.py) · [submission](../benchmarks/AC_SM200_Astra_20261123/run_submission.json) |
| C241 focused history | [selection logic](../benchmarks/AC_SM200_Astra_20261123/recovery_c241_v2/focused_history.py) · [deployment receipt](../benchmarks/AC_SM200_Astra_20261123/recovery_c241_v2/submission.json) |
| Frozen environment and data | [dependency lock](../requirements.lock) · [restoration receipt](../benchmarks/AC_SM200_Astra_20261123/runtime_c241_20261124/verified.json) · [frozen deployment manifest](../benchmarks/AC_SM200_context_budget_20261108/deployment_manifest.context_budget2.json) |

The one-time handoff receipt records a generated `activate.py` launcher.
The current dispatcher produces different bytes for that historical launcher.
Its five search payload files match the handoff and run receipts. The
[handoff receipt](../benchmarks/AC_SM200_Astra_20261123/handoff_submission.json)
preserves the original digest.

## Check a clean clone

From the repository root, materialize the Git LFS inputs once. The hash check
uses the Python standard library and reads only local files. Use Python 3.12
or later as specified in `pyproject.toml`.

```sh
git lfs pull
python3 release/verify_astra_setup.py
```

To repeat the 185 offline regression cases used by the C241 deployment,
use the project's test environment. The recorded OSCAR interpreter was Python
3.13.5. The tests use local fixtures and require no provider credentials.

```sh
stage=benchmarks/AC_SM200_Astra_20261123
PYTHONPATH="$stage/recovery_c241_v2:$stage/recovery_c241:$stage:.:src" \
  python -m pytest -q "$stage/recovery_c241_v2/test_focus.py" \
    "$stage/recovery_c241/test_recovery.py" "$stage/test_astra.py" \
    cluster/test_ac_sm200_c250.py cluster/test_ac_sm200_feedback_v2.py \
    cluster/test_recent_rounds_ledger.py cluster/test_sm_sonnet_transport.py \
    cluster/test_c_agent_transport.py
```

The [publication checks](validation.json) distinguish this checkout's offline
regressions from the earlier cluster tests and the 1,976 historical physics
checks. The scientific evaluator is `deterministic-evaluator-0.30.1` and the
inference tier is `approximate_recast`, with `global_pvalue=null`. The
[publication inventory](manifest.json) records materialized SHA-256 values.
The [November 9 release](https://github.com/wsunamoutlook-prog/dm_discovery/tree/1d396a8c38dcdbf285bab3ec73629b215939dc84/release)
preserves the A/C context-budget verification at its original revision.
