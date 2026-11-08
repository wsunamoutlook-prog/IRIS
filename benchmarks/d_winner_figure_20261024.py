"""Display completed fixed-point checks, not a new search or data fit."""
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/aimplitude-d-mpl')
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

out=Path(__file__).resolve().parent/'D_resume_audit_20261024'
report=json.loads((out/'fixed_checks/summary.json').read_text())
spectra=json.loads((out/'fixed_checks/spectra.json').read_text())
fig,(a,b)=plt.subplots(1,2,figsize=(12,4.7),gridspec_kw={'width_ratios':[1.1,1]})
colors=['#b95d24','#1e768c','#62559d']
for name,label,color in zip(['D_exact','C_at_D_kinematics','C_exact'],
    ['D: 25 terms, D masses','C: 1 term, D masses','C: 1 term, C masses'],colors):
    x=np.array(spectra[name]['grid']);p=np.array(spectra[name]['accepted_probability'])
    a.plot(x,p/np.gradient(x),label=label,color=color,lw=2)
a.set(xlim=(230,290),xlabel='True nuclear recoil energy [keV]',ylabel='Accepted signal probability density [1/keV]',
      title='Kinematics narrow the selected spectrum')
a.legend(frameon=False,fontsize=9);a.grid(alpha=.18)
names=['D_exact','D_constant_F','C_at_D_kinematics','C_exact','D_at_C_kinematics']
labels=['D original','D, constant F only','C at D masses','C original','D at C masses']
q=[report['rows'][n]['q'] for n in names];y=np.arange(len(q))
b.scatter(q,y,s=70,color=['#b95d24','#b95d24','#1e768c','#62559d','#888888'])
for yi,qi in zip(y,q):b.text(qi+.035,yi,f'{qi:.5f}',va='center',fontsize=9)
b.set(yticks=y,yticklabels=labels,xlim=(7.1,9.47),xlabel=r'$q=2(\log L_{\rm fit}-\log L_{\rm null})$',
      title='Fixed-point checks; nuisance parameters refitted')
b.invert_yaxis();b.grid(axis='x',alpha=.18)
for ax in (a,b):
    ax.spines[['top','right']].set_visible(False)
fig.text(.5,.025,'Conditional approximate recast. Identical data and background model. No global significance assigned.',
         ha='center',fontsize=9,color='#444444')
fig.tight_layout(rect=(0,.07,1,1))
fig.savefig(out/'D_winner_diagnosis.png',dpi=180)
fig.savefig(out/'D_winner_diagnosis.pdf')
