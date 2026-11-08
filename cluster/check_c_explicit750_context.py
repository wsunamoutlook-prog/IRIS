"""Read immutable closed rounds for an offline strict-point request check.

This is a preliminary context check during active search. It neither calls the
provider nor substitutes for full WorkLedger validation at checkpoint migration.
"""
import argparse,json
from pathlib import Path
from cluster.c_novelty_20261029 import saved_config,context_factory,proposal_repair_feedback
from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
from dm_discovery import joint_search as js
from dm_discovery.joint_context import bounded_context,unpack_diagnostics,encoded
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.joint_policy import validate_proposal


def check(root,parent):
    root,parent=Path(root),Path(parent)
    cfg=saved_config(parent,'sonnet');contract=json.loads((parent/'contract.json').read_text())
    history=[json.loads(p.read_text()) for p in sorted((parent/'rounds').glob('*.json'))]
    next_round=max(r['round'] for r in history)+1
    if next_round>cfg.rounds:raise ValueError('Original proposal budget exhausted')
    inv=json.loads((root/'benchmarks/novelty_inventory/matching_inventory.json').read_text())
    ctx=context_factory(explicit_points=True)(cfg,next_round,inv,history,parent,contract['experiment'])
    ctx=bounded_context(ctx,history,js.read_points(history,parent,{}),js.latest_feedback(history,parent,cfg.search_metric),cfg,
        dict(provider_used=len(history),provider_limit=cfg.api_budget,
             points_used=sum(r.get('evaluations',0) or 0 for r in history),points_limit=cfg.point_budget))
    raw=json.loads(js.MockProvider().propose(ctx,{})['text']);wire=named_base_from_vector(encode_proposal(raw));witness={}
    def offline(path,key,payload):
        sent=json.loads(payload['messages'][0]['content'])
        assert sent['explicit_agent_point_requirement']==750
        assert sent['mandatory_proposal_repair_feedback']==proposal_repair_feedback(history)
        assert encoded(unpack_diagnostics(sent['fit_diagnostics']))==encoded(js.latest_feedback(history,parent,cfg.search_metric))
        witness.update(outbound_bytes=len(payload['messages'][0]['content'].encode()),
            schema_bytes=len(json.dumps(payload['output_config']['format']['schema'],separators=(',',':')).encode()),
            mock_reply_bytes=len(json.dumps(wire,separators=(',',':')).encode()),complete_diagnostics_preserved=True)
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=SonnetProvider('offline-explicit750-check',arm='C',transport=offline).propose(ctx,{})
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    _,items,_=validate_proposal(json.loads(reply['text']),ctx,cfg,{r.get('structure_id') for r in history if r.get('points_ref')})
    assert len(items)==750 and reply['point_selection']['uniform_refill_points']==0
    return dict(status='passed_offline_closed_round_snapshot',next_round=next_round,history_rows=len(history),
        mock_points=750,real_api_calls=0,physics_calls=0,
        budget_counts='Closed-round snapshot only; live reservations are verified separately by migration WorkLedger',**witness)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--parent',type=Path,required=True)
    a=p.parse_args();r=check(a.root,a.parent)
    (a.root/'logs/explicit750_context_preflight.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r,indent=2))
