"""Read-only compact progress for the local physical pilot."""
from pathlib import Path
from collections import Counter
import json,os,tempfile
BASE=Path(__file__).resolve().parent/'ABC_local10_20261027'
CACHE=Path(tempfile.gettempdir())/'aimplitude_abc_local10_status_cache.json'

def snapshot():
    result={}
    try:cache=json.loads(CACHE.read_text())
    except (FileNotFoundError,json.JSONDecodeError):cache={}
    for arm,d in [(a,BASE/a) for a in 'ABC']+[('C1000',BASE/'C1000/C')]:
        if not d.exists():continue
        values=[]
        for kind in ('de','point'):
            for p in (d/'work'/kind).glob('*.json'):
                stat=p.stat();key=str(p);stamp=[stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns]
                try:
                    saved=cache.get(key,{})
                    if saved.get('stamp')==stamp:row=saved['row']
                    else:
                        full=json.loads(p.read_text());v=full.get('value',{})
                        row=dict(status=full.get('status'),duration_seconds=full.get('duration_seconds',0.),
                            value={k:v[k] for k in ('q','status') if k in v})
                        cache[key]=dict(stamp=stamp,row=row)
                except json.JSONDecodeError: continue
                values.append(row)
        rounds=[json.loads(p.read_text()) for p in sorted((d/'rounds').glob('*.json'))]
        pending=[p.stem for p in sorted((d/'requests').glob('*.json')) if not (d/'replies'/p.name).exists()]
        scored=[r['value'] for r in values if r.get('status')=='returned' and r.get('value',{}).get('status')=='scored']
        valid_rounds=[r for r in rounds if r.get('evaluations')]
        result[arm]=dict(rounds=len(valid_rounds),completed_points=len(values),pending=pending,
            best_q=max((r['q'] for r in scored),default=None),
            outcomes=dict(Counter(r.get('value',{}).get('status',r.get('status')) for r in values)),
            point_seconds=round(sum(r.get('duration_seconds',0) for r in values)),
            summary=json.loads((d/'summary.json').read_text()) if (d/'summary.json').exists() else None)
        if arm=='C1000':
            batches=[r for r in valid_rounds if r.get('macro_round')]
            result[arm].update(macro_allocations_completed=6+len(batches)//10,
                new_feedback_batches_completed=len(batches),total_C_points=600+len(values),
                note='Work points exclude 600 imported points; rounds include six imports and completed feedback batches.')
    tmp=CACHE.with_suffix('.'+str(os.getpid())+'.tmp');tmp.write_text(json.dumps(cache));os.replace(tmp,CACHE)
    return result

if __name__=='__main__':
    for a,r in snapshot().items():
        if a=='C' and (BASE/'C/STOP').exists() and (BASE/'C1000/transition_receipt.json').exists():
            print('C original',r['rounds'],'rounds /',r['completed_points'],
                  'points preserved; slot 7 deliberately cancelled for the budget transition; continuation below')
            continue
        print(a,'allocations' if a=='C1000' else 'rounds',r.get('macro_allocations_completed',r['rounds']),'points',r['completed_points'],'q',r['best_q'],
              'pending',','.join(r['pending']),'outcomes',r['outcomes'])
        if a=='C1000':print('C1000 batches',r['new_feedback_batches_completed'],'total C points including prior600',r['total_C_points'])
        if r['summary'] is not None:print('summary',{k:r['summary'].get(k) for k in ('status','error','stop_reason')})
