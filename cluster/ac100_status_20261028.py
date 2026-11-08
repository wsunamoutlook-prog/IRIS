"""Read existing A/C results, with event/auxiliary q kept separate."""
from pathlib import Path
import argparse,json,csv
from collections import Counter


def status(base):
    base=Path(base);summary={};paired=[]
    for arm in ('A','C'):
        out=base/f'run_{arm}';rounds=[]
        for p in sorted((out/'rounds').glob('*.json')):
            d=json.loads(p.read_text());b=d.get('best_q') or {};f=b.get('fit_feedback_summary') or {}
            if b:
                assert abs(b['q']-f['q_bins']-f['q_aux'])<1e-7
            sample={s['name']:s['totals']['delta_q'] for s in f.get('samples',[])}
            row=dict(arm=arm,round=d['round'],family=d['family'],branch=d['branch'],K=len(d.get('selected',[])),
                interaction_class=d.get('interaction_class'),points=d.get('evaluations',0),scored=d.get('outcome_counts',{}).get('scored',0),
                q=b.get('q'),reward=b.get('reward'),q_bins=f.get('q_bins'),q_aux=f.get('q_aux'),q_science=sample.get('science'),
                q_control=sum(v for k,v in sample.items() if k!='science') if sample else None,
                mass_GeV=(b.get('card') or {}).get('mass_GeV'),delta_keV=(b.get('card') or {}).get('delta_keV'),
                validation_error=d.get('validation_error'))
            rounds.append(row);paired.append(row)
        entries=[]
        path=out/'work.jsonl'
        if path.exists():
            # Ignore only an incomplete final line during a live append.
            lines=path.read_text().splitlines()
            for i,line in enumerate(lines):
                try:entries.append(json.loads(line))
                except json.JSONDecodeError:
                    if i!=len(lines)-1:raise
        counts=Counter(e['kind'] for e in entries if e['event']=='reserved')
        scored=[r for r in rounds if r['q'] is not None]
        summary[arm]=dict(completed_proposals=len(rounds),reserved_api_calls=counts.get('provider',0),
            attempted_points=counts.get('de',0)+counts.get('point',0),completed_round_points=sum(r['points'] for r in rounds),
            scored_points=sum(r['scored'] for r in rounds),best=max(scored,key=lambda r:r['q']) if scored else None)
    print(json.dumps(dict(arms=summary,inference_tier='approximate_recast',global_pvalue=None),indent=2))
    if paired:
        with (base/'paired_q_components.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(paired[0]));w.writeheader();w.writerows(paired)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);status(p.parse_args().base)
