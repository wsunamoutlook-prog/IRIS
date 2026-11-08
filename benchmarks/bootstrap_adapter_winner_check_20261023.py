"""Fresh-ledger winner replay and independent nuisance starts; no new DE search."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[k]='1'
import argparse,json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.f_grammar import FCandidate
from dm_discovery.unified_schema import UnifiedCandidate
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.bootstrap_adapter import BootstrapNuclearEvaluator,from_native
from dm_discovery.unified_ledger import WorkLedger
from benchmarks.bootstrap_adapter_compare_20261023 import ROOT,config,frozen,save


def main():
    p=argparse.ArgumentParser();p.add_argument('--comparison',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve();out.mkdir(exist_ok=False)
    comparison=json.loads((args.comparison/'summary.json').read_text());assert comparison['status']=='completed'
    source=source_fingerprint(ROOT);assert source==comparison['protocol']['source_hash']
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text());assert validation['source_hash']==source and validation['status']=='passed'
    save(out/'protocol.json',dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,
        dataset_hash=comparison['protocol']['dataset_hash'],background_hash=comparison['protocol']['background_hash'],
        inference_tier='approximate_recast',global_pvalue=None,q_absolute_tolerance=1e-5,
        scope='Fresh winner replay and nuisance-only warm=None starts; no DE, no modification of search records'))
    rows=[]
    for arm,cls in (('indexed',UnifiedEvaluator),('correlated',BootstrapNuclearEvaluator)):
        best=comparison['arms'][arm]['best_q']
        if best is None:continue
        target=out/arm;target.mkdir();cfg=config('winner_'+arm).model_copy(update={'de_workers':1})
        ledger=WorkLedger(target,cfg);ev=cls(ROOT,cfg,ledger);frozen(ev)
        card=FCandidate.model_validate(best['card']);item=UnifiedCandidate(id='winner_'+arm,family='fermion',amplitude_json=card.model_dump_json(),rationale='Independent winner re-evaluation')
        result=ev.evaluate(item,card);save(target/'replayed.json',result)
        assert result['status']=='scored' and abs(result['q']-best['q'])<1e-5
        ev.load_forward();tensor,a,_=ev.forwards['fermion'](card)
        engine=ev.exp.make(tensor,cfg.background)
        upper=result['normalization_cap']['profile_upper'];engine.upper[engine.index['signal_strength']]=upper
        engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=upper,normalization=item.normalization))
        null=ev.profile(engine,{'signal_strength':0.},None,'independent_null_start')
        alt=ev.profile(engine,None,None,'independent_signal_start')
        save(target/'independent_null.json',null);save(target/'independent_signal.json',alt)
        q=2*(null['evaluation']['nll']-alt['evaluation']['nll'])
        delta=abs(q-result['q'])
        row=dict(arm=arm,search_q=best['q'],replayed_q=result['q'],independent_start_q=q,
            absolute_q_change=delta,status='passed' if delta<1e-5 else 'profile_start_dependence_unresolved',
            counters=ledger.counters(),experiment=ev.contract)
        rows.append(row);print(json.dumps({k:v for k,v in row.items() if k not in ('counters','experiment')}),flush=True)
        # The original ranking is immutable, even if a diagnostic finds a better local profile.
    save(out/'summary.json',dict(status='passed' if all(r['status']=='passed' for r in rows) else 'unresolved',
        rows=rows,source_hash=source,evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast',global_pvalue=None))


if __name__=='__main__':main()
