"""Package the validated A/C experiment, excluding environments and credentials."""
from pathlib import Path
import hashlib, io, json, tarfile
from dm_discovery.search import source_fingerprint

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'benchmarks/AC_sonnet55_20261028'


def main():
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    assert validation['status'] == 'passed' and validation['source_hash'] == source
    reference = OUT / 'fixed_local_v2/summary.json'
    fixed = json.loads(reference.read_text())
    assert fixed['status'] == 'passed' and fixed['source_hash'] == source
    paths = set()
    for directory in ('src', 'tests', 'cluster', 'configs'):
        paths.update(p for p in (ROOT / directory).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts
                     and p.suffix not in ('.pyc', '.pyo'))
    paths.update((ROOT / 'benchmarks').glob('*.py'))
    for name in ('pyproject.toml', 'requirements.lock', 'requirements-wimpydd.lock',
                 'AGENTS.md', 'README.md', 'logs/validation_summary.json',
                 'docs/AC_SONNET55_GOALS_20261028.md', 'docs/AC_CLUSTER100_SOL61_GOALS_20261028.md',
                 'docs/AC_INTERLEAVED_MATCHED_GOALS_20261028.md'):
        paths.add(ROOT / name)
    paths.add(reference)
    files = {str(p.relative_to(ROOT)): p for p in paths}
    files['expected_experiment.json'] = OUT / 'expected_experiment.json'
    for name, path in files.items():
        assert not path.is_symlink(), name
        assert not any(part.startswith('.env') for part in path.parts), name
        assert path.suffix in ('.py', '.toml', '.lock', '.md', '.json', '.yaml', '.yml', '.sbatch', '.sh', '.csv', '.txt', '.npz'), name
    hashes = {}
    # Check the actual uploaded input archive, not only the working directory.
    with tarfile.open(OUT / 'assets.tar.gz') as archive:
        for member in archive.getmembers():
            if member.isfile():
                h = hashlib.sha256()
                with archive.extractfile(member) as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                        h.update(chunk)
                hashes[member.name] = h.hexdigest()
    for name, path in files.items():
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = dict(source_hash=source, files=hashes,
                    local_validation=validation,
                    experiment_hash=fixed['experiment_hash'],
                    generation_calls_during_preparation=0)
    encoded = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    (OUT / 'deployment_manifest.json').write_bytes(encoded)
    target = OUT / 'code.tar.gz'
    with tarfile.open(target, 'w:gz', compresslevel=2) as archive:
        for name, path in sorted(files.items()):
            archive.add(path, arcname=name, recursive=False)
        info = tarfile.TarInfo('deployment_manifest.json')
        info.size = len(encoded); info.mode = 0o600
        archive.addfile(info, io.BytesIO(encoded))
    receipt = dict(source_hash=source, files=len(hashes), code_files=len(files),
                   archive=str(target), bytes=target.stat().st_size,
                   sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    (OUT / 'payload_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
