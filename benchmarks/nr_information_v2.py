#!/usr/bin/env python3
"""Exact low-CM-momentum Taylor information map of the certified elastic grammar.

This is a spin-resolved free-fermion jet and its kernel, not a completed map into
a nuclear NR operator library. Overall common masses are symbolic and positive.
The expansion requires |p| << min(m,n); coefficients are not experimental fits.
"""
import argparse
import hashlib
import json
from math import comb
from pathlib import Path
import sys
from fractions import Fraction
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from contact_certificate_v2 import PolynomialAmplitudes, add_scaled
from dm_discovery.amplitude_space import contact_generators
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.amplitude_space import ElasticPoint, ContactSpec, contact_matrix


def taylor_vector(raw, algebra, order):
    """Expand E^a/(E+m) with a=0,1, after the exact mass-shell reduction.

    rho=x^2+z^2. Through rho^2:
      1/(E+m)=1/(2m)-rho/(8m^3)+rho^2/(16m^5),
      E/(E+m)=1/2+rho/(8m^2)-rho^2/(16m^4).
    Spinor denominators are thereby removed consistently, including their jets.
    """
    m,n=algebra.fm,algebra.fn
    def series(mass,power):
        return ([1/(2*mass),-1/(8*mass**3),1/(16*mass**5)] if power==0 else
                [algebra.field.one/2,1/(8*mass**2),-1/(16*mass**4)])
    out={}
    for (spin,a,b,c,d,component),coef in raw.items():
        for i,cm in enumerate(series(m,a)):
            for j,cn in enumerate(series(n,b)):
                degree=i+j
                if c+d+2*degree>order:continue
                for k in range(degree+1):
                    key=(spin,c+2*k,d+2*(degree-k),component)
                    out[key]=out.get(key,0)+coef*cm*cn*comb(degree,k)
    return {k:v for k,v in out.items() if v}


def rank_and_kernel(vectors):
    pivots,independent,kernels={ },[],{}
    for idx,original in vectors.items():
        v=original.copy();combination={}
        for key,(pivot,expr) in pivots.items():
            value=v.get(key,0)
            if value:add_scaled(v,pivot,-value);add_scaled(combination,expr,value)
        if v:
            key=min(v);value=v[key]
            expr={idx:1/value};add_scaled(expr,combination,-1/value)
            pivots[key]=({k:c/value for k,c in v.items()},expr);independent.append(idx)
        else:
            relation={idx:1};add_scaled(relation,combination,-1)
            # Verify every null direction against uneliminated spin-matrix jets.
            check={}
            for j,c in relation.items():add_scaled(check,vectors[j],c)
            assert not check
            kernels[idx]={str(j):str(c) for j,c in relation.items()}
    return dict(rank=len(independent),nullity=len(vectors)-len(independent),
                independent_raw_indices=independent,exact_null_vectors=kernels,
                all_kernel_recompositions_zero=True)


def check_numeric_jets(all_jets, generators, out):
    """Compare to full independently evaluated canonical spinors and test convergence order."""
    tolerances=dict(momentum_ratio=2,expected_error_ratio_fractional_tolerance=.2,
                    masses_GeV=[3,2],momenta_GeV=[.08,.04,.02],cos_theta=.3)
    (out/'predeclared_jet_tolerances.json').write_text(json.dumps(tolerances,indent=2)+'\n')
    def value(c):
        def poly(p):return sum(float(a)*3**power[0]*2**power[1] for power,a in p.items())
        return poly(c.numer)/poly(c.denom)
    numeric={order:{idx:{key:value(c) for key,c in v.items()} for idx,v in jets.items()}
             for order,jets in all_jets.items()}
    rows=[]
    for order,jets in numeric.items():
        errors=[]
        for p in (.08,.04,.02):
            point=ElasticPoint(m_chi=3,m_target=2,momentum=p,cos_theta=.3)
            x,z=p*np.sqrt(1.3/2),p*np.sqrt(.7/2)
            angle=np.pi/2-np.arccos(.3)/2
            co,si=np.cos(angle/2),np.sin(angle/2);u=np.array([[co,-si],[si,co]]);r=np.kron(u,u)
            differences=[]
            for idx,v in jets.items():
                exact=r@contact_matrix(ContactSpec(reference_GeV=1,terms=(generators[idx],)),point)@r.T
                jet=np.zeros(16,complex)
                for (spin,a,b,component),c in v.items():jet[spin]+=c*x**a*z**b*(1j if component else 1)
                differences.extend(jet-exact.ravel())
            error=float(np.linalg.norm(differences));errors.append(error)
            rows.append(dict(order=order,p_GeV=p,all_36_spin_matrix_error_norm=error))
        expected=2**(order+1)
        ratio=errors[0]/errors[1]
        assert abs(ratio/expected-1)<.2,(order,ratio,expected)
    (out/'numeric_jet_convergence.json').write_text(json.dumps(rows,indent=2)+'\n')
    return rows


def exact_mass_specializations(all_jets):
    checks={}
    for m,n in ((1,1),(3,2)):
        def value(c):
            def poly(p):
                return sum(Fraction(int(a.numerator),int(a.denominator))*m**k[0]*n**k[1] for k,a in p.items())
            return poly(c.numer)/poly(c.denom)
        ranks=[]
        for order,jets in all_jets.items():
            fixed={i:{k:value(c) for k,c in v.items() if value(c)} for i,v in jets.items()}
            ranks.append(rank_and_kernel(fixed)['rank'])
        assert ranks==[2,8,18,30,36]
        checks[f'm={m},n={n}']=ranks
    return checks


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    algebra=PolynomialAmplitudes(None,None);generators=list(contact_generators())
    cert=json.loads((ROOT/'data/theory_certificates_v2/dirac_d8.json').read_text())
    raw={i:algebra.vector(generators[i]) for i in cert['independent_generator_indices']}
    orders={};all_jets={}
    for order in (0,1,2,3,4):
        jets={i:taylor_vector(v,algebra,order) for i,v in raw.items()}
        all_jets[order]=jets
        orders[order]=rank_and_kernel(jets)
        print('order',order,'rank',orders[order]['rank'],'nullity',orders[order]['nullity'],flush=True)
    convergence=check_numeric_jets(all_jets,generators,out)
    specialized=exact_mass_specializations(all_jets)
    result=dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',
                dataset_hash=None,coefficient_field='Q(m,n)',orders=orders,relativistic_dimension=36,
                momentum='symmetric CM x,z; degree is total powers of small spatial momenta',
                scope='elastic distinguishable massive Dirac free-spin amplitude jets; no nuclear or experimental rank claim',
                normalisation='raw Lorentz tensors; coefficients carry their physical mass dimensions',
                numeric_jet_convergence=convergence,
                exact_mass_specializations=specialized,
                elapsed_seconds=time.monotonic()-start)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    for path in (Path(__file__),Path(__file__).with_name('contact_certificate_v2.py')):
        (out/path.name).write_bytes(path.read_bytes())
    (out/'script_hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()
         for p in out.glob('*.py')},indent=2)+'\n')


if __name__=='__main__':main()
