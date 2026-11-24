#!/bin/bash
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@3600
set -euo pipefail
umask 077
root=${1:?frozen project}
base=${2:?existing authorized campaign}
overlay=${3:?verified operational overlay}
window=${4:-3}
if [[ "$window" != 1 && "$window" != 3 ]]; then exit 2; fi
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$overlay:$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-C-recent-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" -m cluster.verify_recent_startup_overlay --evidence "$overlay" --root "$root" --tested
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
worker=''
trap 'if [[ -n "$worker" ]]; then kill -USR1 "$worker" 2>/dev/null || true; fi' USR1 TERM
"$python" -u -m cluster.ac_sm200_recent_startup --root "$root" --base "$base" \
    --resume --allow-live --recent-rounds "$window" \
    --verified-recovery "$base/maintenance/allocation_resume_fixture_20261112/verification_passed.json" &
worker=$!
set +e
while true; do wait "$worker"; code=$?; kill -0 "$worker" 2>/dev/null || break; done
exit "$code"
