"""Six fixed controls outside the old splitting box; no fit, scan or API call."""
import argparse
import json
from pathlib import Path

import numpy as np

from mass_domain_checks_20261019 import card
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.splitting_domain import kinematic_screen, splitting_search_policy
from dm_discovery.unified_evaluator import UnifiedEvaluator, audits
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unitarity_gate import GateFailure, enforce


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[1]
    cfg=UnifiedConfig(analysis_id='splitting_fixed_controls')
    evaluator=UnifiedEvaluator(root,cfg,None);evaluator.load_forward()
    previous=json.loads((root/'logs/mass_domain_20261019/frozen_inputs_comparison.json').read_text())
    frozen={name:dict(unchanged=evaluator.contract[name]==old['current'],current=evaluator.contract[name]) for name,old in previous.items()}
    if not all(v['unchanged'] for v in frozen.values()):
        raise RuntimeError('Frozen experiment changed')
    declaration=dict(analysis_id=cfg.analysis_id,evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(root),inference_tier='synthetic_test',
        scope='Fixed amplitude/matching/forward controls on the frozen approximate-recast bank; no likelihood fit or experimental reproduction',
        dataset_hash=evaluator.contract['dataset_hash'],experiment=evaluator.contract,
        frozen_inputs=frozen,policy=splitting_search_policy(),real_api_calls=0,likelihood_fits=0,
        global_pvalue=None,predeclared_checks='Existing unmodified matching tolerances, hard unitarity gate at card normalization, finite positive forward reference count')
    (out/'contract.json').write_text(json.dumps(declaration,indent=2)+'\n')
    rows=[]
    for family in ('scalar','fermion','vector'):
        for mass,delta in ((50.,-850.),(100000.,420.)):
            c=card(family,mass,delta,False)
            row=dict(family=family,mass_GeV=mass,delta_keV=delta,card=c.model_dump(mode='json'),kinematics=kinematic_screen(c))
            try:
                if row['kinematics']['status']!='passed_necessary_screen':
                    raise NotImplementedError(row['kinematics']['reason'])
                matching,wave=audits(family,c,cfg.unitarity)
                row.update(matching=matching,unitarity=enforce(wave,1.,cfg.unitarity))
                tensor,forward,weights=evaluator.forwards[family](c)
                if not np.isfinite(weights).all() or not np.isfinite(forward['reference_selected_count']) or forward['reference_selected_count']<=0:
                    raise ArithmeticError('Forward count or weights unresolved')
                row.update(status='passed',forward=forward)
            except (NotImplementedError,ValueError,ArithmeticError,GateFailure) as exc:
                row.update(status=getattr(exc,'status','unsupported_physics' if isinstance(exc,(NotImplementedError,ValueError)) else 'numerical_unresolved'),reason=str(exc),error_type=type(exc).__name__)
            rows.append(row)
            (out/f'case_{len(rows):02d}.json').write_text(json.dumps(row,indent=2,allow_nan=False)+'\n')
            print(json.dumps({k:v for k,v in row.items() if k not in ('card','matching','unitarity','forward','kinematics')}),flush=True)
    (out/'summary.json').write_text(json.dumps(dict(declaration,passed=sum(r['status']=='passed' for r in rows),cases=len(rows),rows=rows),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
