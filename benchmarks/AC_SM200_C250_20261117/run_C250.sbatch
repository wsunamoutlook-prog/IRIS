#!/bin/bash
#SBATCH --job-name=AImplitude-C-SM200-C250
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@3600
set -euo pipefail
umask 077
root=${1:?project}
evidence=${2:?verified preparation}
target=${3:?prepared child run}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root:$root/src:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-c250-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" - "$root" "$evidence" "$target" <<'GATE'
import json,sys
from pathlib import Path
from cluster.ac_sm200_memory_migration import load,sha
from cluster.ac_sm200_c250 import VERSION,verified_release
root,evidence,target=map(Path,sys.argv[1:])
p=load(evidence/'preparation_passed.json')
if p['status']!='passed' or p['target']!=str(target) or p['next_round']!=198:
    raise ValueError('Exact C198 preparation required')
if p['proposal_cap_new']!=250 or p['point_cap']!=200000:
    raise ValueError('Unapproved budgets')
for path,h in ((target/'c250_migration.json',p['receipt_sha256']),
               (evidence/'authorization.json',p['authorization_sha256']),
               (evidence/'verification_01/verification.json',p['release_sha256'])):
    if sha(path)!=h:raise ValueError('Preparation evidence changed')
verified_release(root,evidence/'verification_01/verification.json')
launch=load(evidence/'live_launch_manifest.json')
for name,h in launch['files'].items():
    path=evidence/name
    if path.resolve().parent!=evidence.resolve() or sha(path)!=h:
        raise ValueError('Live launcher changed')
record=load(target/'c250_migration.json')
if record['version']!=VERSION or record['real_api_calls'] or record['job_submitted']:
    raise ValueError('Unexpected preparation receipt')
ready=load(root/'logs/ac_sm200_preparation.json')
checks=root/ready['checks']
print(json.dumps(dict(event='authorized_c250_launch_verified',next_round=198,
    proposal_cap=250,point_cap=200000,physics_validation='identity-bound historical evidence')))
GATE
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
checks=$("$python" -c 'import json,sys;from pathlib import Path;r=Path(sys.argv[1]);print(r/json.loads((r/"logs/ac_sm200_preparation.json").read_text())["checks"])' "$root")
child=0
pause_child() {
    if (( child > 0 )); then kill -USR1 "$child" 2>/dev/null || true; fi
}
trap pause_child USR1 TERM
"$python" -u "$evidence/launch_C250.py" resume --root "$root" --target "$target" \
    --inventory "$checks/matching" --poles "$checks/poles" --allow-live &
child=$!
set +e
while true; do
    wait "$child"
    code=$?
    if ! kill -0 "$child" 2>/dev/null; then break; fi
done
exit "$code"
