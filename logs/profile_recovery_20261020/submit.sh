#!/bin/bash
# Idempotent submission of the authorized isolated 500-slot campaign.
set -euo pipefail
umask 077
base=${1:?absolute deployment base required}
root="$base/project_runtime"
output="$base/runs/live500"
deployment="$base/deployment"
logdir="$base/runs/scheduler_logs"
mkdir -p "$logdir"
exec 9> "$deployment/submission.lock"
flock -n 9
module load python/3.13.5-dz6t
export DM_OPENAI_ENV_FILE=/users/wsun47/Modify_GR/.openai_env
cd "$root"
"$root/.venv-cluster/bin/python" cluster/check_environment.py "$root" \
  > "$deployment/environment_before_submission.json"
"$root/.venv-cluster/bin/python" - <<'PY'
from pathlib import Path
from dm_discovery.search import source_fingerprint
assert source_fingerprint(Path.cwd()) == '882185c6bf5d7c06baf6fd43b187fe4c390e91e0acf69ff7581b61b95c6705eb'
PY
if [[ -s "$deployment/smoke_job_id.txt" ]]; then
  smoke=$(cat "$deployment/smoke_job_id.txt")
else
  if [[ -e "$output" ]]; then
    echo 'Campaign output exists without a saved submission ID; inspect before launching.' >&2
    exit 2
  fi
  smoke=$(sbatch --parsable --job-name=aimplitude-recovery-smoke \
    --output="$logdir/slurm-%j.out" \
    "$root/cluster/de_parallel8.sbatch" "$root" "$output" 3 0)
  printf '%s\n' "$smoke" > "$deployment/smoke_job_id.txt"
fi
if [[ -s "$deployment/gate_job_id.txt" ]]; then
  gate=$(cat "$deployment/gate_job_id.txt")
else
  gate=$(sbatch --parsable --dependency="afterok:${smoke}" --kill-on-invalid-dep=yes \
    --output="$logdir/slurm-%j.out" \
    "$deployment/after_smoke.sbatch" "$root" "$output" "$deployment")
  printf '%s\n' "$gate" > "$deployment/gate_job_id.txt"
fi
"$root/.venv-cluster/bin/python" - "$deployment" "$smoke" "$gate" <<'PY'
import json,sys
from datetime import datetime,timezone
from pathlib import Path
report=dict(status='submitted',smoke_job_id=sys.argv[2],gate_job_id=sys.argv[3],
    timestamp_utc=datetime.now(timezone.utc).isoformat(),
    initial_round_limit=3,continuation_round_limit=50,max_campaign_rounds=500,
    max_api_calls=500,scope='submission only; validation and live outcomes are recorded separately')
path=Path(sys.argv[1])/'submission.json'
if not path.exists():path.write_text(json.dumps(report,indent=2)+'\n')
print(path.read_text())
PY
