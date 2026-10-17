"""Supplement fixed-model checks with candidate shape and ideal-count ceilings.

No experiment efficiency is assumed to equal one: unselected counts are UPPER
bounds on observable counts, or future-response diagnostics, never exclusions.
"""
from pathlib import Path
import argparse,json,math,hashlib,shutil
import numpy as np
from dm_discovery.external_o1 import VERSION,quadrature,rate_by_element
from dm_discovery.lz_recast import o1_research_rate,gaussian_window_probability,TONNE_YEAR_KG_DAY
from dm_discovery.schemas import Halo,digest
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.storage import write_json

ROOT=Path(__file__).resolve().parents[1]


def calculate(row,order):
    mass,delta=row['mass_GeV'],row['delta_keV'];halo=Halo.model_validate(row['halo']);c=row['cp_GeV_minus2']
    e,w=quadrature('Xe',mass,delta,halo,order)
    rate=o1_research_rate(e,mass,delta,c,c,halo);sigma=math.sqrt(23**2+23**2)
    count=2.84*TONNE_YEAR_KG_DAY*.5*np.dot(w*rate,gaussian_window_probability(e,5.4,269.9,sigma))
    intensity=2.84*TONNE_YEAR_KG_DAY*.5*np.dot(w*rate,np.exp(-.5*((248-e)/sigma)**2)/(math.sqrt(2*math.pi)*sigma))
    values=dict(lz_count=count,lz_candidate_intensity_per_keV=intensity)
    for target,exposure,low in [('CF3I',3415.,7.),('C3F8',2571.,2.45)]:
        e,w=quadrature(target,mass,delta,halo,order,extra=[low,100])
        inside=(e>=low)&(e<=100)
        rates=rate_by_element(e[inside],target,mass,delta,c,halo)
        values[target+'_ideal_count_ceiling']=exposure*sum(np.dot(w[inside],r) for r in rates.values())
    e,w=quadrature('CaWO4',mass,delta,halo,order,extra=[40,120,300])
    rates=rate_by_element(e,'CaWO4',mass,delta,c,halo)
    for low,high in [(40,120),(120,300),(300,4000)]:
        inside=(e>=low)&(e<high)
        values[f'CaWO4_unselected_{low}_{high}_per_kg_day']=sum(np.dot(w[inside],r[inside]) for r in rates.values())
    return {k:float(v) for k,v in values.items()}


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--output',required=True);args=p.parse_args()
    src=ROOT/args.input;out=ROOT/args.output;sh=source_fingerprint(ROOT)
    original=json.loads((src/'summary.json').read_text())
    if original['source_hash']!=sh or json.loads((ROOT/'logs/validation_summary.json').read_text())['source_hash']!=sh:
        raise ValueError('Revalidate changed source')
    out.mkdir(parents=True,exist_ok=False);snapshot_sources(ROOT,out);shutil.copy2(__file__,out/Path(__file__).name)
    write_json(out/'protocol.json',dict(order_pair=[32,64],relative_tolerance=.003,absolute_tolerance=1e-10,
        lz_candidate='Density at 248 keV in the explicit Gaussian proxy; not official shape likelihood',
        pico='Ideal raw recoil counts within published <=100 keV analysis window. Efficiency<=1, not calibrated predictions or published limits.',
        cresst='Unselected true-energy rates above the released AR, not detector counts or an exclusion',
        global_pvalue=None),True)
    rows=[]
    for row in json.loads((src/'fixed_models.json').read_text()):
        if 'cp_GeV_minus2' not in row:continue
        first,second=calculate(row,32),calculate(row,64)
        errors={k:abs(first[k]-second[k]) for k in first}
        ok=all(errors[k]<=1e-10+.003*abs(second[k]) for k in errors)
        if abs(second['lz_count']-1)>.003:ok=False
        rows.append(dict(mass_GeV=row['mass_GeV'],delta_keV=row['delta_keV'],vlab_kms=row['vlab_kms'],
            coupling_GeV_minus2=row['cp_GeV_minus2'],prediction=second,
            conditional_candidate_density_per_keV=second['lz_candidate_intensity_per_keV']/second['lz_count'],
            quadrature_absolute_errors=errors,passed=ok,full_constraint_decision=None,global_pvalue=None))
    write_json(out/'predictions.json',rows,True)
    summary=dict(status='passed' if all(r['passed'] for r in rows) else 'numerical_review_required',
        source_hash=sh,dataset_hash=original['dataset_hash'],input_results_hash=hashlib.sha256((src/'fixed_models.json').read_bytes()).hexdigest(),
        evaluator_version=VERSION,inference_tier='approximate_recast',evaluated_scenarios=len(rows),
        global_pvalue=None,official_reproduction=False,
        meaning='Conditional physics predictions; no new fitted data or calibrated detector response')
    write_json(out/'summary.json',summary,True);print(json.dumps(summary,indent=2))
    return 0 if summary['status']=='passed' else 2


if __name__=='__main__':raise SystemExit(main())
