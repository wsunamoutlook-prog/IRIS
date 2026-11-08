"""Replay masked fits, export component/bin diagnostics and constraint audit."""
from pathlib import Path
import argparse,csv,json,hashlib
import numpy as np
from lz_calibration_control_20261025 import engine_for,masks,poisson_terms,ROOT,OUT,write

def main(out):
    out.mkdir(parents=True,exist_ok=False);rows=[];transfers=[];sources={}
    with np.load(ROOT/'benchmarks/amplitude_campaign_20261011/moment_baseline.npz') as z:xe,ye=z['x_edges'],z['y_edges']
    with (out/'bin_components.csv').open('w') as f:
        writer=None
        for branch in ('moments','latent','moments_profiled','exec_beta'):
            engine,ev=engine_for(branch)
            if branch=='moments':
                spec=engine.spec.model_dump(mode='json')
                write(out/'auxiliary_audit.json',dict(
                    base_auxiliaries=spec.get('auxiliary'),base_linear_auxiliaries=spec.get('linear_auxiliary'),
                    constraint_names=engine.constraint_names,standardized_covariance=engine.cov.tolist(),
                    measured_inputs=engine.config,
                    aggregate_ER_constraint='Sum of published component prefit means; variances summed assuming independence. Not a separately released independent total measurement. Component covariance unavailable.',
                    controls=[dict(name=s['name'],sample_id=s['event_sample_id'],events=sum(s['counts'])) for s in spec['samples']],
                    joint_likelihood='Product of disjoint included-sample Poisson terms and each inherited auxiliary once; no new plot likelihood',
                    caution='Source and quoted errors inherited, not newly measured. Unpublished correlations fixed to reference assumptions. 17 independent ER selected-count strips do not supply a physical source/selection model.'))
            for scope in ('controls_only','low_s1_science_plus_controls'):
                path=OUT/f'{branch}_{scope}_v1/result.json';r=json.loads(path.read_text())
                sources[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
                if r['status']!='converged':raise ArithmeticError('Refuse to rank unconverged diagnostic')
                keep,reserved=masks(engine,xe,scope);engine.keep=keep
                p=np.array([r['fit']['evaluation']['parameters'][n] for n in engine.names])
                e=engine.evaluate(p);mu,jac,comp=engine.prediction(p);terms=poisson_terms(engine.counts,mu)
                error=e['nll']-r['fit']['evaluation']['nll']
                if abs(error)>1e-8:raise ArithmeticError('Replay mismatch')
                sci=engine.base.slices['science'];col=engine.index['er_science_15']
                g=r['fit']['evaluation']['parameters']
                rows.append(dict(branch=branch,scope=scope,nll=e['nll'],replay_error=error,kkt=r['fit']['kkt'],
                    included_observed=int(engine.counts[keep].sum()),reserved_observed=int(engine.counts[reserved].sum()),reserved_expected=float(mu[reserved].sum()),
                    bin443_expected=float(mu[sci][443]),bin443_observed=float(engine.counts[sci][443]),
                    event_bin_expected=float(mu[sci][888]),gain_EC_pulls={k:g[k] for k in ('gain1_z','gain2_z','L_z','M_z')},
                    high_ER_transfer=r['diagnostics']['high_ER_control_sensitivity']))
                # This is a fixed-other-nuisance slice, not another profile or p value.
                for val in (0.,1.,3.,10.,30.,100.):
                    if val>engine.upper[col]:continue
                    trial=p.copy();trial[col]=val;v=engine.evaluate(trial);mm,_,cc=engine.prediction(trial)
                    transfers.append(dict(branch=branch,scope=scope,ER_events_in_S1_500_550=val,
                        delta_nll=v['nll']-e['nll'],event_bin_expected=float(mm[sci][888]),
                        parameter_bounds=[float(engine.lower[col]),float(engine.upper[col])],
                        interpretation='Exact conditional slice at fixed other nuisances; no calibration of tail and no significance claim'))
                for sample,sl in engine.base.slices.items():
                    for local,idx in enumerate(range(sl.start,sl.stop)):
                        i,j=divmod(local,len(ye)-1)
                        record=dict(branch=branch,scope=scope,sample=sample,bin=local,included=bool(keep[idx]),reserved=bool(reserved[idx]),
                            observed=float(engine.counts[idx]),expected=float(mu[idx]),poisson_nll=float(terms[idx]))
                        record.update({name:float(v[idx]) for name,v in comp.items()})
                        if writer is None:writer=csv.DictWriter(f,fieldnames=list(record));writer.writeheader()
                        writer.writerow(record)
    write(out/'summary.json',dict(results=rows,source_files=sources,API_calls=0,theory_searches=0,DM_fits=0,
        background_profiles=len(rows),global_pvalue=None,official_reproduction=False,inference_tier='approximate_recast',
        event_hash=ev.exp.event_hash,explanation='All high-S1 science bins withheld from every new fit; prospective_blind=false. Heldout predictions have unresolved response/normalization uncertainty.'))
    write(out/'ER_transfer_slices.json',transfers)
    print(json.dumps(rows,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();main(a.output)
