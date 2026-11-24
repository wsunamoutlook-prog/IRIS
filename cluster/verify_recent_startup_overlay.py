"""Check a separate operational overlay without changing the frozen project."""
import argparse
import json
from pathlib import Path

from cluster.recent_rounds_ledger import VERSION, file_sha


def verify(evidence, root, *, tested=False):
    evidence, root = Path(evidence), Path(root)
    manifest = json.loads((evidence/'overlay_manifest.json').read_text())
    if manifest['version'] != VERSION or manifest['project'] != str(root):
        raise ValueError('Wrong operational overlay identity')
    if file_sha(root/'deployment_manifest.json') != manifest['deployment_manifest_sha256']:
        raise ValueError('Frozen deployment manifest changed')
    for rel, expected in manifest['files'].items():
        path = evidence/rel
        if not path.resolve().is_relative_to(evidence.resolve()) or path.is_symlink():
            raise ValueError('Unexpected overlay path')
        if file_sha(path) != expected:
            raise ValueError('Operational overlay changed: '+rel)
    if tested:
        r = json.loads((evidence/'regression_passed.json').read_text())
        if (r['status'] != 'passed' or r['failed'] or r['skipped'] or r['tests'] != 87
                or r['overlay_manifest_sha256'] != file_sha(evidence/'overlay_manifest.json')
                or r['junit_sha256'] != file_sha(evidence/'regression.xml')
                or r['real_api_calls'] or r['physical_scores']):
            raise ValueError('Successful offline regression receipt is required')
    return manifest


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--tested', action='store_true')
    a = p.parse_args()
    m = verify(a.evidence, a.root, tested=a.tested)
    print(json.dumps(dict(status='passed', version=VERSION, files_checked=len(m['files']),
        tested=a.tested, physics_changed=False)), flush=True)
