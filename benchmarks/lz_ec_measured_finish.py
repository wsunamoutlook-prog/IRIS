"""Finite continuation after a domain-only optimizer repair; no stale reuse."""
from pathlib import Path
import argparse,ast,json,shutil,zipfile
import numpy as np
import lz_ec_measured as runner
from amplitude_lz_campaign import ROOT,sha,write
from dm_discovery.search import source_fingerprint

original_contract=runner.contract
OLD=ROOT/'benchmarks/lz_ec_measured_final_20261012'

def unchanged_nodes(old,new,names):
    def nodes(s):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(s).body if hasattr(n,'name')}
    a,b=nodes(old),nodes(new)
    if any(a[n]!=b[n] for n in names):raise ValueError('Changed response dependency')

def migrate_bank(old,new):
    """Copy only after proving all kernel/interpolation definitions unchanged."""
    oc=json.loads((old/'contract.json').read_text());nc=original_contract()
    rel='src/dm_discovery/lz_ec_measured.py'
    with zipfile.ZipFile(OLD/'source_snapshot.zip') as z:before=z.read(rel).decode()
    import hashlib
    if hashlib.sha256(before.encode()).hexdigest()!=oc['files'][rel]:raise ValueError('Snapshot mismatch')
    after=(ROOT/rel).read_text()
    names=['tib_from_ratio','source_decays','ratio_value','line_ratio','line_log_kernel','LogTensor','normalized']
    unchanged_nodes(before,after,names)
    for p,h in oc['files'].items():
        if p!=rel and nc['files'][p]!=h:raise ValueError('Changed bank input '+p)
    new_contract=oc|nc
    if new.exists():
        if json.loads((new/'contract.json').read_text())!=new_contract:raise ValueError('Changed migrated bank')
        return
    new.mkdir(parents=True)
    for p in old.iterdir():
        if p.suffix=='.npz':shutil.copyfile(p,new/p.name)
    write(new/'contract.json',new_contract)
    write(new/'migration.json',dict(old_path=str(old),old_contract=oc,new_contract=new_contract,
        unchanged_definitions=names,arrays={p.name:sha(p) for p in new.glob('*.npz')},
        reason='Only optimizer feasibility, residual-branch constraint and evaluation metadata changed. Kernel ASTs and all other inputs identical.'))

def contract():return original_contract()|dict(finish_driver=sha(__file__),max_profile_attempts=3)

def fit(e,fixed,path,warm=None):
    c=dict(likelihood_hash=e.likelihood_hash,source_hash=source_fingerprint(ROOT),fixed=fixed)
    if not path.exists():
        old=OLD/path.parent.name/path.name
        possibilities=[old]+[old.with_name(old.stem+f'_attempt{i}.json') for i in (2,3)]
        for p in possibilities:
            if not p.exists():continue
            r=json.loads(p.read_text());warm=r['evaluation']['parameters']
            if not r['converged']:continue
            x=np.array([warm[n] for n in e.names]);evaluation=e.evaluate(x)
            errors={n:float(np.max(np.abs(np.asarray(evaluation[n])-np.asarray(r['evaluation'][n])))) for n in ('nll','gradient','expected')}
            if max(errors.values())>1e-8:raise ArithmeticError('Changed physical evaluation in migration')
            # Extra linear constraint is inactive here. Same objective gradient
            # and old normal cone certify the old stationary point again.
            remainder=float((e.offsets+e.F@x)[-1])
            if not 1e-6<remainder<1-1e-6:raise ValueError('Active new constraint requires refit')
            r.update(contract=c,evaluation=evaluation,optimizer_evaluations=0,
                reused_from=dict(path=str(p),sha256=sha(p),original_optimizer_evaluations=r['optimizer_evaluations'],
                original_contract=r['contract'],revalidation_max_errors=errors,new_constraint_remainder=remainder))
            write(path,r);return r
    for i in range(1,4):
        p=path if i==1 else path.with_name(path.stem+f'_attempt{i}.json')
        if p.exists():
            r=json.loads(p.read_text())
            if r['contract']!=c:raise ValueError('Stale fit')
        else:
            r=e.profile(fixed,warm=warm);r['contract']=c;write(p,r)
        if r['converged']:return r
        warm=r['evaluation']['parameters']
    raise ArithmeticError('Three bounded profiles failed: '+str(path))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--old-bank',type=Path,required=True);p.add_argument('--bank',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();migrate_bank(a.old_bank,a.bank);runner.contract=contract;runner.save_fit=fit;runner.run(a.bank,a.output)
