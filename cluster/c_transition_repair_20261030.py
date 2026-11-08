"""One investigated numeric revision, not a general scientific migration gate."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

TAG='transition_bracket_20261030'
OLD_SOURCE='714ad665ebb34b772b5d880a785fa7a4904cb81835532f3dc30c30a987e9fb2f'
EXPECTED={
 'src/dm_discovery/__init__.py':('1d7cfa7ec1f340bed9f6c5a7021e57582f43dea772d563fffd506eee4df85a71','bb320655ba26221a352f80e71ade182bfe2d634c33c7914c36a690defb0b9322'),
 'src/dm_discovery/f_transitions.py':('2a64d8fc37f4753dc7dad3307ac2002e9bc5694fdd0dba0902c1fc5b48578812','eb4ea5ca2f5e076632b07bb4a17dd800c36b2cf879d40eaf945669268c610730'),
 'src/dm_discovery/unified_evaluator.py':('2b3102dd537caa2484b3a8591504fc5527a7a9943afe88eaf391f9dfdcf7b8f4','15fa74ab6c35af3c49e3840616f04f3b930c3f48eafcd65d033e49b83cdd693c'),
}


def verify_repair_files(prior,root,expected):
    prior,root=Path(prior),Path(root)
    files={p.relative_to(prior).as_posix() for p in (prior/'src').rglob('*.py')}
    files|={p.relative_to(root).as_posix() for p in (root/'src').rglob('*.py')}
    if not set(expected)<=files:raise ValueError('Missing declared repair file')
    changed={}
    for name in sorted(files):
        a,b=prior/name,root/name
        if not a.is_file() or not b.is_file():raise ValueError('Source added/removed: '+name)
        hashes=tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b))
        if name in expected:
            if hashes!=tuple(expected[name]):raise ValueError('Unreviewed numerical patch: '+name)
            changed[name]=dict(before=hashes[0],after=hashes[1])
        elif hashes[0]!=hashes[1]:raise ValueError('Unrelated source changed: '+name)
    return changed


def certificate(root,prior,old):
    from dm_discovery import EVALUATOR_VERSION
    from dm_discovery.search import source_fingerprint
    if old['source_hash']!=OLD_SOURCE or source_fingerprint(prior)!=OLD_SOURCE:
        raise ValueError('Numerical migration requires the investigated flatrows3 source')
    if old['evaluator_version']!='deterministic-evaluator-0.28.1' or EVALUATOR_VERSION!='deterministic-evaluator-0.28.2':
        raise ValueError('Unexpected numerical evaluator epoch')
    return dict(tag=TAG,changes=verify_repair_files(prior,root,EXPECTED),
        previous_evaluator_version=old['evaluator_version'],evaluator_version=EVALUATOR_VERSION,
        historical_results='immutable; not retrospectively rescored or reclassified',
        physics_cache='new identity includes evaluator version; old cached scores/failures cannot be reused',
        physical_thresholds_changed=False,experimental_inputs_changed=False,
        scope='Bounded exact-CM root bracketing and typed numerical failure only; no new physical channel')


def verify_parent_target(details,parent,job,receipt,old_contract):
    """Slurm Command omits argv: bind script, immutable receipt and source."""
    parent=Path(parent).resolve();prior=parent.parent/'project_flatrows3'
    command=next((line.strip() for line in details.splitlines() if 'Command=' in line),'')
    command_path=Path(command.removeprefix('Command=')).resolve() if command.startswith('Command=') else None
    if (job!='8108833' or parent.name!='run_C_flatrows3'
        or command_path!=(prior/'cluster/c_novelty_run_20261029.sbatch').resolve()
        or receipt.get('search_job')!=job or Path(str(receipt.get('output'))).resolve()!=parent
        or Path(str(receipt.get('project'))).resolve()!=prior or receipt.get('source_hash')!=OLD_SOURCE
        or old_contract.get('source_hash')!=OLD_SOURCE):
        raise ValueError('Slurm job/receipt/source does not identify the investigated C parent')


def pause_parent(root,parent,job,timeout=5400):
    """Called only AFTER full validation; finish the current old-version round."""
    root,parent=Path(root).resolve(),Path(parent).resolve()
    if job!='8108833' or parent.name!='run_C_flatrows3':raise ValueError('Unexpected parent job/checkpoint')
    validation=json.loads((root/'logs/validation_summary.json').read_text())
    from dm_discovery.search import source_fingerprint
    if validation['status']!='passed' or validation['source_hash']!=source_fingerprint(root):
        raise ValueError('Full current validation required before requesting a boundary pause')
    details=subprocess.run(['scontrol','show','job',job],check=True,text=True,capture_output=True).stdout
    receipt=json.loads((parent.parent/'flatrows3_submission.json').read_text())
    old_contract=json.loads((parent/'contract.json').read_text())
    verify_parent_target(details,parent,job,receipt,old_contract)
    record=root/'logs/transition_parent_pause.json'
    if record.exists():raise ValueError('Pause receipt exists; inspect instead of repeating')
    # This signal requests checkpoint closure. It does not terminate workers.
    subprocess.run(['scancel','--signal=USR1','--batch',job],check=True)
    record.write_text(json.dumps(dict(status='boundary_pause_requested',job=job,parent=str(parent)),indent=2)+'\n')
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        rows=subprocess.run(['sacct','-j',job,'--noheader','--parsable2','--format=JobIDRaw,State,ExitCode'],
                            check=True,text=True,capture_output=True).stdout.splitlines()
        row=next((r.split('|') for r in rows if r.split('|')[0]==job),None)
        if row and row[1] not in ('RUNNING','COMPLETING','PENDING'):
            if row[1]!='FAILED' or row[2]!='75:0':raise ValueError('Parent did not reach expected boundary pause: '+str(row))
            record.write_text(json.dumps(dict(status='boundary_paused',job=job,parent=str(parent),
                slurm_state=row[1],exit_code=row[2],wait_seconds=time.monotonic()-start),indent=2)+'\n')
            return
        time.sleep(15)
    raise TimeoutError('Parent still finishing its round; preserve it and inspect, do not cancel')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--parent',type=Path,required=True);p.add_argument('--pause-parent',required=True)
    a=p.parse_args();pause_parent(a.root,a.parent,a.pause_parent)
