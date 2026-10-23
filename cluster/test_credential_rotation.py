"""Exercise the real batch's credential loading with offline fake credentials."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("file_key", ["offline-new-key", None])
def test_batch_rotation_never_reuses_inherited_key(tmp_path, file_key):
    project = Path(__file__).resolve().parents[1]
    root = tmp_path / "project"
    bindir = root / ".venv-cluster/bin"
    bindir.mkdir(parents=True)
    commands = tmp_path / "bin"
    commands.mkdir()
    module = commands / "module"
    module.write_text("#!/bin/sh\nexit 0\n")
    module.chmod(0o755)
    record = tmp_path / "invocations.jsonl"
    interpreter = bindir / "python"
    interpreter.write_text(f"#!{Path(sys.executable).resolve()}\n" + r'''
import json, os, pathlib, subprocess, sys
args = sys.argv[1:]
if args[0] == '-':
    # Run the actual ownership/permissions check, without exposing any key.
    raise SystemExit(subprocess.run([sys.executable, *args], input=sys.stdin.buffer.read()).returncode)
if args[0] == 'cluster/startup_validation.py':
    raise SystemExit(0)
with pathlib.Path(os.environ['ROTATION_TEST_RECORD']).open('a') as f:
    f.write(json.dumps({'args': args, 'key': os.environ.get('OPENAI_API_KEY')}) + '\n')
raise SystemExit(0)
''')
    interpreter.chmod(0o755)
    credential = tmp_path / "new.env"
    credential.write_text("export OPENAI_API_KEY=offline-new-key\n" if file_key else "# no credential\n")
    credential.chmod(0o600)
    env = dict(os.environ, PATH=str(commands) + os.pathsep + os.environ['PATH'],
               OPENAI_API_KEY="offline-old-key", DM_OPENAI_ENV_FILE=str(credential),
               ROTATION_TEST_RECORD=str(record), SLURM_JOB_ID="999999",
               SLURM_TMPDIR=str(tmp_path))
    result = subprocess.run(["bash", str(project / "cluster/de_parallel8.sbatch"),
                             str(root), str(tmp_path / "runs/live500"), "500", "0"],
                            env=env, text=True, capture_output=True, timeout=15)
    if file_key is None:
        assert result.returncode == 2
        assert 'OPENAI_API_KEY absent' in result.stderr
        assert not record.exists()  # No preflight or campaign with the old key.
    else:
        assert result.returncode == 0, result.stderr
        calls = [json.loads(line) for line in record.read_text().splitlines()]
        assert len(calls) == 2
        assert all(call['key'] == file_key for call in calls)
        args = calls[-1]['args']
        assert args[args.index('--max-seconds') + 1] == '244800'
        assert args[args.index('--rounds-this-job') + 1] == '500'
