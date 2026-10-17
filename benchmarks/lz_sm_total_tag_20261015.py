"""Replace Table S1 tag errors with the separately published 92 +/- 4% total.

They are alternative descriptions, never multiplied as independent evidence.
Prompt/delayed division is free subject to the common exclusive partition.
"""
import argparse,json
from pathlib import Path
import numpy as np
from lz_sm_comparison_20261015 import Run,write,SMAlternativesLikelihood,ExperimentSpec,KEY,digest,_drop_aux

class TotalTagRun(Run):
    def engine(self,scenario,label='A14'):
        old=super().engine('neutron_tagged',label);d=old.spec.model_dump(mode='json')
        _drop_aux(d,{'lambda_PN','lambda_DN'})
        a=d['linear_auxiliary'];n=len(a['names']);cov=np.zeros((n+1,n+1));cov[:n,:n]=a['covariance'];cov[n,n]=.04**2
        a['names'].append('neutron_total_tag');a['observation'].append(.92);a['covariance']=cov.tolist()
        a['parameter_coefficients'].append({'lambda_PN':1.,'lambda_DN':1.})
        a['source']+=';alternative total neutron tagging 0.92 +/- 0.04 from main text'
        e=SMAlternativesLikelihood(ExperimentSpec.model_validate(d),old.bank,self.inputs,self.cfg,KEY,
            atmospheric_tensors=old.atmospheric_tensors,raw_science_yields=old.atmospheric_yields,
            neutron_tensors=old.neutron_tensors,neutron_labels=old.neutron_labels)
        e.upper[e.index['signal_strength']]=old.upper[old.index['signal_strength']];e.audit_fixed={}
        e.likelihood_hash=digest(dict(parent=e.likelihood_hash,source=self.source,variant='total_tag_only',upper=e.upper.tolist()))
        return e

def main(out,bank,previous):
    r=TotalTagRun(out,bank);prior=json.loads((previous/'attempts.json').read_text());r.attempts=list(prior)
    contract=json.loads((out/'contract.json').read_text());contract['scenarios']={'published_total_tag':'replace per-channel auxiliaries by total tag 0.92 +/- 0.04'}
    write(out/'contract.json',contract)
    write(out/'variant.json',dict(scenarios=['published_total_tag'],meaning='alternative published total-tag Gaussian; no independent per-channel tag priors',
        source='https://arxiv.org/html/2609.02823v1',mean=.92,sigma=.04))
    e=r.engine('published_total_tag');x=e.initial.copy();_,g,_,_=e._compute(x);errors=[]
    for name in ('lambda_PN','lambda_DN',*e.neutron_names):
        j=e.index[name];xp=x.copy();xm=x.copy();xp[j]+=1e-5;xm[j]-=1e-5
        num=(e._compute(xp)[0]-e._compute(xm)[0])/2e-5;errors.append(float(abs(num-g[j])/max(1,abs(num),abs(g[j]))))
    write(out/'gradient_check.json',dict(max_scaled_error=max(errors),passed=max(errors)<2e-4))
    if max(errors)>=2e-4:raise ArithmeticError('Total-tag derivative check failed')
    null=r.pair('published_total_tag')
    for label in ('AA','A14_A2','A14_A8'):r.pair('published_total_tag',label,null)
    e,n,a=r.endpoints[('published_total_tag','A14')];warm=dict(n['evaluation']['parameters'])
    warm['lambda_PN']=.5;warm['lambda_DN']=.42
    for name in e.neutron_names:warm[name]=.5
    repeat=r.fit(e,'restart',False,warm)
    err=abs(repeat['evaluation']['nll']-n['evaluation']['nll'])
    write(out/'summary.json',dict(restart_difference=err,passed=err<1e-3,total_profile_starts=len(r.attempts),
        new_profile_starts=len(r.attempts)-len(prior),objective_calls=sum(a['optimizer_evaluations'] for a in r.attempts),
        inference_tier='approximate_recast',global_pvalue=None,local_pvalue=None))
    if err>=1e-3:raise ArithmeticError('Different tag-division restart disagrees')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--bank',type=Path,required=True)
    p.add_argument('--previous',type=Path,required=True);a=p.parse_args();main(a.output,a.bank,a.previous)
