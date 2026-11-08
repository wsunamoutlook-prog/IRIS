#!/bin/bash
#SBATCH --job-name=aimplitude-S55-prep
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
set -euo pipefail
umask 077
root=${1:?isolated project}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check "$root/deployment_manifest.json"
"$python" -m pytest -q tests/test_three_spin_interleaved.py tests/test_three_spin_joint.py tests/test_three_spin_poles.py tests/test_ac_matched_protocol.py cluster/test_ac100_sol61.py cluster/test_ac_sonnet_20261028.py --junitxml="$root/logs/cluster_AC_tests.xml"
"$python" -m benchmarks.three_spin_joint_inventory_20261025 --output "$root/benchmarks/AC_cluster_inventory" --workers 8
"$python" -m benchmarks.three_spin_pole_checks_20261027 --output "$root/benchmarks/AC_cluster_poles"
"$python" -m benchmarks.ac_cluster_fixed_20261028 --output "$root/benchmarks/AC_cluster_fixed" \
  --reference "$root/benchmarks/AC_sonnet55_20261028/fixed_local_v2/summary.json"
"$python" - "$root" <<'PY'
from pathlib import Path
import sys,json
from dm_discovery.three_spin_policy import inventory
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from cluster.ac_shared_schedule import make_schedule
from cluster.ac_sonnet_runner_20261028 import config
from dm_discovery.joint_search import runtime_config
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
root=Path(sys.argv[1]);inv=inventory(root/'benchmarks/AC_cluster_inventory',source_fingerprint(root))
plan=make_schedule(inv,100,config('C').seed)
(root/'ac_shared_schedule.json').write_text(json.dumps(plan,indent=2)+'\n')
expected=json.loads((root/'expected_experiment.json').read_text())
e=ThreeSpinEvaluator(root,runtime_config(config('C')),None);e.load_forward()
assert digest(e.contract)==digest(expected),'Scientific contract changed on Linux'
(root/'logs/AC_preparation.json').write_text(json.dumps(dict(status='passed',source_hash=source_fingerprint(root),schedule_hash=digest(plan),experiment_hash=digest(e.contract),generation_calls=0),indent=2)+'\n')
print('AC preparation passed; no API requests sent',flush=True)
PY
