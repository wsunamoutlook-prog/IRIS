"""Algebraic generic-rank certificate; independently verify the actual spin map."""
import argparse,json
from pathlib import Path
import sympy as s
import numpy as np
from dm_discovery.amplitude_space import ElasticPoint,chart
from dm_discovery.schemas import digest
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint

def certificate():
    m,n,E,e,x,z=s.symbols('m n E e x z',positive=True)
    B=s.zeros(4)
    B[0,0]=2*m+2*z*z/(E+m);B[2,0]=2*s.I*x*z/(E+m)
    B[3,1]=2*s.I*z
    B[0,2]=2/n*(e*E-e*z*z/(E+m)+x*x)
    B[2,2]=-2*s.I*x*z*(E+e+m)/(n*(E+m));B[1,3]=2*x*(E+e)/n
    det=s.factor(B.det());expected=-16*x*x*z*z*(E+e)**2/n**2
    numerator=s.factor(s.together(det-expected)).as_numer_denom()[0]
    remainder=s.rem(numerator,E**2-m**2-x**2-z**2,E)
    assert s.simplify(remainder)==0
    rows=[]
    for mass,nn,p,c in ((3,2,2,.3),(1000,.939,.2,-.4),(1,1,1,.8)):
        k=ElasticPoint(m_chi=mass,m_target=nn,momentum=p,cos_theta=c);b=chart(k)
        # Spin-matrix vectorization changes normalization, not rank.
        normalized=b/np.linalg.norm(b,axis=0);rank=int(np.linalg.matrix_rank(normalized))
        assert rank==16
        rows.append(dict(m=mass,n=nn,p=p,z=c,rank=rank,condition=float(np.linalg.cond(normalized))))
    return dict(proof='det B_chi=-16*x^2*z^2*(E+e)^2/n^2; target determinant swaps m,n and has the same sign. det(B_chi kron B_N)=det(B_chi)^4 det(B_N)^4.',
        symbolic_mass_shell_remainder=str(remainder),generic_rank=16,
        assumptions='massive positive-energy distinguishable elastic spin-1/2 legs; x,z !=0; no P/C/CP projection',
        exceptional_loci=['threshold p=0','forward q=0','backward x=0'],
        coverage='all 4x4 external-spin matrices at a generic point; not a local-contact or SM/UV completeness proof',
        numeric_checks=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    r=certificate();root=Path(__file__).resolve().parents[1]
    r.update(source_hash=source_fingerprint(root),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=digest({'algebra':'symbolic-mass-shell'}))
    (a.output/'certificate.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
