"""Bounded LZ response audit and paired fixed-model fits. No theory search.

Run after validate. All outputs use a new directory. Do not tune to the event or
published coupling intervals. Failures remain failures, never exclusions.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import shutil
import time
import numpy as np
from scipy.special import ndtr,ndtri,logsumexp
from scipy.optimize import brentq
from lz_2d_fixed_model import fit_case,write,ROOT
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.lz_2d_approx import MomentResponse,gaussian_bins,X_EDGES,Y_EDGES,anchor_efficiency
from dm_discovery.lz_response_latent import LatentResponse,detector_components,VERSION
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.lz_published_results import load_published_results,lookup_result
from dm_discovery.search import source_fingerprint,snapshot_sources

LATENTS=ROOT/'benchmarks/lz_latent_response_v1_20261010'
LEGACY=ROOT/'benchmarks/lz_2d_response_v1_20261010'
PROTOCOL=dict(
    task='ER recombination tail and high-energy NR response, fixed O1 only',
    inference_tier='approximate_recast',mass_GeV=1000.,primary_delta_keV=300.,
    paired=['moment_baseline','latent_NR_only','latent_ER_only','latent_both'],
    extra_cases=['latent_both_delta200','latent_both_delta350','upper_efficiency_width5','upper_efficiency_width20'],
    acceptance='Published 5.4/269.9 keV half-efficiency and .96 plateau are INPUTS; no limit-curve tuning.',
    numerical=dict(ER_panel_width=.125,NR_panel_width=.5,suborder=6,bin_order=24,
        tail_relative_tolerance_above_1e_minus12=.002,tail_total_relative_L1=.0002,
        mc_histogram_L1=.05,probability_sum_tolerance=1e-8),
    mc='2.4 million existing independent GetQuanta/binomial detector draws; zero statistical calibration toys',
    band_sigma='Paper does not specify conversion of non-Gaussian band separation to sigma. Report quantiles AND CDF-equivalent z; do not equate them.',
    gains='Published g1=.110 +/-.002, g2=34.5 +/-1.1 for response diagnostics, not extra fitted priors.',
    raw_roi='S1c 3--600, log10 S2c 2.75--4.15; raw S2>645 unavailable in proxy',
    global_pvalue=None,local_pvalue=None,llm_calls=0,statistical_calibration_toys=0,
    official_reproduction=False,
)

class HybridResponse:
    def __init__(self,er,nr):
        self.er=er;self.nr=nr
        card=dict(ER=er.sha256,NR=nr.sha256,version=VERSION)
        self.sha256=hashlib.sha256(json.dumps(card,sort_keys=True).encode()).hexdigest()
        self.manifest=card
        self.assumptions=(
            'ER response: '+('latent skew recombination in linear S1/S2' if isinstance(er,LatentResponse) else 'legacy moment Gaussian in S1/logS2'),
            'NR response: '+('latent skew recombination in linear S1/S2' if isinstance(nr,LatentResponse) else 'legacy moment Gaussian in S1/logS2'),
            'Published mean yields/ER recombination variance; old WS2024 NR fluctuation parameters and default skewness are assumptions.',
            'Latent model adds compound-binomial DPE variance. Residual quanta and detector smearing approximate.',
            'No full 2026 maps/raw-S2 cut/EC-specific response; independent MC verifies the declared proxy only.',
        )
    def kernel(self,kind,*args,**kwargs):
        return (self.er if kind=='ER' else self.nr).kernel(kind,*args,**kwargs)


def independent_mc(out):
    manifest=json.loads((LATENTS/'manifest.json').read_text())
    if hashlib.sha256((LATENTS/'mc_histograms.csv').read_bytes()).hexdigest()!=manifest['mc_sha256']:
        raise ValueError('MC hash mismatch')
    bins=json.loads((LATENTS/'mc_bins.json').read_text())
    with (LATENTS/'mc_histograms.csv').open() as f: rows=list(csv.DictReader(f))
    r=LatentResponse(LATENTS);results=[]
    for point,b in enumerate(bins):
        k=b['kind'];e=b['energy_keV'];x=np.r_[-np.inf,b['x_edges'],np.inf];y=np.r_[-np.inf,b['linear_s2_edges'],np.inf]
        m,c,w=detector_components(r.parameters(k,[e])[0])
        predicted=np.einsum('i,ijk->jk',w,gaussian_bins(m,c,x,y,order=48))
        observed=np.zeros_like(predicted);n=None
        for row in rows:
            if row['kind']==k and float(row['energy_keV'])==e:
                n=int(row['draws']);observed[int(row['xbin']),int(row['ybin'])]=int(row['count'])/n
        err=float(abs(predicted-observed).sum())
        results.append(dict(kind=k,energy_keV=e,draws=n,histogram_L1=err,
            probability_sum=float(predicted.sum()),passed=err<=.05 and abs(predicted.sum()-1)<1e-8))
        np.savez_compressed(out/f'mc_{k}_{e:g}.npz',predicted=predicted,observed=observed,x_edges=x,y_edges=y)
    write(out/'independent_mc.json',dict(results=results,quanta_calls=manifest['quanta_calls'],
        all_passed=all(x['passed'] for x in results),mc_sha256=manifest['mc_sha256'],
        limitation='Bulk histogram validation against the declared NEST/detector proxy, NOT a calibrated experimental 6-sigma tail.'))
    return results


def numerical_checks(out,er,nr):
    rows=[]
    x=[500,525,550,575,600];y=np.linspace(3.85,4.15,13)
    for kind,energies,r in [('ER',[60,70,80,90,100],er),('NR',[50,150,200,248,269.9,300,350],nr)]:
        ref=LatentResponse(LATENTS,panel_width=.0625 if kind=='ER' else .25)
        a=r.kernel(kind,energies,x,y,order=24);b=ref.kernel(kind,energies,x,y,order=48)
        active=b>1e-12;rel=float(np.max(abs(a[active]/b[active]-1)))
        l1=float(abs(a-b).sum()/b.sum())
        rows.append(dict(kind=kind,energies_keV=energies,max_bin_relative_error_above_1e_minus12=rel,
            relative_total_L1=l1,passed=rel<=.002 and l1<=.0002))
        np.savez_compressed(out/f'quadrature_{kind}.npz',nominal=a,refined=b,x_edges=x,y_edges=y,energies=energies)
    write(out/'numerical_checks.json',rows)
    if not all(x['passed'] for x in rows):raise ArithmeticError('Response quadrature check failed before fit')
    return rows


def response_audit(out,er,nr,old):
    event=[540.07916,3.966964];rows=[]
    for kind,r in [('ER',er),('NR',nr)]:
        cdf=r.band_cdf(kind,*event,step=.5)
        quantiles=[brentq(lambda y:r.band_cdf(kind,event[0],y,step=1)-q,2.5,5.8,xtol=1e-8) for q in [.1,.5,.9]]
        q10,med,q90=quantiles
        rows.append(dict(kind=kind,cdf=cdf,cdf_equivalent_z=float(ndtri(cdf)),
            event_log10_s2=event[1],q10=q10,median=med,q90=q90,
            lower_quantile_width_z=(event[1]-med)/((med-q10)/ndtri(.9)),
            symmetric_quantile_width_z=(event[1]-med)/((q90-q10)/(2*ndtri(.9))),
            quoted_paper_separation=-6.7 if kind=='ER' else -1.5,
            quoted_sigma_definition_confirmed=False,
            energy_grid_z_difference=float(abs(ndtri(cdf)-ndtri(r.band_cdf(kind,*event,step=1)))),
            flat_energy_endpoint_study=[dict(upper_keV=cap,cdf_equivalent_z=float(ndtri(r.band_cdf(kind,*event,step=1,energy_max=cap))))
                for cap in ([100.,150.,200.] if kind=='ER' else [330.,500.,700.])]))
    # Pointwise tests of public gain uncertainty and uncalibrated width/skew alternatives.
    diagnostics=[]
    for g1,g2,w in [(.110,34.5,1.),(.108,33.4,1.),(.108,35.6,1.),(.112,33.4,1.),(.112,35.6,1.),(.110,34.5,.8),(.110,34.5,1.2)]:
        p=float(nr.kernel('NR',[269.9],[3,600],[2.75,4.15],g1=g1,g2=g2,width=w,order=48).sum())
        diagnostics.append(dict(g1=g1,g2=g2,nr_width_scale=w,raw_ROI_probability=p,
            roi_times_assumed_0p96=p*.96,published_total_efficiency=.5,
            total_efficiency_not_reproduced=abs(p*.96-.5)>.1))
    energies=np.unique(np.r_[np.arange(1.,330.,2.),5.4,269.9,330.])
    p=nr.kernel('NR',energies,[3,600],[2.75,4.15],order=48).sum((1,2))
    legacy=old.kernel('NR',energies,[3,600],[2.75,4.15],order=48).sum((1,2))
    anchor=anchor_efficiency(energies)
    np.savez_compressed(out/'efficiency_diagnostic.npz',energy=energies,latent_roi=p,legacy_roi=legacy,anchor_input=anchor)
    write(out/'response_audit.json',dict(bands=rows,high_NR_diagnostics=diagnostics,
        anchor_consistency=dict(max_anchor_minus_raw_probability=float(np.max(anchor-p)),
            energies_anchor_exceeds_raw_by_over_0p01=energies[anchor>p+.01].tolist(),
            interpretation='Anchored conditional response is an empirical surrogate, not a derived cut-efficiency model.'),
        official_band_reproduction=False,
        reference='https://arxiv.org/html/2609.02823v1',
        unresolved='Full analysis detector configuration, band-sigma definition, extreme-tail calibration, numerical total efficiency and covariance.'))
    return rows,diagnostics


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--audit-only',action='store_true');a=p.parse_args()
    source=source_fingerprint(ROOT);v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Validate current source first')
    out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True);snapshot_sources(ROOT,out)
    for script in [__file__,ROOT/'benchmarks/lz_2d_fixed_model.py',ROOT/'benchmarks/lz_latent_response.py',ROOT/'benchmarks/nest_lz_latents.cpp']:
        shutil.copy2(script,out/Path(script).name)
    shutil.copy2(ROOT/'logs/validation_summary.json',out/'validation_summary.json')
    write(out/'protocol.json',PROTOCOL|dict(source_hash=source,evaluator_version=EVALUATOR_VERSION))
    old=MomentResponse(LEGACY);er=LatentResponse(LATENTS);nr=LatentResponse(LATENTS,panel_width=.5)
    started=time.time()
    mc=independent_mc(out);checks=numerical_checks(out,er,nr)
    bands,diagnostics=response_audit(out,er,nr,old)
    print(json.dumps(dict(stage='response_audit',elapsed_seconds=time.time()-started)),flush=True)
    cases=[]
    if not a.audit_only:
        data=load_observations(ROOT/DEFAULT_ARCHIVE);bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
        configurations=[('moment_baseline',old,old,300.,10.),('latent_NR_only',old,nr,300.,10.),
            ('latent_ER_only',er,old,300.,10.),('latent_both',er,nr,300.,10.),
            ('latent_both_delta200',er,nr,200.,10.),('latent_both_delta350',er,nr,350.,10.),
            ('upper_efficiency_width5',er,nr,300.,5.),('upper_efficiency_width20',er,nr,300.,20.)]
        published=load_published_results(ROOT/DEFAULT_ARCHIVE)
        for name,e,n,delta,width in configurations:
            response=HybridResponse(e,n);path=out/name
            print(json.dumps(dict(stage='starting_case',name=name,elapsed_seconds=time.time()-started)),flush=True)
            try:
                s,t=fit_case(data,bg,response,path,delta=delta,efficiency_model='published_anchors',high_efficiency_width=width)
                s.update(case=name,response_hash=response.sha256,response_card=response.manifest,
                    source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast')
                # Never use official results to calibrate a template or fit.
                official=lookup_result(published,'O01s',mass_GeV=1000.,delta_keV=delta)
                s['official_reference']=official
                write(path/'response_identity.json',s)
                cases.append(s)
            except (ValueError,ArithmeticError) as exc:
                path.mkdir(exist_ok=True)
                failure=dict(case=name,status='numerical_or_input_failure',reason=str(exc),nll=None,
                    inference_tier='approximate_recast',source_hash=source,evaluator_version=EVALUATOR_VERSION,
                    response_hash=response.sha256,global_pvalue=None)
                write(path/'failure.json',failure);cases.append(failure)
        # Preserve costly computed kernels and the complete numerical identity.
        for name,r in [('ER',er),('NR',nr)]:
            for i,(key,value) in enumerate(r.cache.items()):
                kind,en,xe,ye,width,order,g1,g2=key
                np.savez_compressed(out/f'kernel_{name}_{i}.npz',log_kernel=value,energy=np.frombuffer(en),
                    x_edges=np.frombuffer(xe),y_edges=np.frombuffer(ye),width=width,order=order,g1=g1,g2=g2,
                    kind=kind,response_hash=r.sha256)
    write(out/'summary.json',dict(status='completed_with_experimental_validation_blockers',
        source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
        latents_sha256=er.file_sha256,response_ER_sha256=er.sha256,response_NR_sha256=nr.sha256,
        dataset_archive_sha256=hashlib.sha256((ROOT/DEFAULT_ARCHIVE).read_bytes()).hexdigest(),
        mc_results=mc,numerical_checks=checks,bands=bands,high_NR_diagnostics=diagnostics,cases=cases,
        kernel_evaluations=dict(ER=er.kernel_evaluations,NR=nr.kernel_evaluations),
        profile_fits=sum(s.get('fits',0) for s in cases),optimizer_evaluations=sum(s.get('optimizer_evaluations',0) for s in cases),
        case_failures=sum(s['status']!='fit_completed' for s in cases),
        independent_GetQuanta_calls=2400000,statistical_calibration_toys=0,llm_calls=0,
        local_pvalue=None,global_pvalue=None,official_reproduction=False,
        wall_seconds=time.time()-started,validation_tests=v))
    print(json.dumps(dict(status='completed',cases=len(cases),wall_seconds=time.time()-started)),flush=True)

if __name__=='__main__':main()
