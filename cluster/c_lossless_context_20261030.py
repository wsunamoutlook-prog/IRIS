"""Strictly scoped lossless-context migration; evaluator and physics are unchanged."""
import json
from pathlib import Path
from cluster.c_transition_repair_20261030 import verify_repair_files

TAG='lossless_context_20261030'
OLD_SOURCE='48daf87ae76f1a952ace6591a0447315ee563136ffd30dc35f8a556872c8989a'
EXPECTED={'src/dm_discovery/joint_context.py':(
    '140c0218a275e9b6e41b022a21eae1f1078cb52618625c36a9c940d509d37497',
    '44e599035861a04cceb23ee5011a9fb86885786958acbf2f0909a5cc7ec37eb3')}


def certificate(root,prior,old):
    from dm_discovery import EVALUATOR_VERSION
    from dm_discovery.search import source_fingerprint
    if old['source_hash']!=OLD_SOURCE or source_fingerprint(prior)!=OLD_SOURCE:
        raise ValueError('Context migration requires the investigated transition2 source')
    if old['evaluator_version']!=EVALUATOR_VERSION or EVALUATOR_VERSION!='deterministic-evaluator-0.28.2':
        raise ValueError('Context repair cannot change evaluator version')
    return dict(tag=TAG,changes=verify_repair_files(prior,root,EXPECTED),
        evaluator_version=EVALUATOR_VERSION,experimental_inputs_changed=False,physical_thresholds_changed=False,
        context_limit_changed=False,sampling_policy_changed=False,
        scope='Lossless complete-bin diagnostic representation only; old results and failed context remain unchanged')


def verify_closed_boundary(source,state,ledger):
    history=state.values.get('memory',[])
    if (state.next!=('context',) or state.values.get('round')!=47 or not history
            or history[-1]['round']!=46 or state.values.get('provider_failure')
            or ledger._counts['provider']!=46 or ledger._counts['point']+ledger._counts['de']!=22000
            or set(ledger.reserved)!=set(ledger.completed)):
        raise ValueError('Not the investigated closed round46 context boundary')
    row=json.loads((Path(source)/'rounds/0046.json').read_text())
    if row!=history[-1] or not row.get('points_ref'):
        raise ValueError('Round46 checkpoint differs from immutable physical batch')
