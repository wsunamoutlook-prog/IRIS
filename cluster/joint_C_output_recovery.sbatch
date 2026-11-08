#!/bin/bash
#SBATCH --job-name=aimplitude-ABC-C-resume
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
# Original 72h allocation minus 9m37s already used by C job 7903739.
#SBATCH --time=71:50:23
set -euo pipefail
umask 077
root=${1:?isolated C project directory}
run=${2:?copied C continuation directory}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-C-output-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/check_environment.py "$root"
"$python" cluster/abc100_manifest.py --check "$root/deployment_manifest.json"
"$python" cluster/abc100_manifest.py --check "$root/C_output_recovery_manifest.json"
"$python" -m pytest -q benchmarks/test_abc_c_output_recovery_20261024.py \
  tests/test_joint_search.py tests/test_joint_campaign.py \
  --junitxml="$root/logs/C_output_recovery_${SLURM_JOB_ID}.xml"
"$python" -u benchmarks/abc_c_output_recovery_20261024.py \
  --root "$root" --output "$run" \
  --inventory "$root/benchmarks/abc100_cluster_matching" \
  --credential /users/wsun47/.anthropic_env --allow-live
