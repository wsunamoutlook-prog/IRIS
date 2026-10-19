"""Fast deployment checks; no physics fitting, credentials or network access."""
import argparse
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path


def pins(path):
    return dict(line.strip().split('==', 1) for line in path.read_text().splitlines()
                if line.strip() and not line.lstrip().startswith('#'))


def check(root):
    root = Path(root).resolve()
    errors = []
    for name, expected in pins(root / 'requirements.lock').items():
        try:
            actual = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            actual = None
        if actual != expected:
            errors.append(dict(environment='main', package=name,
                               expected=expected, actual=actual))
    legacy = root / '.venv-wimpydd/bin/python'
    legacy_info = None
    if not legacy.is_file():
        errors.append(dict(environment='legacy', reason='Missing .venv-wimpydd/bin/python'))
    else:
        probe = subprocess.run([str(legacy), '-c',
            'import inspect,sys,json,importlib.metadata; '
            'print(json.dumps(dict(version=list(sys.version_info[:3]), '
            'getargspec=hasattr(inspect,"getargspec"), '
            'packages={n:importlib.metadata.version(n) for n in json.loads(sys.argv[1])})))',
            json.dumps(list(pins(root / 'requirements-wimpydd.lock')))],
            capture_output=True, text=True, timeout=30)
        if probe.returncode:
            errors.append(dict(environment='legacy', reason='Dependency probe failed',
                               returncode=probe.returncode))
        else:
            legacy_info = json.loads(probe.stdout)
            if legacy_info['version'][:2] != [3, 10] or not legacy_info['getargspec']:
                errors.append(dict(environment='legacy', reason='Requires Python 3.10 with inspect.getargspec'))
            for name, expected in pins(root / 'requirements-wimpydd.lock').items():
                actual = legacy_info['packages'][name]
                if actual != expected:
                    errors.append(dict(environment='legacy', package=name,
                                       expected=expected, actual=actual))
    return dict(status='passed' if not errors else 'blocked',
                main_python=list(sys.version_info[:3]), legacy=legacy_info, errors=errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root')
    result = check(parser.parse_args().root)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['status'] == 'passed' else 2)
