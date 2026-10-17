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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from contact_certificate_v2 import PolynomialAmplitudes, add_scaled
from dm_discovery.amplitude_space import contact_generators
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint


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


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    algebra=PolynomialAmplitudes(None,None);generators=list(contact_generators())
    cert=json.loads((ROOT/'data/theory_certificates_v2/dirac_d8.json').read_text())
    raw={i:algebra.vector(generators[i]) for i in cert['independent_generator_indices']}
    orders={}
    for order in (0,1,2,3,4):
        jets={i:taylor_vector(v,algebra,order) for i,v in raw.items()}
        orders[order]=rank_and_kernel(jets)
        print('order',order,'rank',orders[order]['rank'],'nullity',orders[order]['nullity'],flush=True)
    result=dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',
                dataset_hash=None,coefficient_field='Q(m,n)',orders=orders,relativistic_dimension=36,
                momentum='symmetric CM x,z; degree is total powers of small spatial momenta',
                scope='elastic distinguishable massive Dirac free-spin amplitude jets; no nuclear or experimental rank claim',
                normalisation='raw Lorentz tensors; coefficients carry their physical mass dimensions',
                elapsed_seconds=time.monotonic()-start)
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    for path in (Path(__file__),Path(__file__).with_name('contact_certificate_v2.py')):
        (out/path.name).write_bytes(path.read_bytes())
    (out/'script_hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()
         for p in out.glob('*.py')},indent=2)+'\n')


if __name__=='__main__':main()
