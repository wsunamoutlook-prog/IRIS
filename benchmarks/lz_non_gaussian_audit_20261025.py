"""Predeclared finite response audit. No use of science fits to tune response."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import json,csv,argparse,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.special import ndtri
from dm_discovery.lz_2d_approx import MomentResponse,gaussian_bins
from dm_discovery.lz_response_latent import detector_components
from lz_eft2024_non_gaussian import EFTLatentResponse,band_statistics,ROOT,DATA,VERSION

def write(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False,default=lambda v:v.item() if isinstance(v,np.generic) else str(v))+'\n')
def band_job(job):
 name,kind,s1=job
 r=EFTLatentResponse() if name=='latent' else MomentResponse(ROOT/('benchmarks/lz_eft2024_response_20261025' if name=='new_moments' else 'benchmarks/lz_2d_response_v1_20261010'))
 return dict(model=name,**band_statistics(r,kind,s1))
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=4);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False);r=EFTLatentResponse();start=time.time()
 protocol=dict(version=VERSION,response_hash=r.sha256,source_independent_checks='upstream exact quanta/binomial detector vs deterministic latent approximation',
  histogram_L1=.05,quadrature_bin_relative=.002,quadrature_total_relative_L1=.0002,
  populated_tail_tolerance='5 binomial standard errors plus 10% of reference probability; this tests a proxy at O(1e-2), not a 6-sigma tail',
  sigma_definition_confirmed=False,official_reproduction=False,global_pvalue=None)
 write(a.output/'protocol.json',protocol)
 data=list(csv.DictReader((DATA/'mc_histograms.csv').open()));bins=json.loads((DATA/'mc_bins.json').read_text());mc=[]
 for b in bins:
  k,e=b['kind'],b['energy_keV'];x=np.r_[-np.inf,b['x_edges'],np.inf];y=np.r_[-np.inf,b['linear_s2_edges'],np.inf]
  m,c,w=detector_components(r.parameters(k,[e])[0]);pred=np.einsum('i,ijk->jk',w,gaussian_bins(m,c,x,y,order=48));obs=np.zeros_like(pred)
  for z in data:
   if z['kind']==k and float(z['energy_keV'])==e:
    n=int(z['draws']);obs[int(z['xbin']),int(z['ybin'])]=int(z['count'])/n
  err=float(abs(pred-obs).sum());ref=float(obs[:,:5].sum());got=float(pred[:,:5].sum());tol=5*np.sqrt(ref*(1-ref)/n)+.1*ref
  row=dict(kind=k,energy_keV=e,histogram_L1=err,normalization=float(pred.sum()),tail_MC=ref,tail_latent=got,tail_tolerance=tol,
   passed=bool(err<=.05 and abs(pred.sum()-1)<1e-8 and abs(ref-got)<=tol))
  mc.append(row);np.savez_compressed(a.output/f'mc_{k}_{e:g}.npz',predicted=pred,observed=obs,x=x,y=y)
 write(a.output/'mc_validation.json',mc);print(json.dumps(dict(stage='mc',checks=mc)),flush=True)
 checks=[]
 for kind,energies in [('ER',[60.,70.,80.,90.,100.]),('NR',[50.,150.,200.,248.,269.9,300.])]:
  coarse=EFTLatentResponse(panel_width=.125 if kind=='ER' else .5);fine=EFTLatentResponse(panel_width=.0625 if kind=='ER' else .25)
  x=[500,525,550,575,600];y=np.linspace(3.85,4.15,13)
  u=coarse.kernel(kind,energies,x,y,order=24);v=fine.kernel(kind,energies,x,y,order=48);active=v>1e-12
  rel=float(np.max(abs(u[active]/v[active]-1))) if active.any() else 0.;l1=float(abs(u-v).sum()/v.sum())
  checks.append(dict(kind=kind,max_bin_relative_above_1e_minus12=rel,relative_total_L1=l1,passed=rel<=.002 and l1<=.0002))
 write(a.output/'quadrature.json',checks);print(json.dumps(dict(stage='quadrature',checks=checks)),flush=True)
 jobs=[(name,k,x) for name in ('old_moments','new_moments','latent') for k in ('ER','NR') for x in (100,200,300,400,500,540,600)]
 with ProcessPoolExecutor(max_workers=a.workers) as pool:bands=list(pool.map(band_job,jobs))
 raw=list(csv.DictReader((ROOT/'benchmarks/lz_non_gaussian_20261025/figure2_reference/curves.csv').open()))
 for b in bands:
  for key in ('mean','q10','q90'):
   rows=[z for z in raw if z['kind']==b['kind'] and z['curve']==key];xs=np.array([float(z['S1c']) for z in rows]);ys=np.array([float(z['log10S2c']) for z in rows])
   if b['S1c']<xs.min() or b['S1c']>xs.max():b['reference_'+key]=None;continue
   b['reference_'+key]=float(np.interp(b['S1c'],xs,ys));b['error_'+key]=b[key]-b['reference_'+key]
  b['reference_count']=sum('error_'+key in b for key in ('mean','q10','q90'))
  b['plot_agreement']=b['reference_count']==3 and all(abs(b['error_'+key])<(.02 if key=='mean' else .03) for key in ('mean','q10','q90'))
 write(a.output/'bands.json',bands)
 # Refine the conditional energy integral at the anomalous S1, not its tail law.
 grid=[]
 for k in ('ER','NR'):
  coarse=next(b for b in bands if b['model']=='latent' and b['kind']==k and b['S1c']==540)
  fine=band_statistics(r,k,540,step=.5)
  errs={key:abs(coarse[key]-fine[key]) for key in ('mean','q10','q90','event_CDF_equivalent_z')}
  grid.append(dict(kind=k,errors=errs,passed=max(errs.values())<.002))
 write(a.output/'energy_grid.json',grid)
 result=dict(protocol,status='numerical_checks_passed' if all(v['passed'] for v in mc+checks+grid) else 'checks_failed',
  mc=mc,quadrature=checks,energy_grid=grid,band_plot_passes={name:sum(b['plot_agreement'] for b in bands if b['model']==name) for name in ('old_moments','new_moments','latent')},
  band_plot_points_per_model=14,wall_seconds=time.time()-start,MC_draws=2400000,experimental_calibration=False)
 write(a.output/'summary.json',result);print(json.dumps(result),flush=True)
if __name__=='__main__':main()
