#!/bin/bash
#SBATCH --job-name=AImplitude-C-novel-S55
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
out=${2:?prepared checkpoint}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-c-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
paths=$("$python" - "$out" <<'PY'
import json,sys
from pathlib import Path
from dm_discovery.search import source_fingerprint
root=Path.cwd();out=Path(sys.argv[1])
p=json.loads((root/'logs/novelty_preparation.json').read_text())
assert p['status']=='passed' and p['source_hash']==source_fingerprint(root)
assert p['startup_contract_verified'] and p['provider_calls']==0
from cluster.c_preparation_paths import prepared_paths
paths=prepared_paths(root,out,p)
c=json.loads((out/'contract.json').read_text())['config']
assert c['arm']=='C' and c['workers']==8 and c['batch_size']==1000
assert c['api_budget']==100 and c['point_budget']==100000
print(paths['inventory']);print(paths['poles'])
PY
)
mapfile -t artifacts <<< "$paths"
[[ ${#artifacts[@]} == 2 ]]
worker=''
trap 'if [[ -n "$worker" ]]; then kill -USR1 "$worker" 2>/dev/null || true; fi' USR1 TERM
"$python" -u -m cluster.c_novelty_20261029 --root "$root" --output "$out" --mode sonnet \
  --inventory "${artifacts[0]}" --poles "${artifacts[1]}" \
  --credential /users/wsun47/.anthropic_env --allow-live --resume &
worker=$!
set +e
while true; do wait "$worker"; code=$?; kill -0 "$worker" 2>/dev/null || break; done
exit "$code"
