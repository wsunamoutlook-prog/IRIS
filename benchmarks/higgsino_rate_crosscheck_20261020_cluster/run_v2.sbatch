#!/bin/bash
#SBATCH --job-name=higgsino-rate-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
set -euo pipefail
umask 077
module load python/3.13.5-dz6t
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLBACKEND=Agg
unset OPENAI_API_KEY
cd /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime
/oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime/.venv-cluster/bin/python /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/benchmarks/higgsino_rate_crosscheck_20261020/runner_v2.py --root /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime --out /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/benchmarks/higgsino_rate_crosscheck_20261020/results_v2
