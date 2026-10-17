"""Finite grammar audit: every slot attempted, failures preserved, no fit score."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time
from collections import Counter
from dm_discovery.spin_one import contact_generators,VectorSpace,VectorTerm,compile_irreducible,matching_check
from dm_discovery.vector_matching import match_contact
from dm_discovery.fermion_space import local_slots,slot_block,FermionSpace,compile_space as fcompile
from dm_discovery.scalar_space import contact_slots,ScalarSpace,ScalarTerm,compile_space as scompile
from dm_discovery.f_grammar import Expression
from dm_discovery.f_nuclear import write
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]

def run(out):
    out.mkdir(parents=True,exist_ok=False);start=time.monotonic();source=source_fingerprint(ROOT)
    write(out/'protocol.json',dict(source_hash=source_fingerprint(ROOT),mass_GeV=1000,delta_keV=0,max_dimension=8,all_slots_attempted=True,fit_tolerance=2e-5,off_grid_tolerance=3e-5,terms_are_redundant=True,not_an_independent_structure_count=True,search_data_used=False))
    totals={};records=[]
    for spin,slots in ((0,contact_slots()),(.5,local_slots()),(1,list(contact_generators()))):
        counts=Counter()
        with (out/f'spin{spin}.jsonl').open('w') as f:
            for i,t in enumerate(slots):
                row=dict(slot=i,spin=spin,definition=t if spin==0 else t.model_dump(mode='json'))
                try:
                    if spin==0:
                        factors=[]
                        for key,power in (('x',t['t_power']),('y',t['crossing_power'])):
                            if power:factors.append(Expression(op='power',power=power,args=(Expression(op=key),)))
                        e=Expression(op='constant',value=1.) if not factors else factors[0] if len(factors)==1 else Expression(op='multiply',args=tuple(factors))
                        card=ScalarSpace(name='audit',mass_GeV=1000,terms=(ScalarTerm(direction=t['direction'],proton=e,neutron=e),));scompile(card)
                        report=dict(direction=t['direction']);extra=t['direction']=='DA'
                    elif spin==.5:
                        card=FermionSpace(name='audit',mass_GeV=1000,blocks=(slot_block(t,1000,.25),),reference_GeV=.25)
                        _,rr=fcompile(card);report=rr;extra=any(x['operator'] in (3,12,15) for r in rr for x in r['terms'])
                    else:
                        report=match_contact(t.model_dump_json(),1000,.25)
                        extra=any(x['current'][0]=='P' and x['current'][2]!=x['current'][1] for x in report['terms'])
                    row.update(status='matched_needs_consistent_nuclear_bank' if extra else 'matched_leading_candidate',matching=report)
                except (ValueError,ArithmeticError,NotImplementedError) as exc:row.update(status='unsupported_or_unresolved',reason=str(exc))
                counts[row['status']]+=1;f.write(json.dumps(row,allow_nan=False)+'\n');f.flush()
                if i%250==0:print(spin,i,dict(counts),flush=True)
        totals[str(spin)]=dict(slots=len(slots),counts=dict(counts))
    if source!=source_fingerprint(ROOT):raise RuntimeError('Source changed during audit; do not certify this run')
    write(out/'summary.json',dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,status='audit_completed_not_all_physics_supported',spins=totals,seconds=time.monotonic()-start,independent_structure_count=None,full_kinematic_certification=False,notes='Numerical leading matching only; matched slots still require physical-domain/full-amplitude and unitarity checks before scoring. Zero/small unresolved is not a certified symmetry zero.'))
    print(totals,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)
