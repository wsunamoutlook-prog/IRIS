"""Fixed-card checks only: no agent, optimization, API or changed detector inputs."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.f_grammar import FCandidate, FBlock
from dm_discovery.f_matching import term
from dm_discovery.scalar_space import ScalarSpace, ScalarTerm
from dm_discovery.spin_one import VectorSpace, VectorTerm
from dm_discovery.unified_evaluator import UnifiedEvaluator, audits
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unitarity_gate import GateFailure, enforce
from dm_discovery.search import source_fingerprint


def card(family,mass,delta,pseudo):
    common=dict(name='mass_domain_fixed_check',mass_GeV=mass,delta_keV=delta,
                coefficient_GeV_minus2=1e-8)
    species='complex_transition' if delta else 'complex_elastic'
    if family=='scalar':
        return ScalarSpace(**common,species=species,
            terms=(ScalarTerm(direction='P' if pseudo else 'S'),))
    if family=='vector':
        return VectorSpace(**common,species=species,
            terms=(VectorTerm(tensor='I',direction='P' if pseudo else 'S'),))
    return FCandidate(**common,blocks=(FBlock(contact=term('SP' if pseudo else 'SS')),))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[1]
    config=UnifiedConfig(analysis_id='mass_domain_fixed_checks')
    evaluator=UnifiedEvaluator(root,config,None);evaluator.load_forward()
    declaration=dict(evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(root),
        experiment=evaluator.contract,real_api_calls=0,optimizations=0,
        cases='S and P nucleon currents at mass 1 and 100000 GeV, delta -350,0,350 keV; all three spins',
        scope='Finite fixed-card numerical controls; no experimental fit or complete domain certification')
    (out/'contract.json').write_text(json.dumps(declaration,indent=2)+'\n')
    rows=[]
    for family in ('scalar','fermion','vector'):
        for mass in (1.,100000.):
            for delta in (-350.,0.,350.):
                for pseudo in (False,True):
                    c=card(family,mass,delta,pseudo)
                    row=dict(family=family,mass_GeV=mass,delta_keV=delta,
                             structure='P' if pseudo else 'S',card=c.model_dump(mode='json'))
                    start=time.monotonic()
                    try:
                        matching,wave=audits(family,c,config.unitarity)
                        gate=enforce(wave,1.,config.unitarity)
                        row.update(physics_status='passed',matching=matching,unitarity=gate)
                    except (ValueError,ArithmeticError,NotImplementedError,GateFailure) as exc:
                        row.update(physics_status=getattr(exc,'status',
                            'unsupported_physics' if isinstance(exc,NotImplementedError) else 'numerical_or_domain_unresolved'),
                            physics_reason=str(exc),error_type=type(exc).__name__)
                    # Also probe forward support without profiling any likelihood.
                    # This diagnostic cannot override a failed amplitude gate.
                    try:
                        tensor,audit,weights=evaluator.forwards[family](c)
                        row.update(forward_status='passed',forward=audit,
                                   weights_finite=bool(np.isfinite(weights).all()))
                    except (ValueError,ArithmeticError,NotImplementedError) as exc:
                        row.update(forward_status='unsupported_physics' if isinstance(exc,NotImplementedError) else 'numerical_or_domain_unresolved',
                                   forward_reason=str(exc),forward_error_type=type(exc).__name__)
                    row['seconds']=time.monotonic()-start;rows.append(row)
                    (out/f'case_{len(rows):02d}.json').write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')
                    print(json.dumps({k:v for k,v in row.items() if k not in ('card','matching','unitarity','forward')}),flush=True)
    summary=dict(declaration,cases=len(rows),
        physics_passed=sum(r['physics_status']=='passed' for r in rows),
        forward_passed=sum(r['forward_status']=='passed' for r in rows),
        both_passed=sum(r['physics_status']==r['forward_status']=='passed' for r in rows),
        rows=[{k:v for k,v in r.items() if k not in ('card','matching','unitarity','forward')} for r in rows])
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':main()
