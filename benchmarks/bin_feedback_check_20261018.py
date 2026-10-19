"""Independently check saved Poisson terms, baseline scores and render diagnostics."""
import argparse
import json
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.stats import poisson
from dm_discovery.storage import write_json
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'benchmarks/bin_feedback_20261018/mixed_mock')
    a=p.parse_args();out=a.output.resolve();run=json.loads((out/'summary.json').read_text())
    old=json.loads((ROOT/'benchmarks/agent_readiness_20261018/real_chain/verification.json').read_text())
    assert run['status']=='completed' and run['counters']['real_api_calls']==0
    for k in ('dataset_hash','background_hash'):assert run['contract']['experiment'][k]==old['contract']['experiment'][k]
    rows=[];max_nll_error=0.;max_q_error=0.;bins=0
    for path in sorted((out/'work/physics').glob('*.json')):
        r=json.loads(path.read_text())
        if r['status']!='returned' or r['value']['status']!='scored':continue
        row=r['value'];d=row['fit_feedback'];q=0
        for s in d['samples']:
            keep=np.array(s['included']);n=np.array(s['observed'])[keep]
            mu=np.array(s['expected'])[keep];mu0=np.array(s['expected_null'])[keep]
            nll=-poisson.logpmf(n,mu);nll0=-poisson.logpmf(n,mu0)
            error=max(float(np.max(abs(nll-np.array(s['nll'],float)[keep]))),float(np.max(abs(nll0-np.array(s['nll_null'],float)[keep]))))
            max_nll_error=max(max_nll_error,error);assert error<1e-10
            dq=2*(nll0-nll);assert np.allclose(dq,np.array(s['delta_q'],float)[keep],rtol=1e-8,atol=1e-10)
            q+=float(dq.sum());bins+=len(n)
            if s['layout']=='S1c_log10S2c':assert s['shape']==[17,56]
        q+=2*(d['summary']['auxiliary_nll_null']-d['summary']['auxiliary_nll'])
        error=abs(q-row['q']);max_q_error=max(max_q_error,error);assert error<1e-7
        rows.append(row)
    anchors=[]
    for c in old['candidates']:
        if not c.get('best'):continue
        b=c['best'];matches=[r for r in rows if digest(r['card'])==digest(b['card'])]
        assert len(matches)==1
        now=matches[0];delta=now['q']-b['q'];dc=now['selected_signal_count']-b['selected_signal_count']
        assert abs(delta)<1e-7 and abs(dc)<1e-7
        anchors.append(dict(family=c['family'],old_q=b['q'],new_q=now['q'],delta_q=delta,
            selected_count_difference=dc,identical_card=True))
    contexts=[json.loads(p.read_text()) for p in sorted((out/'contexts').glob('*.json'))]
    assert len(contexts)==6
    sizes=[]
    for ctx in contexts[1:]:
        d=ctx['fit_diagnostics'];assert sum(len(s['observed']) for s in d['samples'])==2869
        assert d['selection']['round']==ctx['round']-1
        sizes.append(len(json.dumps(ctx,separators=(',',':'),sort_keys=True).encode()))
        assert sizes[-1]<=300000
    outcomes=Counter();failures=[]
    for r in run['memory']:
        outcomes.update(r['outcome_counts']);failures.extend(r.get('failures',[]))
    assert all(f.get('reward') is None and f.get('q') is None for f in failures)
    if failures:
        assert any(r.get('failures') for c in contexts[1:] for r in c['memory'])
    best={}
    for r in run['memory']:
        b=r.get('best')
        if b and (r['family'] not in best or b['reward']>best[r['family']]['best']['reward']):best[r['family']]=r
    comparison=[]
    for family,r in best.items():
        b=r['best'];first=next(x['best'] for x in run['memory'] if x['family']==family)
        card=b['card'];terms=card.get('terms',card.get('blocks'))
        comparison.append(dict(family=family,round=r['round'],q=b['q'],reward=b['reward'],mass_GeV=card['mass_GeV'],
            delta_keV=card['delta_keV'],neutron_constant=terms[0]['neutron']['args'][0]['value'],
            selected_signal_count=b['selected_signal_count'],first_cycle_q=first['q'],delta_q_since_first_cycle=b['q']-first['q'],
            feedback=b['fit_feedback_summary']))
    report=dict(status='passed',source_hash=run['contract']['source_hash'],evaluator_version=run['contract']['evaluator_version'],
        dataset_hash=run['contract']['experiment']['dataset_hash'],background_hash=run['contract']['experiment']['background_hash'],
        inference_tier='approximate_recast',global_pvalue=None,counters=run['counters'],
        scored_physics_points=len(rows),checked_bins=bins,max_absolute_bin_nll_error=max_nll_error,
        outcome_counts=dict(outcomes),failure_classes=[dict(status=f['status'],reason=f['reason']) for f in failures],
        max_absolute_joint_q_error=max_q_error,provider_context_bytes=sizes,baseline_fixed_cards=anchors,best_by_family=comparison,
        independent_check='scipy.stats.poisson.logpmf on saved profiled predictions; independent likelihood arithmetic, not independent detector validation',
        scope='Six scripted mixed-spin proposals, one DE generation each, same data/background. No live LLM, toy calibration or global search claim.')
    write_json(out/'verification.json',report)
    plot(out,best)
    print(json.dumps({k:v for k,v in report.items() if k not in ('best_by_family','baseline_fixed_cards')},indent=2))
    print(json.dumps(dict(best_by_family=[{k:v for k,v in r.items() if k!='feedback'} for r in comparison],baseline=anchors),indent=2))


def plot(out,best):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import SymLogNorm
    from matplotlib.patches import Rectangle
    winner=max(best.values(),key=lambda r:r['best']['reward'])
    d=json.loads((out/winner['best']['fit_feedback_ref']['path']).read_text())['value']['fit_feedback']
    fig,axes=plt.subplots(3,3,figsize=(14,9),sharex=True,sharey=True,constrained_layout=True)
    titles=['Background-only residual','Candidate + background residual','Local fit improvement $\\Delta q_i$']
    for i,s in enumerate(d['samples'][:3]):
        for j,key in enumerate(('residual_null','residual','delta_q')):
            ax=axes[i,j];z=np.array(s[key]).reshape(s['shape']).T
            kw=dict(cmap='RdBu_r',vmin=-4,vmax=4) if j<2 else dict(cmap='PiYG',norm=SymLogNorm(linthresh=.02,vmin=-10,vmax=10,base=10))
            m=ax.pcolormesh(d['grid']['x'],d['grid']['y'],z,shading='flat',**kw)
            if i==0:
                ax.set_title(titles[j],fontsize=12)
                ax.add_patch(Rectangle((500,3.95),50,.025,fill=False,edgecolor='black',lw=1.2))
            if j==0:ax.set_ylabel(s['name']+'\n$\\log_{10}(S2_c/\\mathrm{phd})$')
            if i==2:ax.set_xlabel('$S1_c$ [phd]')
        fig.colorbar(axes[i,0].collections[0],ax=list(axes[i,:2]),label='Signed Poisson deviance residual',shrink=.86)
        fig.colorbar(m,ax=axes[i,2],label='$\\Delta q_i$ (symmetric log color scale)',shrink=.86)
    fig.suptitle(f"Mixed-spin mock diagnostic: {winner['family']}, round {winner['round']}\nFrozen LZ approximate recast; residuals are not Gaussian significance",fontsize=15)
    fig.savefig(out/'residual_maps.png',dpi=180);fig.savefig(out/'residual_maps.pdf');plt.close(fig)


if __name__=='__main__':main()
