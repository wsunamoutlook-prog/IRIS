"""Bounded local integration evidence. No API, cluster, toys or discovery claim.

Run after full validation. Fixed controls exercise C/P/PL/CPL, while independent
indexed draws test the actual proposal policy without replacing failures.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from test_cpl_policy import control
from dm_discovery.cpl_policy import COUNTS,select_context,materialize,UnsupportedConstruction,_mask
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unified_agent import run,optimize
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.search import source_fingerprint
from dm_discovery.unitarity_gate import enforce,GateFailure
from dm_discovery import EVALUATOR_VERSION


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def algebra(out):
    from dm_discovery.vector_chart import matrix,CONVERSION
    from dm_discovery.spin_one import reverse_point,chart
    from dm_discovery.amplitude_extensions import TransitionPoint
    from dm_discovery.physics import MN_GEV
    from dm_discovery.f_loops import ScalarPairSelfEnergy
    from dm_discovery.vector_matching import match_contact
    rows=[]
    for delta in (0.,.00035,-.00035):
        p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta,m_target=MN_GEV,sqrt_s=1000+MN_GEV+.2,cos_theta=.23)
        A=chart(p,.25)@CONVERSION
        errors=[float(np.linalg.norm(matrix(reverse_point(p),.25,a)-matrix(p,.25,a).conj().T)/np.linalg.norm(matrix(p,.25,a))) for a in range(36)]
        rows.append(dict(delta_GeV=delta,rank=int(np.linalg.matrix_rank(A/np.linalg.norm(A,axis=0))),max_reverse_error=max(errors)))
    loop=ScalarPairSelfEnergy(mediator_GeV=2,intermediate_GeV=.5,second_intermediate_GeV=.7,kappa_GeV=.1)
    dispersion=[]
    for z in (-.0001,-.01,-.1,-1.,-4.):
        a=loop.self_energy(z).real;b=loop.spacelike_dispersion(z)
        dispersion.append(dict(t_GeV2=z,feynman_parameter=a,dispersion=b,relative_error=abs(a-b)/max(abs(a),abs(b))))
    cuts=[loop.cut_check(t*loop.threshold) for t in (0.,.8,1.,1.2,3.)]
    matching=[]
    for a in range(36):
        try:matching.append(dict(direction=a,status='matched',report=match_contact(json.dumps({'chart_direction':a}),1000.,.25)))
        except (NotImplementedError,ArithmeticError) as e:matching.append(dict(direction=a,status='unsupported_physics' if isinstance(e,NotImplementedError) else 'numerical_unresolved',reason=str(e)))
    assert all(r['rank']==36 and r['max_reverse_error']<2e-12 for r in rows)
    assert max(r['relative_error'] for r in dispersion)<2e-7
    save(out/'algebra.json',dict(inference_tier='synthetic_test',data_used=False,vector=rows,loop_dispersion=dispersion,loop_cuts=cuts,
        vector_matching=matching,scope='Independent dispersion vs Feynman parameter quadrature for registered self-energy; numerical finite-point chart/matching checks, no new nuclear validation'))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    parser.add_argument('--mode',choices=('algebra','controls','search','all','loop-recheck'),default='all')
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    source=source_fingerprint(ROOT);v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Validate current source before scans')
    cfg=UnifiedConfig.model_validate_json((ROOT/'configs/three_spin_cpl_mock_20261022.json').read_text())
    result=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,real_API_calls=0,global_pvalue=None,mode=args.mode)
    if args.mode in ('algebra','all','loop-recheck'):
        algebra(out);print('Algebra and registered-loop dispersion checks passed',flush=True)
    if args.mode in ('controls','all','loop-recheck'):
        work=out/'control_work';work.mkdir();ledger=WorkLedger(work,cfg);ev=UnifiedEvaluator(ROOT,cfg,ledger)
        assert ev.contract['dataset_hash']=='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
        assert ev.contract['background_hash']=='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'
        result['experiment']=ev.contract;save(out/'experiment.json',ev.contract)
        rows=[];fits=[]
        for family in COUNTS:
            for sector in (('PL','CPL') if args.mode=='loop-recheck' else ('C','P','PL','CPL')):
                start=time.monotonic();item=materialize(control(family,sector,delta=350.))
                r=ev.evaluate(item,item.card());save(out/f'{family}_{sector}.json',r)
                row=dict(family=family,sectors=sector,status=r['status'],q=r.get('q'),reward=r.get('reward'),reason=r.get('reason'),seconds=time.monotonic()-start)
                if r['status']=='scored':
                    # A separately exercised rejection must remain a physical
                    # failure with no reward, not a penalty-buyable candidate.
                    wave=r['unitarity']
                    try:enforce(wave,1.01*.5/wave['largest'],cfg.unitarity)
                    except GateFailure as ex:assert ex.status=='physical_rejection';row['oversized_amplitude_rejected']=True
                    else:raise AssertionError('Unitarity hard bound did not reject')
                rows.append(row);save(out/'controls_progress.json',rows);print(json.dumps(row),flush=True)
            if args.mode=='loop-recheck':continue
            # Every independent coordinate in one CPL control gets a small DE
            # budget. Five initial points plus one generation; not convergence.
            start=time.monotonic();item=materialize(control(family,'CPL',delta=350.))
            fit=optimize(item,cfg,ledger,ev,10+len(fits));save(out/f'{family}_CPL_DE.json',fit)
            fits.append(dict(family=family,evaluations=fit['evaluations'],scored=fit['scored'],best=fit['best'],outcome_counts=fit['outcome_counts'],seconds=time.monotonic()-start))
            print(json.dumps({k:v for k,v in fits[-1].items() if k!='best'}),flush=True)
        result.update(controls=rows,DE_controls=fits,counters=ledger.counters(),inference_tier='approximate_recast',
            interpretation='Fixed coverage controls and bounded optimizer smoke, not a uniform campaign ranking or converged parameter inference')
    if args.mode in ('search','all','loop-recheck'):
        start=time.monotonic();search=run(ROOT,cfg,out/'indexed_search')
        result['search']=dict(status=search['status'],rounds_completed=search['rounds_completed'],scored_candidates=search['scored_candidates'],
            search_allocation=search['search_allocation'],counters=search['counters'],seconds=time.monotonic()-start,
            outcome_counts=dict(sum((Counter(r.get('outcome_counts',{})) for r in search['memory']),Counter())))
        assert search['rounds_completed']==cfg.max_rounds and search['status']=='completed'
        assert search['counters']['real_api_calls']==0
        print(json.dumps(result['search']),flush=True)
    if source_fingerprint(ROOT)!=source:raise ValueError('Source changed during checks')
    save(out/'summary.json',result)


if __name__=='__main__':main()
