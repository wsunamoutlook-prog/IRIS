"""Copy the closed generation under its run lock with independent, verified files."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import batched
import json
import os
from pathlib import Path

from cluster.recent_rounds_ledger import file_sha, fingerprint


def destination(rel):
    if rel.parts[0] == 'lineage':
        return Path('lineage/previous') / Path(*rel.parts[1:])
    if len(rel.parts) == 1 and (rel.name.startswith('checkpoints.sqlite')
            or rel.name in ('contract.json', 'summary.json', 'provider_preflight.json', 'astra_preparation.json')):
        return Path('lineage') / rel
    return rel


def copy_one(source, dest):
    before = fingerprint(source)
    dest.parent.mkdir(parents=True, exist_ok=True)
    checksum = sha256()
    with source.open('rb') as src, dest.open('xb') as dst:
        for block in iter(lambda: src.read(4 * 1024 * 1024), b''):
            checksum.update(block)
            dst.write(block)
    value = checksum.hexdigest()
    after = fingerprint(dest)
    if (fingerprint(source) != before or source.samefile(dest) or before[1] != after[1] or file_sha(dest) != value):
        raise ValueError('History copy changed: ' + str(source))
    return value, dict(parent=before, child=after)


def copy_history(parent, target, report):
    def names():
        for folder, dirs, files in os.walk(parent):
            here = Path(folder)
            if here == parent:
                dirs[:] = [n for n in dirs if n != 'startup_integrity']
            if any((here / n).is_symlink() for n in dirs):
                raise ValueError('Symbolic link in parent history')
            for name in sorted(files):
                rel = (here / name).relative_to(parent)
                if rel == Path('.lock') or name == 'checkpoints.sqlite-shm':
                    continue
                yield rel
    def copy(rel):
        out = destination(rel)
        checksum, stamps = copy_one(parent / rel, target / out)
        return str(rel), str(out), checksum, stamps

    lineage = target / 'lineage'
    lineage.mkdir()
    count, work = 0, {}
    index = lineage / 'copied_sha256.jsonl'
    with index.open('x') as log, ThreadPoolExecutor(max_workers=8) as pool:
        for chunk in batched(names(), 256):
            for rel, out, checksum, stamps in pool.map(copy, chunk):
                log.write(json.dumps([rel, out, checksum]) + '\n')
                if rel.startswith('work/'):
                    work[rel] = stamps
                count += 1
                if count % 50000 == 0:
                    report('C261_history_files_copied', verified=count)
        log.flush()
        os.fsync(log.fileno())
    return work, count
