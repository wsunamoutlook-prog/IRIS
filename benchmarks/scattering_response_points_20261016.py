"""Check candidate-level nuclear interpolation at independent off-grid points."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import argparse,json
from pathlib import Path
import numpy as np
from nuclear_density_reference import run_reference,ORIGINAL,BINARIES
from complete_nuclear_20261016 import table
from dm_discovery.complete_nuclear import Bank,response,SPINS
from dm_discovery.scalar_space import ScalarSpace,compile_space as scalar_coefficients
from dm_discovery.fermion_space import FermionSpace,compile_space as fermion_coefficients
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import HBARC_GEV_FM,KEV_GEV,vmin,eta
from dm_discovery.f_nuclear import velocity_moment,write,sha
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--results',type=Path,required=True);p.add_argument('--refined',action='store_true');p.add_argument('--historical-fermion-only',action='store_true');a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    rows=json.loads(a.results.read_text());selected={}
    for r in rows:
        b=r['best']
        if b and b['status']=='scored' and (r['spin'] not in selected or b['q']>selected[r['spin']]['q']):selected[r['spin']]=b
    cards={f"spin{spin}":(ScalarSpace if spin==0 else FermionSpace).model_validate(b['candidate']) for spin,b in selected.items()}
    if a.historical_fermion_only:cards.pop('spin0.5',None)
    old=json.loads((ROOT/'benchmarks/scattering_controls_v1_20261016/results.json').read_text())[0]['result']
    cards['historical_A14']=FermionSpace.model_validate(old['candidate'])
    energies=np.unique(np.r_[np.linspace(10.125,699.875,48),150.125,200.125,225.125,246.125,271.125,300.125,350.125,400.125,500.125])
    if a.refined:
        extra=json.loads((ROOT/'benchmarks/complete_nuclear_gcn_refined_v1_20261016/protocol.json').read_text())['validation_energies_keV']
        energies=np.unique(np.r_[energies,extra])
    tolerance=1e-3
    write(a.output/'protocol.json',dict(source_hash=source_fingerprint(ROOT),results_sha256=sha(a.results),runner_sha256=sha(Path(__file__)),
        relative_candidate_rate_tolerance=tolerance,energies_keV=energies.tolist(),
        refined=a.refined,historical_fermion_only=a.historical_fermion_only,candidate_cards={k:v.model_dump(mode='json') for k,v in cards.items()},scope='Independent off-grid exact density evaluations; sampled interpolation check, not all-energy or many-body error bound'))
    BINARIES['export17']=ROOT/'.runtime/dmscatter-isospin-reference-20261016/bin/dmscatter'
    checks=[];ledger=[]
    for model,folder in (('gcn','complete_nuclear_gcn_v3_20261016'),('jj55','complete_nuclear_jj55_v1_20261016')):
        if a.refined:folder=f'complete_nuclear_{model}_refined_v1_20261016'
        bank=Bank(ROOT/'benchmarks'/folder)
        for iso in nuclei('Xe'):
            A=iso['A']
            if A not in bank.W:continue
            n=iso['nuclear_mass_GeV'];b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
            ctrl=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
            raw,meta=run_reference(a.output,f'{model}_{A}','export17',ORIGINAL/'targets/Xe'/f'xe{A}{model}.dres','ws',54,A-54,energies*n/(A*.938272),ctrl)
            ledger.append(meta);exact=table(raw);interp=bank.tables(A,energies);q=np.sqrt(2*n*energies*KEV_GEV)
            for name,card in cards.items():
                scalar=isinstance(card,ScalarSpace);fn=scalar_coefficients(card) if scalar else fermion_coefficients(card)[0]
                c=fn(-q*q);vm=vmin(energies,card.mass_GeV,n,card.delta_keV);h=eta(vm,card.halo);v=velocity_moment(vm,card.halo)
                aa,bb=response(c,q,exact,SPINS.get(A,0),dm_spin=0 if scalar else .5);expected=aa*h+bb*v
                aa,bb=response(c,q,interp,SPINS.get(A,0),dm_spin=0 if scalar else .5);actual=aa*h+bb*v
                for i,E in enumerate(energies):
                    scale=max(expected[i],actual[i]);err=float(abs(actual[i]-expected[i])/scale) if scale else 0.
                    checks.append(dict(model=model,A=A,candidate=name,energy_keV=float(E),positive_rate=bool(scale),actual=float(actual[i]),expected=float(expected[i]),relative_error=err,passed=err<=tolerance))
        print(model,max(x['relative_error'] for x in checks if x['model']==model),flush=True)
    write(a.output/'checks.json',checks);write(a.output/'reference_calls.json',ledger)
    write(a.output/'summary.json',dict(status='passed' if all(x['passed'] for x in checks) else 'failed',source_hash=source_fingerprint(ROOT),inference_tier='synthetic_test',dataset_hash=None,
        comparisons=len(checks),positive_rate_comparisons=sum(x['positive_rate'] for x in checks),maximum_relative_error=max(x['relative_error'] for x in checks),reference_calls=len(ledger)))
    if not all(x['passed'] for x in checks):raise SystemExit('Candidate interpolation diagnostic failed; do not treat as physical exclusion')
