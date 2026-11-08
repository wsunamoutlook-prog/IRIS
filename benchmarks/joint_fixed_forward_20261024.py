"""Two fixed O3/O12 controls through the direct-point ledger and contact adapter.

No physical-parameter search, paid call, data update or new best-fit claim.
The comparison is implementation regression, not independent physics validation.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse
import json
from pathlib import Path

from dm_discovery.contact_adapter import ContactNuclearEvaluator
from dm_discovery.contact_search import DATA,BG
from dm_discovery.f_grammar import FCandidate
from dm_discovery.joint_policy import JointConfig,ParameterPoint,structure_id
from dm_discovery.joint_search import JointLedger,runtime_config,build_graph,MockProvider
from dm_discovery.joint_memory import parameters,point_record
from dm_discovery.local_contact_space import tensor_id
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.storage import write_json
from dm_discovery.unified_schema import UnifiedCandidate

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();source=source_fingerprint(ROOT)
    v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Full current-source validation required')
    args.output.mkdir(parents=True,exist_ok=False)
    cards=json.loads((ROOT/'benchmarks/nuclear_closure_20261024/forward_cards.json').read_text())
    references={k:json.loads((ROOT/f'benchmarks/nuclear_closure_20261024/fixed_forward_final/consistent_gcn_contacts/fermion_O{k}_endo.json').read_text()) for k in ('3','12')}
    cfg=JointConfig(arm='C',workers=2,rounds=1,point_budget=8)
    runtime=runtime_config(cfg);ledger=JointLedger(args.output,runtime)
    evaluator=ContactNuclearEvaluator(ROOT,runtime,ledger)
    assert evaluator.contract['dataset_hash']==DATA and evaluator.contract['background_hash']==BG
    protocol=dict(source_hash=source,inference_tier='approximate_recast',dataset_hash=DATA,background_hash=BG,
        global_pvalue=None,real_api_calls=0,DE_points=0,physical_parameter_search=False,
        q_atol=1e-5,count_rtol=2e-8,reference_hashes={k:digest(v) for k,v in references.items()},
        purpose='Same-response fixed-card regression through new direct point dispatch; not search-quality or independent-physics validation')
    write_json(args.output/'protocol.json',protocol);rows=[];history=[];inventory=[]
    with ParallelDEPool(ROOT,runtime,ledger,evaluator) as pool:
        for index,k in enumerate(('3','12')):
            card=FCandidate.model_validate(cards[k])
            item=UnifiedCandidate(id='fixed_O'+k,family='fermion',amplitude_json=card.model_dump_json(),rationale=protocol['purpose'])
            wrapped=pool.evaluate(item,[[]],index+1,work_kind='point')[0]
            if wrapped['status']!='returned':raise RuntimeError(wrapped)
            result=wrapped['value'];reference=references[k]['result']
            write_json(args.output/f'O{k}.json',result)
            assert result['status']==reference['status']=='scored',result
            q_error=abs(result['q']-reference['q'])
            count=result['selected_signal_count'];old=reference['selected_signal_count']
            count_error=abs(count-old)/max(abs(old),1e-30)
            assert q_error<=protocol['q_atol'] and count_error<=protocol['count_rtol']
            rows.append(dict(operator='O'+k,q=result['q'],q_reference=reference['q'],q_absolute_error=q_error,
                selected_signal_count=count,selected_count_relative_error=count_error,
                adapter_identity=result.get('contact_adapter'),fit_feedback_ref=result.get('fit_feedback_ref')))
            key=tensor_id(card.blocks[0].contact)
            selected=parameters(card,[dict(tensor_id=key,degree=0)],'a0')['selected']
            p=ParameterPoint(**parameters(card,selected,'a0'));sid=structure_id('endo',p)
            point=point_record(0,index+1,item,[],result,selected,'endo',sid,'agent','a0')
            write_json(args.output/f'points/{index+1:04d}.json',[point])
            history.append(dict(round=index+1,candidate_id=item.id,family='fermion',branch='endo',
                best=result,best_q=result,structure_id=sid,selected=selected,failures=[],
                points_ref=dict(path=f'points/{index+1:04d}.json',hash=digest([point])),
                outcome_counts={'scored':1},policy=dict(phase='fixed_control',exploration=True)))
            inventory.append(dict(id=key,tensor=card.blocks[0].contact.model_dump(mode='json'),
                old_name=None,max_degree=0,pilot_branches=['elastic','endo','exo']))
            print(json.dumps(rows[-1]),flush=True)
    # Exercise the actual next-context node with full real bin diagnostics,
    # then interrupt BEFORE a mock/provider or any additional physical point.
    graph=build_graph(ROOT,cfg,args.output,inventory,ledger,evaluator,MockProvider()).compile()
    state=graph.invoke(dict(round=3,memory=history),interrupt_after=['context'])
    ctx=state['context'];assert ctx['fit_diagnostics'] and len(ctx['parameter_memory'])==2
    assert ledger.counters()['reserved']['provider']==0
    context_bytes=len(json.dumps(ctx,allow_nan=False).encode())
    write_json(args.output/'summary.json',dict(protocol,status='passed',rows=rows,counters=ledger.counters(),
        next_context_bytes=context_bytes,full_bin_feedback_delivered=True,
        note='Two predeclared fixed cards at m=1000 GeV, delta=365 keV. No claim that the agent found these models.'))


if __name__=='__main__':main()
