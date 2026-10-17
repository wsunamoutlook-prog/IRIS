"""Coverage inventory: every finite Lorentz slot, not only familiar seeds."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import argparse,csv
from collections import Counter
import numpy as np
from dm_discovery.fermion_space import local_slots,slot_block,FermionSpace,compile_space
from dm_discovery.amplitude_space import ElasticPoint,ContactSpec,contact_matrix
from dm_discovery.f_matching import matching_audit
from dm_discovery.f_nuclear import write,sha
from dm_discovery.physics import MN_GEV
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.on_shell_contacts import reduce_contact
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    write(a.output/'protocol.json',dict(runner_sha256=sha(Path(__file__)),amplitude_relative_tolerance=2e-12,
        deltas_keV=[0,350,-100],matching_free_nucleon_tolerance=.10,
        spanning_argument='Complete 16 Clifford matrices on each line; all k,l,q monomials through degree2; all metric and epsilon invariant contractions. Redundant before EOM/Fierz/Schouten quotient; no independent rank claim.',
        actual_search_coverage='inventory only, not a fit',source_hash=source_fingerprint(ROOT)))
    rows=[];errors=[];slots=local_slots();point=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.3,cos_theta=.2)
    for i,t in enumerate(slots):
        b=slot_block(t,1000,.25);card=FermionSpace(name=f'slot{i}',reference_GeV=.25,blocks=(b,))
        a0=contact_matrix(ContactSpec(reference_GeV=.25,terms=(t,)),point)*.25**2*card.coefficient_GeV_minus2
        x=-point.t/.25**2;y=(point.s-(1000+MN_GEV)**2)/.25**2
        a1=card.coefficient_GeV_minus2*b.coupling('proton',x,y)*b.spin_matrix(point,.25);scale=max(np.linalg.norm(a0),np.linalg.norm(a1),1e-25);err=float(np.linalg.norm(a0-a1)/scale);errors.append(err)
        for delta in (0,350,-100):
            c=card.model_copy(update={'delta_keV':delta,'blocks':(slot_block(t,1000,.25,delta_keV=delta),)});row=dict(slot=i,dimension=t.operator_dimension,left=t.left,right=t.right,momenta=' '.join(t.momenta),pairs=str(t.pairs),epsilon=str(t.epsilon),s_power=t.s_power,t_power=t.t_power,delta_keV=delta,generated=True,matching_status=None,operators=None,nr_error=None,blocker=None)
            ward,reduced,steps=reduce_contact(t,1000,1000+delta*1e-6,MN_GEV,.25)
            if not ward:
                row.update(matching_status='certified_Ward_zero',operators='',blocker=None);rows.append(row);continue
            try:
                cc,reports=compile_space(c);audit=matching_audit(c,cc)
                row.update(matching_status='passed_free_nucleon_gate',operators=','.join(str(x) for x in sorted({v['operator'] for r in reports for v in r['terms']})),nr_error=audit['maximum_relative_error'])
            except (ValueError,ArithmeticError,NotImplementedError) as exc:row.update(matching_status='unresolved_or_unsupported',blocker=str(exc))
            rows.append(row)
        if i%100==0:print(i,len(slots),flush=True)
    with (a.output/'capability_inventory.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    write(a.output/'slots.json',[t.model_dump(mode='json') for t in slots]);write(a.output/'amplitude_errors.json',errors)
    write(a.output/'summary.json',dict(status='passed' if max(errors)<2e-12 else 'failed',source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,
        redundant_slots=len(slots),independent_parameters=None,dimension_counts=dict(Counter(t.operator_dimension for t in slots)),maximum_amplitude_conversion_error=max(errors),
        matching_counts=dict(Counter(r['matching_status'] for r in rows)),total_matching_cases=len(rows),complete_nuclear_space=False))
if __name__=='__main__':main()
