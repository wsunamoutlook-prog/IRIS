"""Scientific run diagnostics; q is an in-sample likelihood improvement, not Z."""
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/aimplitude-local-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import json
import numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'benchmarks/local_assistant20_screen50_20261022';R=ROOT/'benchmarks/local_assistant20_refine3_20261022'
colors={'scalar':'#2972B6','fermion':'#A64497','vector':'#23866B'}
def main():
 screen=json.loads((S/'run/memory/round_20.json').read_text())['memory']
 sel=json.loads((R/'selection.json').read_text())['selected']
 fig,axes=plt.subplots(1,2,figsize=(11,4.6),layout='constrained')
 ax=axes[0];qs=[r['best']['q'] for r in screen]
 for row in screen:
  ax.scatter(row['round'],row['best']['q'],color=colors[row['family']],marker='o' if row['search_audit']['mode']=='explore' else 's',s=45 if row['search_audit']['mode']=='explore' else 23,zorder=3)
 ax.plot(range(1,21),np.maximum.accumulate(qs),color='#28323F',lw=1.4,label='Best so far')
 for family,label in [('scalar','Spin 0'),('fermion','Spin 1/2'),('vector','Spin 1')]:ax.scatter([],[],color=colors[family],s=35,label=label)
 ax.axvline(13,color='#68717E',lw=.8,ls=':');ax.text(12.7,.3,'First endothermic proposal',rotation=90,ha='right',va='bottom',fontsize=8,color='#5A626D')
 ax.set(xlabel='Assistant proposal round (50 DE points each)',ylabel=r'$q=2\Delta\log\mathrm{Lik}$',title='Fresh-memory screening',xlim=(.3,20.7),ylim=(0,10));ax.set_xticks([1,5,9,13,17,20]);ax.legend(loc='upper left',frameon=False,fontsize=8)
 run=R/'run';ids={};points={i:{} for i in (1,2,3)}
 for line in (run/'work.jsonl').read_text().splitlines():
  d=json.loads(line)
  if d['kind']!='de':continue
  if d['event']=='reserved':ids[d['key']]=d['identity']
  elif d['event']=='completed':
   ident=ids[d['key']];v=json.loads((run/f'work/de/{d["key"]}.json').read_text())['value'];points[ident['round']][ident['index']]=v['q'] if v['status']=='scored' else float('nan')
 ax=axes[1]
 for i,old in enumerate(sel,1):
  indices=sorted(points[i]);best=old['best']['q'];trace=[best]
  for j in indices:
   q=points[i][j]
   if np.isfinite(q):best=max(best,q)
   trace.append(best)
  p=json.loads((R/f'proposal_{i}.json').read_text())['candidates'][0]
  color=['#174E8A','#4B9CCC','#A64497'][i-1]
  ax.plot([0]+[j+1 for j in indices],trace,color=color,lw=1.6,label=f'Round {old["round"]}: {len(p["coordinates"])} free coordinates')
 ax.set(xlabel='Additional DE points',ylabel=r'Best $q$',title='Predeclared top-three refinement',xlim=(0,500));ax.legend(frameon=False,fontsize=8,loc='lower right')
 for ax in axes:ax.grid(alpha=.15);ax.spines[['top','right']].set_visible(False)
 fig.suptitle('Local assistant + deterministic evaluator | frozen LZ approximate recast',fontsize=12)
 fig.supxlabel('No historical candidate import; no live API; global p-value uncalibrated.',fontsize=9,color='#525D6B')
 for suffix in ('png','pdf'):fig.savefig(R/f'local_search_diagnostics.{suffix}',dpi=180)
 print(R/'local_search_diagnostics.png')
if __name__=='__main__':main()
