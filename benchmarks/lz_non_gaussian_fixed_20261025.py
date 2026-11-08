"""Paired FIXED-model response diagnostic, not a search or official fit.

Both sides condition on nominal gains and measured L/M charge-ratio means.
All normalization/tagging/remaining auxiliaries use the existing profile model.
EC uses the same charge redistribution assumption as before, applied BEFORE
detector fluctuations; it is explicitly not a calibrated EC tail distribution.
"""
import os
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
from pathlib import Path
import argparse,json,hashlib,time
import numpy as np
from scipy.special import logsumexp
from dm_discovery.lz_2d_approx import MomentResponse,gaussian_bins,anchor_efficiency
from dm_discovery.lz_response_latent import skew_quadrature
from dm_discovery.lz_ec_measured import LogTensor,line_ratio,line_log_kernel
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import JointLedger,runtime_config
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
from dm_discovery.search_nuclear import ContactForward,BANK_PATH
from dm_discovery.complete_nuclear import Bank
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from lz_eft2024_non_gaussian import EFTLatentResponse,ROOT,DATA
from three_spin_fixed_response_20261025 import cards
import lz_ec_measured as legacy

FROZEN={'gain1_z':0.,'gain2_z':0.,'L_z':0.,'M_z':0.}
def write(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def const_tensor(logs,d=2):
 c=np.zeros((7,)*d+logs.shape);c[(0,)*d]=logs
 return LogTensor.from_coefficients(c,d)

def ec_components(row,ratio):
 ph0,el,ions,vq,vi,cqi,vr,alpha=np.asarray(row,float)
 if not np.isfinite(ratio) or ratio<=0:raise ValueError('Positive finite EC ratio required')
 z,w=skew_quadrature(alpha)
 ne=np.clip(el+np.sqrt(vr)*z,0,ions) # same upstream quanta bound
 ph=ph0+el-ratio*ne;ne=ratio*ne
 if np.any(ph<=0):raise NotImplementedError('EC ratio leaves positive-quanta domain; no clipping or tail repair')
 p=el/ions;ve=p*p*vi;ce=p*cqi;vp=vq+ve-2*ce;cov=ce-ve
 vp2=vp+(1-ratio)**2*ve+2*(1-ratio)*cov;ve2=ratio**2*ve;cov2=ratio*(cov+(1-ratio)*ve)
 c=np.zeros((len(z),2,2));g1=.110;g2=34.5;d=.214;s=.338;eff=.70;se=.35
 c[:,0,0]=g1*g1*vp2+g1*ph*(1-g1+d*(1-d)/(1+d)**2+s*s/(1+d))
 c[:,1,1]=g2*g2*(ve2+ne*((1-eff)/eff+se*se/eff));c[:,0,1]=c[:,1,0]=g1*g2*cov2
 if np.any(np.linalg.eigvalsh(c)<=0):raise ArithmeticError('EC detector covariance')
 return np.c_[g1*ph,g2*ne],c,w

def ec_log_kernel(r,e,ratio,x,y,order=48):
 m,c,w=ec_components(r.parameters('ER',[e])[0],ratio)
 with np.errstate(divide='ignore'):lw=np.log(w)
 return logsumexp(gaussian_bins(m,c,x,10**y,order,logarithmic=True)+lw[:,None,None],axis=0)

def prepare(out,branch):
 out.mkdir(parents=True,exist_ok=False);cfg,inp,b,old,oldcards=legacy.context()
 r=EFTLatentResponse() if branch=='latent' else MomentResponse(ROOT/'benchmarks/lz_eft2024_response_20261025')
 v=legacy.ordinary(r,b,oldcards,(0.,0.),order=48)
 np.save(out/'ordinary.npy',v,allow_pickle=False)
 e=b['nr_energy'];ker=r.kernel('NR',e,b['x_edges'],b['y_edges'],order=48,logarithmic=True)
 ker=ker-logsumexp(ker,axis=(1,2),keepdims=True)+np.log(anchor_efficiency(e))[:,None,None]
 np.save(out/'nr.npy',ker,allow_pickle=False)
 rows=[]
 for iso,ls in inp['ec_lines'].items():
  for line in ls+([dict(mode='higher_low',energy_keV=35.5)] if iso=='I125' else []):
   ratio=line_ratio(r,inp,cfg,iso,line,0.,.9);fn=ec_log_kernel if branch=='latent' else line_log_kernel
   value=fn(r,line['energy_keV'],ratio,b['x_edges'],b['y_edges'],order=48)
   np.save(out/f'{iso}_{line["mode"]}.npy',value,allow_pickle=False)
   row=dict(isotope=iso,**line,charge_ratio=ratio,shape_assumption='existing beta charge redistribution, not measured EC tail')
   if branch=='latent':
    fine=fn(r,line['energy_keV'],ratio,b['x_edges'],b['y_edges'],order=96)
    active=fine>-700;rel=float(abs(np.exp(value[active])-np.exp(fine[active])).sum()/np.exp(fine[active]).sum())
    row['quadrature_relative_L1']=rel
    if rel>.002:raise ArithmeticError('EC bin quadrature unresolved')
   rows.append(row)
 manifest=dict(branch=branch,response_hash=r.sha256,frozen_parameters=FROZEN,EC=rows,
  implementation={str(p.relative_to(ROOT)):sha(p) for p in (Path(__file__),ROOT/'benchmarks/lz_eft2024_non_gaussian.py',ROOT/'src/dm_discovery/lz_response_latent.py')},
  outputs={p.name:sha(p) for p in out.glob('*.npy')},inference_tier='approximate_recast',official_reproduction=False,global_pvalue=None)
 write(out/'manifest.json',manifest);return manifest

def load(out):
 m=json.loads((out/'manifest.json').read_text())
 for name,h in m['implementation'].items():
  if sha(ROOT/name)!=h:raise ValueError('Changed diagnostic implementation')
 for name,h in m['outputs'].items():
  if sha(out/name)!=h:raise ValueError('Changed diagnostic template')
 return m

class FixedForward:
 def __init__(self,ker,hash_,b,bank):
  self.ker=ker;self.hash=hash_;self.base=object.__new__(ContactForward)
  self.base.grid=b['nr_energy'];self.base.acceptance=anchor_efficiency(b['nr_energy']);self.base.bank=bank
 def __call__(self,card):
  w,audit=self.base._weights(card);use=w>0
  v=logsumexp(self.ker[use]+np.log(w[use])[:,None,None],axis=0);total=logsumexp(v)
  audit.update(reference_selected_count=float(np.exp(total)*220*4710),signal_kernel_hash=self.hash)
  return const_tensor(v-total),audit,w

class FixedEvaluator(ThreeSpinEvaluator):
 def profile(self,engine,fixed,warm,label):
  return super().profile(engine,dict(FROZEN,**(fixed or {})),dict(warm or {},**FROZEN),label)

def fit(out,branch,templates):
 out.mkdir(parents=True,exist_ok=False);m=load(templates)
 cfg=JointConfig(arm='C',theory_scope='three_spin_contact',detector_response='eft2024_moments',point_budget=100)
 rt=runtime_config(cfg);ledger=JointLedger(out,rt);ev=FixedEvaluator(ROOT,rt,ledger)
 _,_,b,_,_=legacy.context();ker=np.load(templates/'nr.npy')
 bank=dict(ev.exp.bank);bank['ordinary']=const_tensor(np.load(templates/'ordinary.npy'));bank['lines']={}
 for iso,rs in ev.exp.bank['lines'].items():
  bank['lines'][iso]=[dict(row,tensor=const_tensor(np.load(templates/f'{iso}_{row["mode"]}.npy'),3 if row['shell'] else 2)) for row in rs]
 bank['hash']=digest(dict(parent=ev.exp.background_hash,diagnostic=m));ev.exp.bank=bank;ev.exp.background_hash=bank['hash']
 for kind,folder in (('neutron','sm_neutron_bank_v1_20261015'),('atmospheric','atmospheric_bank_v3_20261015')):
  tensors={}
  for name in ev.exp.manifests[kind]['outputs']:
   with np.load(ROOT/'benchmarks'/folder/name) as z:w=z['weights']
   use=w>0;v=logsumexp(ker[use]+np.log(w[use])[:,None,None],axis=0);tensors[Path(name).stem]=const_tensor(v-logsumexp(v))
  if kind=='neutron':ev.exp.nt=sorted(tensors.items())
  else:ev.exp.at=tensors
 ev.forwards={f:FixedForward(ker,digest(m),b,Bank(ROOT/BANK_PATH)) for f in ('scalar','fermion','vector')}
 ev.contract.update(detector_response='conditional_'+branch,kernel_hash=digest(m),background_hash=bank['hash'],
  auxiliary_and_template_hash=digest(dict(parent=ev.contract['auxiliary_and_template_hash'],diagnostic=m,frozen=FROZEN)))
 write(out/'contract.json',ev.contract);items,_=cards();result={}
 for label in ('fermion_endo','historical_D14'):
  item=items[label];row=ev.evaluate(item,item.card());write(out/(label+'.json'),row)
  result[label]={k:row.get(k) for k in ('status','q','reward','selected_signal_count','reference_selected_count','amplitude_scale','reason','fit')}
  print(json.dumps(dict(stage='fit',branch=branch,model=label,status=row['status'],q=row.get('q'))),flush=True)
 write(out/'summary.json',dict(inference_tier='approximate_recast',global_pvalue=None,official_reproduction=False,
  rows=result,counters=ledger.counters(),null_nll=ev.null['evaluation']['nll'] if ev.null else None,
  fixed_nuisance=FROZEN,physical_parameters_searched=False,event_hash=ev.exp.event_hash))

def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','fit']);p.add_argument('--branch',choices=['moments','latent'],required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--templates',type=Path);a=p.parse_args()
 v=json.loads((ROOT/'logs/validation_summary.json').read_text())
 if v['status']!='passed' or v['source_hash']!=source_fingerprint(ROOT):raise ValueError('Current full validation required')
 checks=json.loads((ROOT/'benchmarks/lz_non_gaussian_20261025/audit_v2/summary.json').read_text())
 if checks['status']!='numerical_checks_passed':raise ValueError('Response numerical validation required')
 if a.mode=='prepare':prepare(a.output,a.branch)
 else:fit(a.output,a.branch,a.templates)
if __name__=='__main__':main()
