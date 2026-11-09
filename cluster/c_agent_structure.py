"""Opt-in C: category coverage, agent-composed structures and 750 explicit points.

No CLI, implicit submission, paid campaign or historical checkpoint migration.
"""
import json
from pathlib import Path

from dm_discovery import joint_search as js
from dm_discovery.agent_structure import C_VERSION,build_context,cells
from dm_discovery.schemas import digest
from cluster.c_novelty_20261029 import config as old_config,BoundaryPause,proposal_repair_feedback
from cluster.c_agent_transport import coordinate_contract
from cluster.a_history_transport import pack,META
from cluster.joint_sonnet import MODEL


def config(rounds,workers=8, *, sm_competition=False):
    return old_config(rounds,workers).model_copy(update={'structure_policy':'agent_structure_c_v1','sm_competition':sm_competition})


def context_factory(detail='54',stop=None,*,continue_invalid_proposals=False,encode_history=True):
    cells(detail)
    def build(cfg,r,inventory,memory,out,contract):
        if stop and stop[0]:
            raise BoundaryPause('Boundary stop before next provider call')
        if not continue_invalid_proposals and memory and memory[-1].get('validation_error'):
            last=Path(out)/'contexts'/f'{memory[-1]["round"]:04d}.json'
            if last.exists() and json.loads(last.read_text()).get('explicit_agent_point_requirement')==750:
                from cluster.ac_sm200_validation_repair import acknowledged_fault
                if not acknowledged_fault(out,memory[-1]):
                    raise BoundaryPause('explicit750_invalid_proposal_charged_no_retry')
        ctx=build_context(cfg,r,inventory,memory,out,contract,detail=detail)
        ctx['grammar']['covariants']=ctx['grammar']['covariants'].replace(
            'Use exact tensor objects in policy.allowed.',
            'Choose exact IDs/tensors from agent_structure.registry for your selected family and branch. '
            'policy.allowed is an example compiler view, not a separate eligibility restriction.')
        ctx['proposal_coordinate_contract']=coordinate_contract(ctx)
        ctx['mandatory_proposal_repair_feedback']=proposal_repair_feedback(memory)
        from dm_discovery.joint_context import ARRAY_ENCODING
        from dm_discovery import EVALUATOR_VERSION
        ctx['diagnostic_array_encoding']=ARRAY_ENCODING
        ctx['numerical_revision']=dict(evaluator_version=EVALUATOR_VERSION,
            note='Numerical failures and missing capability are not physical exclusions. '
                 'Historical results remain immutable; all original gates and tolerances apply.')
        # Share A's exact scoreboard representation, not its evidence-selection
        # policy. The existing B/C bounded feedback selector runs AFTER this.
        if not encode_history:
            return ctx
        view={'memory':[], 'agent_structure':{'scoreboard':ctx['agent_structure']['scoreboard']}}
        encoded=pack(view,target_bytes=0)
        if META in encoded:
            ctx['agent_structure']['scoreboard']=encoded['agent_structure']['scoreboard']
            ctx[META]=encoded[META]
            ctx['lossless_history_hash_scope']='original_hash covers only {memory: [], agent_structure: {scoreboard: <fully expanded scoreboard>}}; it excludes other context fields. The shared-value format is unchanged.'
        return ctx
    return build


def run(root,out,inventory=None,poles=None,*,rounds,coverage_detail='54',workers=8,
        physical=False,provider=None,resume=False,stop=None,pause_after_round=False,sm_competition=False):
    root=Path(root);cfg=config(rounds,workers,sm_competition=sm_competition)
    protocol=dict(version=C_VERSION,model=MODEL,coverage_detail=coverage_detail,
        driver_hashes={name:digest((root/'cluster'/name).read_text()) for name in
            ('c_agent_structure.py','c_agent_transport.py','a_history_transport.py',
             'c_novelty_20261029.py','joint_sonnet.py')},
        parameter_points_per_structure=1000,proposals_per_arm=rounds,
        physical_point_limit_per_arm=1000*rounds,minimum_structural_exploration_fraction=.25,
        parameter_point_policy='explicit_750_v1',required_agent_points=750,
        coordinator_exploration_points=250,coordinator_refill=False,intra_batch_feedback=False,
        invalid_reply_policy='charge_and_pause_at_boundary_no_retry',
        historical_parameters_imported=False,global_pvalue=None,
        interpretation='Agent chooses structure within coverage categories and explicit parameters; no fixed frontier, no DE. New opt-in protocol, not a retroactive reinterpretation of earlier C.')
    if sm_competition:
        from dm_discovery.sm_competition import VERSION as SM_VERSION
        protocol['sm_competition']=SM_VERSION
    return js.run(root,cfg,out,inventory=inventory,physical=physical,provider=provider,
        allow_live=physical,resume=resume,pole_certificate=poles,
        context_factory=context_factory(coverage_detail,stop),protocol=protocol,
        pause_after_round=pause_after_round)
