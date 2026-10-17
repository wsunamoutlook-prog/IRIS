"""Exact Clifford reduction certificate and finite scalar grammar audit."""
from pathlib import Path
from functools import lru_cache
import argparse,json
import numpy as np
import sympy as s
from dm_discovery.scalar_space import *
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.f_matching import point_qv
from dm_discovery.f_transitions import transition_qv
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.f_nuclear import write,sha
ROOT=Path(__file__).resolve().parents[1]

def symbolic():
    n,z,d,k2,t,ms,L=s.symbols('n z d k2 t ms L',nonzero=True)
    # a=slash(p4), b=slash(p2), k=slash(p1+p3); order a < k < b.
    order={'a':0,'k':1,'b':2};sq={'a':n*n,'b':n*n,'k':k2}
    dots={frozenset(('a','b')):n*n-t/2,frozenset(('a','k')):(z+d)/2,frozenset(('b','k')):(z-d)/2}
    @lru_cache(None)
    def reduce(w,g5):
        if not w:return s.Matrix([1,0])
        if w[0]=='a':return n*reduce(w[1:],g5)
        if w[-1]=='b':return (-n if g5 else n)*reduce(w[:-1],g5)
        for i in range(len(w)-1):
            a,b=w[i:i+2]
            if a==b:return sq[a]*reduce(w[:i]+w[i+2:],g5)
            if order[a]>order[b]:
                return -reduce(w[:i]+(b,a)+w[i+2:],g5)+2*dots[frozenset((a,b))]*reduce(w[:i]+w[i+2:],g5)
        if w==('k',):return s.Matrix([0,1])
        raise AssertionError(w)
    # Dslash*gamma5 = -B, B=kslash lslash qslash-z qslash+d lslash.
    B={('k','a','a'):1,('k','a','b'):-1,('k','b','a'):1,('k','b','b'):-1,('a',):d-z,('b',):d+z}
    val=lambda words,g:sum((c*reduce(w,g) for w,c in words.items()),s.zeros(2,1)).applyfunc(s.simplify)
    da=-val(B,False);dv=-val(B,True)
    tensor={('k',)+w:-s.I*c for w,c in B.items()};dt=val(tensor,True)
    expected=[s.Matrix([2*n*z,-(4*n*n-t)]),s.Matrix([-2*n*d,t]),s.Matrix([-s.I*(k2*(4*n*n-t)-z*z+d*d),2*s.I*n*d])]
    assert all((a-b).applyfunc(s.simplify)==s.zeros(2,1) for a,b in zip((da,dv,dt),expected))
    # At D<=8 the two-index Clifford sector has only two-momentum tensors
    # and their duals. Certify all six explicitly, not just familiar examples.
    vectors={'k':{'k':1},'l':{'a':1,'b':1},'q':{'a':1,'b':-1}}
    tensor_relations=[]
    known={('k','l',False):[s.I*d,0],('k','q',False):[s.I*z,-2*s.I*n],('l','q',False):[-s.I*t,0],
           ('k','l',True):[s.I*d,-2*s.I*n],('k','q',True):[s.I*z,0],('l','q',True):[s.I*(4*n*n-t),0]}
    for (left,right,g5),target in known.items():
        words={}
        for a,ca in vectors[left].items():
            for b,cb in vectors[right].items():
                words[a,b]=words.get((a,b),0)+s.I*ca*cb/2
                words[b,a]=words.get((b,a),0)-s.I*ca*cb/2
        actual=val(words,g5);assert (actual-s.Matrix(target)).applyfunc(s.simplify)==s.zeros(2,1)
        tensor_relations.append(dict(left=left,right=right,gamma5=g5,coefficients=str(actual)))
    # Canonical polynomial quotient, d<=8. k2=2(ma^2+mb^2)-t;
    # DV/DA have coefficients already within {1,t,z} times S/P/V/A.
    R=s.zeros(4,6);R[:,:4]=s.eye(4)
    R[1,4]=2*s.I*n*d/(ms*L**2);R[3,4]=t/L**2
    R[0,5]=2*n*z/(ms*L**2);R[2,5]=-(4*n*n-t)/L**2
    cols=[];names=[]
    for entry in contact_slots(8):
        h=R[:,LABELS.index(entry['direction'])]*(-t/L**2)**entry['t_power']*(z/L**2)**entry['crossing_power']
        cols.append(s.Matrix([s.Poly(h[i],t,z).coeff_monomial(mon) for i in range(4) for mon in (1,t,z)]));names.append(entry)
    mat=s.Matrix.hstack(*cols);rank=mat.rank()
    assert rank==12 and len(cols)==14
    return dict(status='passed_exact_symbolic',relations=[str(x) for x in (da,dv,dt)],local_dimension_cutoff=8,
        raw_slots_per_nucleon=14,quotient_rank_per_nucleon=rank,real_diagonal_slots_per_nucleon=len(contact_slots(8,True)),
        proof='Clifford words reduced exactly by anticommutators and endpoint Dirac equations; complete finite momentum tensor generating set from 1806.01291 III A',
        limitations='fixed massive external nucleons, four-point local one-nucleon amplitude; no SM gauge completion, loops or nuclear completeness inferred',
        complete_two_momentum_tensor_reductions=tensor_relations,slots=names)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    write(a.output/'predeclared.json',dict(full_spin_backward_error=2e-12,scaled_NR=1e-4,physical_NR=.10,rank='exact symbolic',inference_tier='synthetic_test',runner_sha256=sha(Path(__file__))))
    exact=symbolic();write(a.output/'clifford_certificate.json',exact)
    rows=[];matching=[];unitarity=[]
    for delta in (0.,350.,-100.):
        for label in LABELS:
            c=ScalarSpace(name='certificate',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',max_dimension=9,terms=(ScalarTerm(direction=label),))
            for q,v in (((.0001,.00001) if not delta else (.005,.0001)),(.03,.001),(.25,.002),(.45,.002)):
                k=transition_qv(c.mass_GeV,q,v,delta*1e-6) if delta else point_qv(c.mass_GeV,q,v)
                b=regular_matrices(k,c.reference_GeV);R=reduction(k,c.reference_GeV);diff=b-scalar_chart(k)@R;scale=np.linalg.norm(abs(scalar_chart(k))@abs(R),axis=0)
                j=LABELS.index(label);err=float(np.linalg.norm(diff[:,j])/max(scale[j],1.));assert err<2e-12
                rows.append(dict(direction=label,delta_keV=delta,q=q,v=v,backward_error=err,
                    relative_error=float(np.linalg.norm(diff[:,j])/max(np.linalg.norm(b[:,j]),1e-30)),evaluation='regular matrix; no cancelling chart projection'))
            if label!='DT':matching.append(dict(direction=label,delta_keV=delta,scaled=matching_check(c,True),physical=matching_check(c)))
        # DA is the newly added, previously absent spin-orbit direction.
        c=ScalarSpace(name='DA',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',terms=(ScalarTerm(direction='DA'),))
        unitarity.append(dict(delta_keV=delta,check=unitarity_check(c)))
    write(a.output/'full_spin.json',rows);write(a.output/'matching.json',matching);write(a.output/'unitarity.json',unitarity)
    summary=dict(status='passed',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),inference_tier='synthetic_test',dataset_hash=None,
        local_d8_raw_slots_per_N=14,local_d8_independent_per_N=12,real_diagonal_d8_independent_per_N=6,
        maximum_backward_error=max(r['backward_error'] for r in rows),maximum_scaled_NR_error=max(r['scaled']['maximum_relative_error'] for r in matching),
        maximum_physical_NR_error=max(r['physical']['maximum_relative_error'] for r in matching),
        complete_nuclear_embedding=False,full_S_matrix_certificate=False)
    write(a.output/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
