import copy
import importlib.util
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('agent_structure_fixtures',ROOT/'tests/test_agent_structure.py')
fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)
ctx,covered,mock_proposal,accept,row=(getattr(fixtures,k) for k in ('ctx','covered','mock_proposal','accept','row'))
from cluster.a_history_transport import REF, META, pack, unpack, wire


def long_view(tmp_path):
    history = covered(tmp_path)
    context = ctx(tmp_path, 56, history)
    raw = mock_proposal(context)
    raw.update(family='vector', branch='endo')
    allowed = [r for r in context['agent_structure']['registry']
               if r['family']=='vector' and 'endo' in r['pilot_branches']]
    raw['points'][0].update(splitting_coordinate=.2, selected=[dict(
        tensor_id=r['id'], degree=r['max_degree'], proton0=.4, neutron0=.2,
        proton1=.3 if r['max_degree'] else 0., neutron1=-.1 if r['max_degree'] else 0.)
        for r in allowed], poles=[])
    template = row(raw, context)
    _, items, _ = accept(raw, context)
    # Byte-shaped synthetic diagnostic fixture; no scientific evaluation.
    template['best_q'].update(card=items[0].card().model_dump(mode='json'),
        fixture_diagnostics=dict(expected=[.001*i for i in range(2000)],
                                 observed=[0]*2000, included=[True]*2000))
    for r in range(55, 100):
        v = copy.deepcopy(template)
        v['round'] = r
        v['best_q']['q'] = r/100
        v['best_q']['reward'] = r/100-.1
        history.append(v)
    # Ensure the last record, rather than a tiny initial fixture, is the best.
    history[-1]['best_q'].update(q=2.,reward=1.9)
    return history, ctx(tmp_path,100,history)


def test_long_history_exact_and_bounded(tmp_path):
    history, original = long_view(tmp_path)
    before = wire(original)
    assert len(before)>300000
    packed = pack(original,target_bytes=292000)
    assert len(wire(packed))<292000
    assert wire(unpack(packed))==before
    assert wire(original)==before
    assert len(unpack(packed)['agent_structure']['scoreboard'])==99
    assert unpack(packed)['memory']==original['memory']
    from cluster.a_agent_structure import context_factory,config
    from dm_discovery.three_spin_policy import catalog
    from dm_discovery.schemas import digest
    from cluster.joint_sonnet import SonnetProvider,MODEL
    actual=context_factory('54')(config(100,1),100,catalog(),history,tmp_path,{})
    assert actual==packed
    raw=mock_proposal(actual)
    raw['points'][0]['selected'][0].update(degree=1,proton1=.2,neutron1=.1)
    _,_,resolved=accept(raw,actual)
    assert resolved['agent_selection']['request_context_hash']==digest(actual)
    sent=[]
    def transport(endpoint,key,payload=None):
        if endpoint.startswith('models/'):return {'id':MODEL}
        sent.append(payload)
        return dict(model=MODEL,id='offline_long_history',content=[dict(type='text',text=wire(raw).decode())],stop_reason='end_turn',usage={})
    result=SonnetProvider('offline-placeholder',arm='A',transport=transport).propose(actual,fixtures.response_schema())
    assert result.get('provider_failure') is None
    assert len(sent[0]['messages'][0]['content'].encode())<=300000
    assert len(history)==99



def test_shared_values_reject_corruption_cycles_and_unknown_indices(tmp_path):
    original = ctx(tmp_path)
    original['memory'] = [dict(values=list(range(100)), error='kept')]*4
    packed = pack(original,target_bytes=0)
    assert META in packed
    for invalid in (-1, 99999, True, '0'):
        bad=copy.deepcopy(packed);bad['memory']={REF:invalid}
        with pytest.raises(ValueError,match='reference'):
            unpack(bad)
    bad=copy.deepcopy(packed);bad['lossless_history_encoding']['values'][0]={REF:0}
    with pytest.raises(ValueError,match='Cyclic'):
        unpack(bad)
    bad=copy.deepcopy(packed);bad['round']=2
    with pytest.raises(ValueError,match='hash'):
        unpack(bad)
    assert pack(original,target_bytes=10000000) is original
    original['memory']=[{REF:0}]
    with pytest.raises(ValueError,match='Reserved'):
        pack(original,target_bytes=0)


def test_uncompressible_context_stops_before_provider_reservation(tmp_path,monkeypatch):
    import cluster.a_agent_structure as runner
    # Unique content cannot be deduplicated: fail locally rather than silently
    # trimming evidence or consuming a proposal on a known oversized request.
    monkeypatch.setattr(runner,'build_context',lambda *a,**k:dict(
        memory=[{'unique':'x'*300001}],agent_structure={'scoreboard':[]}))
    out=tmp_path/'too_large'
    with pytest.raises(ValueError,match='cannot fit'):
        runner.run(ROOT,out,rounds=1,coverage_detail='54',workers=1)
    assert not (out/'work.jsonl').exists() or not (out/'work.jsonl').read_text().strip()
    assert not list((out/'rounds').glob('*.json'))
    assert not list((out/'points').glob('*.json'))
