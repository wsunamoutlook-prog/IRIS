#!/bin/bash
#SBATCH --job-name=aimplitude-AC-S55-fix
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
out=${2:?run directory}
arm=${3:?A or C}
previous=${4:?prior paused output}
revision=${5:-transport2}
[[ "$arm" == A || "$arm" == C ]]
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-ac-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/abc100_manifest.py --check "$root/deployment_manifest.json"
"$python" - "$root" <<'PY'
import json,sys
from pathlib import Path
from dm_discovery.search import source_fingerprint
p=Path(sys.argv[1]);s=json.loads((p/'logs/AC_preparation.json').read_text())
assert s['status']=='passed' and s['source_hash']==source_fingerprint(p)
PY
if [[ ! -e "$out/contract.json" ]]; then
  "$python" -m cluster.ac_sonnet_transport_resume --root "$root" --source "$previous" --output "$out" --revision "$revision"
fi
resume=()
if [[ -e "$out/contract.json" ]]; then resume=(--resume); fi
worker=''
trap 'if [[ -n "$worker" ]]; then kill -USR1 "$worker" 2>/dev/null || true; fi' USR1 TERM
"$python" -u -m cluster.ac_sonnet_runner_20261028 --root "$root" --output "$out" --arm "$arm" \
  --inventory "$root/benchmarks/AC_cluster_inventory" --poles "$root/benchmarks/AC_cluster_poles" \
  --schedule "$root/ac_shared_schedule.json" --credential /users/wsun47/.anthropic_env --allow-live "${resume[@]}" &
worker=$!
set +e
while true; do wait "$worker"; code=$?; kill -0 "$worker" 2>/dev/null || break; done
exit "$code"
