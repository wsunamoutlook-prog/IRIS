#!/bin/bash
#SBATCH --job-name=AImplitude-A-DE400
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@3600
set -euo pipefail
umask 077
root=${1:?isolated project}
out=${2:?new output}
rounds=${3:?authorized proposals}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-a400-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
"$python" -m cluster.prepare_a_de400_20261030 --root "$root" --output "$out" --rounds "$rounds" --verify
checks=$("$python" -c 'import json; from pathlib import Path; p=json.loads(Path("logs/a_de400_preparation.json").read_text()); print(str(Path(p["artifact_paths"]["inventory"]).parent))')
resume=()
if [[ -e "$out/contract.json" ]]; then resume=(--resume); fi
worker=''
trap 'if [[ -n "$worker" ]]; then kill -USR1 "$worker" 2>/dev/null || true; fi' USR1 TERM
"$python" -u -m cluster.a_de400_20261030 --root "$root" --output "$out" --rounds "$rounds" --workers 8 \
  --inventory "$root/$checks/inventory" --poles "$root/$checks/poles" \
  --schedule "$root/a_de400_schedule.json" --credential /users/wsun47/.anthropic_env --allow-live "${resume[@]}" &
worker=$!
set +e
while true; do wait "$worker"; code=$?; kill -0 "$worker" 2>/dev/null || break; done
exit "$code"
