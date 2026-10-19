"""Verify delivered finalists and aggregate immutable three-round records."""
import json
from pathlib import Path
from collections import Counter
import numpy as np
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate,FAMILIES
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unitarity_gate import audit,enforce,UnitarityPolicy,GateFailure
from dm_discovery.unified_agent import run
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.storage import write_json
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/unitarity_hard_campaign_20261018'


def main():
    out=BASE/'verification'
    if out.exists():raise ValueError('Preserve verification; use the saved report or a new declared verification directory')
    out.mkdir()
    old=json.loads((ROOT/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())
    report=dict(evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),inference_tier='approximate_recast',
        dataset_hash=old['dataset_hash'],background_hash=old['background_hash'],global_pvalue=None,
        physical_scope='minimal nucleon tree sectors; transition diagonal blocks explicitly zero; finite energy nodes',
        full_s_matrix_certificate=False,continuous_energy_certificate=False,spins={})
    for spin in ('s0','s05','s1'):
        cfg=UnifiedConfig.model_validate_json((ROOT/f'configs/unitarity_hard_{spin}_20261018.json').read_text())
        summary=json.loads((BASE/spin/'summary.json').read_text())
        assert summary['status']=='completed'
        for name in ('dataset_hash','background_hash'):
            assert summary['contract']['experiment'][name]==old[name]
        rounds=[json.loads(p.read_text()) for p in sorted((BASE/spin/'rounds').glob('*.json'))]
        valid=[r for r in rounds if r.get('best')]
        winner=max(valid,key=lambda r:r['best']['reward'])
        qwinner=max(valid,key=lambda r:r['best']['q'])
        resumed=run(ROOT,cfg,BASE/spin,resume=True)
        assert resumed['counters']==summary['counters'] and resumed['memory']==summary['memory']
        ledger_dir=out/spin;ledger_dir.mkdir()
        ledger=WorkLedger(ledger_dir,cfg)
        evaluator=UnifiedEvaluator(ROOT,cfg,ledger)
        check_rows=[]
        for record in {r['candidate_id']:r for r in (winner,qwinner)}.values():
            item=UnifiedCandidate.model_validate(record['proposal'])
            card=FAMILIES[item.family].model_validate(record['best']['card'])
            verified=evaluator.evaluate(item,card)
            if verified['status']!='scored':raise ArithmeticError('Finalist replay failed: '+str(verified))
            if abs(verified['q']-record['best']['q'])>1e-4:raise ArithmeticError('Finalist score did not replay')
            tensor,forward,_=evaluator.forwards[item.family](card)
            engine=evaluator.exp.make(tensor,cfg.background)
            engine.upper[engine.index['signal_strength']]=verified['normalization_cap']['profile_upper']
            # Independent initial point, with identical likelihood and constraints.
            warm=dict(zip(engine.names,engine.initial))
            warm['signal_strength']=min(.2,engine.upper[engine.index['signal_strength']]*.3)
            fit=engine.profile(warm=warm,max_evaluations=5000,tolerance=5e-5)
            checks=[dict(optimizer='native_independent_start',converged=fit['converged'],nll=fit['evaluation']['nll'])]
            if not fit['converged']:
                from mass_profile_optimizer_20261018 import scaled_profile
                fit=scaled_profile(engine,warm=warm,max_evaluations=5000,tolerance=5e-5)
                checks.append(dict(optimizer='independent_Fisher_coordinate_start',converged=fit['converged'],nll=fit['evaluation']['nll']))
            if not fit['converged']:raise ArithmeticError('Independent nuisance start unresolved')
            discrepancy=abs(fit['evaluation']['nll']-verified['fit']['nll'])
            if discrepancy>5e-5:raise ArithmeticError('Independent nuisance start disagrees')
            write_json(ledger_dir/(record['candidate_id']+'_independent_profile.json'),fit)
            stress_bound=None
            try:
                stress=audit(card,item.family,UnitarityPolicy(energies_GeV=(1.,),geometric_midpoints=False))
                stress_bound=stress['largest']*verified['amplitude_scale']
                stress_result=enforce(stress,verified['amplitude_scale'])
            except GateFailure as e:stress_result=dict(status=e.status,**e.feedback)
            check_rows.append(dict(candidate=record['candidate_id'],score_replay_q=verified['q'],
                independent_profile_checks=checks,independent_nll_difference=discrepancy,
                primary_gate=verified['unitarity_summary'],stress_1_GeV=stress_result,
                stress_1_GeV_bound=stress_bound))
        counts=Counter()
        for r in rounds:counts.update(r['outcome_counts'])
        report['spins'][spin]=dict(old_best=old['best'][spin],best_reward=winner,best_q=qwinner,
            rounds_completed=summary['rounds_completed'],candidate_records=len(rounds),outcome_counts=dict(counts),
            scored_DE_stages=sum(r['best'] is not None and bool(r['proposal']['coordinates']) for r in rounds),
            DE_converged_stages=sum(r['DE_converged'] for r in rounds),counters=summary['counters'],
            resume_idempotent=True,finalist_checks=check_rows,
            candidates=[dict(id=r['candidate_id'],q=r['best']['q'] if r['best'] else None,
                reward=r['best']['reward'] if r['best'] else None,outcomes=r['outcome_counts']) for r in rounds])
        write_json(BASE/'comparison.json',report)
        print(json.dumps(dict(spin=spin,old_q=old['best'][spin]['q'],new_best_q=qwinner['best']['q'],
            reward_winner=winner['candidate_id'],counts=dict(counts),verified=True)),flush=True)
    report['status']='completed'
    report['validation']=json.loads((ROOT/'logs/validation_summary.json').read_text())
    write_json(BASE/'comparison.json',report)


if __name__=='__main__':main()
