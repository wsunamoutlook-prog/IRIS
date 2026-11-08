"""Replay saved null points to attribute response differences; no new fitting."""
from pathlib import Path
import json
import numpy as np
from scipy.special import logsumexp
from lz_non_gaussian_fixed_20261025 import (ROOT, FixedEvaluator, JointConfig,
    runtime_config, const_tensor, load, digest)

B=ROOT/'benchmarks/lz_non_gaussian_20261025'

def main():
    output=B/'component_replay_v1.json'
    if output.exists():raise ValueError('Preserve previous diagnostics')
    results={}
    for branch,version in [('moments','v1'),('latent','v3')]:
        templates=B/f'conditional_{branch}_templates_{version}'
        manifest=load(templates)
        rt=runtime_config(JointConfig(arm='C',theory_scope='three_spin_contact',
            detector_response='eft2024_moments',point_budget=100))
        ev=FixedEvaluator(ROOT,rt,None)
        bank=dict(ev.exp.bank)
        bank['ordinary']=const_tensor(np.load(templates/'ordinary.npy'))
        bank['lines']={iso:[dict(row,tensor=const_tensor(
            np.load(templates/f'{iso}_{row["mode"]}.npy'),3 if row['shell'] else 2))
            for row in rows] for iso,rows in ev.exp.bank['lines'].items()}
        bank['hash']=digest(dict(parent=ev.exp.background_hash,diagnostic=manifest))
        ev.exp.bank=bank;ev.exp.background_hash=bank['hash']
        ker=np.load(templates/'nr.npy')
        if np.isnan(ker).any() or np.isposinf(ker).any():raise ArithmeticError('Invalid kernel')
        for kind,folder in [('neutron','sm_neutron_bank_v1_20261015'),('atmospheric','atmospheric_bank_v3_20261015')]:
            tensors={}
            for name in ev.exp.manifests[kind]['outputs']:
                with np.load(ROOT/'benchmarks'/folder/name) as z:w=z['weights']
                use=w>0
                v=logsumexp(ker[use]+np.log(w[use])[:,None,None],axis=0)
                tensors[Path(name).stem]=const_tensor(v-logsumexp(v))
            if kind=='neutron':ev.exp.nt=sorted(tensors.items())
            else:ev.exp.at=tensors
        records=[json.loads(p.read_text())['value'] for p in
            (B/f'conditional_{branch}_fit_v1/work/profile').glob('*.json')]
        nulls=[r for r in records if r['evaluation']['parameters']['signal_strength']==0]
        if len(nulls)!=1:raise ValueError('Expected one converged null')
        old=nulls[0]['evaluation'];engine=ev.exp.make(ev.dummy,rt.background)
        x=np.array([old['parameters'][p] for p in engine.names])
        replay=engine.evaluate(x)
        if abs(replay['nll']-old['nll'])>1e-8:raise ArithmeticError('Null replay disagrees')
        mu,_,components=engine.prediction(x)
        if not np.allclose(sum(components.values()),mu,rtol=1e-12,atol=1e-14):
            raise ArithmeticError('Component sum mismatch')
        offset=engine.base.slices['science'].start
        results[branch]=dict(null_NLL=old['nll'],replay_NLL_error=replay['nll']-old['nll'],
            bins={str(i):dict(observed=float(engine.counts[offset+i]),expected=float(mu[offset+i]),
                components={name:float(v[offset+i]) for name,v in components.items() if v[offset+i]>1e-12})
                for i in [888,443,498,442,557,325]})
    output.write_text(json.dumps(dict(note='Saved-null replay; no optimization, no tuned response, count expectations not p-values',results=results),indent=2)+'\n')
    print(json.dumps(results,indent=2))

if __name__=='__main__':main()
