#!/bin/bash
#SBATCH --job-name=AImplitude-recent-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:15:00
set -euo pipefail
umask 077
root=${1:?frozen project}
overlay=${2:?operational overlay}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$overlay:$root/src:$root:$root/.validation-packages"
export AIMPLITUDE_TEST_PROJECT="$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-recent-test-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" -m cluster.verify_recent_startup_overlay --evidence "$overlay" --root "$root"
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
"$python" -m pytest -q "$overlay/cluster/test_recent_rounds_ledger.py" \
    "$root/tests/test_joint_search.py" "$root/cluster/test_ac_sm200_wrapper_continue.py" \
    --junitxml="$overlay/regression.xml" --basetemp="$overlay/test_tmp"
"$python" - "$root" "$overlay" <<'PY'
import json,os,sys,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
from cluster.recent_rounds_ledger import file_sha
from cluster.verify_recent_startup_overlay import verify
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
root,overlay=map(Path,sys.argv[1:])
manifest=verify(overlay,root)
suites=list(ET.parse(overlay/'regression.xml').getroot().iter('testsuite'))
counts={k:sum(int(s.attrib.get(k,0)) for s in suites) for k in ('tests','errors','failures','skipped')}
if counts['tests']!=87 or counts['errors'] or counts['failures'] or counts['skipped']:
    raise ValueError('Operational regression incomplete')
source=source_fingerprint(root)
if source!='d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3':
    raise ValueError('Frozen scientific source changed')
record=dict(status='passed',at_utc=datetime.now(timezone.utc).isoformat(),
    slurm_job_id=os.environ['SLURM_JOB_ID'],tests=counts['tests'],failed=0,skipped=0,
    source_hash=source,evaluator_version=EVALUATOR_VERSION,
    overlay_manifest_sha256=file_sha(overlay/'overlay_manifest.json'),
    junit_sha256=file_sha(overlay/'regression.xml'),real_api_calls=0,physical_scores=0,
    production_files_changed=False,current_C_restarted=False,
    note='Synthetic operational regression only; historical physical-validation evidence not rerun')
with (overlay/'regression_passed.json').open('x') as f:json.dump(record,f,indent=2)
print(json.dumps(record),flush=True)
PY
