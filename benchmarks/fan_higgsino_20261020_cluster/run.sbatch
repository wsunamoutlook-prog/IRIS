#!/bin/bash
#SBATCH --job-name=fan-higgsino-ref
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:30:00
set -euo pipefail
umask 077
module load python/3.13.5-dz6t
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export MPLBACKEND=Agg
unset OPENAI_API_KEY
cd /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime
/oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime/.venv-cluster/bin/python /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/benchmarks/fan_higgsino_comparison_20261020/runner.py --root /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime --inputs /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/benchmarks/fan_higgsino_comparison_20261020/cases.json --output /oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/benchmarks/fan_higgsino_comparison_20261020/results
