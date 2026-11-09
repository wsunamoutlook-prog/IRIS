"""Opt-in agent-selected structures with 400-point DE; no implicit submission."""
from pathlib import Path

from dm_discovery import joint_search as js
from dm_discovery.agent_structure import VERSION, build_context
from dm_discovery.schemas import digest
from cluster.a_de400_20261030 import config as de400_config
from cluster.ac100_runner_20261028 import BoundaryPause
from cluster.joint_sonnet import MODEL
from cluster.a_history_transport import pack, wire


def config(rounds, workers=8, *, sm_competition=False):
    return de400_config(rounds,workers).model_copy(update={'structure_policy':'agent_structure_v1','sm_competition':sm_competition})


def context_factory(detail, stop=None, *, encode_history=True):
    from dm_discovery.agent_structure import cells
    cells(detail)  # Validate the explicit choice before any provider call.
    def build(cfg,r,inventory,memory,out,contract):
        if stop and stop[0]:
            raise BoundaryPause('Boundary stop before next provider call')
        context=build_context(cfg,r,inventory,memory,out,contract,detail=detail)
        if not encode_history:
            # The SM200 coordinator adds mandatory feedback before applying
            # its audited presentation encoding and final byte check.
            return context
        # Exact wire representation only. Leave room for the provider envelope;
        # do not trim evidence or change the structure/memory selection policy.
        target=cfg.context_bytes-8000
        encoded=pack(context,target_bytes=target)
        if len(wire(encoded))>target:
            raise ValueError('Exact A context cannot fit with the provider envelope; no history was dropped')
        return encoded
    return build


def run(root,out,inventory=None,poles=None,*,rounds,coverage_detail,workers=8,
        physical=False,provider=None,resume=False,stop=None,pause_after_round=False,sm_competition=False):
    root=Path(root)
    cfg=config(rounds,workers,sm_competition=sm_competition)
    factory=context_factory(coverage_detail,stop)
    protocol=dict(version=VERSION,model=MODEL,coverage_detail=coverage_detail,
        driver_hashes={name:digest((root/'cluster'/name).read_text()) for name in
            ('a_agent_structure.py','a_history_transport.py','a_de400_20261030.py','joint_sonnet.py')},
        parameter_points_per_slot=400,proposals_per_arm=rounds,
        physical_point_limit_per_arm=400*rounds,minimum_structural_exploration_fraction=.25,
        historical_parameters_imported=False,global_pvalue=None,
        interpretation='Agent chooses amplitude structure; category coverage constrains exploration; DE optimizes continuous parameters. Not the historical fixed-structure A/C control.')
    if sm_competition:
        from dm_discovery.sm_competition import VERSION as SM_VERSION
        protocol['sm_competition']=SM_VERSION
    return js.run(root,cfg,out,inventory=inventory,physical=physical,provider=provider,
        allow_live=physical,resume=resume,pole_certificate=poles,
        context_factory=factory,protocol=protocol,pause_after_round=pause_after_round)
