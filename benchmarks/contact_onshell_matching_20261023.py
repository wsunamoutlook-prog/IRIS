"""Independent, no-data contact reduction and nuclear-bridge inventory."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from benchmarks.bootstrap_reference_20261023 import contact
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.contact_onshell import reduce_tensor,relation_record,regular_remainders,VERSION
from dm_discovery.contact_adapter import from_native,to_native,roundtrip_audit
from dm_discovery.local_contact_space import catalog
from dm_discovery.f_grammar import FCandidate,FBlock
from dm_discovery.f_matching import compile_nr,matching_audit,matrix_nr,OPS,point_qv,term
from dm_discovery.f_transitions import transition_qv
from dm_discovery.bootstrap_adapter import REGISTERED
from dm_discovery.physics import MN_GEV
from dm_discovery.search import source_fingerprint


def save(path,x):path.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output;out.mkdir(parents=True,exist_ok=False)
    protocol=dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        version=VERSION,inference_tier='synthetic_test',dataset_hash=None,global_pvalue=None,
        data_used=False,real_api_calls=0,likelihood_fits=0,
        amplitude_rtol=2e-10,amplitude_atol=2e-13,independent_NR_remainder_max=.10,
        benchmark_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        reference_sha256=hashlib.sha256((ROOT/'benchmarks/bootstrap_reference_20261023.py').read_bytes()).hexdigest(),
        masses_GeV=[1.,50.,1000.,100000.],splittings_keV=[0.,100.,-350.],
        claim='Constructive exact rewrite rules, finite independent numerical evidence; incomplete SCT quotient')
    save(out/'protocol.json',protocol)
    relations=[relation_record(t) for _,t in catalog()];save(out/'relations.json',relations)
    remainders=regular_remainders();save(out/'remainders.json',[dict(id=k,tensor=t.model_dump(mode='json')) for k,t in remainders])
    checks=[]
    for ma,mb,mn,w,z in ((3.,3.,1.,5.5,.27),(3.,3.2,1.,5.5,.27),(3.2,3.,1.,5.5,-.43),
                         (2.,2.4,.7,4.2,1.),(2.4,2.,.7,4.2,-1.),(3.,3.,1.,4.,1.)):
        point=TransitionPoint(m_chi=ma,m_chi_out=mb,m_target=mn,sqrt_s=w,cos_theta=z)
        ref=7.
        for key,t in catalog():
            def value(t):return contact(t,point)/ref**len(t.momenta)*(point.s/ref**2)**t.s_power*(point.t/ref**2)**t.t_power
            actual=value(t)
            expected=sum((leaf.coefficient(point,ref)*value(leaf.tensor) for leaf in reduce_tensor(t.model_dump_json())),np.zeros((4,4),complex))
            err=float(np.linalg.norm(actual-expected));norm=float(np.linalg.norm(actual))
            checks.append(dict(id=key,point=point.model_dump(),absolute_error=err,reference_norm=norm,
                               passed=err<=2e-13+2e-10*norm))
    save(out/'identity_checks.json',checks)
    print('exact-rewrite checks',len(checks),'failed',sum(not r['passed'] for r in checks),flush=True)
    rows=[]
    for index,(key,t) in enumerate(remainders):
        row=dict(id=key,tensor=t.model_dump(mode='json'),old_name=next((n for n in REGISTERED if term(n)==t),None),points=[])
        for m in protocol['masses_GeV']:
            for d in protocol['splittings_keV']:
                point=dict(mass_GeV=m,delta_keV=d)
                try:
                    card=FCandidate(name='inventory',mass_GeV=m,delta_keV=d,reference_GeV=.25,blocks=(FBlock(contact=t),))
                    check=roundtrip_audit(card)
                    coeff,reports=compile_nr(card);audit=matching_audit(card,coeff)
                    errors=[]
                    for q,v in ((.023,.0007),(.113,.0013),(.37,.0017)):
                        pp=transition_qv(m,q,v,d*1e-6) if d else point_qv(m,q,v)
                        expected=contact(t,pp)/card.reference_GeV**len(t.momenta)/(4*m*MN_GEV)
                        cs=coeff([-q*q])[0,:,0]/card.coefficient_GeV_minus2
                        actual=matrix_nr({op:cs[op-1] for op in OPS if op<=15},q,v)
                        err=float(np.linalg.norm(actual-expected)/max(np.linalg.norm(expected),1e-30));errors.append(err)
                    if max(errors)>.10:raise ArithmeticError('Independent Weyl NR remainder exceeds unchanged .10 gate')
                    point.update(status='passed_finite_matching',maximum_independent_remainder=max(errors),
                        native_remainder=audit['maximum_relative_error'],matching_reports=reports,
                        adapter_max_absolute_error=max(x['absolute_error'] for x in check['checks']))
                except NotImplementedError as exc:point.update(status='unsupported_physics',reason=str(exc))
                except ArithmeticError as exc:point.update(status='numerical_unresolved',reason=str(exc))
                row['points'].append(point)
        row['pilot_branches']=[b for b,d in (('elastic',0.),('endo',100.),('exo',-350.))
            if all(r['status']=='passed_finite_matching' for r in row['points'] if r['delta_keV']==d and r['mass_GeV'] in (1000.,100000.))]
        row['pilot_condition']='Two high-mass finite controls passed; EVERY actual DE point still must pass all native gates'
        rows.append(row)
        if (index+1)%8==0:print('matching inventory',index+1,'/',len(remainders),flush=True)
    save(out/'matching_inventory.json',rows)
    old={n:all(any(r['old_name']==n and r['pilot_branches'] for r in rows) for _ in [0]) for n in REGISTERED}
    summary=dict(status='passed' if all(r['passed'] for r in checks) and all(old.values()) else 'failed',
        protocol=protocol,identity_comparisons=len(checks),identity_failures=sum(not r['passed'] for r in checks),
        exact_all_mass_zero_relations=sum(r['exact_zero'] for r in relations),regular_remainders=len(remainders),
        counts_by_explicit_momenta=dict(Counter(len(t.momenta) for _,t in remainders)),
        matching_outcomes=dict(Counter(p['status'] for r in rows for p in r['points'])),
        eligible_by_branch={b:sum(b in r['pilot_branches'] for r in rows) for b in ('elastic','endo','exo')},
        old_nine_retained=old,complete_onshell_quotient=False,experimental_scores=False)
    save(out/'summary.json',summary);print(json.dumps(summary,indent=2),flush=True)
    if summary['status']!='passed':raise SystemExit(1)


if __name__=='__main__':main()
