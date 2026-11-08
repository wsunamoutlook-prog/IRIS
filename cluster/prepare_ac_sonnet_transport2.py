"""Stage a separate transport repair without modifying active source or results."""
from pathlib import Path
import hashlib,json,shutil,tarfile
BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=BASE/'project';new=BASE/'project_transport2'
if new.exists():raise SystemExit('Repair project already exists; inspect instead of overwriting')
shutil.copytree(old,new,symlinks=True)
with tarfile.open(BASE/'transport2.tar.gz') as t:t.extractall(new,filter='data')
patch=json.loads((new/'transport2_patch.json').read_text())
manifest=json.loads((new/'deployment_manifest.json').read_text())
for name,expected in patch['files'].items():
    actual=hashlib.sha256((new/name).read_bytes()).hexdigest()
    if actual!=expected:raise RuntimeError('Repair upload hash mismatch')
    manifest['files'][name]=actual
manifest['transport_revision']=patch
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
print(new)
