#!/bin/bash
#SBATCH --job-name=AImplitude-runtime-C241
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=02:00:00
set -euo pipefail
umask 077
root=${1:?project}
stage=${2:?runtime directory}
module load python/3.13.5-dz6t
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
cd "$stage"
sha256sum --check stage.sha256
python3 - "$root" <<'PY'
import hashlib,json,sys
from pathlib import Path
manifest=json.loads((Path(sys.argv[1])/'deployment_manifest.json').read_bytes())
lock=Path('requirements.lock').read_bytes()
if hashlib.sha256(lock).hexdigest()!=manifest['files']['requirements.lock']:
    raise SystemExit('Lockfile differs from frozen deployment')
PY
python3 -m venv "$stage/venv"
"$stage/venv/bin/python" -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --no-deps -r "$stage/requirements.lock" > "$stage/pip-install.log" 2>&1 &
installer=$!
python3 -B restore_deployment.py "$root" "$stage" "$root/../project.tar.gz" >"$stage/archive-restore.log"
wait "$installer"
"$stage/venv/bin/python" -m pip check > "$stage/pip-check.log"
"$stage/venv/bin/python" - <<'PY'
import importlib.metadata as md,json,platform,sys,hashlib
from pathlib import Path
from datetime import datetime,timezone
import numpy,scipy.optimize,pydantic,langgraph.checkpoint.sqlite
pins={name:md.version(name) for name,_ in (line.split('==') for line in Path('requirements.lock').read_text().splitlines() if line.strip())}
if sys.version_info[:3]!=(3,13,5) or any(pins[n]!=v for n,v in (line.split('==') for line in Path('requirements.lock').read_text().splitlines() if line.strip())):
    raise SystemExit('Runtime differs from the original pins')
with Path('environment.json').open('x') as f:
    json.dump(dict(utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),packages=pins,python_path=sys.executable,
              lock_sha256=hashlib.sha256(Path('requirements.lock').read_bytes()).hexdigest(),pip_check=Path('pip-check.log').read_text().strip()),f,indent=2,sort_keys=True)
PY
