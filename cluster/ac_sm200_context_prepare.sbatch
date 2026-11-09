#!/bin/bash
#SBATCH --job-name=AImplitude-context-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
set -euo pipefail
umask 077
root=${1:?project}
base=${2:?campaign}
prior=${3:?previous project}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-context-check-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
checks="benchmarks/AC_SM200_checks/${SLURM_JOB_ID:?}"
"$python" -m cluster.ac_sm200_reuse_physics --root "$root" --prior "$prior" --checks "$checks"
"$python" -m pytest -q -n 4 --dist worksteal cluster/test_ac_sm200_20261103.py cluster/test_sm_sonnet_transport.py cluster/test_sm_prompt_json.py cluster/test_sm_prompt_constraints.py cluster/test_ac_sm200_validation_repair.py cluster/test_ac_sm200_fence_repair.py cluster/test_ac_sm200_unitarity_skip.py cluster/test_ac_sm200_numerical_skip.py cluster/test_ac_sm200_proposal_skip.py cluster/test_ac_sm200_wrapper_continue.py cluster/test_a_history_transport.py cluster/test_c_agent_transport.py cluster/test_ac_sonnet_20261028.py cluster/test_context_presentation.py cluster/test_ac_sm200_context_repair.py --junitxml=logs/ac_sm200_related.xml
"$python" -m cluster.prepare_ac_sm200_20261103 --root "$root" --base "$base" --checks "$checks"
