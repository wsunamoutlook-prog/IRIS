"""Stage an isolated policy continuation, without touching old run outputs."""
from pathlib import Path
import argparse,hashlib,json,shutil,tarfile,zipfile
from dm_discovery.search import source_fingerprint

BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
p=argparse.ArgumentParser();p.add_argument('--revision',choices=['novelty1','novelty2'],default='novelty1')
p.add_argument('--finish-staged',action='store_true');args=p.parse_args()
revision=args.revision
old=BASE/('project_transport6' if revision=='novelty1' else 'project_novelty1');new=BASE/('project_'+revision)
if args.finish_staged:
    if not new.exists() or (BASE/(revision+'_submission.json')).exists() or (new/'.validation-packages').exists():
        raise SystemExit('Recovery requires an unsubmitted project before dependency extraction')
else:
    if new.exists():raise SystemExit('New project already exists; inspect instead of overwriting')
    shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster'))
    (new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
with tarfile.open(BASE/(revision+'.tar.gz')) as archive:
    # Historical benchmark directories may be symlinked to a read-only older
    # deployment. Materialize only the patched path, retaining other references.
    # Never extract through a link into that older project.
    for member in archive.getmembers():
        rel=Path(member.name)
        if rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe upload path')
        parent=new
        for part in rel.parts[:-1]:
            parent=parent/part
            if parent.is_symlink():
                target=parent.resolve();entries=list(target.iterdir()) if target.is_dir() else []
                parent.unlink();parent.mkdir()
                for entry in entries:(parent/entry.name).symlink_to(entry,target_is_directory=entry.is_dir())
            else:parent.mkdir(exist_ok=True)
        leaf=new/rel
        if leaf.is_symlink():leaf.unlink()
    archive.extractall(new,filter='data')
patch=json.loads((new/(revision+'_patch.json')).read_text())
manifest=json.loads((new/'deployment_manifest.json').read_text())
if revision=='novelty2':
    # Regenerated validation results are outputs. The search checks their passed
    # status/current source separately; do not pin a stale parent result as input.
    manifest['files'].pop('logs/validation_summary.json',None)
    manifest['generated_outputs']=['logs/validation_summary.json']
for name,expected in patch['files'].items():
    actual=hashlib.sha256((new/name).read_bytes()).hexdigest()
    if actual!=expected:raise ValueError('Uploaded file mismatch: '+name)
    manifest['files'][name]=actual
if revision=='novelty2':
    packages=new/'.validation-packages';packages.mkdir()
    for wheel in sorted((new/'validation_wheels').glob('*.whl')):
        with zipfile.ZipFile(wheel) as archive:
            for info in archive.infolist():
                if Path(info.filename).is_absolute() or '..' in Path(info.filename).parts:raise ValueError('Unsafe wheel path')
            archive.extractall(packages)
    for path in packages.rglob('*'):
        if path.is_file():manifest['files'][path.relative_to(new).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
if source_fingerprint(new)!=patch['source_hash']:raise ValueError('Staged source differs from tested local source')
manifest['source_hash']=patch['source_hash'];manifest['novelty_revision']=patch
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
print(json.dumps(dict(status='staged',root=str(new),source_hash=patch['source_hash'],files=len(patch['files']))))
