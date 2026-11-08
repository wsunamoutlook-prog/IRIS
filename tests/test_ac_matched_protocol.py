"""Bounded paired protocol validation, not evidence of physical fit quality."""
import copy,json
import numpy as np
import pytest
from benchmarks.ac_matched_20261028 import manifest,setup_item,common_population,validate_reply,run
from dm_discovery.three_spin_policy import catalog
from dm_discovery.schemas import digest


def mock_reply(request):
    points=[]
    for i in range(50):
        p=copy.deepcopy(request['structure']['point']);p.update(label=f'a{i}',mass_GeV=10**(1+i/20))
        points.append(p)
    return dict(request_hash=digest(request),rationale='Protocol test only, no physical scores',points=points)


def test_manifest_interleaves_single_and_multiple_with_equal_spin_allocation():
    rows=manifest()['structures']
    assert [p['K'] for p in rows]==[1,3,1,3,1,3]
    assert {f:sum(p['family']==f for p in rows) for f in ('scalar','fermion','vector')}==dict(scalar=2,fermion=2,vector=2)
    for p in rows:
        _,_,item=setup_item(p,catalog());a=common_population(item,p['round']);b=common_population(item,p['round'])
        assert np.array_equal(a,b) and a.shape[0]==25


def test_C_reply_cannot_change_structure_degree_budget_or_feedback():
    spec=manifest()['structures'][0];_,ctx,item=setup_item(spec,catalog());request=dict(structure=spec)
    raw=mock_reply(request);assert validate_reply(raw,request,ctx,item)[0].shape[0]==50
    for mutate in (lambda p:p.update(request_hash='bad'),lambda p:p['points'].pop(),
                   lambda p:p['points'][0]['selected'][0].update(degree=0)):
        bad=copy.deepcopy(raw);mutate(bad)
        with pytest.raises(ValueError):validate_reply(bad,request,ctx,item)


def test_equal_600_attempts_identical_prefix_and_durable_resume(tmp_path):
    a=run('A',tmp_path/'A',physical=False)
    c=run('C',tmp_path/'C',physical=False,reply_factory=mock_reply)
    assert a['attempts']==c['attempts']==600
    for r in range(1,7):
        aa=json.loads((tmp_path/'A/points'/f'{r:04d}.json').read_text())
        cc=json.loads((tmp_path/'C/points'/f'{r:04d}.json').read_text())
        np.testing.assert_allclose([p['coordinate_values'] for p in aa[:25]],[p['coordinate_values'] for p in cc[:25]],rtol=0,atol=1e-13)
        np.testing.assert_allclose([p['q'] for p in aa[:25]],[p['q'] for p in cc[:25]],rtol=0,atol=1e-10)
        assert sum(p['origin']=='broad' for p in cc)==25 and sum(p['origin']=='agent' for p in cc)==50
    again=run('C',tmp_path/'C',physical=False,resume=True,reply_factory=mock_reply)
    assert again['work']['reserved']==c['work']['reserved'] and again['attempts']==600
    assert c['global_pvalue'] is None and c['inference_tier']=='synthetic_test'
