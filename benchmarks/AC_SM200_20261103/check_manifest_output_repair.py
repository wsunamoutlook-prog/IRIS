"""Regression for immutable inputs versus generated validation receipts."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

from cluster import abc100_manifest as checker
from dm_discovery.search import source_fingerprint


def run():
    root = Path.cwd()
    evidence = root / 'benchmarks/AC_SM200_20261103'
    revised = json.loads((evidence / 'deployment_manifest.runtime_v2.json').read_text())
    assert source_fingerprint(root) == revised['source_hash']
    assert 'logs/validation_summary.json' not in revised['files']
    assert 'deployment_local_evidence/initial_validation_summary.json' in revised['files']
    checks = []
    with TemporaryDirectory() as directory:
        p = Path(directory)
        for subdir in ('data', 'logs', 'deployment_local_evidence'):
            (p / subdir).mkdir()
        (p / 'data/input.json').write_text('frozen data')
        (p / 'deployment_local_evidence/initial_validation_summary.json').write_text('local receipt')
        (p / 'logs/validation_summary.json').write_text('bundled local receipt')
        files = {n: sha256((p / n).read_bytes()).hexdigest() for n in (
            'data/input.json', 'deployment_local_evidence/initial_validation_summary.json')}
        manifest = p / 'deployment_manifest.json'
        manifest.write_text(json.dumps(dict(source_hash='frozen-source', files=files)))

        def check(expect_error=False, fingerprint='frozen-source'):
            with patch.object(checker, 'source_fingerprint', return_value=fingerprint), \
                 patch('sys.argv', ['check', '--check', str(manifest)]), redirect_stdout(StringIO()):
                try:
                    checker.main()
                except ValueError:
                    assert expect_error
                    return
                assert not expect_error

        check(); checks.append('initial_input_integrity_passes')
        (p / 'logs/validation_summary.json').write_text('fresh cluster validation receipt')
        check(); checks.append('fresh_validation_output_does_not_invalidate_inputs')
        (p / 'data/input.json').write_text('changed data')
        check(True); checks.append('changed_scientific_input_is_rejected')
        (p / 'data/input.json').write_text('frozen data')
        (p / 'deployment_local_evidence/initial_validation_summary.json').write_text('changed evidence')
        check(True); checks.append('changed_archived_evidence_is_rejected')
        (p / 'deployment_local_evidence/initial_validation_summary.json').write_text('local receipt')
        check(True, 'different-source'); checks.append('changed_source_identity_is_rejected')
    result = dict(status='passed', checks=checks, actual_source_hash=revised['source_hash'],
                  real_api_calls=0, physical_evaluations=0)
    with (evidence / 'manifest_output_regression.json').open('x') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    run()
