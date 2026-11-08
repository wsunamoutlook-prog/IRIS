#!/bin/bash
#SBATCH --job-name=AImplitude-SM200-profilecheck
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=00:20:00
set -euo pipefail
umask 077
module load python/3.13.5-dz6t
cd /oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_prompt1
export PYTHONPATH=/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_prompt1/src:/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_prompt1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_prompt1/.venv-cluster/bin/python -u /oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/diagnostic_profile_repair_20261104/probe_profile_repaired_cluster_20261104.py /oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_prompt1 /oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/diagnostic_profile_repair_20261104
