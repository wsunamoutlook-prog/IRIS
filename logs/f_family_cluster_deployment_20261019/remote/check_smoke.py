"""Deployment-only adapter to the tested feedback-integrity gate.

No provider access. Select the current configuration explicitly; the historical
cluster/check_live_smoke.py CLI defaults to the preserved October 18 campaign.
"""
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('config', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.root / 'cluster'))
    from check_live_smoke import assess
    from dm_discovery.search import source_fingerprint
    from dm_discovery.unified_schema import UnifiedConfig
    read = lambda path: json.loads(path.read_text())
    config = UnifiedConfig.model_validate_json(args.config.read_text())
    report = assess(
        read(args.output / 'summary.json'),
        {n: read(args.output / 'contexts' / f'round_{n}.json') for n in (2, 3)},
        {n: read(args.output / 'memory' / f'round_{n}.json') for n in (1, 2)},
        config.model_dump(mode='json'), source_fingerprint(args.root),
        expected_rounds=3,
    )
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
