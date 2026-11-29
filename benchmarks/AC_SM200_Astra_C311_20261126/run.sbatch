#!/bin/bash
#SBATCH --job-name=AImplitude-C-SM200-Astra-C311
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
stage=${2:?stage}
old="$(dirname "$root")/context_budget_campaign_Astra_20261123/maintenance"
runtime="$old/runtime_c241_20261124"
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$stage:$old/recovery_c241_v2:$old/recovery_c241:$old/run:$root:$root/src:$root/.validation-packages"
export PYTHONDONTWRITEBYTECODE=1 LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false MPLBACKEND=Agg
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-astra-${SLURM_JOB_ID:?}"
python="$runtime/venv/bin/python"
test "$SLURM_CPUS_PER_TASK" -eq 8
"$python" -u - "$stage" "$old" "$root" "$SLURM_JOB_ID" <<'PY'
import hashlib, importlib.metadata, json, platform, sys
from pathlib import Path
s,old,root = map(Path,sys.argv[1:4])
def load(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
a=load(s/'authorization.json')
receipt=load(s.parent.parent/'submission.json')
if (receipt['job_id']!=sys.argv[4] or receipt['manifest_sha256']!=sha(s/'manifest.json')
        or receipt['authorization_sha256']!=sha(s/'authorization.json')
        or receipt['target']!=str(root.parent/a['target'])
        or a['deployment_manifest_sha256']!=sha(root/'deployment_manifest.json')
        or a['validation_summary_sha256']!=sha(root/'logs/validation_summary.json')
        or a['original_astra_manifest_sha256']!=sha(old/'run/manifest.json')
        or a['focus_manifest_sha256']!=sha(old/'recovery_c241_v2/manifest.json')
        or a['parent_submission_sha256']!=sha(old/'recovery_c241_v2/submission.json')):
    raise SystemExit('Changed C311 owner, authorization, base, or parent release')
prior=load(old/'recovery_c241_v2/submission.json')
for directory, manifest in [(s,load(s/'manifest.json')),(old/'run',load(old/'run/manifest.json')),
        (old/'recovery_c241',prior['previous_manifest']),(old/'recovery_c241_v2',prior['files_sha256'])]:
    if any(Path(n).name!=n or sha(directory/n)!=value for n,value in manifest.items()):
        raise SystemExit('Changed deployed file in '+str(directory))
runtime=old/'runtime_c241_20261124'
env=load(runtime/'environment.json')
restored=list(runtime.glob('restoration_*.json'))
if (len(restored)!=1 or sha(restored[0])!=prior['runtime']['restoration_sha256']
        or load(restored[0])['still_missing'] or sha(runtime/'environment.json')!=prior['runtime']['environment_sha256']
        or platform.python_version()!=env['python'] or sys.executable!=env['python_path']
        or any(importlib.metadata.version(n)!=v for n,v in env['packages'].items())):
    raise SystemExit('Changed frozen Python environment')
print(json.dumps(dict(event='C311_deployment_verified',job=receipt['job_id'],packages=len(env['packages']),
                      local_regression_count=receipt['local_regressions']['tests'])),flush=True)
PY
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
(
    unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
    "$python" -m pytest -q -o cache_dir="$stage/pytest-cache" --tb=short --junitxml="$stage/tests.xml" \
        "$stage/test_phase.py" "$old/recovery_c241_v2/test_focus.py" "$old/recovery_c241/test_recovery.py" \
        "$old/run/test_astra.py" cluster/test_ac_sm200_c250.py cluster/test_ac_sm200_feedback_v2.py \
        cluster/test_recent_rounds_ledger.py cluster/test_sm_sonnet_transport.py cluster/test_c_agent_transport.py
)
"$python" - "$stage" <<'PY'
import hashlib,json,sys
from pathlib import Path
from xml.etree import ElementTree
from dm_discovery.storage import write_json
s=Path(sys.argv[1]); x=s/'tests.xml'; cases=ElementTree.parse(x).findall('.//testcase')
expected=json.loads((s.parent.parent/'submission.json').read_bytes())['local_regressions']['tests']
if not cases or len(cases)!=expected or any(c.find(t) is not None for c in cases for t in ('failure','skipped','error')):
    raise SystemExit('Incomplete C311 regression suite')
write_json(s/'regressions.json',dict(tests=len(cases),failed=0,skipped=0,xml_sha256=hashlib.sha256(x.read_bytes()).hexdigest()),exclusive=True)
PY
exec "$python" -u "$stage/continue_astra.py" "$root" "$stage"
