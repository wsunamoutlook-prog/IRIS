#!/bin/bash
#SBATCH --job-name=aimplitude-gate
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --time=00:15:00
set -euo pipefail
umask 077
root=${1:?project path required}
output=${2:?campaign path required}
expected_rounds=${3:-3}
module load python/3.13.5-dz6t
logdir="$(dirname "$output")/scheduler_logs"
exec 9> "$logdir/smoke_continuation.lock"
flock -n 9
if [[ -e "$logdir/post_smoke_job_id.txt" ]]; then
  echo 'A post-smoke allocation was already submitted; no duplicate submission.'
  exit 2
fi
"$root/.venv-cluster/bin/python" "$root/cluster/check_live_smoke.py" "$root" "$output" \
  --expected-rounds "$expected_rounds" \
  > "$logdir/smoke_gate_${SLURM_JOB_ID}.json"
next=$(sbatch --parsable --dependency="afterok:${SLURM_JOB_ID}" --kill-on-invalid-dep=yes \
  --output="$logdir/slurm-%j.out" "$root/cluster/live500.sbatch" "$root" "$output" 50 1)
printf '%s\n' "$next" > "$logdir/post_smoke_job_id.txt"
echo "Smoke operational checks passed; queued $next with the same 500-call contract."
