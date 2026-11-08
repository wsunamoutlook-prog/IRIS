#!/bin/bash
#SBATCH --job-name=aimplitude-contact40
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=72:00:00
#SBATCH --signal=B:USR1@3600
set -euo pipefail
umask 077
root=${1:?new project directory required}
run=${2:?new output directory required}
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export PYTHONPATH="$root/src:$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-contact-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE

# All startup checks are unpaid and run on the allocated compute node.
"$python" cluster/check_environment.py "$root"
"$python" -m dm_discovery validate --config configs/validation.yaml
inventory="$root/benchmarks/contact_cluster_matching_${SLURM_JOB_ID}"
"$python" benchmarks/contact_onshell_matching_20261023.py --output "$inventory"
"$python" benchmarks/contact_forward_controls_20261023.py \
  --inventory "$inventory" --output "$root/benchmarks/contact_cluster_forward_${SLURM_JOB_ID}"

# Exercise the same coordinator/physical evaluator with mock proposals and
# then replay completed rounds. No generation calls occur in this test.
mock="$root/benchmarks/contact_cluster_mock_${SLURM_JOB_ID}"
"$python" benchmarks/contact_claude_comparison_20261023.py \
  --inventory "$inventory" --output "$mock" --through-round 2
"$python" benchmarks/contact_claude_comparison_20261023.py \
  --inventory "$inventory" --output "$mock" --through-round 2 --resume

# Key is read only inside the main process from the explicitly authorized
# private file. Neither shell environment nor numerical workers receive it.
resume=()
if [[ -d "$run" ]]; then resume=(--resume); fi
worker_pid=''
trap 'if [[ -n "$worker_pid" ]]; then kill -USR1 "$worker_pid" 2>/dev/null || true; fi' USR1 TERM
"$python" benchmarks/contact_claude_comparison_20261023.py \
  --inventory "$inventory" --output "$run" --allow-live-api \
  --credential-file /users/wsun47/.anthropic_env "${resume[@]}" &
worker_pid=$!
set +e
while true; do
  wait "$worker_pid"
  code=$?
  kill -0 "$worker_pid" 2>/dev/null || break
done
exit "$code"
