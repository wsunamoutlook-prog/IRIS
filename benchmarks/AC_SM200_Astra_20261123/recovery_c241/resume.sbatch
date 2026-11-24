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
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$stage:$original:$root:$root/src:$root/.validation-packages" PYTHONDONTWRITEBYTECODE=1
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false MPLBACKEND=Agg
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-astra-${SLURM_JOB_ID:?}"
python="$root/.venv-cluster/bin/python"
test "$SLURM_CPUS_PER_TASK" -eq 8
"$python" - "$stage" "$original" <<'PY'
import hashlib,json,sys
from pathlib import Path
s,o=map(Path,sys.argv[1:])
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=load(s/'manifest.json')
if set(manifest)!={'resume.sbatch','resume_c241.py','test_recovery.py','diagnostic_columns.py'}:
    raise SystemExit('Unexpected recovery release')
intent=load(s/'submission_intent.json')
if intent['files_sha256']!=manifest or intent['previous_job_id']!='9519664':
    raise SystemExit('Recovery intent does not bind the release')
for base,m in [(s,manifest),(o,load(o/'manifest.json'))]:
    if any(sha(base/n)!=h for n,h in m.items()):raise SystemExit('Changed source in '+str(base))
prep=o.parent/'prepare'
if (o/'manifest.json').read_bytes()!=(prep/'manifest.json').read_bytes():raise SystemExit('Original releases differ')
PY
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
(
    unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
    "$python" -m pytest -q -o cache_dir="$stage/pytest-cache" --tb=short --junitxml="$stage/tests.xml" \
        "$stage/test_recovery.py" "$original/test_astra.py" cluster/test_ac_sm200_c250.py \
        cluster/test_ac_sm200_feedback_v2.py cluster/test_recent_rounds_ledger.py \
        cluster/test_sm_sonnet_transport.py cluster/test_c_agent_transport.py
)
"$python" - "$stage" <<'PY'
import hashlib,json,sys
from pathlib import Path
from xml.etree import ElementTree
from dm_discovery.storage import write_json
s=Path(sys.argv[1]);x=s/'tests.xml';cases=ElementTree.parse(x).findall('.//testcase')
if not cases or any(c.find(t) is not None for c in cases for t in ('failure','skipped','error')):
    raise SystemExit('Incomplete recovery regressions')
write_json(s/'regressions.json',dict(tests=len(cases),failed=0,skipped=0,xml_sha256=hashlib.sha256(x.read_bytes()).hexdigest()),exclusive=True)
PY
exec "$python" -u "$stage/resume_c241.py" "$root" "$stage"
