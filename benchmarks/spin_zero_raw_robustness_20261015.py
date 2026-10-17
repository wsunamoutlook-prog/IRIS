"""Final two pre-budgeted audits: raw-q shared-response winner vs joint SM."""
from pathlib import Path
import argparse,json
from dm_discovery.spin_zero import ScalarCandidate
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_nuclear import write,sha
from spin_zero_comparison_20261015 import Study

def run(out):
    s=Study(out,existing=True);target=s.out/'raw_robustness';target.mkdir(exist_ok=False)
    raw=max((r for r in s.results if r['spin']==0 and r['best']),key=lambda r:r['best']['result']['q'])['best']['result']
    paired=json.loads((s.out/'equivalence/fermion_A4/result.json').read_text())
    write(target/'protocol.json',dict(candidates=[raw['candidate'],paired['candidate']],new_DE_calls=0,
        scenario='joint_SM',script_sha256=sha(Path(__file__)),remaining_full_audits=2))
    rows=[]
    for spin,source,cls in [(0,raw,ScalarCandidate),(.5,paired,FCandidate)]:
        c=cls.model_validate(source['candidate']);signal,_,_=s.forward(c);e=s.experiment.make(signal,'joint_SM')
        null=s.profile(e,f'raw_robustness/null_{spin}',{'signal_strength':0.},source['fit']['evaluation']['parameters'])
        result=s.final(e,c,f'raw_robustness/spin{spin}',null,'mixed' if spin==0 else 'axial_current',null['evaluation']['parameters'])
        rows.append(dict(spin=spin,q=result.get('q'),signal=result.get('selected_signal_count'),status=result['status'],null=null,result=result))
    passed=all(r['status']=='scored' for r in rows) and abs(rows[0]['q']-rows[1]['q'])<2e-3
    write(target/'summary.json',dict(status='passed' if passed else 'failed',rows=rows,
        interpretation='Fixed physical shape and equal leading response, joint_SM nuisance profile only; no new search or significance.',
        local_pvalue=None,global_pvalue=None))
    if not passed:raise ArithmeticError('Raw-leader background comparison unresolved')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
