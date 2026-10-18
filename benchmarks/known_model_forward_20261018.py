"""Frozen-detector Higgsino transition integration check, without any likelihood fit."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.known_models import higgsino_transition
from dm_discovery.f_nuclear import SpinBank
from dm_discovery.f_lz_latest import signal_bank,LatestFEvaluator
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
r=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
contract=json.loads((r/'benchmarks/lz_ec_measured_bank_v3_20261012/contract.json').read_text())
frozen={k:sha(r/k)==v for k,v in contract['files'].items()}
if not all(frozen.values()):raise ValueError('Frozen experimental/background input changed')
latest=LatestFEvaluator(r,r/'benchmarks/f_signal_kernels_20261013',r/'benchmarks/f_spin_bank_20261013')
protocol=dict(source_hash=source_fingerprint(r),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,
 frozen_lz_contract=latest.contract,
 experimental_data_fitted=False,uses_frozen_detector_and_nuclear_assumptions=True,relative_tolerance=1e-10,
 background_contract_checks=frozen,comparison='new Majorana transition vs prior Dirac-block surrogate; self-consistency/integration check, not independent physics validation')
(a.output/'protocol.json').write_text(json.dumps(protocol,indent=2))
spin=SpinBank(r/'benchmarks/f_spin_bank_20261013');kernels=r/'benchmarks/f_signal_kernels_20261013';rows=[]
for delta in (350.,-350.):
 c=higgsino_transition(delta_keV=delta)
 new,na,_=signal_bank(r,kernels,c,spin)
 old,oa,_=signal_bank(r,kernels,c.model_copy(update={'species':'Dirac'}),spin)
 err=float(np.max(abs(new.coefficients-old.coefficients)))
 count_error=abs(na['reference_selected_count']/oa['reference_selected_count']-1)
 row=dict(delta_keV=delta,new_count=na['reference_selected_count'],old_count=oa['reference_selected_count'],count_relative_error=count_error,
 detector_log_coefficient_max_abs_error=err,passed=bool(max(err,count_error)<1e-10),forward_audit=na)
 rows.append(row);(a.output/f'delta_{delta}.json').write_text(json.dumps(row,indent=2))
summary=dict(protocol=protocol,status='passed' if all(x['passed'] for x in rows) else 'failed',rows=rows,fit_calls=0,ranking_changed=None,global_pvalue=None)
(a.output/'summary.json').write_text(json.dumps(summary,indent=2));print(summary['status'])
if summary['status']!='passed':raise SystemExit(1)
