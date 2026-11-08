#!/bin/bash
#SBATCH --job-name=aimplitude-context2
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@3600
set -euo pipefail
umask 077
root=${1:?project directory}
run=${2:?new continuation output}
parent=${3:?paused legacy output}
inventory=${4:?verified matching inventory}
checkpoint=${5:?paused screen100 checkpoint}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-contact-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
# The unchanged production source already passed the full cluster regression.
# run() checks that fingerprint and the independent matching certificate again.
# New tests exercise the changed budget/migration/coordinator only, with no API.
"$python" -m pytest -q benchmarks/test_contact_two_stage_20261023.py benchmarks/test_contact_context_recovery_20261024.py tests/test_contact_claude.py tests/test_contact_search.py
resume=()
if [[ -d "$run" ]]; then resume=(--resume); fi
worker_pid=''
trap 'if [[ -n "$worker_pid" ]]; then kill -USR1 "$worker_pid" 2>/dev/null || true; fi' USR1 TERM
"$python" benchmarks/contact_two_stage_recovery_20261024.py \
  --inventory "$inventory" --output "$run" --parent-run "$parent" --recover-from "$checkpoint" \
  --allow-live-api --credential-file /users/wsun47/.anthropic_env "${resume[@]}" &
worker_pid=$!
set +e
while true; do
  wait "$worker_pid"
  code=$?
  kill -0 "$worker_pid" 2>/dev/null || break
done
exit "$code"
