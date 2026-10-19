#!/bin/bash
#SBATCH --job-name=aimplitude-8cpu-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=01:00:00
set -euo pipefail
umask 077
root=${1:?project path required}
summary=${2:?saved live summary required}
output=${3:?new benchmark output required}
module load python/3.13.5-dz6t
cd "$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLBACKEND=Agg LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
unset OPENAI_API_KEY DM_OPENAI_ENV_FILE
"$root/.venv-cluster/bin/python" -m pytest cluster/test_parallel_runtime.py -q
"$root/.venv-cluster/bin/python" -m cluster.benchmark_parallel \
  --root "$root" --summary "$summary" --output "$output"
