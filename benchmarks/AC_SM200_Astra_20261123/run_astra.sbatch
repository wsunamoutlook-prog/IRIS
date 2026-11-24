#!/bin/bash
#SBATCH --job-name=AImplitude-C-SM200-Astra
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@3600
set -euo pipefail
umask 077
root=${1:?project directory}
release=${2:?stage directory}
action=${3:?prepare or run}
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$release:$root:$root/src:$root/.validation-packages"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLBACKEND=Agg MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-astra-${SLURM_JOB_ID:?}"
if [[ "$action" == "prepare" ]]; then
    unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
fi
python="$root/.venv-cluster/bin/python"
test "$SLURM_CPUS_PER_TASK" -eq 8
"$python" - "$release" "$action" <<'PY'
import hashlib, json, sys
from pathlib import Path
stage = Path(sys.argv[1])
action = sys.argv[2]
if action not in ('prepare','run') or stage.name != action:
    raise SystemExit('Stage and action disagree')
manifest = json.loads((stage/'manifest.json').read_text())
if set(manifest) != {'astra_provider.py','warm_start.py','test_astra.py','run_astra.sbatch','authorization.json'}:
    raise SystemExit('Unexpected release manifest')
for name, expected in manifest.items():
    if hashlib.sha256((stage/name).read_bytes()).hexdigest() != expected:
        raise SystemExit('Changed release artifact: '+name)
if action == 'run':
    prep = stage.parent/'prepare'
    if (prep/'manifest.json').read_bytes() != (stage/'manifest.json').read_bytes():
        raise SystemExit('Live files differ from tested preparation')
    checks = json.loads((prep/'regressions.json').read_text())
    if checks['tests'] < 1 or checks['skipped'] or checks['failed'] or checks['xml_sha256'] != hashlib.sha256((prep/'tests.xml').read_bytes()).hexdigest():
        raise SystemExit('Preparation regression evidence changed')
PY
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
if [[ "$action" == "prepare" ]]; then
    "$python" -m pytest -q -o cache_dir="$release/pytest-cache" --tb=short --junitxml="$release/tests.xml" \
        "$release/test_astra.py" cluster/test_ac_sm200_c250.py cluster/test_ac_sm200_feedback_v2.py \
        cluster/test_recent_rounds_ledger.py cluster/test_sm_sonnet_transport.py cluster/test_c_agent_transport.py
    "$python" - "$release" <<'PY'
import json, hashlib, sys
from pathlib import Path
from xml.etree import ElementTree
from dm_discovery.storage import write_json
path = Path(sys.argv[1]) / 'tests.xml'
cases = ElementTree.parse(path).findall('.//testcase')
failed = sum(c.find('error') is not None or c.find('failure') is not None for c in cases)
skipped = sum(c.find('skipped') is not None for c in cases)
if not cases or failed or skipped:
    raise SystemExit('Offline regression suite was incomplete')
result = dict(tests=len(cases),failed=failed,skipped=skipped,generation_requests=0,physics_scores=0,
              xml_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
write_json(path.parent/'regressions.json',result,exclusive=True)
print(json.dumps(result),flush=True)
PY
fi
exec "$python" -u "$release/warm_start.py" "$action" "$root" "$release"
