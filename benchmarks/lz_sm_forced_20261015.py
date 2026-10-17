"""Finite diagnostic: force neutron yield and retain full companion spectra."""
import argparse,json
from pathlib import Path
from lz_sm_comparison_20261015 import Run,write

def main(out,bank,run):
    r=Run(out,bank);base=json.loads((run/'attempts.json').read_text())
    # One shared declared 90-start ceiling across the main fit and this audit.
    r.attempts=list(base);rows=[]
    for scenario in ('neutron_tagged','neutron_untagged_stress'):
        null=json.loads((run/scenario/'null/fit.json').read_text())
        for key in ('E6','E7','E8'):
            e=r.engine(scenario)
            if scenario=='neutron_tagged':e.audit_fixed={'lambda_PN':.05,'lambda_DN':.87}
            scale=.08 if scenario=='neutron_tagged' else 1.
            fixed={name:0. for name in e.neutron_names};fixed[f'neutron_{key}_total']=1./scale
            fit=r.fit(e,scenario+'/'+key,False,null['evaluation']['parameters'],fixed)
            diag=r.diagnostics(e,fit)
            rows.append(dict(scenario=scenario,key=key,incident_MeV=r.manifest['audit'][key]['incident_MeV'],
                delta_nll=fit['evaluation']['nll']-null['evaluation']['nll'],counts=diag['counts']['neutron'],
                event_bin_total=diag['event_bin_total'],kkt=fit['kkt']))
            write(out/'forced_checks.json',rows)
    write(out/'summary.json',dict(total_profile_starts=len(r.attempts),new_profile_starts=len(r.attempts)-len(base),
        objective_calls=sum(a['optimizer_evaluations'] for a in r.attempts),rows=rows,
        caveat='fixed selected science yield one and fixed tag fractions; profiled other nuisances, not a confidence interval',
        local_pvalue=None,global_pvalue=None,inference_tier='approximate_recast'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--bank',type=Path,required=True)
    p.add_argument('--run',type=Path,required=True);a=p.parse_args();main(a.output,a.bank,a.run)
