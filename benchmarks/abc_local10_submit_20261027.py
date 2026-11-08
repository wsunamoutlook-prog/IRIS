"""Expand an explicitly authored numerical design and validate before submission.

No search policy, automatic fallback, history lookup, or score optimization.
The calling assistant chooses all design rows and reads only the arm's context.
"""
from pathlib import Path
import json,os
from benchmarks.abc_local10_20261027 import config
from dm_discovery.joint_policy import validate_proposal
from dm_discovery.amplitude_agent import immutable
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/ABC_local10_20261027'


def submit(arm,round_index,design,reason,*,support=None,degrees=None,relationships=(),weights=(),base=BASE,configuration=None):
    out=Path(base)/arm;ctx=json.loads((out/'requests'/f'{round_index:04d}.json').read_text())['context']
    pol=ctx['policy'];allowed={r['id']:r for r in pol['allowed']}
    ids=pol['forced_support'] if support is None else support
    if ids is None:ids=pol['suggested_support']
    degrees=degrees or {};points=[]
    for index,row in enumerate(design):
        selected=[]
        for key in sorted(ids):
            degree=degrees.get(key,0)
            c=row.get('coefficients',{}).get(key,(1.,row.get('ratio',1.),row.get('slope',0.),row.get('slope',0.)*row.get('ratio',1.)))
            selected.append(dict(tensor_id=key,degree=degree,proton0=c[0],neutron0=c[1],
                proton1=c[2] if degree else 0.,neutron1=c[3] if degree else 0.))
        points.append(dict(label='a'+str(index),mass_GeV=row['mass'],splitting_coordinate=row.get('fraction',0.),
            selected=selected,poles=row.get('poles',[])))
    raw=dict(round=round_index,memory_hash=ctx['memory_hash'],rationale=reason,mode='new',revisit_structure=None,
        points=points,k_weights=[],structure_weights=list(weights),relationships=list(relationships),allocation_update=None)
    histories=[json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
    cfg=configuration or config(arm,100)
    proposal,items,_=validate_proposal(raw,ctx,cfg,{r.get('structure_id') for r in histories})
    if ctx.get('locked_structure_id'):
        from dm_discovery.joint_policy import structure_id
        assert structure_id(pol['branch'],proposal.points[0],pol['family'])==ctx['locked_structure_id'], 'Cannot change structure within a 1000-point allocation'
    assert len(items)==ctx['optimizer']['agent_batch']
    immutable(out/'assistant_designs'/f'{round_index:04d}.json',dict(reason=reason,design=design,
        support=ids,degrees=degrees,source='assistant authored after inspecting current arm request',
        historical_best_imported=False,external_api_calls=0))
    dest=out/'replies'/f'{round_index:04d}.json';dest.parent.mkdir(exist_ok=True)
    assert not dest.exists(),'Immutable assistant response already submitted'
    tmp=dest.with_suffix('.tmp');tmp.write_text(proposal.model_dump_json(indent=2)+'\n');os.replace(tmp,dest)
    print(arm,round_index,len(items),'validated and submitted')
