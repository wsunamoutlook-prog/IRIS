"""Offline release check for feedback/memory drivers; no provider or cluster calls."""
import argparse
from datetime import datetime, timezone
import json
import platform
from importlib.metadata import version
from pathlib import Path
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json
from cluster.ac_sm200_feedback_v2 import VERSION
from cluster.ac_sm200_memory_migration import sha, driver_manifest

TESTS = ('cluster/test_ac_sm200_feedback_v2.py', 'cluster/test_ac_sm200_memory_migration.py',
    'tests/test_joint_search.py', 'tests/test_agent_structure.py', 'tests/test_c_agent_structure.py',
    'tests/test_ac_sm_competition.py', 'cluster/test_context_presentation.py')


def environment():
    return dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(),
        packages={p:version(p) for p in ('numpy','scipy','pydantic','langgraph','langgraph-checkpoint-sqlite')})


def verify(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start = datetime.now(timezone.utc).isoformat()
    before = source_fingerprint(root)
    drivers = driver_manifest(root)
    tests = {p: sha(root/p) for p in TESTS}
    command = [sys.executable, '-m', 'pytest', '-q', *TESTS, '--tb=short', '--junitxml='+str(output/'tests.xml')]
    # The selected suites exercise mocks, transport and storage. They do not
    # invoke experimental physics validation or use provider credentials.
    with (output/'tests.log').open('x') as log:
        result = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    cases = ET.parse(output/'tests.xml').getroot().findall('.//testcase') if (output/'tests.xml').exists() else []
    failed = sum(c.find('failure') is not None or c.find('error') is not None for c in cases)
    skipped = sum(c.find('skipped') is not None for c in cases)
    unchanged = (before == source_fingerprint(root) and drivers == driver_manifest(root)
                 and tests == {p: sha(root/p) for p in TESTS})
    passed = result.returncode == 0 and bool(cases) and not failed and not skipped and unchanged
    record = dict(version=VERSION, status='passed' if passed else 'failed', started_utc=start,
        finished_utc=datetime.now(timezone.utc).isoformat(), execution_host=socket.gethostname(),
        environment=environment(),
        source_hash=before, evaluator_version=EVALUATOR_VERSION, source_unchanged=unchanged,
        driver_manifest=drivers, tests_sha256=tests, command=command, returncode=result.returncode,
        tests=len(cases), failed=failed, skipped=skipped, evidence_sha256={p.name:sha(p) for p in output.iterdir() if p.is_file()},
        real_api_calls=0, physical_validation_tests_new=0, test_scope='offline search/feedback/storage/transport regressions')
    write_json(output/'verification.json', record, exclusive=True)
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    record = verify(args.root, args.output)
    print(json.dumps({k:record[k] for k in ('status','tests','failed','skipped','source_unchanged')}))
    return 0 if record['status']=='passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
