#!/bin/bash
#SBATCH --job-name=aimplitude-D-random
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@900
set -euo pipefail
umask 077
root=${1:?isolated D project}
run=${2:?D output directory}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-D-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check "$root/deployment_manifest.json"
"$python" -m pytest -q benchmarks/test_abc_d_random_20261024.py \
  --junitxml="$root/logs/D_regression_${SLURM_JOB_ID}.xml"
"$python" benchmarks/abc100_platform_check_20261024.py \
  --reference "$root/benchmarks/abc100_platform_reference" \
  --failed-forward "$root/benchmarks/abc100_cluster_forward" \
  --output "$root/benchmarks/D_platform_verified_${SLURM_JOB_ID}"
resume=()
if [[ -f "$run/protocol.json" ]]; then resume=(--resume); fi
"$python" -u benchmarks/abc_d_random_20261024.py \
  --inventory "$root/benchmarks/abc100_cluster_matching" --output "$run" "${resume[@]}" &
child=$!
trap 'kill -USR1 "$child" 2>/dev/null || true' USR1 TERM INT
set +e
wait "$child"
status=$?
# A trap can interrupt wait while the child finishes its current candidate.
while kill -0 "$child" 2>/dev/null; do wait "$child"; status=$?; done
exit "$status"
