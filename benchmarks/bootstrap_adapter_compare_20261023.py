"""Predeclared, local, equal-budget adapter pilot; never calls a provider.

Run after formal validate. Outputs are immutable per proposal; --resume only
reuses matching source/config/experiment contracts and completed ledger work.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import time
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.bootstrap_adapter import (BootstrapNuclearEvaluator,from_native,
    coverage,roundtrip_audit,REGISTERED)
from dm_discovery.bootstrap_search import propose,audit_evaluated_result,SECTORS,BRANCHES,VERSION
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_agent import optimize
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.f_grammar import FCandidate,FBlock,Expression,Exchange
from dm_discovery.f_matching import term,compile_nr

ROOT=Path(__file__).resolve().parents[1]
DATA='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
BG='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'
FROZEN_KEYS=('dataset_hash','background_hash','kernel_hash','nuclear_manifest_hash',
             'auxiliary_and_template_hash','unitarity_policy','profile_policy','reward_version')


def save(path,data):
    payload=json.dumps(data,indent=2,allow_nan=False)+'\n'
    if path.exists():
        # Tuples in a protocol become JSON arrays. Compare serialized values,
        # otherwise a completed resume falsely rejects identical contents.
        assert json.loads(path.read_text())==json.loads(payload), 'Refusing to overwrite '+str(path)
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(payload)


def config(arm):
    return UnifiedConfig(analysis_id='bootstrap_adapter_'+arm,seed=20261023,
        max_rounds=8,de_population=5,de_generations=4,de_workers=4,de_updating='deferred',
        max_de_calls=200,max_physics_calls=220,max_profile_calls=665,
        max_total_reserved_evaluations=3325000,max_polynomial_degree=1,
        search_policy='off',family_reflection='off')


def protocol():
    source=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=source:
        raise RuntimeError('Run formal validate for current source before scans')
    return dict(version=VERSION,source_hash=source,evaluator_version=EVALUATOR_VERSION,
        dataset_hash=DATA,background_hash=BG,inference_tier='approximate_recast',
        global_pvalue=None,real_api_calls=0,arms={a:config(a).model_dump(mode='json') for a in ('indexed','correlated')},
        seed=20261023,sectors=SECTORS,branches=BRANCHES,coverage=coverage(),
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        tolerance=dict(spin_relative=2e-10,spin_absolute=1e-18,nr_relative=2e-8,
                       forward_relative=2e-8,q_absolute=1e-5),
        scope='offline tree/t-only ablation with distinct proposal measures; not a live AI or complete-CPL comparison')


def frozen(ev):
    assert ev.contract['dataset_hash']==DATA and ev.contract['background_hash']==BG
    old=json.loads((ROOT/'benchmarks/three_spin_cpl20_check_20261023/controls/summary.json').read_text())['experiment']
    for k in FROZEN_KEYS:assert ev.contract[k]==old[k], k


def control_cards():
    cards=[];c=lambda v:Expression(op='constant',value=v)
    shape=Expression(op='add',args=(c(1.),Expression(op='multiply',args=(c(.3),Expression(op='x')))))
    for name,delta in (('SS',0.),('SP',100.),('AA',-200.)):
        cards.append(FCandidate(name='control_'+name,mass_GeV=1000.,delta_keV=delta,reference_GeV=.25,
            blocks=(FBlock(contact=term(name),proton=shape,neutron=c(.7)),),max_degree=1))
    cards.append(FCandidate(name='control_mixed_pole',mass_GeV=750.,delta_keV=-100.,reference_GeV=.25,
        blocks=(FBlock(contact=term('VA'),proton=c(.2),neutron=c(-.3)),
                FBlock(contact=term('PP'),proton=c(.4),neutron=c(.1))),max_degree=1,
        exchanges=(Exchange(kind='scalar',mass_GeV=.7,chi=(.0002,.0001),proton=(.0003,-.0002),neutron=(-.0001,.0004)),)))
    return cards


def controls(out):
    target=out/'controls'
    if (target/'summary.json').exists():return json.loads((target/'summary.json').read_text())
    target.mkdir(exist_ok=True);cfg=config('controls').model_copy(update={'de_workers':1})
    ledgers={};evs={}
    for label,cls in (('native',UnifiedEvaluator),('adapter',BootstrapNuclearEvaluator)):
        directory=target/label;directory.mkdir(exist_ok=True)
        ledgers[label]=WorkLedger(directory,cfg);evs[label]=cls(ROOT,cfg,ledgers[label]);frozen(evs[label])
    rows=[]
    # Share immutable arrays in this one process; scoring/ledgers remain separate.
    evs['native'].load_forward();evs['adapter'].forwards=evs['native'].forwards
    for card in control_cards():
        path=target/(card.name+'.json')
        if path.exists():rows.append(json.loads(path.read_text()));continue
        back=from_native(card).native(card.name)
        spin=roundtrip_audit(card);fn,_=compile_nr(card);gn,_=compile_nr(back)
        t=-np.array([.005,.05,.15,.3,.45])**2
        nr_error=float(np.linalg.norm(fn(t)-gn(t))/max(np.linalg.norm(fn(t)),1e-300))
        assert nr_error<2e-8
        before,a,w=evs['native'].forwards['fermion'](card)
        after,b,z=evs['adapter'].forwards['fermion'](back)
        count_error=abs(a['reference_selected_count']-b['reference_selected_count'])/a['reference_selected_count']
        weights_error=float(np.linalg.norm(w-z)/np.linalg.norm(w))
        # Same log-grid values at each detector nuisance node; no fit is used here.
        response_error=max(float(np.max(np.abs(before._eval(before.coefficients,(u,v))
                                               -after._eval(after.coefficients,(u,v)))))
                           for u,v in ((0.,0.),(-1.,.5),(1.,-1.)))
        assert count_error<2e-8 and weights_error<2e-8 and response_error<2e-8
        fitted={}
        for label,cc in (('native',card),('adapter',back)):
            item=UnifiedCandidate(id=card.name,family='fermion',amplitude_json=cc.model_dump_json(),rationale='predeclared equivalence control')
            fitted[label]=evs[label].evaluate(item,cc);audit_evaluated_result(fitted[label],cfg)
            save(target/label/(card.name+'.json'),fitted[label])
        left,right=(fitted[k] for k in ('native','adapter'))
        assert left['status']==right['status']
        q_error=abs(left['q']-right['q']) if left['status']=='scored' else None
        if q_error is not None:assert q_error<1e-5
        row=dict(name=card.name,status=left['status'],spin=spin,nr_relative_error=nr_error,
            count_relative_error=count_error,weight_relative_error=weights_error,log_response_error=response_error,
            q_native=left.get('q'),q_adapter=right.get('q'),q_absolute_error=q_error,
            reason=left.get('reason'),scope='conversion equivalence, not independent nuclear validation')
        rows.append(row);save(path,row);print(json.dumps(dict(stage='control',name=card.name,status=row['status'],q_error=q_error)),flush=True)
    summary=dict(rows=rows,counters={k:l.counters() for k,l in ledgers.items()},
        experiment=evs['native'].contract,inference_tier='approximate_recast',global_pvalue=None)
    save(target/'summary.json',summary);return summary


def scan(out,arm):
    target=out/arm
    if (target/'summary.json').exists():return json.loads((target/'summary.json').read_text())
    target.mkdir(exist_ok=True);cfg=config(arm);save(target/'config.json',cfg.model_dump(mode='json'))
    ledger=WorkLedger(target,cfg)
    cls=BootstrapNuclearEvaluator if arm=='correlated' else UnifiedEvaluator
    ev=cls(ROOT,cfg,ledger);frozen(ev);save(target/'experiment.json',ev.contract)
    memory=[];start=time.monotonic()
    with ParallelDEPool(ROOT,cfg,ledger,ev) as pool:
        for round_index in range(1,9):
            path=target/'rounds'/f'{round_index}.json'
            if path.exists():
                row=json.loads(path.read_text());memory.append(row);continue
            item,draw=propose(arm,round_index,memory,cfg.seed)
            save(target/'proposals'/f'{round_index}.json',dict(draw=draw,proposal=None if item is None else item.model_dump(mode='json')))
            t=time.monotonic()
            if item is None:
                row=dict(draw=draw,best=None,evaluations=0,outcome_counts={'null_draw':1})
            else:
                fit=optimize(item,cfg,ledger,ev,round_index,parallel=pool)
                row=dict(fit,draw=draw)
                if fit['best'] and arm=='correlated':
                    best=item.at(fit['best_coordinates'])
                    row['best_correlated_construction']=from_native(best).model_dump(mode='json')
            row['elapsed_seconds']=time.monotonic()-t;save(path,row);memory.append(row)
            print(json.dumps(dict(stage=arm,round=round_index,evaluations=row['evaluations'],
                outcomes=row['outcome_counts'],q=(row.get('best') or {}).get('q'),reward=(row.get('best') or {}).get('reward'),
                seconds=row['elapsed_seconds'])),flush=True)
    points=Counter();reasons=Counter();calls=0
    for path in (target/'work/de').glob('*.json'):
        result=json.loads(path.read_text());assert result['status']=='returned',path
        row=result['value'];audit_evaluated_result(row,cfg)
        points[row['status']]+=1;calls+=1
        if row['status']!='scored':reasons[row.get('reason','unknown')]+=1
        if arm=='correlated' and row['status']=='scored':assert row['bootstrap_adapter']['status']=='passed_adapter_identity'
    assert calls==sum(r['evaluations'] for r in memory)==ledger.counters()['reserved']['de']<=200
    assert ledger.counters()['unresolved']==0 and ledger.counters()['real_api_calls']==0
    scored=[r for r in memory if r.get('best')]
    best_reward=max(scored,key=lambda r:r['best']['reward']) if scored else None
    # Also rank all sampled parameter points by raw q, not only the reward winners.
    all_scored=[json.loads(p.read_text())['value'] for p in (target/'work/de').glob('*.json')
                if json.loads(p.read_text())['value'].get('status')=='scored']
    best_q=max(all_scored,key=lambda r:r['q']) if all_scored else None
    summary=dict(arm=arm,proposals=len(memory),scored_proposals=len(scored),point_outcomes=dict(points),
        failure_reasons=dict(reasons),best_reward=None if best_reward is None else best_reward['best'],
        best_reward_round=None if best_reward is None else best_reward['draw']['round'],best_q=best_q,
        unique_proposal_identities=len({r['draw'].get('candidate_identity') for r in memory if r['draw'].get('candidate_identity')}),
        coordinate_counts=[r['draw'].get('coordinate_count',0) for r in memory],
        uniform_proposals=sum(r['draw']['uniform'] for r in memory),counters=ledger.counters(),
        measured_round_seconds=sum(r['elapsed_seconds'] for r in memory),session_seconds=time.monotonic()-start,
        experiment=ev.contract,inference_tier='approximate_recast',global_pvalue=None)
    save(target/'summary.json',summary);return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--resume',action='store_true')
    args=p.parse_args();out=args.output.resolve();contract=protocol()
    if args.resume:
        assert out.exists();assert json.loads((out/'protocol.json').read_text())==json.loads(json.dumps(contract))
    else:
        out.mkdir(exist_ok=False);save(out/'protocol.json',contract)
        shutil.copy2(ROOT/'docs/BOOTSTRAP_ADAPTER_GOALS_20261023.md',out/'predeclared_goals.md')
    fixed=controls(out)
    results={arm:scan(out,arm) for arm in ('indexed','correlated')}
    for k in FROZEN_KEYS:assert results['indexed']['experiment'][k]==results['correlated']['experiment'][k]
    # P-only rounds have identical cards, bounds and DE seeds. Check the result too.
    paired=[]
    for r in (4,8):
        a=json.loads((out/'indexed/rounds'/f'{r}.json').read_text())
        b=json.loads((out/'correlated/rounds'/f'{r}.json').read_text())
        assert a['proposal']['coordinates']==b['proposal']['coordinates']
        assert a['outcome_counts']==b['outcome_counts']
        diff=None if not a['best'] else abs(a['best']['q']-b['best']['q'])
        if diff is not None:assert diff<1e-5
        paired.append(dict(round=r,status='passed_common_pole_control',q_absolute_error=diff))
    assert source_fingerprint(ROOT)==contract['source_hash']
    save(out/'summary.json',dict(status='completed',protocol=contract,controls=fixed,arms=results,
        common_pole_controls=paired,full_s_matrix_certificate=False,
        interpretation='finite offline ablation; different priors/parameter dimensions; no significance, no global optimum'))
    print(json.dumps(dict(status='completed',output=str(out))),flush=True)


if __name__=='__main__':main()
