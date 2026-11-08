#!/bin/bash
#SBATCH --job-name=aimplitude-ABC
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
set -euo pipefail
umask 077
root=${1:?isolated project directory}
run=${2:?new run directory}
arm=${3:?A B or C}
[[ "$arm" == A || "$arm" == B || "$arm" == C ]]
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-abc-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE

# Full current-source suite passed locally before submission; repeat the new
# orchestration/process tests and independent physics controls on Linux.
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check "$root/deployment_manifest.json"
"$python" -m pytest -q tests/test_joint_search.py tests/test_joint_campaign.py \
  --junitxml="$root/logs/cluster_joint_tests.xml"
inventory="$root/benchmarks/abc100_cluster_matching"
"$python" benchmarks/contact_onshell_matching_20261023.py --output "$inventory"
"$python" benchmarks/joint_fixed_forward_20261024.py --output "$root/benchmarks/abc100_cluster_forward"

batch=8
if [[ "$arm" == C ]]; then batch=100; fi
"$python" -u -m dm_discovery.joint_search --arm "$arm" --mode claude \
  --rounds 100 --point-budget 10000 --api-budget 100 --workers 8 \
  --population 25 --generations 3 --batch-size "$batch" --complete-allocation \
  --seed 2026102402 --inventory "$inventory" --output "$run" \
  --credential /users/wsun47/.anthropic_env --allow-live
