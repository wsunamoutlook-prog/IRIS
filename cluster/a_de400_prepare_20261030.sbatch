#!/bin/bash
#SBATCH --job-name=AImplitude-A400-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
set -euo pipefail
umask 077
root=${1:?isolated project}
out=${2:?new output}
rounds=${3:?authorized proposals}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
"$python" -m dm_discovery validate --config configs/validation.yaml --workers 8
"$python" -m pytest -q cluster/test_a_de400.py cluster/test_ac100_sol61.py cluster/test_ac_sonnet_20261028.py --junitxml=logs/a_de400_related.xml
checks="benchmarks/A_DE400_checks/${SLURM_JOB_ID:?}"
mkdir -p benchmarks/A_DE400_checks
mkdir "$checks"
"$python" -m benchmarks.three_spin_joint_inventory_20261025 --output "$checks/inventory" --workers 8
"$python" -m benchmarks.three_spin_pole_checks_20261027 --output "$checks/poles"
"$python" -m benchmarks.ac_cluster_fixed_20261028 --output "$checks/fixed" --reference benchmarks/AC_sonnet55_20261028/fixed_local_v2/summary.json
"$python" -m cluster.prepare_a_de400_20261030 --root "$root" --output "$out" --rounds "$rounds" --checks "$checks"
