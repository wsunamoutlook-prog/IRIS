#!/bin/bash
#SBATCH --job-name=aimplitude-de8
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=24:00:00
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

"$python" cluster/check_environment.py "$root" > "$logdir/de8_environment_${SLURM_JOB_ID}.json"
if [[ -f logs/validation_summary.json ]]; then
  cp logs/validation_summary.json "$logdir/de8_validation_before_${SLURM_JOB_ID}.json"
fi
"$python" -m dm_discovery validate --config configs/validation.yaml > "$logdir/de8_validation_${SLURM_JOB_ID}.log" 2>&1
cp logs/validation_summary.json "$logdir/de8_validation_${SLURM_JOB_ID}.json"

# Fixed-point equality/throughput evidence on this allocation, before any API
# request. This uses the complete evaluator, not only the unitarity subroutine.
benchmark="$logdir/de8_benchmark_${SLURM_JOB_ID}"
"$python" benchmarks/de_parallel8_20261019.py --root "$root" --config "$config" --output "$benchmark" \
  > "$logdir/de8_benchmark_${SLURM_JOB_ID}.log" 2>&1
"$python" - "$benchmark/certificate.json" <<'PY'
import json, sys
c=json.load(open(sys.argv[1]))
if c['status']!='passed' or c['cold_eight_point_speedup']<=1:
    raise SystemExit('Parallel equality/speed check failed; inspect before any paid search.')
PY

if [[ -n ${DM_OPENAI_ENV_FILE:-} ]]; then
  "$python" - "$DM_OPENAI_ENV_FILE" <<'PY'
import os, stat, sys
from pathlib import Path
s=Path(sys.argv[1]).stat()
if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode & 0o077:
    raise SystemExit('Credential file must be user-owned and private (chmod 600).')
PY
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
  --output "$output" --rounds-this-job "$rounds" --max-seconds 72000 --allow-live-api &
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
