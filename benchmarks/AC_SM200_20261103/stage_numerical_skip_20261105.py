"""Stage one isolated, validated-dependency continuation; no generation here."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

TOP=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
OLD=TOP/'project_unitarity_skip1'
REFERENCE=TOP/'project_prompt1'
PARENT=TOP/'unitarity_skip_campaign1'
ROOT=TOP/'project_numerical_skip1'
BASE=TOP/'numerical_skip_campaign1'


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def save(path,value):
    with Path(path).open('x') as f:
        json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())


def main():
    plan=json.loads((TOP/'numerical_skip_plan_20261105.json').read_text())
    if sha(__file__)!=plan['stage_script_sha256']:raise ValueError('Stage script differs')
    if plan['status']!='locally_ready' or plan['local_related_failed'] or plan['local_related_skipped']:raise ValueError('Local tests not passed')
    if ROOT.exists() or BASE.exists():raise ValueError('Existing repair project/base: inspect rather than restage')
    if (plan['project']!=str(ROOT) or plan['base']!=str(BASE) or plan['parent']!=str(PARENT)
            or plan['source_hash']!='d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3'):
        raise ValueError('Repair destination/source differs')
    queue=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],check=True,capture_output=True,text=True).stdout
    if any('SM200' in line for line in queue.splitlines()):raise ValueError('Existing SM200 job; no duplicate')
    acct=subprocess.run(['sacct','-j','8384288,8384289,8384290','-n','-P','--format=JobID,State,ExitCode'],check=True,capture_output=True,text=True).stdout
    rows={p[0]:p[1:] for line in acct.splitlines() if len(p:=line.split('|'))==3}
    expected={'8384288':['COMPLETED','0:0'],'8384289':['FAILED','75:0'],'8384290':['FAILED','75:0']}
    if any(rows.get(k)!=v for k,v in expected.items()):raise ValueError('Original job boundary differs')
    if sha(OLD/'deployment_manifest.json')!=plan['parent_manifest_sha256']:
        raise ValueError('Parent manifest changed')
    archive=TOP/'numerical_skip_patch_20261105.tar.gz'
    if sha(archive)!=plan['patch_sha256']:raise ValueError('Patch checksum differs')
    old=json.loads((OLD/'deployment_manifest.json').read_text())
    from hashlib import sha256
    stop=json.loads((PARENT/'STOP_AC.json').read_text())
    stop_hash=sha256(json.dumps(stop,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    if stop_hash!=plan['parent_stop_hash']:raise ValueError('Parent stop changed')
    ROOT.mkdir();BASE.mkdir();(BASE/'scheduler_logs').mkdir()
    save(BASE/'staging_started.json',dict(plan=plan,queue=queue,original_jobs=rows))
    for rel,h in old['files'].items():
        src=OLD/rel;dst=ROOT/rel
        if sha(src)!=h:raise ValueError('Parent immutable file changed: '+rel)
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    with tarfile.open(archive) as tar:
        for m in tar.getmembers():
            p=Path(m.name)
            if not m.isfile() or p.is_absolute() or '..' in p.parts or m.name not in plan['patch_files']:
                raise ValueError('Undeclared patch member')
            data=tar.extractfile(m).read()
            if hashlib.sha256(data).hexdigest()!=plan['patch_files'][m.name]:raise ValueError('Patch bytes differ')
            target=ROOT/m.name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
    manifest=json.loads((ROOT/'deployment_manifest.json').read_text())
    if sha(ROOT/'deployment_manifest.json')!=plan['manifest_sha256']:raise ValueError('New manifest differs')
    for rel,h in manifest['files'].items():
        if sha(ROOT/rel)!=h:raise ValueError('New immutable file mismatch: '+rel)
    for name in ('.venv-cluster','.venv-wimpydd','.validation-packages'):
        if (OLD/name).exists():(ROOT/name).symlink_to((OLD/name).resolve(),target_is_directory=True)
    for name in ('logs','cache'):(ROOT/name).mkdir(exist_ok=True)
    sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
    from dm_discovery.search import source_fingerprint
    from cluster.ac_sm200_20261103 import config,protocol
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    if source_fingerprint(ROOT)!=plan['source_hash']:raise ValueError('Source differs')
    if source_fingerprint(OLD)!=plan['source_hash']:raise ValueError('Scientific source changed')
    for name in ('expected_experiment.json','expected_SM_experiment.json'):
        if (OLD/name).read_bytes()!=(ROOT/name).read_bytes():raise ValueError('Frozen experiment changed')
    if {a:config(a).model_dump(mode='json') for a in ('A','C')}!=plan['configs']:
        raise ValueError('Authorized budgets or policies changed')
    if {a:protocol(ROOT,a) for a in ('A','C')}!=plan['protocols']:
        raise ValueError('Repair driver hashes differ')
    record=dict(plan,status='staged_no_paid_calls',files_verified=len(manifest['files']),
        paid_calls_inherited={'A':11,'C':7},completed_search_points_inherited={'A':3200,'C':5000},
        automatic_monitoring=False,old_outputs_preserved=True)
    save(BASE/'staged.json',record)
    result=submit_jobs(ROOT,BASE,record,continuation_parent=PARENT,continuation_project=REFERENCE,continuation_kind='numerical_skip_20261105')
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
