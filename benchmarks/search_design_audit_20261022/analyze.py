"""Offline design audit of frozen run records; no API, DE, or live mutation."""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path

from dm_discovery.exploration_policy import check_candidate, report, select_context, structure_id
from dm_discovery.unified_context import encode_context
from dm_discovery.unified_evaluator import complexity
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
CUTOFF = 76


def item_for(row, coordinates=None):
    return UnifiedCandidate(id='audit_probe', family=row['family'],
        amplitude_json=json.dumps(row['best']['card']), rationale='Offline design probe',
        coordinates=row['search_audit']['coordinates'] if coordinates is None else coordinates,
        normalization='profiled_amplitude')


def main():
    live = json.loads((BASE/'raw/summary.json').read_text())
    cfg = UnifiedConfig.model_validate(live['contract']['config'])
    memory = [r for r in live['memory'] if r['round'] <= CUTOFF]
    evaluated = [r for r in memory if r.get('evaluations', 0)]
    scored = [r for r in memory if r.get('best')]
    coverage = Counter()
    rows = []
    for r in scored:
        card = r['best']['card']
        blocks = card['blocks']
        label = '+'.join(b['contact']['left']+b['contact']['right'] for b in blocks)
        branch = 'elastic' if card['delta_keV'] == 0 else ('endo' if card['delta_keV'] > 0 else 'exo')
        coverage[label+'/'+branch] += 1
        f = r['optimization_feedback']; trace = f['progress']
        initial_population_q = trace[0].get('best_q_so_far') if trace else None
        rows.append(dict(round=r['round'], family=r['family'], label=label, branch=branch,
            mass_GeV=card['mass_GeV'], delta_keV=card['delta_keV'], q=r['best']['q'], reward=r['best']['reward'],
            free_parameters=f['free_parameter_count'], evaluations=r['evaluations'],
            q_gain_after_initial_population=None if initial_population_q is None else r['best']['q']-initial_population_q,
            solver_success=f.get('solver',{}).get('success'), mode=r['search_audit']['mode'],
            structure_id=r['search_audit']['structure_id'], novelty=r['search_audit']['novelty']))
    # Evaluated but unscored rounds have no fitted card; identify separately.
    unresolved = [dict(round=r['round'], family=r['family'], evaluations=r['evaluations'],
                      outcomes=r['outcome_counts']) for r in evaluated if not r.get('best')]
    contexts = {}
    for n in (1,21,41,61,77):
        c = json.loads((BASE/f'raw/round_{n}.json').read_text())
        contexts[n] = dict(total_bytes=len(encode_context(c).encode()),
            section_bytes={k:len(encode_context(v).encode()) for k,v in c.items()},
            memory_rounds=[r['round'] for r in c['memory']], memory_selection=c.get('memory_selection'),
            best_by_family=c.get('history_summary',{}).get('best_by_family'),
            parent_ranking=c['search_policy']['parent_ranking'])

    # Same fitted amplitude, same q, different reward from omitting mass from DE.
    r47, r48 = [next(r for r in memory if r['round']==n) for n in (47,48)]
    a47, a48 = item_for(r47), item_for(r48)
    same_card = a47.card().identity == a48.card().identity
    assert same_card and r47['best']['q'] == r48['best']['q']
    assert abs(r48['best']['reward']-r47['best']['reward']-.05) < 1e-12
    freeze_probe = dict(rounds=[47,48], same_physics_identity=same_card,
        q=[r['best']['q'] for r in (r47,r48)], reward=[r['best']['reward'] for r in (r47,r48)],
        cost=[complexity(a)['score'] for a in (a47,a48)],
        paths_removed=sorted(set(p.path for p in a47.coordinates)-set(p.path for p in a48.coordinates)))

    # The zero seed of an independently free leaf reduces the charged slot count,
    # even though both parameterizations reach exactly the same fitted card.
    path='blocks.0.neutron.args.0.value'
    coord=[dict(path=path,lower=-.1,upper=.1)]
    nonzero=item_for(r48,coord)
    d=copy.deepcopy(r48['best']['card']); d['blocks'][0]['neutron']['args'][0]['value']=0.
    zero=UnifiedCandidate(id='zero_seed',family=r48['family'],amplitude_json=json.dumps(d),
        rationale='Zero seed reward probe; not a fitted candidate',coordinates=coord)
    value=r48['best']['card']['blocks'][0]['neutron']['args'][0]['value']
    same_at_value=nonzero.at([value]).identity == zero.at([value]).identity
    same_support=structure_id(nonzero)==structure_id(zero)
    assert same_at_value and same_support
    assert abs(complexity(nonzero)['score']-complexity(zero)['score']-.5)<1e-12
    zero_probe=dict(same_physics_at_nonzero_value=same_at_value,same_search_support=same_support,
        nonzero_seed_cost=complexity(nonzero)['score'],zero_seed_cost=complexity(zero)['score'],
        unearned_reward_advantage=cfg.complexity_weight*.5,
        scope='Code-level counterexample, not evidence that the live provider exploited zero seeding')

    # Historical cards are admissible as new structures in the current policy.
    policy=select_context(memory,77,cfg)
    assert policy['mode']=='explore'
    old_admission=[]
    for spin in ('s0','s05','s1'):
        prior=json.loads((ROOT/f'benchmarks/unitarity_hard_campaign_20261018/{spin}/summary.json').read_text())
        row=max((r for r in prior['memory'] if r.get('best')),key=lambda r:r['best']['q'])
        item=item_for(row,[])
        admitted=check_candidate(item,policy,memory)
        old_admission.append(dict(spin=spin,family=item.family,delta_keV=item.card().delta_keV,**admitted))
    assert all(r['novelty']=='new_structure' for r in old_admission)

    report_data=dict(cutoff_round=CUTOFF,downloaded_summary_rounds=live['rounds_completed'],
        inference_tier=live['inference_tier'],global_pvalue=None,source_hash=live['contract']['source_hash'],
        dataset_hash=live['contract']['experiment']['dataset_hash'],
        background_hash=live['contract']['experiment']['background_hash'],
        total_rounds=len(memory),evaluated_candidates=len(evaluated),scored_candidates=len(scored),
        evaluation_budget_consumed=sum(r.get('evaluations',0) for r in memory),
        family_counts=dict(Counter(r['family'] for r in evaluated)),scored_coverage=dict(coverage),
        unscored_evaluations=unresolved,allocation=report(memory),contexts=contexts,
        historical_admission=old_admission,freeze_reward_probe=freeze_probe,zero_seed_reward_probe=zero_probe,
        zero_gain_after_initial_population=sum(abs(r['q_gain_after_initial_population'])<1e-9 for r in rows if r['q_gain_after_initial_population'] is not None),
        solver_successes=sum(r['solver_success'] is True for r in rows),
        distinct_native_support_ids=len({r['structure_id'] for r in rows}),
        per_round=rows,raw_file_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (BASE/'raw').glob('*.json')})
    (BASE/'offline_audit.json').write_text(json.dumps(report_data,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in report_data.items() if k not in ('per_round','contexts','raw_file_sha256','historical_admission')},indent=2))


if __name__=='__main__':
    main()
