"""Finite forced-neutrino-yield diagnostics; no significance calculation."""
import argparse,json
from pathlib import Path
import numpy as np
from lz_atmospheric_comparison_20261015 import Run,ROOT,write

def main(out,bank,run):
    a=Run(out,bank)
    records=[]
    for scenario in ('free_normalization','free_spectrum'):
        e=a.engine(scenario)
        ref=json.loads((run/scenario/'null/fit.json').read_text())
        d0=a.diagnostics(e,ref)
        warm=ref['evaluation']['parameters']
        for count in (.11,1.,3.):
            if scenario=='free_normalization':fixed={'signal_strength':0.,'atmospheric_NR':count/.11}
            else:
                # Hardest registered source band, >=1 GeV. It retains ALL
                # lower recoils; this is not a high-recoil-only template.
                fixed={'signal_strength':0.,**{f'atmo_band_{j}_count':count if j==3 else 0. for j in range(4)}}
            key=f'{scenario}_{count}'
            folder=out/key;folder.mkdir()
            start=dict(zip(e.names,map(float,e.initial)));start.update(warm);start.update(fixed)
            for n in range(3):
                r=e.profile(fixed,warm=start,tolerance=5e-5,max_evaluations=5000,max_iterations=900)
                write(folder/f'attempt_{n+1}.json',r)
                a.attempts.append(dict(key=key,attempt=n+1,converged=r['converged'],kkt=r['kkt'],optimizer_evaluations=r['optimizer_evaluations']))
                write(out/'attempts.json',a.attempts)
                if r['converged']:break
                start=r['evaluation']['parameters']
                if n==1:
                    start={k:.995*v+.005*float(e.initial[e.index[k]]) for k,v in start.items()};start.update(fixed)
            if not r['converged']:raise ArithmeticError('Unresolved forced profile')
            write(folder/'fit.json',r);d=a.diagnostics(e,r)
            records.append(dict(scenario=scenario,forced_selected_atmo_count=count,
                twice_nll_loss=2*(r['evaluation']['nll']-ref['evaluation']['nll']),
                window_twice_nll_change=2*(d['parts']['science_window']-d0['parts']['science_window']),
                other_science_twice_nll_change=2*(d['parts']['science_other']-d0['parts']['science_other']),
                selected_atmo_window=d['atmospheric_window'],kkt=r['kkt']))
            print(json.dumps(records[-1]),flush=True)
    write(out/'forced_counts.json',records)
    write(out/'summary.json',dict(status='passed',profile_starts=len(a.attempts),objective_calls=sum(v['optimizer_evaluations'] for v in a.attempts),
        source_hash=a.source,event_hash=a.event_hash,inference_tier='approximate_recast',local_pvalue=None,global_pvalue=None))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--bank',type=Path,required=True);p.add_argument('--run',type=Path,required=True);args=p.parse_args();main(args.output,args.bank,args.run)
