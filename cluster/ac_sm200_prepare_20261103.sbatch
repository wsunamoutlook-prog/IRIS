#!/bin/bash
#SBATCH --job-name=AImplitude-SM200-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=08:00:00
set -euo pipefail
umask 077
root=${1:?isolated project}
base=${2:?authorized campaign base}
parent=${3:-}
prior=${4:-}
kind=${5:-}
if [[ -n "$kind" && "$kind" != json_fence_20261105 && "$kind" != unitarity_skip_20261105 && "$kind" != numerical_skip_20261105 && "$kind" != proposal_skip_20261106 ]]; then exit 2; fi
if [[ -n "$kind" && ( -z "$parent" || -z "$prior" ) ]]; then exit 2; fi
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-sm200-check-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
checks="benchmarks/AC_SM200_checks/${SLURM_JOB_ID:?}"
mkdir -p benchmarks/AC_SM200_checks
if [[ "$kind" == proposal_skip_20261106 ]]; then
    "$python" -m cluster.ac_sm200_reuse_physics --root "$root" --prior "$(dirname "$parent")/project_numerical_skip1" --checks "$checks"
else
    "$python" -m dm_discovery validate --config configs/validation.yaml --workers 8
fi
"$python" -m pytest -q cluster/test_ac_sm200_20261103.py cluster/test_sm_sonnet_transport.py cluster/test_sm_prompt_json.py cluster/test_sm_prompt_constraints.py cluster/test_ac_sm200_validation_repair.py cluster/test_ac_sm200_fence_repair.py cluster/test_ac_sm200_unitarity_skip.py cluster/test_ac_sm200_numerical_skip.py cluster/test_ac_sm200_proposal_skip.py cluster/test_a_history_transport.py cluster/test_c_agent_transport.py cluster/test_ac_sonnet_20261028.py --junitxml=logs/ac_sm200_related.xml
if [[ "$kind" != proposal_skip_20261106 ]]; then
mkdir "$checks"
"$python" -m benchmarks.three_spin_joint_inventory_20261025 --output "$checks/matching" --workers 8
"$python" -m benchmarks.three_spin_pole_checks_20261027 --output "$checks/poles"
if [[ -n "$prior" ]]; then
    "$python" -m benchmarks.ac_cluster_fixed_20261028 --output "$checks/fixed_forward"
    "$python" -m cluster.ac_sm200_fixed_repair_check --root "$root" --checks "$checks" --prior "$prior"
else
    "$python" -m benchmarks.ac_cluster_fixed_20261028 --output "$checks/fixed_forward" --reference benchmarks/SM_processes_20261103/fixed_forward/summary.json
fi
"$python" -m benchmarks.sm_process_checks_20261103 --output "$checks/sm_profiles" --checks "$checks"
fi
"$python" -m cluster.prepare_ac_sm200_20261103 --root "$root" --base "$base" --checks "$checks"
if [[ -n "$parent" ]]; then
    if [[ "$kind" == proposal_skip_20261106 ]]; then
        "$python" -m cluster.ac_sm200_proposal_skip --root "$root" --base "$base" --parent "$parent"
    elif [[ "$kind" == numerical_skip_20261105 ]]; then
        "$python" -m cluster.ac_sm200_numerical_skip --root "$root" --base "$base" --parent "$parent"
    elif [[ "$kind" == unitarity_skip_20261105 ]]; then
        "$python" -m cluster.ac_sm200_unitarity_skip --root "$root" --base "$base" --parent "$parent"
    elif [[ "$kind" == json_fence_20261105 ]]; then
        "$python" -m cluster.ac_sm200_fence_repair --root "$root" --base "$base" --parent "$parent"
    elif [[ -n "$prior" ]]; then
        "$python" -m cluster.ac_sm200_validation_repair --root "$root" --base "$base" --parent "$parent" --prior "$prior"
    else
        "$python" -m cluster.ac_sm200_prompt_repair --root "$root" --base "$base" --parent "$parent"
    fi
fi
