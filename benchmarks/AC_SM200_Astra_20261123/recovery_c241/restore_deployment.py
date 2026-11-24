"""Restore missing manifest members from a verified local-to-cluster archive only."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def restore(root,stage,archives):
    manifest=json.loads((root/'deployment_manifest.json').read_bytes())
    allow=json.loads((stage/'missing.json').read_bytes())
    expected=manifest['files']
    if manifest['source_hash']!='d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3' or any(expected.get(k)!=v for k,v in allow.items()):
        raise ValueError('Restoration sources do not match the original deployment manifest')
    missing={n for n in allow if not (root/n).is_file()}
    restored=[]
    for archive in archives:
        if not missing:break
        with tarfile.open(archive,mode='r|*') as tar:
            for member in tar:
                if not member.isfile():continue
                parts=Path(member.name).parts
                rel=next((str(Path(*parts[i:])) for i in range(min(4,len(parts))) if str(Path(*parts[i:])) in missing),None)
                if rel is None:continue
                dest=(root/rel).resolve()
                # The frozen deployment may link into related AImplitude projects owned by the same user.
                scratch=root.parent.parent.resolve()
                if not dest.is_relative_to(scratch) or not dest.relative_to(scratch).parts[0].startswith('aimplitude_'):
                    raise ValueError('Untrusted restoration target '+str(dest))
                dest.parent.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=dest.parent,prefix='.astra-restore-',delete=False) as f:
                    temp=Path(f.name)
                    try:
                        with tar.extractfile(member) as source:
                            import shutil
                            shutil.copyfileobj(source,f,1024*1024)
                        f.flush();os.fsync(f.fileno())
                        if sha(temp)!=expected[rel]:continue
                        try:os.link(temp,dest)
                        except FileExistsError:
                            if not dest.is_file() or sha(dest)!=expected[rel]:raise
                        restored.append(rel);missing.remove(rel)
                    finally:temp.unlink(missing_ok=True)
    report=dict(source=manifest['source_hash'],archives=[str(p) for p in archives],restored=restored,
                still_missing=sorted(missing),previously_existing_overwritten=0)
    print(json.dumps(report),flush=True)
    return report


if __name__=='__main__':
    root,stage,*archives=map(Path,sys.argv[1:])
    report=restore(root,stage,archives)
    name='restoration_'+str(__import__('time').time_ns())+'.json'
    with (stage/name).open('x') as f:json.dump(report,f);f.write('\n')
