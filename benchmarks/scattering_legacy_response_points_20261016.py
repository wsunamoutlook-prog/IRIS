"""Finalist-only interpolation audit under the retained hybrid nuclear model."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse,json
from pathlib import Path
import numpy as np
from nuclear_density_reference import run_reference,ORIGINAL,BINARIES
from complete_nuclear_20261016 import table
from dm_discovery.complete_nuclear import Bank,response,SPINS
from dm_discovery.scalar_space import ScalarSpace,compile_space as sf
from dm_discovery.fermion_space import FermionSpace,compile_space as ff
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import HBARC_GEV_FM,KEV_GEV,vmin,eta,helm_squared
from dm_discovery.f_nuclear import velocity_moment,write,sha
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    parents=ROOT/'benchmarks/scattering_legacy_recheck_v1_20261016/results.json';rows=json.loads(parents.read_text())
    cards={f"spin{x['spin']}_{x['branch']}":(ScalarSpace if x['spin']==0 else FermionSpace).model_validate(x['recheck']['candidate']) for x in rows if x['status']=='passed'}
    bank=Bank(ROOT/'benchmarks/complete_nuclear_gcn_refined_v1_20261016')
    extra=json.loads((bank.path/'protocol.json').read_text())['validation_energies_keV']
    e=np.unique(np.r_[np.linspace(10.125,699.875,48),150.125,200.125,225.125,246.125,271.125,300.125,350.125,400.125,500.125,extra])
    write(a.output/'protocol.json',dict(parent_sha256=sha(parents),runner_sha256=sha(Path(__file__)),source_hash=source_fingerprint(ROOT),
        nuclear_hash=bank.hash,relative_rate_tolerance=.001,energy_keV=e.tolist(),cards={k:c.model_dump(mode='json') for k,c in cards.items()},
        scope='Independent exact GCN density evaluations for all retained hybrid-model finalists; Helm M and zero even-Xe spin responses are retained model assumptions, not validated many-body truth'))
    BINARIES['export17']=ROOT/'.runtime/dmscatter-isospin-reference-20261016/bin/dmscatter';checks=[];ledger=[]
    for iso in nuclei('Xe'):
        A=iso['A'];n=iso['nuclear_mass_GeV'];q=np.sqrt(2*n*e*KEV_GEV);J=SPINS.get(A,0)
        if A in SPINS:
            b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
            ctrl=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
            raw,meta=run_reference(a.output,str(A),'export17',ORIGINAL/'targets/Xe'/f'xe{A}gcn.dres','ws',54,A-54,e*n/(A*.938272),ctrl)
            exact=table(raw);interp=bank.tables(A,e);ledger.append(meta)
        else:exact=np.zeros((len(e),8,2,2));interp=exact.copy()
        charge=np.array([A,108-A]);M=(2*J+1)/(16*np.pi)*helm_squared(q,A)[:,None,None]*np.outer(charge,charge)
        exact[:,0]=M;interp[:,0]=M
        for key,c in cards.items():
            scalar=isinstance(c,ScalarSpace);coeff=sf(c) if scalar else ff(c)[0];C=coeff(-q*q)
            if np.any(C[:,[2,11,14],:]):raise ValueError('Not a retained hybrid-response candidate')
            vm=vmin(e,c.mass_GeV,n,c.delta_keV);h=eta(vm,c.halo);v=velocity_moment(vm,c.halo)
            aa,bb=response(C,q,exact,J,0 if scalar else .5);expected=aa*h+bb*v
            aa,bb=response(C,q,interp,J,0 if scalar else .5);actual=aa*h+bb*v
            for i,E in enumerate(e):
                scale=max(actual[i],expected[i]);err=float(abs(actual[i]-expected[i])/scale) if scale else 0.
                checks.append(dict(candidate=key,A=A,E=float(E),positive=bool(scale),relative_error=err,passed=err<=.001))
    write(a.output/'checks.json',checks);write(a.output/'reference_calls.json',ledger)
    write(a.output/'summary.json',dict(status='passed' if all(x['passed'] for x in checks) else 'failed',inference_tier='synthetic_test',dataset_hash=None,
        source_hash=source_fingerprint(ROOT),candidates=len(cards),comparisons=len(checks),positive_rate_comparisons=sum(x['positive'] for x in checks),
        maximum_relative_error=max(x['relative_error'] for x in checks),reference_calls=len(ledger),many_body_error_certified=False))
    if not all(x['passed'] for x in checks):raise SystemExit('Finalist interpolation check failed; numerical unresolved')
