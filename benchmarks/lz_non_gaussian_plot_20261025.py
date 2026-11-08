"""Plot saved response checks, with independent official-figure references."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse,csv,json
import numpy as np
from scipy.special import ndtr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from lz_eft2024_non_gaussian import ROOT,EFTLatentResponse,conditional_components
from dm_discovery.lz_2d_approx import MomentResponse
BASE=ROOT/'benchmarks/lz_non_gaussian_20261025'

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 rows=json.loads((BASE/'audit_v2/bands.json').read_text());direct=json.loads((BASE/'full_nest_audit_v1/comparisons.json').read_text())
 refs=list(csv.DictReader((BASE/'figure2_reference/curves.csv').open()))
 colors={'old_moments':'#85919b','new_moments':'#ca8614','latent':'#087e8b','full_nest':'#9548a2'}
 names={'old_moments':'Old WS2024 moments','new_moments':'EFT2024 moments','latent':'EFT2024 non-Gaussian','full_nest':'Direct public NEST'}
 fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
 for ax,kind in zip(axes[0],('ER','NR')):
  for key,style in [('mean','-'),('q10','--'),('q90','--')]:
   rr=[z for z in refs if z['kind']==kind and z['curve']==key]
   ax.plot([float(z['S1c']) for z in rr],[float(z['log10S2c']) for z in rr],color='#182730',ls=style,lw=2,label='Published Fig. 2 (read from PDF)' if key=='mean' else None)
  for model in ('new_moments','latent','full_nest'):
   rr=([z for z in direct if z['kind']==kind and z['halfwidth']==10] if model=='full_nest' else [z for z in rows if z['kind']==kind and z['model']==model and z['S1c']<=540])
   for key,style in [('mean','-'),('q10','--'),('q90','--')]:
    ax.plot([z['S1c'] for z in rr],[z[key] for z in rr],color=colors[model],ls=style,lw=1.3,label=names[model] if key=='mean' else None)
  ax.set(xlim=(95,545),xlabel='S1c [phd]',ylabel='log10(S2c / phd)',title=kind+' calibration band: mean and 10/90%')
  ax.grid(alpha=.16);ax.legend(fontsize=7.5,loc='lower right')
 ax=axes[1,0]
 for model in ('old_moments','new_moments','latent'):
  rr=[z for z in rows if z['kind']=='ER' and z['model']==model and z['S1c']<=540]
  xx=[z['S1c'] for z in rr]
  ax.plot(xx,[z['error_q10'] for z in rr],'-o',ms=3,color=colors[model],label=names[model])
  ax.plot(xx,[z['error_q90'] for z in rr],'--',color=colors[model])
 ax.axhspan(-.03,.03,color='#087e8b',alpha=.09,label='Predeclared plot tolerance')
 ax.axhline(0,color='k',lw=.6);ax.set(xlabel='S1c [phd]',ylabel='Model minus published log10(S2c)',title='ER width discrepancy remains (solid: lower, dashed: upper)')
 ax.legend(fontsize=7.5);ax.grid(alpha=.16)
 ax=axes[1,1];yy=np.linspace(3.94,4.95,100);saved=[]
 for name in ('new_moments','latent'):
  r=EFTLatentResponse() if name=='latent' else MomentResponse(ROOT/'benchmarks/lz_eft2024_response_20261025')
  w,m,s,space=conditional_components(r,'ER',540.,step=.5)
  cdf=np.array([w@ndtr(((10**y if space=='linear' else y)-m)/s) for y in yy])
  ax.semilogy(yy,cdf,color=colors[name],lw=2,label=names[name]);saved.append(dict(model=name,y=yy.tolist(),cdf=cdf.tolist()))
 ax.axvline(3.966964,color='#b85232',ls=':',label='Observed event coordinate')
 ax.set(xlabel='log10(S2c / phd)',ylabel='Conditional ER cumulative probability',ylim=(1e-18,1),title='Tail prediction changes; no measured tail probability')
 ax.grid(alpha=.16);ax.legend(fontsize=7.5,loc='lower right')
 fig.suptitle('Public-response validation: closer central bands do not validate the extreme tail',fontsize=13)
 fig.savefig(a.output/'response_comparison.png',dpi=180);plt.close(fig)
 (a.output/'tail_plot_data.json').write_text(json.dumps(saved,indent=2)+'\n')
if __name__=='__main__':main()
