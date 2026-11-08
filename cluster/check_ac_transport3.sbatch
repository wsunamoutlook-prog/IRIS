#!/bin/bash
#SBATCH --job-name=aimplitude-C-transport3-test
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=00:30:00
set -euo pipefail
umask 077
root=/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/project_transport3
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
unset OPENAI_API_KEY ANTHROPIC_API_KEY
python="$root/.venv-cluster/bin/python"
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
"$python" -m pytest -q cluster/test_ac_sonnet_20261028.py --junitxml=logs/transport3_tests.xml
"$python" - <<'PY'
import json
from pathlib import Path
from dm_discovery.search import source_fingerprint
root=Path.cwd();source=source_fingerprint(root)
v=json.loads((root/'logs/validation_summary.json').read_text())
assert v['status']=='passed' and v['source_hash']==source
p=json.loads((root/'logs/AC_preparation.json').read_text());assert p['status']=='passed' and p['source_hash']==source
(root/'logs/transport3_preparation.json').write_text(json.dumps(dict(status='passed',source_hash=source,provider_calls=0),indent=2)+'\n')
PY
