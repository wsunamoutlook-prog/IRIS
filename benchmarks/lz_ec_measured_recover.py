"""Explicit two-attempt amendment for the high-charge null starting point."""
from pathlib import Path
import argparse,json
import lz_ec_measured_finish as finish
import lz_ec_measured as runner
from amplitude_lz_campaign import ROOT,sha,write
from dm_discovery.search import source_fingerprint

def recover(e,fixed,path,warm=None):
    if path.parent.name!='high_charge_1p0' or path.stem!='null':return finish.fit(e,fixed,path,warm)
    # The first three saved attempts failed, the latter two from the same bad
    # point. Use the converged neighbouring mean-response case as a start.
    base=json.loads((path.parent.parent/'activity_selection/null.json').read_text())
    warm=base['evaluation']['parameters']
    c=dict(likelihood_hash=e.likelihood_hash,source_hash=source_fingerprint(ROOT),fixed=fixed)
    for i in (4,5):
        p=path.with_name(path.stem+f'_attempt{i}.json')
        if p.exists():
            r=json.loads(p.read_text())
            if r['contract']!=c:raise ValueError('Stale recovery')
        else:
            r=e.profile(fixed,warm=warm);r['contract']=c;r['recovery_driver_hash']=sha(__file__);write(p,r)
        if r['converged']:return r
        warm=r['evaluation']['parameters']
    raise ArithmeticError('Bounded recovery failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bank',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    amendment=dict(reason='High-charge null cold start reached zero background coefficients with a huge gradient; warm start from converged q=0.9 null.',
        affected_case='high_charge_1p0/null',extra_attempts=2,total_data_profile_budget=80,driver_hash=sha(__file__),source_hash=source_fingerprint(ROOT))
    target=a.output/'bounded_recovery_amendment.json'
    if target.exists() and json.loads(target.read_text())!=amendment:raise ValueError('Changed amendment')
    write(target,amendment);runner.contract=finish.contract;runner.save_fit=recover;runner.run(a.bank,a.output)
