#!/bin/bash
#SBATCH --job-name=aimplitude-random500
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@7200
set -euo pipefail
umask 077
root=${1:?isolated project directory}
run=${2:?cold random output}
inventory=${3:?verified matching inventory}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-random-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
# Full validation ran for the frozen production fingerprint before deployment;
# the driver verifies that evidence. New coordinator regression runs here too.
"$python" -m pytest -q benchmarks/test_contact_random500_20261024.py
resume=()
if [[ -d "$run" ]]; then resume=(--resume); fi
worker_pid=''
trap 'if [[ -n "$worker_pid" ]]; then kill -USR1 "$worker_pid" 2>/dev/null || true; fi' USR1 TERM
"$python" benchmarks/contact_random500_20261024.py --inventory "$inventory" --output "$run" "${resume[@]}" &
worker_pid=$!
set +e
while true; do
  wait "$worker_pid"
  code=$?
  kill -0 "$worker_pid" 2>/dev/null || break
done
exit "$code"
