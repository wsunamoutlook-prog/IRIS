"""Package authorized project sources/inputs, never environments or credentials."""
import hashlib
import json
from pathlib import Path
import tarfile
from dm_discovery.search import source_fingerprint

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmarks/abc100_deployment_20261024'
FROZEN=['amplitude_campaign_20261011','f_de_metadata_verified_20261013',
    'f_signal_kernels_20261013','f_spin_bank_20261013','lz_ec_measured_bank_v3_20261012',
    'sm_neutron_bank_v1_20261015','atmospheric_bank_v3_20261015','sm_comparison_v1_20261015',
    'lz_2d_response_v1_20261010','lz_ec_rare_20261012','complete_nuclear_gcn_refined_v1_20261016']

def files(path):
    if path.is_file():return [path]
    return [p for p in path.rglob('*') if p.is_file() and not any(
        x in p.parts for x in ('__pycache__','.git','.pytest_cache')) and p.name!='.DS_Store'
        and p.suffix!='.pyc' and not p.name.startswith('.env')]

def main():
    chosen=set()
    for name in ('src','tests','configs','data','vendor','calibrations','cluster',
                 'pyproject.toml','requirements.lock','requirements-wimpydd.lock','AGENTS.md',
                 'benchmarks/nuclear_closure_20261024',
                 'benchmarks/joint_search_20261024/baseline',
                 'docs/ABC100_CLUSTER_GOALS_20261024.md'):
        chosen.update(files(ROOT/name))
    chosen.update((ROOT/'benchmarks').glob('*.py'))
    hashed=set(chosen)
    for name in FROZEN:hashed.update(files(ROOT/'benchmarks'/name))
    manifest=dict(source_hash=source_fingerprint(ROOT),files={str(p.relative_to(ROOT)):
        hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(hashed)},
        arms=list('ABC'),proposals_each=100,parameter_attempts_each=10000,
        cpus_each=8,model='claude-opus-5-5',cold_memory=True)
    target=OUT/'deployment_manifest.json'
    target.write_text(json.dumps(manifest,indent=2)+'\n')
    with tarfile.open(OUT/'payload.tar.gz','w:gz') as tar:
        for p in sorted(chosen):tar.add(p,arcname=str(p.relative_to(ROOT)),recursive=False)
        tar.add(target,arcname='deployment_manifest.json')
    print(json.dumps(dict(files=len(chosen),checked_files=len(hashed),source_hash=manifest['source_hash'],
        archive_bytes=(OUT/'payload.tar.gz').stat().st_size,
        archive_sha256=hashlib.sha256((OUT/'payload.tar.gz').read_bytes()).hexdigest())),flush=True)

if __name__=='__main__':main()
