#!/bin/bash
#SBATCH --job-name=AImplitude-Astra-access
#SBATCH --partition=batch
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:08:00
set -euo pipefail
umask 077
root=${1:?project directory}
evidence=${2:?preflight directory}
cd "$root"
module load python/3.13.5-dz6t
export PYTHONPATH="$evidence:$root:$root/src:$root/.validation-packages"
"$root/.venv-cluster/bin/python" - "$evidence" <<'PY'
import sys
from pathlib import Path
from astra_provider import AstraProvider, MODEL, ModelAccessError, application_key
from dm_discovery.storage import write_json

out = Path(sys.argv[1]) / 'model_access.json'
try:
    key = application_key()
    report = AstraProvider(key, allow_live=True).preflight()
except Exception as exc:
    details = exc.diagnostic if isinstance(exc, ModelAccessError) else {}
    write_json(out, dict(status='failed', model=MODEL, error_type=type(exc).__name__, **details,
                         generation_requests=0), exclusive=True)
    raise SystemExit('Exact model lookup failed; no generation requested') from None
write_json(out, report, exclusive=True)
print('Authorized Astra model lookup passed; zero generations.')
PY
