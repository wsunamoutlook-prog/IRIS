#!/bin/bash
#SBATCH --job-name=AImplitude-C-novel-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
set -euo pipefail
umask 077
root=${1:?}; parent_root=${2:?}; parent=${3:?}; out=${4:?}
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$root/.venv-cluster/bin/python" - <<'PY'
from pathlib import Path
import json,subprocess,sys
old=Path('../project_novelty2/logs/validation_runs/20261029T092745Z_cfd73b2b/parallel/events.jsonl')
events=[json.loads(l) for l in old.read_text().splitlines()]
failed=sorted({e['nodeid'] for e in events if e['outcome']=='failed'})
assert len(failed)==13, 'Inspect unexpected previous failure set'
Path('logs/historical_retry_nodeids.json').write_text(json.dumps(failed,indent=2)+'\n')
subprocess.run([sys.executable,'-m','pytest','-v','--tb=short','--override-ini','addopts=',
    '-n','8','--dist','worksteal','--max-worker-restart','0',
    '--junitxml=logs/historical_retry.xml',*failed],check=True)
PY
exec bash cluster/c_novelty_prepare_20261029.sbatch "$root" "$parent_root" "$parent" "$out"
