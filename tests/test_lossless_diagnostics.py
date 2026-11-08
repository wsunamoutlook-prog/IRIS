"""Complete diagnostic representation: no information loss or physics changes."""
import copy
import json
from pathlib import Path
import pytest
from dm_discovery.joint_context import (ARRAY_ENCODING, encoded, pack_diagnostics,
                                        unpack_diagnostics, bounded_context)
from dm_discovery.joint_policy import JointConfig

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/'benchmarks/novel_theory_20261029/round47_context_fixture.json'


def diagnostic():
    return dict(samples=[dict(name='science',shape=[20,10],expected=[.123]*200,
        nll=[.123]*199+[2.6],observed=[0.0]*195+[1,1.0,-0.0,None,False],
        included=[True]*198+[False,None],residual=[-.5]*200,delta_q=[.1]*200)],
        grid=dict(flattening='C'),precision=dict(full_precision_hash='original-artifact'),
        inference_tier='approximate_recast',global_pvalue=None)


def test_exact_typed_round_trip_and_no_mutation():
    d=diagnostic();before=encoded(d);p=pack_diagnostics(d);wire=encoded(p)
    assert encoded(unpack_diagnostics(json.loads(wire)))==before
    assert encoded(d)==before and encoded(p)==wire
    assert len(wire)<len(before)
    for k in ('residual','delta_q','expected','shape'):
        assert encoded(p['samples'][0][k])==encoded(d['samples'][0][k])
    assert p['samples'][0]['included']['length']==200
    assert p['samples'][0]['observed']['default']==0.0
    assert p['samples'][0]['nll']['reference']=='expected'


@pytest.mark.parametrize('value',[None,{},dict(samples=[]),dict(samples=[dict(expected=[],observed=[],included=[],nll=[])]),
    dict(samples=[dict(expected=[1.],observed=[0.],included=[True],nll=[1.])])])
def test_small_or_absent_arrays_stay_in_original_form(value):
    assert pack_diagnostics(value)==value
    assert unpack_diagnostics(pack_diagnostics(value))==value


@pytest.mark.parametrize('bad',['hash','version','unknown_meta','index','duplicate','descending','bool_index',
    'out_of_range','length','huge_length','unknown_key','reference','unknown_mode','default','nonfinite'])
def test_malformed_arrays_never_silently_repaired(bad):
    p=pack_diagnostics(diagnostic());a=p['samples'][0]['observed']
    if bad=='hash':p['lossless_array_encoding']['original_view_hash']='wrong'
    elif bad=='version':p['lossless_array_encoding']['version']='future'
    elif bad=='unknown_meta':p['lossless_array_encoding']['extra']=1
    elif bad=='index':a['exceptions'][0][0]=-1
    elif bad=='duplicate':a['exceptions'].append(a['exceptions'][-1])
    elif bad=='descending':a['exceptions'].reverse()
    elif bad=='bool_index':a['exceptions'][0][0]=True
    elif bad=='out_of_range':a['exceptions'][-1][0]=200
    elif bad=='length':a['length']=199
    elif bad=='huge_length':a['length']=10**30
    elif bad=='unknown_key':a['extra']=1
    elif bad=='reference':p['samples'][0]['nll']['reference']='residual'
    elif bad=='unknown_mode':a['encoding']='arbitrary'
    elif bad=='default':a['default']=[0]
    elif bad=='nonfinite':a['exceptions'][-1][1]=float('nan')
    with pytest.raises(ValueError):unpack_diagnostics(p)


def test_dense_observations_are_not_expanded():
    d=diagnostic();d['samples'][0]['observed']=list(range(200))
    p=pack_diagnostics(d)
    assert p['samples'][0]['observed']==d['samples'][0]['observed']
    assert encoded(unpack_diagnostics(p))==encoded(d)


def test_real_round47_diagnostics_round_trip_and_headroom():
    d=json.loads(FIXTURE.read_text());original=d['diagnostics'];p=pack_diagnostics(original)
    assert encoded(unpack_diagnostics(p))==encoded(original)
    assert len(encoded(original))-len(encoded(p))>50000
    cfg=JointConfig.model_validate(d['config'])
    # Reproduce the historical size guard with saved policy and complete maps.
    base=copy.deepcopy(d['base']);base['size_guard_fixture']='x'*3000
    with pytest.raises(ValueError,match='No bins were discarded'):
        bounded_context(base,[],[],original,cfg)
    base['diagnostic_array_encoding']=ARRAY_ENCODING
    c=bounded_context(base,[],[],original,cfg)
    assert len(encoded(c))<240000
    assert encoded(unpack_diagnostics(c['fit_diagnostics']))==encoded(original)
    assert c['mandatory_proposal_repair_feedback']==base['mandatory_proposal_repair_feedback']
    assert c['proposal_coordinate_contract']==base['proposal_coordinate_contract']


def test_encoding_is_opt_in_no_ab_or_historical_view_changes(tmp_path):
    from dm_discovery.three_spin_policy import base_context,catalog
    for arm in ('B','C'):
        cfg=JointConfig(arm=arm,theory_scope='three_spin_contact',pole_search=True)
        base=base_context(cfg,1,catalog(),[],tmp_path,{})
        result=bounded_context(base,[],[],diagnostic(),cfg)
        assert encoded(result['fit_diagnostics'])==encoded(diagnostic())


def test_frozen_numeric_precision_and_nonfinite_rejection():
    d=diagnostic();d['samples'][0]['observed'][-1]=1.2345678901234567
    assert encoded(unpack_diagnostics(pack_diagnostics(d)))==encoded(d)
    d['samples'][0]['observed'][-1]=float('nan')
    with pytest.raises(ValueError):pack_diagnostics(d)
