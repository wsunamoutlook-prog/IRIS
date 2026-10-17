"""Independent forward integration and real released-likelihood regression.

Reference rate: separately implemented sin/cos Helm, Galactic velocity integral,
atom fractions and constants retained from round12; common physical assumptions.
This is not independent nuclear-many-body or experimental-response validation.
"""
from pathlib import Path
import argparse
import json
import math

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

from round12_recast_physics import reference_rate
from dm_discovery.physics import XE_ATOMIC_U
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.lz_joint import JointConfig, JointForward, JOINT_VERSION
from dm_discovery.lz_de import ForwardBudget, Journal
from dm_discovery.xenon_likelihood import Xenon1TLikelihood
from dm_discovery.storage import write_json

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    out=Path(parser.parse_args().output);out.mkdir(parents=True,exist_ok=False)
    tolerance=dict(relative=1e-5, absolute=1e-22, nll_absolute=.003,
                   published_template_limit_relative=5e-5)
    write_json(out/'predeclared_tolerances.json',tolerance,True)
    cfg=JointConfig(run_de=False,response_policy='table_support_only_assumed')
    release=Xenon1TLikelihood(ROOT)
    budget=ForwardBudget(20,Journal(out/'calls.jsonl'))
    forward=JointForward('free_isoscalar',cfg,release,budget,Journal(out/'evaluations.jsonl'))
    cases=[(50.,0.),(50.,110.),(1080.,350.)];rows=[];profiles=[]
    for mass,delta in cases:
        actual=forward.prediction([math.log10(mass),delta])
        # Independent support formula, not production recoil_endpoints/quadrature.
        support=[]
        speed=(cfg.halo.vesc_kms+cfg.halo.vlab_kms)/299792.458
        for atom in XE_ATOMIC_U:
            nucleus=atom*.93149410242-54*.00051099895
            mu=mass*nucleus/(mass+nucleus)
            rad=1-2*delta*1e-6/(mu*speed*speed)
            if rad>=0:
                support.extend(mu*mu*speed*speed/(2*nucleus)*(1+sign*math.sqrt(rad))**2*1e6
                               for sign in [-1,1])
        low,high=min(support),max(support)
        def rate(e):return reference_rate(e,mass,delta,1e-7,1e-7,cfg.halo)*365250.
        def integrate(a,b,weight=lambda e:1.):
            a=max(a,low);b=min(b,high)
            if b<=a:return 0.
            edges=sorted(set([a,b,*[v for v in support if a<v<b],*np.arange(a,b,10.)]))
            return sum(quad(lambda e:rate(e)*weight(e),u,v,epsabs=1e-24,epsrel=2e-8,limit=100)[0]
                       for u,v in zip(edges[:-1],edges[1:]))
        ref_true=np.array([integrate(a,b) for a,b in zip(release.true_edges[:-1],release.true_edges[1:])])
        # Explicit column sums independently check orientation/exposure/efficiency.
        ref_bins=np.array([sum(ref_true[t]*release.matrix[t,r] for t in range(277)) for r in range(80)])
        outside=integrate(0,release.true_edges[0])+integrate(release.true_edges[-1],high)
        obs=cfg.observation;sigma=obs.gaussian_sigma_keV;factor=2.84*.5
        lo,hi=obs.observed_window_keV
        count=integrate(low,high,lambda e:factor*.5*(math.erfc((e-hi)/(sigma*math.sqrt(2)))-math.erfc((e-lo)/(sigma*math.sqrt(2)))))
        intensity=integrate(low,high,lambda e:factor*math.exp(-.5*((248-e)/sigma)**2)/(sigma*math.sqrt(2*math.pi)))
        pairs=[('lz_count',actual['moments']['lz_count'],count),
               ('lz_intensity',actual['moments']['lz_intensity'],intensity),
               ('outside_true_count',actual['moments']['outside_true_count'],outside)]
        pairs += [(f'xenon_bin_{i}',a,b) for i,(a,b) in enumerate(zip(actual['moments']['xenon_bins'],ref_bins))]
        for quantity,a,b in pairs:
            error=abs(a-b)
            rows.append(dict(mass_GeV=mass,delta_keV=delta,quantity=quantity,actual=a,reference=b,
                absolute_error=error,relative_error=error/abs(b) if b else None,
                passed=bool(error<=tolerance['absolute']+tolerance['relative']*abs(b))))
        for mode in cfg.modes:
            ref=release.profile(ref_bins,count,intensity,mode,(cfg.coupling_norm_upper_GeV_minus2/math.sqrt(2e-14))**2)
            a=actual['profiles'][mode]
            error=abs(a['nll']-ref['nll'])
            profiles.append(dict(mass_GeV=mass,delta_keV=delta,mode=mode,
                actual_nll=a['nll'],reference_nll=ref['nll'],absolute_error=error,
                passed=error<=tolerance['nll_absolute']))
    template=ROOT/'benchmarks/round5_xenon_final/expected_counts_comparison.csv'
    signals=np.genfromtxt(template,delimiter=',',names=True)['upstream_expected']
    strength=brentq(lambda a:2*release.nll(a*signals)-2.705543454095404,.001,.1)
    original=json.loads((template.parent/'summary.json').read_text())['comparisons'][0]['upstream_limit_cm2']
    error=abs(strength*1e-45/original-1)
    passed=all(r['passed'] for r in rows+profiles) and error<=tolerance['published_template_limit_relative']
    write_json(out/'pointwise_comparisons.json',rows,True)
    write_json(out/'profile_comparisons.json',profiles,True)
    summary=dict(status='passed' if passed else 'failed',evaluator_version=JOINT_VERSION,
        source_hash=source_fingerprint(ROOT),dataset_hash=digest(dict(xenon=release.dataset_hash,cases=cases)),
        physics_comparison_tier='synthetic_test',public_template_tier='approximate_recast',
        comparisons=len(rows),profile_comparisons=len(profiles),forward_calls=budget.used,
        max_relative_error=max(r['relative_error'] or 0 for r in rows),
        max_nll_difference=max(r['absolute_error'] for r in profiles),
        public_template_limit_cm2=strength*1e-45,upstream_limit_relative_error=error,
        evidence='Independent scalar rate and adaptive integrals; shared Helm/SHM/NIST assumptions and public detector matrix. Not new nuclear or detector validation.',
        global_pvalue=None)
    write_json(out/'summary.json',summary,True);print(json.dumps(summary,indent=2))
    if not passed:raise SystemExit(1)


if __name__=='__main__':main()
