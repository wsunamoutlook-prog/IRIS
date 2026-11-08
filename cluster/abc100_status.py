"""Read-only interim curves; no network, no model requests, no inference calibration."""
import argparse
from collections import Counter
from bisect import bisect_right
import json
from pathlib import Path

def status(run):
    run=Path(run)
    if not run.exists():return dict(stage='startup_checks_or_pending',run=str(run))
    paths=sorted((run/'rounds').glob('*.json'))
    rows=[json.loads(p.read_text()) for p in paths]
    journal=[]
    if (run/'work.jsonl').exists():
        for line in (run/'work.jsonl').read_text().splitlines():
            try:journal.append(json.loads(line))
            except json.JSONDecodeError:break  # writer's uncommitted final line
    reserved=Counter(e['kind'] for e in journal if e.get('event')=='reserved')
    completed=Counter(e['kind'] for e in journal if e.get('event')=='completed')
    events=Counter(e.get('event') for e in journal)
    start=(run/'contract.json').stat().st_mtime if (run/'contract.json').exists() else None
    physics_times=sorted(p.stat().st_mtime for p in (run/'work/physics').glob('*.json'))
    q=None;reward=None;points=0;curve=[]
    for path,r in zip(paths,rows):
        points+=r.get('evaluations',0)
        if r.get('best_q'):q=max(q if q is not None else float('-inf'),r['best_q']['q'])
        reward_winner=r.get('best_reward') or r.get('best')  # Legacy runs stored the reward winner as best.
        if reward_winner:reward=max(reward if reward is not None else float('-inf'),reward_winner['reward'])
        curve.append(dict(round=r['round'],point_attempts=points,best_q=q,best_reward=reward,
            completed_physics_calls=bisect_right(physics_times,path.stat().st_mtime),
            elapsed_search_seconds=None if start is None else max(0.,path.stat().st_mtime-start)))
    summary=json.loads((run/'summary.json').read_text()) if (run/'summary.json').exists() else None
    return dict(run=str(run),stage=summary['status'] if summary else 'running_or_interrupted_check_slurm',
        completed_rounds=len(rows),completed_round_point_attempts=points,reserved=dict(reserved),
        completed=dict(completed),journal_events=dict(events),best_q=q,best_reward=reward,curve=curve,
        elapsed_curve_note='Immutable file timestamps relative to contract creation, excluding queue/startup checks; total CPU must come from Slurm accounting.',
        final_timing=summary.get('timing') if summary else None,
        reported_tokens=summary.get('reported_tokens') if summary else None,
        failures=dict(sum((Counter(r.get('outcome_counts',{})) for r in rows),Counter())),
        proposal_errors=[dict(round=r['round'],error=r.get('validation_error'),provider=r.get('provider_failure'))
            for r in rows if r.get('validation_error') or r.get('provider_failure')],
        contract=json.loads((run/'contract.json').read_text()) if (run/'contract.json').exists() else None,
        model_lookup=json.loads((run/'provider_preflight.json').read_text()) if (run/'provider_preflight.json').exists() else None,
        global_pvalue=None)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path)
    args=p.parse_args();print(json.dumps({arm:status(args.campaign/('run_'+arm)) for arm in 'ABC'},indent=2))
