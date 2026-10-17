"""Audit the raw-q scalar leader's exact leading-response counterpart.

No optimization of physical parameters and no re-ranking of historical trials.
This guard prevents a different DE initialization from looking like spin evidence.
"""
from pathlib import Path
import argparse,json
from dm_discovery.spin_comparison import make_candidate
from dm_discovery.spin_zero import ScalarCandidate
from dm_discovery.f_nuclear import write,sha
from spin_zero_comparison_20261015 import Study

def run(out):
    s=Study(out,existing=True);target=s.out/'equivalence';target.mkdir(exist_ok=False)
    raw=max((r for r in s.results if r['spin']==0 and r['best']),key=lambda r:r['best']['result']['q'])
    chosen=raw['best'];x=chosen['x'];result=chosen['result']
    if raw['family']!='mixed' or x[4]!=0:
        raise NotImplementedError('This algebraic reduction requires the observed scalar mixed leader h=0')
    write(target/'protocol.json',dict(source_key=raw['key'],source_candidate=result['candidate'],
        reduction='scalar A + 0*P -> scalar A; same leading NR coefficients as fermion A4',
        rate_tolerance=1e-10,q_tolerance=2e-3,script_sha256=sha(Path(__file__)),new_DE_calls=0))
    scalar=ScalarCandidate.model_validate(result['candidate'])
    _,_,ws=s.forward(scalar)
    f=make_candidate(.5,'axial_current',x[:4]);tensor,_,wf=s.forward(f)
    error=float(abs(ws-wf)@s.forward.acceptance/(ws@s.forward.acceptance))
    e=s.experiment.make(tensor);null=json.loads((s.out/'observed/null.json').read_text())
    paired=s.final(e,f,'equivalence/fermion_A4',null,'axial_current',result['fit']['evaluation']['parameters'])
    dq=abs(paired['q']-result['q']) if paired.get('q') is not None else None
    ok=error<1e-10 and dq is not None and dq<2e-3
    write(target/'summary.json',dict(status='passed' if ok else 'failed',source_q=result['q'],counterpart_q=paired.get('q'),
        rate_relative_error=error,q_difference=dq,source_family=raw['family'],source_parameters=x,
        interpretation='Same observable response; no new physical structure or optimizer search. Search-family reward costs remain separate.',
        local_pvalue=None,global_pvalue=None))
    if not ok:raise ArithmeticError('Cross-spin response equivalence failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
