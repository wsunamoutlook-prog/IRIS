"""Isolated EFT2024 latent branch. Not silently installed in the search.

Reuses the tested skew-recombination quadrature, now fed by unchanged upstream
EFT2024 parameters. Residual ion fluctuations and detection remain Gaussian
approximations, checked against exact GetQuanta + binomial reference events.
"""
from pathlib import Path
import hashlib,json
import numpy as np
from scipy.special import ndtr,ndtri
from scipy.optimize import brentq
from numpy.polynomial.hermite import hermgauss
from dm_discovery.lz_response_latent import LatentResponse,detector_components

VERSION='eft2024-latent-response-diagnostic-1'
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'benchmarks/lz_non_gaussian_20261025/response_v1'

class EFTLatentResponse(LatentResponse):
 def __init__(self,directory=DATA,*,panel_width=.125,suborder=6):
  super().__init__(directory,panel_width=panel_width,suborder=suborder)
  if self.manifest['source_commit']!='nest-541b6430dae6ea289cf110c99f174a9187f7fdee':raise ValueError('Unexpected upstream source')
  self.assumptions=(
   'Public EFT2024 quanta means/fluctuations and upstream GetQuanta default skewness.',
   'Non-Gaussian recombination retained; mean-ion approximation and Gaussian residual partition/detection remain.',
   'DPE=.214, SPE=.338, extraction=.70, SE=.35 are the frozen detector proxy; not full selection/maps.',
   'No independent extreme-tail calibration; NR outside AmBe calibration is extrapolation.',
  )
  identity=dict(parent=self.sha256,version=VERSION,implementation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
  self.sha256=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
  self.manifest=self.manifest|dict(branch_identity=identity,response_hash=self.sha256)

def conditional_components(response,kind,s1,step=1.,upper=None):
 """Flat true-energy mixture at fixed S1; do not impose the science ROI."""
 upper=upper or (200. if kind=='ER' else 330.)
 e=np.r_[np.arange(1.,upper,step),upper];dw=np.empty(len(e));dw[0]=(e[1]-e[0])/2;dw[-1]=(e[-1]-e[-2])/2;dw[1:-1]=(e[2:]-e[:-2])/2
 if isinstance(response,LatentResponse):
  weights=[];means=[];sds=[]
  for row,de in zip(response.parameters(kind,e),dw):
   m,c,w=detector_components(row,suborder=response.suborder,panel_width=response.panel_width)
   vx=c[:,0,0];dx=s1-m[:,0]
   weights.append(de*w*np.exp(-dx**2/(2*vx))/np.sqrt(2*np.pi*vx))
   means.append(m[:,1]+c[:,1,0]/vx*dx);sds.append(np.sqrt(c[:,1,1]-c[:,1,0]**2/vx))
  w=np.concatenate(weights);m=np.concatenate(means);sd=np.concatenate(sds);space='linear'
 else:
  m0,c=response.distribution(kind,e);vx=c[:,0,0];dx=s1-m0[:,0]
  w=dw*np.exp(-dx**2/(2*vx))/np.sqrt(2*np.pi*vx)
  m=m0[:,1]+c[:,1,0]/vx*dx;sd=np.sqrt(c[:,1,1]-c[:,1,0]**2/vx);space='log'
 if not np.isfinite(w).all() or w.sum()<=0:raise ArithmeticError('Unresolved conditional density')
 return w/w.sum(),m,sd,space

def band_statistics(response,kind,s1,step=1.,upper=None):
 w,m,sd,space=conditional_components(response,kind,s1,step,upper)
 p0=float(w@ndtr(-m/sd)) if space=='linear' else 0.
 if p0>1e-8:raise ArithmeticError('Nonpositive-S2 mass prevents high-S1 band comparison')
 def cdf(y):return float((w@ndtr(((10**y if space=='linear' else y)-m)/sd)-p0)/(1-p0))
 quantiles={str(q):brentq(lambda y:cdf(y)-q,1.,6.,xtol=1e-9) for q in (.1,.5,.9)}
 def mean(order):
  if space=='log':return float(w@m),0.
  z,v=hermgauss(order);value=m[:,None]+np.sqrt(2)*sd[:,None]*z;prob=w[:,None]*v/np.sqrt(np.pi)
  missing=float(prob[value<=0].sum())
  if missing>1e-8:raise ArithmeticError('Log-mean quadrature crosses unresolved S2=0 mass')
  return float(np.sum(prob*np.log10(np.where(value>0,value,1.)))/(1-missing)),missing
 avg,miss=mean(24);coarse,_=mean(12)
 if abs(avg-coarse)>1e-5:raise ArithmeticError('Conditional log mean not converged')
 event_cdf=cdf(3.966964)
 return dict(kind=kind,S1c=s1,mean=avg,q10=quantiles['0.1'],median=quantiles['0.5'],q90=quantiles['0.9'],
  event_CDF=event_cdf,event_CDF_equivalent_z=float(ndtri(event_cdf)) if 0<event_cdf<1 else None,paper_sigma_definition_confirmed=False,
  nonpositive_S2_mass=p0,mean_quadrature_error=abs(avg-coarse),omitted_GH_mass=miss,
  lower_width_distance=(3.966964-quantiles['0.5'])/((quantiles['0.5']-quantiles['0.1'])/ndtri(.9)))
