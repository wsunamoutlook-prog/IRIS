#!/bin/bash
set -euo pipefail
umask 077
stage=${1:?extension directory}
role=${2:?stage role}
case "$role" in
    verify|prepare)
        unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
        ;;
    live) ;;
    *) exit 64 ;;
esac
python3 -I "$stage/control461.py" check "$role"
top=/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103
root="$top/project_context_budget2"
parent="$top/context_budget_campaign_Astra_C311_20261126/maintenance/continuation"
astra="$top/context_budget_campaign_Astra_20261123/maintenance"
cd "$root"
module load python/3.13.5-dz6t
python="$astra/runtime_c241_20261124/venv/bin/python"
export PYTHONPATH="$stage:$parent:$astra/recovery_c241_v2:$astra/recovery_c241:$astra/run:$root:$root/src:$root/.validation-packages"
export PYTHONDONTWRITEBYTECODE=1 LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false MPLBACKEND=Agg
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-astra-${SLURM_JOB_ID:?}"
test "$SLURM_CPUS_PER_TASK" -eq 8
"$python" "$stage/control461.py" runtime
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
case "$role" in
    verify)
        "$python" -m pytest -q --rootdir="$top" --tb=short -o cache_dir="$stage/pytest-cache" --junitxml="$stage/tests.xml" \
            "$stage/test_extension.py" "$stage/test_receipts.py" "$parent/test_phase.py" "$astra/recovery_c241_v2/test_focus.py" \
            "$astra/recovery_c241/test_recovery.py" "$astra/run/test_astra.py" cluster/test_ac_sm200_c250.py \
            cluster/test_ac_sm200_feedback_v2.py cluster/test_recent_rounds_ledger.py \
            cluster/test_sm_sonnet_transport.py cluster/test_c_agent_transport.py
        exec "$python" "$stage/control461.py" tested
        ;;
    prepare)
        "$python" -u "$stage/extension.py" prepare
        exec python3 -I "$stage/control461.py" activate
        ;;
    live)
        exec "$python" -u "$stage/extension.py" live
        ;;
esac
