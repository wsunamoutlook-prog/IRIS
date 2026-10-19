#!/bin/bash
#SBATCH --job-name=aimplitude500-8cpu
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --signal=B:USR1@1800

set -euo pipefail
umask 077
root=${1:?project path required}
output=${2:?persistent campaign output path required}
rounds=${3:-50}
continue_jobs=${4:-0}
certificate=${5:?eight-CPU equivalence certificate required}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
config="$root/configs/unified_live500_sol61_20261018.json"
cd "$root"
mkdir -p "$(dirname "$output")/scheduler_logs"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-mpl-${SLURM_JOB_ID:?}"

# Fail quickly on missing optional/legacy dependencies, before credentials or
# the expensive 500-round orchestration fixture are used.
"$python" "$root/cluster/check_environment.py" "$root" \
  > "$(dirname "$output")/scheduler_logs/environment_${SLURM_JOB_ID}.json"

# The caller supplies a private file on the cluster, outside the repository.
# Only its existence/ownership/permissions are examined; never print its text.
if [[ -n ${DM_OPENAI_ENV_FILE:-} ]]; then
  "$python" - "$DM_OPENAI_ENV_FILE" <<'PY'
import os, stat, sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.stat()
if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
    raise SystemExit('Credential file must be owned by this user and private (chmod 600).')
PY
  set -a
  source "$DM_OPENAI_ENV_FILE"
  set +a
fi
if [[ -z ${OPENAI_API_KEY:-} ]]; then
  echo 'OPENAI_API_KEY is absent; no paid requests were sent.' >&2
  exit 2
fi

logdir="$(dirname "$output")/scheduler_logs"
# Full validation happens on an allocated compute node, not a login node.
if [[ -f logs/validation_summary.json ]]; then
  cp logs/validation_summary.json "$logdir/validation_before_${SLURM_JOB_ID}.json"
fi
"$python" -m dm_discovery validate --config configs/validation.yaml \
  > "$logdir/validation_${SLURM_JOB_ID}.log" 2>&1
cp logs/validation_summary.json "$logdir/validation_${SLURM_JOB_ID}.json"
"$python" -m dm_discovery unified-preflight --config "$config" \
  > "$logdir/preflight_${SLURM_JOB_ID}.json"

worker_pid=''
trap 'if [[ -n "$worker_pid" ]]; then kill -USR1 "$worker_pid" 2>/dev/null || true; fi' USR1 TERM
"$python" -m cluster.parallel_campaign --certificate "$certificate" --root "$root" --config "$config" \
  --output "$output" --rounds-this-job "$rounds" --max-seconds 72000 \
  --allow-live-api &
worker_pid=$!
set +e
while true; do
  wait "$worker_pid"
  code=$?
  # wait may return when the shell receives the advance-warning signal while
  # Python is finishing a round. Do not mistake that for a completed worker.
  kill -0 "$worker_pid" 2>/dev/null || break
done
set -e
if [[ $code -eq 75 && $continue_jobs -eq 1 ]]; then
  next=$(sbatch --parsable --dependency="afterok:${SLURM_JOB_ID}" \
    --output="$logdir/slurm-%j.out" "$root/cluster/parallel8.sbatch" \
    "$root" "$output" "$rounds" 1 "$certificate")
  printf '%s\n' "$next" >> "$logdir/continuation_job_ids.txt"
  echo "Queued bounded continuation $next; same config, memory and 500-call budget."
  exit 0
fi
if [[ $code -eq 75 || $code -eq 76 ]]; then
  echo 'Stopped at a round boundary. Same-contract resume is available.'
  exit 0
fi
exit "$code"
