"""Finite sampler diagnostics and indexed free-nucleon matching probes.

No experimental fitting, API calls, toys, or new independent physics reference.
Do not interpret a matching probe as a certified full nuclear prediction.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.f16_policy import VERSION, _mask, select_context, materialize
from dm_discovery.f_grammar import FCandidate,FBlock
from dm_discovery.f_matching import compile_nr,matching_audit
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedConfig


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();root=Path(__file__).resolve().parents[1]
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    validated=json.loads((root/'logs/validation_summary.json').read_text())
    source=source_fingerprint(root)
    if validated['status']!='passed' or validated['source_hash']!=source:
        raise ValueError('Validate current source before these bounded checks')
    cfg=UnifiedConfig.model_validate_json((root/'configs/f16_uniform_adaptive_mock_20261022.json').read_text())
    rng=np.random.default_rng(92471)
    masks=np.array([_mask(rng,[.5]*16) for _ in range(20000)])
    draws=[select_context([],r,cfg) for r in range(1,41)]
    # There is deliberately no scored history in this pure proposal test.
    cards=[materialize(d) for d in draws]
    audit=[]
    for delta in (0.,350.,-350.):
        for a in range(16):
            c=FCandidate(name=f'A{a+1}',mass_GeV=1000,delta_keV=delta,
                         reference_GeV=.25,blocks=(FBlock(direction=a),),max_degree=0)
            row=dict(A_index=a+1,direction_zero_based=a,mass_GeV=1000,delta_keV=delta)
            try:
                coeff,match=compile_nr(c);check=matching_audit(c,coeff)
                row.update(status='passed_free_nucleon_matching_probe',maximum_relative_error=check['maximum_relative_error'],matching=match)
            except NotImplementedError as e:row.update(status='unsupported_physics',reason=str(e))
            except ArithmeticError as e:row.update(status='numerical_unresolved',reason=str(e))
            audit.append(row)
    summary=dict(inference_tier='synthetic_test',dataset_hash=None,data_used=False,
        source_hash=source,evaluator_version=EVALUATOR_VERSION,policy_version=VERSION,
        validation=validated,
        sampling=dict(draws=20000,expected_mean_active=8.,mean_active=float(masks.sum(axis=1).mean()),
            activation_frequencies=masks.mean(axis=0).tolist(),
            above_three_fraction=float((masks.sum(axis=1)>3).mean())),
        materialized_proposals=dict(count=len(cards),actual_data_fits=0,
            max_active=max(sum(d['draw']['mask']) for d in draws),
            observed_directions=sorted({a+1 for d in draws for a,on in enumerate(d['draw']['mask']) if on}),
            min_DE_parameters=min(len(c.coordinates) for c in cards),max_DE_parameters=max(len(c.coordinates) for c in cards),
            phases=dict(Counter(d['phase'] for d in draws)),
            purpose='Materialization/transport only; empty history implies fallback uniform after warmup'),
        matching_counts=dict(Counter(r['status'] for r in audit)),matching_probes=audit,
        physical_scope='Fixed unit t-independent F, one direction at a time, m=1000 GeV, delta=0,+/-350 keV. This is a numerical leading free-nucleon check, not independent nuclear validation, unitarity certification, or full likelihood scoring.',
        actual_API_calls=0,global_pvalue=None)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (out/'draws.json').write_text(json.dumps(draws,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('matching_probes','validation')},indent=2))


if __name__=='__main__':main()
