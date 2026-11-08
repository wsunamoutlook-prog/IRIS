"""Verify deployment bytes without reading credentials or making network calls."""
import argparse
import hashlib
import json
from pathlib import Path
from dm_discovery.search import source_fingerprint

def main():
    p=argparse.ArgumentParser();p.add_argument('--check',type=Path,required=True)
    args=p.parse_args();root=args.check.resolve().parent
    manifest=json.loads(args.check.read_text())
    if source_fingerprint(root)!=manifest['source_hash']:
        raise ValueError('Deployed source differs from validated source')
    for rel,expected in manifest['files'].items():
        path=root/rel
        if not path.resolve().is_relative_to(root) and not rel.startswith(('data/','vendor/','benchmarks/','calibrations/')):
            raise ValueError('Unexpected deployment link: '+rel)
        actual=hashlib.sha256(path.read_bytes()).hexdigest()
        if actual!=expected:raise ValueError('Deployment input mismatch: '+rel)
    print(json.dumps(dict(status='passed',source_hash=manifest['source_hash'],
        files_checked=len(manifest['files']),real_api_calls=0)),flush=True)

if __name__=='__main__':main()
