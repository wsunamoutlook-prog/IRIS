#!/bin/bash
# Install both declared environments in this project only. No API access.
set -euo pipefail
root=$(cd "${1:?absolute project directory required}" && pwd)
module load python/3.13.5-dz6t
if [[ ! -x "$root/.venv-cluster/bin/python" ]]; then
  python3 -m venv "$root/.venv-cluster"
fi
python="$root/.venv-cluster/bin/python"
"$python" -m pip install -r "$root/requirements.lock"
"$python" -m pip install --no-build-isolation --no-deps -e "$root"

if [[ ! -x "$root/.venv-wimpydd/bin/python" ]]; then
  # uv's managed interpreter is local to this project, not a system upgrade.
  if [[ ! -x "$root/.runtime/bootstrap-tools/bin/python" ]]; then
    "$python" -m venv "$root/.runtime/bootstrap-tools"
  fi
  "$root/.runtime/bootstrap-tools/bin/python" -m pip install uv==0.9.5
  uv="$root/.runtime/bootstrap-tools/bin/uv"
  export UV_CACHE_DIR="$root/.runtime/uv-cache"
  export UV_PYTHON_INSTALL_DIR="$root/.runtime/python"
  "$uv" python install 3.10.19 --no-bin --no-config
  legacy_python=$("$uv" python find 3.10.19 --managed-python --no-project --no-config)
  "$legacy_python" -m venv "$root/.venv-wimpydd"
fi
"$root/.venv-wimpydd/bin/python" -m pip install -r "$root/requirements-wimpydd.lock"
"$python" -m pip check
"$root/.venv-wimpydd/bin/python" -m pip check
"$python" "$root/cluster/check_environment.py" "$root"
