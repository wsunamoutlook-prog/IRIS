#!/bin/bash
#SBATCH --job-name=aimplitude-recovery-gate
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
deployment=${3:?deployment scripts path required}
module load python/3.13.5-dz6t
config="$root/configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json"
logdir="$(dirname "$output")/scheduler_logs"
exec 9> "$logdir/freflect_smoke_continuation.lock"
flock -n 9
if [[ -e "$logdir/post_smoke_job_id.txt" ]]; then
  echo 'A continuation was already submitted; refusing duplicate submission.'
  exit 2
fi
"$root/.venv-cluster/bin/python" "$deployment/check_smoke.py" "$root" "$output" "$config" \
  > "$logdir/smoke_gate_${SLURM_JOB_ID}.json"
next=$(sbatch --parsable --dependency="afterok:${SLURM_JOB_ID}" --kill-on-invalid-dep=yes \
  --output="$logdir/slurm-%j.out" "$root/cluster/de_parallel8.sbatch" "$root" "$output" 50 1)
printf '%s\n' "$next" > "$logdir/post_smoke_job_id.txt"
echo "Feedback-integrity checks passed; queued $next within the same 500-call contract."
