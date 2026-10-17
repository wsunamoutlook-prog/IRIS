"""Bounded warm restarts; preserve failed attempts and reuse verified fits."""
from pathlib import Path
import argparse,json,shutil
import lz_ec_measured as runner
from amplitude_lz_campaign import ROOT,sha,write
from dm_discovery.search import source_fingerprint

original_contract=runner.contract
def contract():
    return original_contract()|dict(continuation_driver=sha(__file__),max_profile_attempts=3)

def fit(e,fixed,path,warm=None):
    c=dict(likelihood_hash=e.likelihood_hash,source_hash=source_fingerprint(ROOT),fixed=fixed)
    for attempt in range(1,4):
        dest=path if attempt==1 else path.with_name(path.stem+f'_attempt{attempt}.json')
        if dest.exists():
            result=json.loads(dest.read_text())
            if result['contract']!=c:raise ValueError('Changed cached fit')
        else:
            result=e.profile(fixed,warm=warm);result['contract']=c;write(dest,result)
        if result['converged']:return result
        warm=result['evaluation']['parameters']
    raise ArithmeticError('Three bounded attempts failed: '+str(path))

def run(bank,out,reuse=None):
    if reuse and not out.exists():
        # Let the original runner initialize its contract first, then copies
        # are handled by this checked adapter on demand.
        original_fit=fit
        def reuse_fit(e,fixed,path,warm=None):
            old=reuse/path.relative_to(out)
            if old.exists() and not path.exists():
                d=json.loads(old.read_text());expected=dict(likelihood_hash=e.likelihood_hash,source_hash=source_fingerprint(ROOT),fixed=fixed)
                if d['contract']!=expected:raise ValueError('Unverified fit reuse')
                shutil.copyfile(old,path)
            return original_fit(e,fixed,path,warm)
        runner.save_fit=reuse_fit
    else:runner.save_fit=fit
    runner.contract=contract
    runner.run(bank,out)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bank',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--reuse',type=Path)
    a=p.parse_args();run(a.bank,a.output,a.reuse)
