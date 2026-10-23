from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

root=Path('/Users/sunwenrong/Desktop/AI WIMP/dm_discovery')
out=root/'docs/AImplitude_Technical_Note_20261016/figures'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':15,'mathtext.fontset':'dejavusans','pdf.fonttype':42,'ps.fonttype':42})
fig, ax=plt.subplots(figsize=(14,8.2))
fig.subplots_adjust(0,0,1,1)
ax.set(xlim=(0,14),ylim=(0,8.2));ax.axis('off')
green='#006B52';purple='#4338CA';brown='#9A431A';grey='#596675'
xs=[.18,4.88,9.58];w=4.24;h=2.70;top=4.85;bot=.90

def box(x,y,title,color,lines):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.015,rounding_size=.075',facecolor='white',edgecolor=color,linewidth=1.7))
    ax.add_patch(FancyBboxPatch((x+.025,y+h-.59),w-.05,.55,boxstyle='round,pad=0.005,rounding_size=.05',facecolor=color,edgecolor='none',alpha=.11))
    ax.text(x+.16,y+h-.31,title,ha='left',va='center',color=color,fontsize=16,weight='bold')
    for k,line in enumerate(lines):
        ax.text(x+w/2,y+h-.91-.385*k,line,ha='center',va='center',fontsize=14.4)

def arrow(p1,p2,color=grey,rad=0,style='-',lw=1.6):
    ax.add_patch(FancyArrowPatch(p1,p2,arrowstyle='-|>',mutation_scale=16,linewidth=lw,color=color,linestyle=style,connectionstyle=f'arc3,rad={rad}'))

box(xs[0],top,'1   States and native grammar',green,[
    r'DM spin $0,\,1/2,\,1$; target $p,n$',
    'Elastic / endothermic / exothermic',
    r'$\mathcal{M}_N=\sum_{a=1}^{4(2j+1)^2}F_a^N\mathcal{A}_a$',
    'Contact + registered poles / loops',
    'Frozen data, halo and physical gates'])
box(xs[1],top,'2   Agent proposal',purple,[
    'Choose support, F expressions,',
    'free parameters, bounds and seed',
    r'At least 25% exploratory proposals',
    'Every 20 rounds: optional family',
    'Validate before later registered use'])
box(xs[2],top,'3   Parameter optimization',green,[
    r'$m_a$: 1 GeV to 100 TeV, log scale',
    r'$\delta$: branch-specific coordinates',
    '25 population vectors; 19 generations',
    'Up to 500 points; 8 shared workers',
    'Preserve coefficient correlations'])
box(xs[2],bot,'4   Deterministic evaluation',green,[
    'Native validity, kinematics, population',
    'Matching + nuclear / detector response',
    'Hard finite-domain unitarity gate',
    'Checked at every scored point',
    'Unsupported / unresolved: no score'])
box(xs[1],bot,'5   Conditional LZ likelihood',brown,[
    r'$dR/dE_R\ \longrightarrow\ (\mathrm{S1c},\mathrm{S2c})$',
    'Science and disjoint control samples',
    'Profile normalization and nuisances',
    r'$r=q-0.05\,\mathcal{C}$; no novelty bonus',
    'Approximate recast; no global p-value'])
box(xs[0],bot,'6   Verified feedback / memory',purple,[
    'Scores, failures and gate witnesses',
    '2D residuals + binwise fit contribution',
    'Parameter boundaries and DE history',
    'Validated families + checkpoint ledger',
    'No model-weight training'])
arrow((xs[0]+w+.04,top+1.35),(xs[1]-.05,top+1.35))
arrow((xs[1]+w+.04,top+1.35),(xs[2]-.05,top+1.35))
arrow((xs[2]+w/2,top-.05),(xs[2]+w/2,bot+h+.06))
arrow((xs[2]-.06,bot+1.35),(xs[1]+w+.05,bot+1.35))
arrow((xs[1]-.06,bot+1.35),(xs[0]+w+.05,bot+1.35))
arrow((xs[0]+2.05,bot+h+.06),(xs[1]+1.95,top-.06),color=purple,rad=-.20)
ax.text(3.80,4.03,'next proposal + family feedback',color=purple,fontsize=13.5,ha='center')
arrow((xs[1]+3.0,bot+h+.06),(xs[2]+2.05,top-.06),rad=.13,style='--')
ax.text(8.38,3.99,'inner DE objective',color=grey,fontsize=13.5,ha='center')
ax.text(7,7.98,'One sequential proposal loop; parallel physics within each candidate',ha='center',va='center',fontsize=16,color=grey)
ax.text(7,.39,'500 proposal calls maximum  |  New F families compose supported primitives; unknown primitives remain pending',ha='center',fontsize=13,color=grey)
fig.savefig(out/'workflow_unified_20261019.pdf')
fig.savefig(out/'workflow_unified_20261019.png',dpi=160)
plt.close(fig)
print(out/'workflow_unified_20261019.pdf')
