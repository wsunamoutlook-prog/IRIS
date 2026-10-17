"""Render verified results; never recalculate or edit a ranking by hand."""
from pathlib import Path
import csv,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from amplitude_lz_campaign import ROOT,write,sha
from dm_discovery.search import source_fingerprint

OUT=ROOT/'benchmarks/lz_ec_measured_final_v2_20261012'
REVIEW=ROOT/'benchmarks/lz_ec_measured_review_20261012'
OLD=ROOT/'benchmarks/lz_ec_rare_20261012'
s=json.loads((OUT/'summary.json').read_text());a=json.loads((REVIEW/'checks.json').read_text())
d=json.loads((REVIEW/'diagnostics.json').read_text());env=json.loads((REVIEW/'auxiliary_envelope.json').read_text())
assert s['status']=='completed' and all(x['status']=='passed' for x in (a,d,env))
assert s['source_hash']==source_fingerprint(ROOT)
rows=[]
for r in s['results']:
    old=json.loads((OLD/'EC_q0p9'/r['candidate']/'result.json').read_text())
    # The old report's q0 is stored as its descriptive profile improvement.
    oq=old.get('q0',old.get('q0_uncalibrated'))
    if oq is None:
        oq=2*(old['null_nll']-old['best_nll'])
    rows.append(dict(variant=r['variant'],candidate=r['candidate'],old_q0=oq,new_q0=r['q0'],
        old_selected_signal=old['selected_signal'],new_selected_signal=r['selected_signal'],
        old_coupling=r['reference_coupling'],new_coupling=r['coupling'],
        coupling_change_percent=100*(r['coupling']/r['reference_coupling']-1),
        coupling_units='dimensionless g_chi' if 'vector' in r['candidate'] else 'GeV^-2 card normalization',
        mass_and_delta_and_F='fixed',inference_tier='approximate_recast',global_pvalue='null'))
def csvfile(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
csvfile(REVIEW/'candidate_comparison.csv',rows)
background=[]
for v,x in a['nulls'].items():
    background.append(dict(variant=v,Xe124_selected=x['selected_counts']['Xe124'],I125_selected=x['selected_counts']['I125'],
        EC_candidate_cell=sum(x['candidate_cell'][n] for n in ('Xe124','I125')),
        EC_known_window=sum(x['known_event_window_counts'][n] for n in ('Xe124','I125')),
        gain1_pull=x['parameters']['gain1_z'],gain2_pull=x['parameters']['gain2_z'],L_pull=x['parameters']['L_z'],M_pull=x['parameters']['M_z'],
        extra_survival=x['parameters'].get('extra_survival','not_fitted'),low_survival=x['parameters'].get('low_survival','shared_or_not_fitted')))
csvfile(REVIEW/'background_comparison.csv',background)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(12.8,4.9),layout='constrained')
labels=['Constant, delta=300 keV','Constant, delta=350 keV','Elastic, t dependent','Elastic, vector']
rr=[r for r in rows if r['variant']=='activity_selection'];idx=np.arange(4)
axes[0].barh(idx+.17,[r['old_q0'] for r in rr],height=.31,color='#a6b9c9',label='Previous fixed EC response')
axes[0].barh(idx-.17,[r['new_q0'] for r in rr],height=.31,color='#007f73',label='Measured nuisances + source activity')
axes[0].set_yticks(idx,labels);axes[0].invert_yaxis();axes[0].set_xlabel('Uncalibrated profile improvement q0')
axes[0].set_title('Same four amplitude cards');axes[0].legend(frameon=False,fontsize=9,loc='lower right')
ratios=[.8,.9,1.];vnames=['high_charge_0p8','activity_selection','high_charge_1p0']
fit=[next(r['EC_known_window'] for r in background if r['variant']==v) for v in vnames]
envelope=[max(r['expected_ec'] for r in env['records'] if r['region']=='window' and r['high_charge_ratio']==q) for q in ratios]
axes[1].semilogy(ratios,fit,'o-',color='#007f73',label='Background-only fit')
axes[1].semilogy(ratios,envelope,'s--',color='#bd673d',label='Auxiliary pull radius 2; survival = 1')
axes[1].axhline(1,color='#a64747',lw=1.2,label='One observed event in this window')
axes[1].set_xticks(ratios);axes[1].set_ylim(1e-5,2.5);axes[1].set_xlabel('Assumed high-energy EC charge ratio')
axes[1].set_ylabel('Expected EC events in known-event window');axes[1].set_title('Conditional EC leakage; fixed moment law')
axes[1].legend(frameon=False,fontsize=8,loc='upper right',bbox_to_anchor=(1,.82))
fig.suptitle('LZ public-measurement update | approximate recast',fontsize=15)
fig.text(.5,-.06,'Window: S1c >= 450 phd, log10(S2c) <= 4. Ratios are assumptions; dashed curve is NOT a confidence upper limit.\nListed capture modes only. Extreme tails and missing selection maps remain uncalibrated.',ha='center',fontsize=9)
fig.savefig(REVIEW/'comparison.png',dpi=180,bbox_inches='tight');fig.savefig(REVIEW/'comparison.pdf',bbox_inches='tight');plt.close(fig)
write(REVIEW/'report_products.json',dict(source_hash=s['source_hash'],driver_hash=sha(__file__),
    products={p.name:sha(p) for p in [REVIEW/'candidate_comparison.csv',REVIEW/'background_comparison.csv',REVIEW/'comparison.png',REVIEW/'comparison.pdf']}))
