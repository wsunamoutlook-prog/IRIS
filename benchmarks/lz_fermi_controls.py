"""Eight real-SED fixed-coupling sensitivity controls; not joint-fit candidates.

Uses only the existing vector-card domain. Large gamma rates must visibly
change the released likelihood. These controls need not fit LZ and are not
discovery/exclusion confidence statements.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_agent import immutable
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.amplitude_lz_evaluator import load_prepared,signal_template
from dm_discovery.cross_scale import VectorBenchmark,DwarfJointSED,PhotonYields,photon_flux
from dm_discovery.search import source_fingerprint
from lz_fermi_review import independent_rates

ROOT=Path(__file__).resolve().parents[1]


def controls(out):
    out=Path(out);out.mkdir(exist_ok=False)
    data=ROOT/'data/cross_scale_v1_20261009'
    d=DwarfJointSED(data,['Draco','Sculptor'],accept_conditional_independence=True);y=PhotonYields(data)
    base=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    rows=[]
    for m,M in ((500,750),(1000,3000)):
        for g in (.05,.1,.2,.3):
            q=VectorBenchmark(m_chi_GeV=m,mediator_GeV=M,g_chi=1,g_quark=g)
            result=d.evaluate(q,y);refs=independent_rates(q)
            error=max(abs(refs[k]/q.sigma_v_by_flavour()[k]-1) for k in refs)
            if error>1e-12:raise ArithmeticError('Independent control rate failed')
            scan=[]
            for s in d.seds:
                p=result['per_dwarf'][s.name];flux=photon_flux(q,y,s)*10**(p['log10J']-s.log10j)
                scan.append(float(np.max(flux/(s.norm[:,-1]*s.ref_dnde))))
            card=DensityAmplitude(form='vector_quark',mass_GeV=m,elementary=q)
            selected=signal_template(card,base,.5)['reference_selected_count']
            rows.append(dict(particle=q.model_dump(),sigma_v=sum(refs.values()),fermi=result,
                nominal_LZ_selected_count=selected,max_profiled_scan_fractions=scan,
                trace_relative_error=error,interpretation='Fixed-point sensitivity control, not an allowed joint-fit solution'))
    result=dict(status='passed',fixed_controls=len(rows),per_dwarf_J_profiles=2*len(rows),rows=rows,
        maximum_gamma_delta_nll=max(r['fermi']['delta_nll_vs_null'] for r in rows),
        max_trace_relative_error=max(r['trace_relative_error'] for r in rows),
        inference_tier='approximate_recast',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        official_reproduction=False,local_pvalue=None,global_pvalue=None)
    immutable(out/'controls.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    print(json.dumps({k:v for k,v in controls(a.output).items() if k!='rows'},indent=2))
