"""Stage required-row transport separately; preserve the completed A run."""
from pathlib import Path
import hashlib,json,shutil,tarfile
BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=BASE/'project_transport4';new=BASE/'project_transport5'
if new.exists():raise SystemExit('Repair project already exists; inspect instead of overwriting')
shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster'))
(new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
with tarfile.open(BASE/'transport5.tar.gz') as t:t.extractall(new,filter='data')
patch=json.loads((new/'transport5_patch.json').read_text())
manifest=json.loads((new/'deployment_manifest.json').read_text())
for name,expected in patch['files'].items():
    actual=hashlib.sha256((new/name).read_bytes()).hexdigest()
    if actual!=expected:raise RuntimeError('Repair upload hash mismatch: '+name)
    manifest['files'][name]=actual
manifest['transport_revision']=patch
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
print(new)
