"""Versioned masked-control diagnostic, no anomaly-driven response fitting.

Reuses measured gains, EC and disjoint veto/AC/MSSI likelihoods exactly once.
Model calibration curves are NOT independent Gaussian observations.
"""
import os
for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[n]='1'
from pathlib import Path
import argparse,json,hashlib
import numpy as np
from scipy.special import logsumexp,gammaln,xlogy
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.profile_refinement import refined_profile
from lz_non_gaussian_fixed_20261025 import (ROOT,FixedEvaluator,JointConfig,
    runtime_config,const_tensor,load,FROZEN)

BASE=ROOT/'benchmarks/lz_non_gaussian_20261025'
OUT=ROOT/'benchmarks/lz_calibration_control_20261025'
VERSION='calibration-control-diagnostic-2'

def write(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')

def engine_for(branch):
    rt=runtime_config(JointConfig(arm='C',theory_scope='three_spin_contact',detector_response='eft2024_moments',point_budget=100))
    ev=FixedEvaluator(ROOT,rt,None)
    if branch=='moments_profiled':return ev.exp.make(ev.dummy,rt.background),ev
    if branch not in ('moments','latent','exec_beta'):raise ValueError('Unknown response')
    version='v1' if branch=='moments' else 'v3'
    templates=OUT/'exec_beta_templates_v2' if branch=='exec_beta' else BASE/f'conditional_{branch}_templates_{version}'
    manifest=load(templates);bank=dict(ev.exp.bank)
    bank['ordinary']=const_tensor(np.load(templates/'ordinary.npy'))
    bank['lines']={iso:[dict(row,tensor=const_tensor(np.load(templates/f'{iso}_{row["mode"]}.npy'),3 if row['shell'] else 2)) for row in rows] for iso,rows in bank['lines'].items()}
    bank['hash']=digest(dict(parent=ev.exp.background_hash,diagnostic=manifest));ev.exp.bank=bank;ev.exp.background_hash=bank['hash']
    ker=np.load(templates/'nr.npy')
    for kind,folder in [('neutron','sm_neutron_bank_v1_20261015'),('atmospheric','atmospheric_bank_v3_20261015')]:
        tensors={}
        for name in ev.exp.manifests[kind]['outputs']:
            with np.load(ROOT/'benchmarks'/folder/name) as z:w=z['weights']
            use=w>0;v=logsumexp(ker[use]+np.log(w[use])[:,None,None],axis=0)
            tensors[Path(name).stem]=const_tensor(v-logsumexp(v))
        if kind=='neutron':ev.exp.nt=sorted(tensors.items())
        else:ev.exp.at=tensors
    return ev.exp.make(ev.dummy,rt.background),ev

def masks(engine,x_edges,scope):
    if scope not in ('controls_only','low_s1_science_plus_controls'):raise ValueError('Unknown mask')
    counts=engine.counts;keep=np.ones(len(counts),bool);s=engine.base.slices['science']
    nx=len(x_edges)-1;ny=(s.stop-s.start)//nx
    if nx*ny!=s.stop-s.start:raise ValueError('Grid mismatch')
    keep[s]=False
    if scope=='low_s1_science_plus_controls':keep[s]=np.repeat(np.asarray(x_edges[1:])<=300,ny)
    reserved=np.zeros(len(counts),bool);reserved[s]=np.repeat(np.asarray(x_edges[:-1])>=300,ny)
    if np.any(keep&reserved):raise AssertionError('Reserved-region leakage')
    return keep,reserved

def poisson_terms(n,mu):
    n=np.asarray(n,float);mu=np.asarray(mu,float)
    if np.any(mu<0) or np.any((mu==0)&(n>0)):raise ArithmeticError('Zero model support')
    return mu-xlogy(n,mu)+gammaln(n+1)

def diagnostics(engine,fit,keep,reserved):
    x=np.array([fit['evaluation']['parameters'][n] for n in engine.names]);mu,jac,comps=engine.prediction(x)
    terms=poisson_terms(engine.counts,mu);e=engine.evaluate(x)
    reconstructed=float(terms[keep].sum()+e['auxiliary_nll'])
    if abs(reconstructed-e['nll'])>1e-8:raise ArithmeticError('Masked NLL reconstruction failed')
    rows={}
    for name,sl in engine.base.slices.items():
        k=keep[sl];rows[name]=dict(included_bins=int(k.sum()),observed_train=int(engine.counts[sl][k].sum()),
            expected_train=float(mu[sl][k].sum()),train_poisson_nll=float(terms[sl][k].sum()),
            observed_withheld=int(engine.counts[sl][~k].sum()),expected_withheld=float(mu[sl][~k].sum()))
    # Columns with no data sensitivity are explicit; no arbitrary value is a prediction.
    norms=np.linalg.norm(jac[keep],axis=0);zero=[n for n,v in zip(engine.names,norms) if v==0]
    science=engine.base.slices['science'];delayed=engine.base.slices['delayed'];ny=56
    high=[]
    for j in range(11,17):
        name=f'er_science_{j}';col=jac[:,engine.index[name]]
        transfer=float(col[delayed].sum());n=int(engine.counts[delayed][j*ny:(j+1)*ny].sum())
        high.append(dict(parameter=name,delayed_observed_in_strip=n,delayed_transfer=transfer,
            conditional_zero_count_95_upper=float(-np.log(.05)/transfer) if n==0 and transfer>0 else None,
            upper_scope='Poisson n=0 conservative conditional bound, other backgrounds nonnegative, transfer held fixed; not a model-uncertainty interval'))
    return dict(reconstruction_error=reconstructed-e['nll'],samples=rows,zero_data_columns=zero,
        high_ER_control_sensitivity=high,reserved_observed=int(engine.counts[reserved].sum()),reserved_expected=float(mu[reserved].sum()),
        anomaly_bin=dict(index=888,observed=float(engine.counts[science][888]),expected=float(mu[science][888]),
            components={k:float(v[science][888]) for k,v in comps.items() if v[science][888]>1e-12}),
        warning='Held-out means are conditional point predictions, not calibrated leakage bounds. Response was NOT learned from the withheld events.')

def run(out,branch,scope):
    out.mkdir(parents=True,exist_ok=False)
    receipt=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if receipt['status']!='passed' or receipt['source_hash']!=source_fingerprint(ROOT):raise ValueError('Unvalidated production source')
    engine,ev=engine_for(branch)
    with np.load(ROOT/'benchmarks/amplitude_campaign_20261011/moment_baseline.npz') as z:x,y=z['x_edges'],z['y_edges']
    keep,reserved=masks(engine,x,scope);engine.keep=keep
    identity=dict(version=VERSION,branch=branch,scope=scope,keep=keep.tolist(),reserved=reserved.tolist(),
        source_hash=source_fingerprint(ROOT),implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        dataset_hash=engine.dataset_hash,event_hash=ev.exp.event_hash,parent_likelihood_hash=engine.likelihood_hash,
        auxiliary_counting='Every existing constraint once; no digitized model curve or postfit total as independent auxiliary',
        prospective_blind=False,physical_parameters_searched=False,real_API_calls=0,global_pvalue=None,inference_tier='approximate_recast')
    engine.likelihood_hash=digest(identity);write(out/'contract.json',identity)
    fixed={'signal_strength':0.}
    if branch!='moments_profiled':fixed.update(FROZEN)
    # No previous best-fit memory: start at declared initialization.
    warm=None;attempts=[]
    for tol in (1e-10,1e-12,1e-13):
        f=refined_profile(engine,fixed,warm=warm,max_evaluations=1500,objective_tolerance=tol)
        write(out/f'attempt_{len(attempts)+1}.json',f)
        attempts.append(dict(converged=f['converged'],kkt=f['kkt'],nll=f['evaluation']['nll'],evaluations=f['optimizer_evaluations']))
        if f['converged']:break
        warm=f['evaluation']['parameters']
    result=dict(contract=identity,attempts=attempts,status='converged' if f['converged'] else 'numerical_failure',fit=f)
    if f['converged']:result['diagnostics']=diagnostics(engine,f,keep,reserved)
    write(out/'result.json',result);print(json.dumps(dict(branch=branch,scope=scope,status=result['status'],attempts=attempts)),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--branch',choices=['moments','latent','moments_profiled','exec_beta'],required=True);p.add_argument('--scope',choices=['controls_only','low_s1_science_plus_controls'],required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output,a.branch,a.scope)
if __name__=='__main__':main()
