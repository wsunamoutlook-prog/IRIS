"""Copy the already-verified A source/input snapshot into a new D-only root."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

BASE=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')

def main():
    source=BASE/'project_A';target=BASE/'project_D'
    if target.exists():raise RuntimeError('D root already exists: inspect; never overwrite')
    manifest=json.loads((source/'deployment_manifest.json').read_text())
    target.mkdir()
    for name in ('data','vendor','calibrations','.venv-cluster','.venv-wimpydd'):
        (target/name).symlink_to((source/name).resolve(),target_is_directory=True)
    for rel,expected in manifest['files'].items():
        path=source/rel
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise RuntimeError('Reference input bytes changed: '+rel)
        if rel.split('/')[0] in ('data','vendor','calibrations'):continue
        dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
    for name in ('abc100_cluster_matching','abc100_platform_reference','abc100_cluster_forward'):
        dest=target/'benchmarks'/name
        shutil.copytree(source/'benchmarks'/name,dest,dirs_exist_ok=True)
    for rel in ('benchmarks/abc100_platform_check_20261024.py',
                'benchmarks/test_abc100_platform_20261024.py'):
        shutil.copy2(source/rel,target/rel)
    (target/'logs').mkdir(exist_ok=True);(target/'cache').mkdir(exist_ok=True)
    shutil.copy2(source/'logs/validation_summary.json',target/'logs/validation_summary.json')
    with tarfile.open(BASE/'D100_overlay.tar.gz') as tar:tar.extractall(target,filter='data')
    for rel in ('benchmarks/abc_d_random_20261024.py','benchmarks/test_abc_d_random_20261024.py',
                'cluster/prepare_D100.py','cluster/random_D100.sbatch',
                'docs/D100_RANDOM_BASELINE_GOALS_20261024.md',
                'benchmarks/abc100_platform_check_20261024.py',
                'benchmarks/test_abc100_platform_20261024.py'):
        manifest['files'][rel]=hashlib.sha256((target/rel).read_bytes()).hexdigest()
    for name in ('abc100_cluster_matching','abc100_platform_reference','abc100_cluster_forward'):
        for path in (target/'benchmarks'/name).rglob('*'):
            if path.is_file():manifest['files'][str(path.relative_to(target))]=hashlib.sha256(path.read_bytes()).hexdigest()
    manifest.update(arms=['D'],proposals_each=100,parameter_attempts_each=10000,
        cpus_each=8,model=None,memory=False,api_calls=0,reference_project=str(source))
    (target/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(dict(project=str(target),files=len(manifest['files']),source_hash=manifest['source_hash'])),flush=True)

if __name__=='__main__':main()
