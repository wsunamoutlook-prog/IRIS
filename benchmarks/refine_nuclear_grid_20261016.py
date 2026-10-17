"""Numerical table refinement from unchanged density inputs; no data fitting."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse,json
from pathlib import Path
import numpy as np
from nuclear_density_reference import run_reference,ORIGINAL,BINARIES
from complete_nuclear_20261016 import table
from dm_discovery.complete_nuclear import Bank,VERSION
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import HBARC_GEV_FM
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--model',choices=['gcn','jj55'],required=True);a=p.parse_args()
    parent=ROOT/'benchmarks'/('complete_nuclear_gcn_v3_20261016' if a.model=='gcn' else 'complete_nuclear_jj55_v1_20261016');bank=Bank(parent)
    failures=json.loads((ROOT/'benchmarks/scattering_response_points_v1_20261016/checks.json').read_text())
    intervals=sorted({(5*np.floor(r['energy_keV']/5),5*np.floor(r['energy_keV']/5)+5) for r in failures if not r['passed']})
    extra=np.unique(np.concatenate([np.arange(lo,hi+.001,.03125) for lo,hi in intervals]));extra=np.setdiff1d(extra,bank.energy)
    # These new validation points are not table nodes and were not used in the
    # failed candidate check; the refinement tolerance is unchanged.
    checks=np.unique(np.concatenate([np.arange(lo+.01317,hi,.097) for lo,hi in intervals]))
    energy=np.unique(np.r_[bank.energy,extra]);a.output.mkdir(parents=True,exist_ok=False)
    write(a.output/'protocol.json',dict(source_hash=source_fingerprint(ROOT),runner_sha256=sha(Path(__file__)),parent_bank_hash=bank.hash,
        intervals_keV=[list(x) for x in intervals],step_keV=.03125,validation_energies_keV=checks.tolist(),
        scope='Refine whole 5-keV cells containing failed off-grid comparisons; same raw GCN/JJ55 density files, halo and detector',
        matrix_relative_tolerance=.003,matrix_absolute_tolerance=2e-7,required_candidate_rate_tolerance=.001))
    BINARIES['export17']=ROOT/'.runtime/dmscatter-isospin-reference-20261016/bin/dmscatter'
    arrays={'energy':energy};ledger=[];validation=[]
    for iso in nuclei('Xe'):
        A=iso['A']
        if A not in bank.W:continue
        n=iso['nuclear_mass_GeV'];b=np.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        ctrl=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
        raw,meta=run_reference(a.output,f'{A}_new','export17',ORIGINAL/'targets/Xe'/f'xe{A}{a.model}.dres','ws',54,A-54,np.r_[extra,checks]*n/(A*.938272),ctrl)
        ledger.append(meta);W=table(raw);merged=np.zeros((len(energy),8,2,2));merged[np.searchsorted(energy,bank.energy)]=bank.W[A];merged[np.searchsorted(energy,extra)]=W[:len(extra)];arrays[str(A)]=merged
        predicted=np.array([np.interp(checks,energy,v) for v in merged.reshape(len(energy),-1).T]).T.reshape(len(checks),8,2,2)
        for i,E in enumerate(checks):
            for k in range(8):
                err=float(np.max(abs(predicted[i,k]-W[len(extra)+i,k])));scale=float(np.max(abs(W[len(extra)+i,k])))
                validation.append(dict(A=A,E=float(E),response=k,error=err,scale=scale,passed=err<=2e-7+.003*scale))
        print(A,flush=True)
    np.savez_compressed(a.output/'responses.npz',**arrays);write(a.output/'reference_calls.json',ledger)
    passed=all(r['passed'] for r in validation)
    write(a.output/'manifest.json',dict(status='passed' if passed else 'failed',version=VERSION,evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        inference_tier='synthetic_test',dataset_hash=None,nuclear_model=a.model,grid_revision='adaptive-0.03125-in-failed-5keV-cells',parent_bank_hash=bank.hash,
        outputs={'responses.npz':sha(a.output/'responses.npz')},validation=validation,reference_comparisons=0,reference_calls=len(ledger),
        formula_validation_parent=str(parent/'manifest.json'),absent=[124,126],physical_error_certified=False))
    if not passed:raise SystemExit('Refined matrix interpolation failed')
