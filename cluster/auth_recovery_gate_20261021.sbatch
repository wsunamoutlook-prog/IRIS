#!/bin/bash
#SBATCH --job-name=aimplitude-auth-recovery
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=32G
#SBATCH --time=00:15:00
set -euo pipefail
umask 077
base=${1:?deployment base required}
root="$base/project_runtime"
output="$base/runs/live500"
operation="$base/deployment/legacy_api_recovery_20261021"
config="$root/configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json"
logdir="$base/runs/scheduler_logs"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
cd "$root"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export DM_OPENAI_ENV_FILE=/users/wsun47/Modify_GR/.openai_env
"$python" - "$DM_OPENAI_ENV_FILE" <<'PY'
import os, stat, sys
from pathlib import Path
s = Path(sys.argv[1]).stat()
assert stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and not (s.st_mode & 0o077)
PY
unset OPENAI_API_KEY
set -a
source "$DM_OPENAI_ENV_FILE"
set +a
# Read-only authentication/model-access probe. No generation or retry.
"$python" - "$config" "$operation" <<'PY'
import json, os, sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, build_opener
from dm_discovery.agent_providers import _NoRedirect
model = json.loads(Path(sys.argv[1]).read_text())['provider']['model']
key = os.environ.get('OPENAI_API_KEY')
if not key:
    raise SystemExit('Selected credential file did not provide OPENAI_API_KEY')
request = Request('https://api.openai.com/v1/models/' + quote(model, safe=''),
                  headers={'Authorization': 'Bearer ' + key}, method='GET')
try:
    with build_opener(_NoRedirect).open(request, timeout=30) as response:
        result = json.loads(response.read(1048576))
        assert result.get('id') == model
except HTTPError as exc:
    raise SystemExit('Legacy credential model-access probe failed: HTTP ' + str(exc.code)) from None
except Exception:
    raise SystemExit('Legacy credential model-access probe failed; no response body logged') from None
record = dict(status='passed', model=model, method='GET /v1/models/{model}',
              credential_source=os.environ['DM_OPENAI_ENV_FILE'], generation_requests=0)
with (Path(sys.argv[2]) / ('credential_check_' + os.environ['SLURM_JOB_ID'] + '.json')).open('x') as f:
    json.dump(record, f, indent=2)
print(json.dumps(record), flush=True)
PY
unset OPENAI_API_KEY
"$python" -m pytest cluster/test_auth_recovery_20261021.py -q \
  > "$operation/offline_tests_${SLURM_JOB_ID}.txt" 2>&1
cat "$operation/offline_tests_${SLURM_JOB_ID}.txt"
"$python" cluster/startup_validation.py --root "$root" --output "$output" \
  --config "$config" --job-id "$SLURM_JOB_ID" --reuse-only \
  > "$operation/startup_evidence_${SLURM_JOB_ID}.json"
"$python" cluster/auth_recovery_20261021.py --root "$root" --output "$output" \
  --config "$config" --record "$operation/checkpoint_transition" --expected-round 46 \
  --credential-source "$DM_OPENAI_ENV_FILE" --authorize-known-authentication-resume \
  --authorization 'User explicitly requested reverting to the previously used API credential and continuing the existing campaign.'
next=$(sbatch --parsable --job-name=aimplitude-de8-legacy \
  --dependency="afterok:${SLURM_JOB_ID}" --kill-on-invalid-dep=yes \
  --output="$logdir/slurm-%j.out" \
  "$root/cluster/de_parallel8.sbatch" "$root" "$output" 500 1)
printf '%s\n' "$next" > "$operation/continuation_job_id.txt"
printf 'Submitted continuation job %s with legacy credential source.\n' "$next"
