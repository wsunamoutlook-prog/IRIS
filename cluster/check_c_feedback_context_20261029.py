"""Read a real closed C history; check the new outbound request entirely offline."""
import argparse,json
from collections import Counter
from pathlib import Path
from cluster.c_novelty_20261029 import saved_config,context_factory,proposal_repair_feedback
from cluster.joint_sonnet import SonnetProvider,MODEL,group_rows,named_base_from_vector
from dm_discovery import joint_search as js
from dm_discovery.joint_context import bounded_context,unpack_diagnostics,encoded
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.schemas import digest


def journal_snapshot(path):
    """Fast read-only context audit, NOT a substitute for startup WorkLedger.

    Check journal pairing/hash chain here. Full immutable result-file hashes are
    still checked by clone/startup on the compute job before any real API call.
    """
    raw=Path(path).read_bytes();previous='0'*64;reserved=set();completed=set();counts=Counter()
    for line in raw.splitlines():
        row=json.loads(line);body={k:v for k,v in row.items() if k!='hash'}
        if row['previous']!=previous or digest(body)!=row['hash']:raise ValueError('Changed work journal')
        previous=row['hash'];pair=(row['kind'],row['key'])
        if row['event']=='reserved':
            if pair in reserved:raise ValueError('Duplicate reservation')
            reserved.add(pair);counts[row['kind']]+=1
        elif row['event']=='completed':
            if pair not in reserved or pair in completed:raise ValueError('Unpaired completion')
            completed.add(pair)
        else:raise ValueError('Unknown journal event')
    if reserved!=completed:raise ValueError('Expected closed parent journal')
    return raw,counts


def check(root,parent):
    root,parent=Path(root),Path(parent)
    cfg=saved_config(parent,'sonnet');contract=json.loads((parent/'contract.json').read_text())
    history=[json.loads(p.read_text()) for p in sorted((parent/'rounds').glob('*.json'))]
    r=max(row['round'] for row in history)+1
    inventory=json.loads((root/'benchmarks/novelty_inventory/matching_inventory.json').read_text())
    before,counts=journal_snapshot(parent/'work.jsonl')
    ctx=context_factory()(cfg,r,inventory,history,parent,contract['experiment'])
    ctx=bounded_context(ctx,history,js.read_points(history,parent,{}),
        js.latest_feedback(history,parent,cfg.search_metric),cfg,
        dict(provider_used=counts['provider'],provider_limit=cfg.api_budget,
             points_used=counts['de']+counts['point'],points_limit=cfg.point_budget))
    required=proposal_repair_feedback(history)
    assert ctx['mandatory_proposal_repair_feedback']==required
    raw=js.MockProvider().propose(ctx,{})
    named=named_base_from_vector(encode_proposal(json.loads(raw['text'])))
    witness={}
    def offline(path,key,payload=None):
        assert payload is not None and path=='messages'
        sent=json.loads(payload['messages'][0]['content'])
        assert sent['mandatory_proposal_repair_feedback']==required
        assert sent['fit_diagnostics']==ctx['fit_diagnostics']
        assert encoded(unpack_diagnostics(sent['fit_diagnostics']))==encoded(js.latest_feedback(history,parent,cfg.search_metric))
        from cluster.joint_sonnet import unpack_coordinate_guides,novelty_coordinate_guides,FLAT_NOVEL_VERSION
        assert sent['wire_format']['version']==FLAT_NOVEL_VERSION
        assert unpack_coordinate_guides(sent['wire_format']['coordinate_contract'],ctx)==novelty_coordinate_guides(ctx)
        witness.update(outbound_bytes=len(payload['messages'][0]['content'].encode()),
                       response_schema_bytes=len(json.dumps(payload['output_config']['format']['schema'],separators=(',',':')).encode()),
                       coordinate_guide_bytes=len(json.dumps(ctx['proposal_coordinate_contract'],separators=(',',':')).encode()),
                       coordinate_guide_lossless=True,
                       mandatory_feedback_bytes=len(json.dumps(required).encode()),
                       source_error_rounds=[e['source_round'] for e in required['examples']],
                       complete_bin_diagnostics_preserved=True,
                       diagnostic_encoded_bytes=len(encoded(sent['fit_diagnostics'])),
                       diagnostic_decoded_bytes=len(encoded(unpack_diagnostics(sent['fit_diagnostics']))))
        return dict(model=MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(named))])
    reply=SonnetProvider('offline-feedback-preflight',arm='C',transport=offline).propose(ctx,{})
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    from dm_discovery.joint_policy import validate_proposal
    _,items,_=validate_proposal(json.loads(reply['text']),ctx,cfg,
        {row.get('structure_id') for row in history if row.get('points_ref')})
    assert len(items)==750 and (parent/'work.jsonl').read_bytes()==before
    return dict(status='passed_offline_actual_history_check',next_round=r,
        history_rows=len(history),paid_calls=0,physics_calls=0,
        inherited_provider_calls=counts['provider'],
        inherited_points=counts['de']+counts['point'],
        full_result_hash_verification='required separately by unchanged clone/startup WorkLedger',
        exact_mock_points=750,context_bytes=len(json.dumps(ctx).encode()),**witness)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--parent',type=Path,required=True);args=parser.parse_args()
    record=check(args.root,args.parent)
    (args.root/'logs/mandatory_feedback_preflight.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2))
