#!/bin/bash
#SBATCH --job-name=aimplitude-de8
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@1800

set -euo pipefail
umask 077
root=${1:?project path required}
output=${2:?new parallel campaign output path required}
rounds=${3:-3}
continue_jobs=${4:-0}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
config="$root/configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json"
cd "$root"
logdir="$(dirname "$output")/scheduler_logs"
mkdir -p "$logdir"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-de8-${SLURM_JOB_ID:?}"

# Reuse passed startup evidence only for the exact scientific/runtime identity.
# This helper never updates campaign checkpoints, results or work reservations.
# A cache miss runs the full regression/suite/parallel benchmark before any API.
"$python" cluster/startup_validation.py --root "$root" --output "$output" \
  --config "$config" --job-id "$SLURM_JOB_ID"

if [[ -n ${DM_OPENAI_ENV_FILE:-} ]]; then
  "$python" - "$DM_OPENAI_ENV_FILE" <<'PY'
import os, stat, sys
from pathlib import Path
s=Path(sys.argv[1]).stat()
if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode & 0o077:
    raise SystemExit('Credential file must be user-owned and private (chmod 600).')
PY
  # A selected file must supply the key itself; never silently retain an
  # inherited credential from an earlier allocation after a key rotation.
  unset OPENAI_API_KEY
  set -a
  source "$DM_OPENAI_ENV_FILE"
  set +a
fi
if [[ -z ${OPENAI_API_KEY:-} ]]; then
  echo 'OPENAI_API_KEY absent; no paid request was sent.' >&2
  exit 2
fi
"$python" -m dm_discovery unified-preflight --config "$config" > "$logdir/de8_preflight_${SLURM_JOB_ID}.json"

# The standard campaign driver now selects whole-point parallelism from config.
# Do not use cluster.parallel_campaign (the historical nested-unity adapter).
worker_pid=''
trap 'if [[ -n "$worker_pid" ]]; then kill -USR1 "$worker_pid" 2>/dev/null || true; fi' USR1 TERM
"$python" -m dm_discovery.unified_campaign --root "$root" --config "$config" \
  --output "$output" --rounds-this-job "$rounds" --max-seconds 244800 --allow-live-api &
worker_pid=$!
set +e
while true; do
  wait "$worker_pid"
  code=$?
  kill -0 "$worker_pid" 2>/dev/null || break
done
set -e
if [[ $code -eq 75 && $continue_jobs -eq 1 ]]; then
  next=$(sbatch --parsable --dependency="afterok:${SLURM_JOB_ID}" \
    --output="$logdir/slurm-%j.out" "$root/cluster/de_parallel8.sbatch" "$root" "$output" "$rounds" 1)
  printf '%s\n' "$next" >> "$logdir/de8_continuation_job_ids.txt"
  exit 0
fi
if [[ $code -eq 75 || $code -eq 76 ]]; then
  echo 'Paused at round boundary; no automatic continuation.'
  exit 0
fi
exit "$code"
