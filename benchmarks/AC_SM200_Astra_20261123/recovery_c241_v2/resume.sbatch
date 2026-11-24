#!/bin/bash
#SBATCH --job-name=AImplitude-C-SM200-Astra-C241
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
stage=${2:?recovery directory}
original="$(dirname "$stage")/run"
previous="$(dirname "$stage")/recovery_c241"
runtime="$(dirname "$stage")/runtime_c241_20261124"
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$stage:$previous:$original:$root:$root/src:$root/.validation-packages" PYTHONDONTWRITEBYTECODE=1
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false MPLBACKEND=Agg
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-astra-${SLURM_JOB_ID:?}"
python="$runtime/venv/bin/python"
test "$SLURM_CPUS_PER_TASK" -eq 8
"$python" - "$stage" "$original" "$previous" "$runtime" <<'PY'
import hashlib,json,sys,platform,importlib.metadata
from pathlib import Path
s,o,previous,runtime=map(Path,sys.argv[1:])
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=load(s/'manifest.json')
if set(manifest)!={'resume.sbatch','resume_focused.py','test_focus.py','focused_history.py'}:
    raise SystemExit('Unexpected recovery release')
intent=load(s/'submission_intent.json')
if intent['files_sha256']!=manifest or intent['previous_job_id']!='9533834' or intent['original_job_id']!='9519664':
    raise SystemExit('Recovery intent does not bind the release')
env=load(runtime/'environment.json')
restored=list(runtime.glob('restoration_*.json'))
if (len(restored)!=1 or sha(restored[0])!=intent['runtime']['restoration_sha256'] or load(restored[0])['still_missing']
        or sha(runtime/'environment.json')!=intent['runtime']['environment_sha256']
        or platform.python_version()!=env['python'] or sys.executable!=env['python_path']
        or any(importlib.metadata.version(n)!=v for n,v in env['packages'].items())):
    raise SystemExit('Restored environment differs from verified receipt')
for base,m in [(s,manifest),(o,load(o/'manifest.json')),(previous,intent['previous_manifest'])]:
    if any(sha(base/n)!=h for n,h in m.items()):raise SystemExit('Changed source in '+str(base))
prep=o.parent/'prepare'
if (o/'manifest.json').read_bytes()!=(prep/'manifest.json').read_bytes():raise SystemExit('Original releases differ')
PY
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
(
    unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
    "$python" -m pytest -q -o cache_dir="$stage/pytest-cache" --tb=short --junitxml="$stage/tests.xml" \
        "$stage/test_focus.py" "$previous/test_recovery.py" "$original/test_astra.py" cluster/test_ac_sm200_c250.py \
        cluster/test_ac_sm200_feedback_v2.py cluster/test_recent_rounds_ledger.py \
        cluster/test_sm_sonnet_transport.py cluster/test_c_agent_transport.py
)
"$python" - "$stage" <<'PY'
import hashlib,json,sys
from pathlib import Path
from xml.etree import ElementTree
from dm_discovery.storage import write_json
s=Path(sys.argv[1]);x=s/'tests.xml';cases=ElementTree.parse(x).findall('.//testcase')
expected=json.loads((s/'submission_intent.json').read_bytes())['local_regressions']['tests']
if len(cases)!=expected or not cases or any(c.find(t) is not None for c in cases for t in ('failure','skipped','error')):
    raise SystemExit('Incomplete recovery regressions')
write_json(s/'regressions.json',dict(tests=len(cases),failed=0,skipped=0,xml_sha256=hashlib.sha256(x.read_bytes()).hexdigest()),exclusive=True)
PY
exec "$python" -u "$stage/resume_focused.py" "$root" "$stage"
