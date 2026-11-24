import copy
import math
import pytest

import diagnostic_columns as d
from dm_discovery import joint_context as native
from cluster import ac_sm200_feedback_v2 as feedback


def diagnostics():
    xs=[(123451+i)*1e-8 for i in range(8)]*48
    # Use short literal decimal strings, just like the published provider view.
    xs=[float(format(x,'.6g')) for x in xs]
    return {'samples':[{'name':'science','expected':xs,'included':[True]*len(xs),
        'observed':[0]*len(xs),'nll':xs.copy(),'residual':[-x for x in xs],'delta_q':xs.copy()},
        {'name':'control','expected':[0.0,-0.0,1e-305,1e300,None,0,False]}]}


def test_exact_numeric_feedback_and_legacy_reference_on_actual_json_wire():
    original=diagnostics()
    packed=d.pack(original)
    assert d.MARKER in packed
    assert len(native.encoded(packed)) < len(native.encoded(native.pack_diagnostics(original)))
    import json
    assert native.encoded(d.unpack(json.loads(native.encoded(packed))))==native.encoded(original)
    assert packed['samples'][0]['nll']['reference']=='expected'
    assert native.encoded(d.unpack(native.pack_diagnostics(original)))==native.encoded(original)
    assert d.pack(None) is None and d.unpack(None) is None


def test_signed_zero_and_extreme_exponents_are_distinguishable():
    assert d.block([-0.0,0.0]*4)==[0,'-0',0,'-0',0,'-0',0,'-0',0]
    assert d.block([1e-300,1e300])[0] is None
    obj=diagnostics()
    obj['samples'][0]['expected'][0]=-0.0
    restored=d.unpack(d.pack(obj))
    assert math.copysign(1,restored['samples'][0]['expected'][0])==-1


@pytest.mark.parametrize('change', ['power','coefficient','width','truncation','checksum','version','instructions'])
def test_corruption_fails_before_use(change):
    packed=d.pack(diagnostics())
    column=packed['samples'][0]['expected']['blocks']
    if change=='power':column[0][0]=True
    if change=='coefficient':column[0][1]=1.25
    if change=='width':column[0].pop()
    if change=='truncation':column.pop()
    if change=='checksum':packed[d.MARKER]['packed_hash']='0'*64
    if change=='version':packed[d.MARKER]['version']+=1
    if change=='instructions':packed[d.MARKER]['instructions']='other'
    with pytest.raises(ValueError):d.unpack(packed)


def test_scope_restores_original_on_failure_and_does_not_modify_input():
    original=diagnostics();saved=copy.deepcopy(original);previous=feedback.pack_diagnostics
    with pytest.raises(RuntimeError):
        with d.presentation():
            assert feedback.pack_diagnostics is d.pack
            d.pack(original)
            raise RuntimeError
    assert feedback.pack_diagnostics is previous and native.encoded(original)==native.encoded(saved)
