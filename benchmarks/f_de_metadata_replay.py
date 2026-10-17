"""Replay selected scores after the direct-F audit metadata correction."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
validation=json.loads((ROOT/'logs/validation_summary.json').read_text());assert validation['status']=='passed' and validation['source_hash']==source_fingerprint(ROOT)
campaign=ROOT/'benchmarks/f_combination_de_20261013';old=json.loads((campaign/'contract.json').read_text());manifest=json.loads((campaign/'source_snapshot_manifest.json').read_text())
changed=[name for name,h in manifest['files'].items() if name.startswith(('src/','tests/')) and sha(ROOT/name)!=h]
assert set(changed)=={'src/dm_discovery/__init__.py','src/dm_discovery/f_transitions.py','tests/test_f_de.py'}
ev=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013');assert ev.contract==old['likelihood']
folders=[ROOT/'benchmarks/f_de_control_A14_20261013/final_01',ROOT/'benchmarks/f_de_control_AA_20261013/final_01',
         campaign/'round_03/A14_A2_mixed_start/final_01',campaign/'round_03/A14_A8_interference/final_01']
write(a.output/'protocol.json',dict(old_source_hash=old['source_hash'],new_source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
                                  changed_files=changed,unchanged_physics_and_likelihood_files=[n for n in manifest['files'] if n.startswith('src/') and n not in changed],
                                  reward_absolute_tolerance=1e-6,count_relative_tolerance=1e-12,contract=ev.contract))
snapshot_sources(ROOT,a.output);rows=[]
for j,folder in enumerate(folders):
 card=FCandidate.model_validate_json((folder/'candidate.json').read_text());previous=json.loads((folder/'result.json').read_text())
 result=ev.evaluate(card,a.output/f'candidate_{j+1:02d}');error=abs(result['reward']-previous['reward']);count_error=abs(result['reference_selected_count']/previous['reference_selected_count']-1)
 assert result['status']=='scored' and error<1e-6 and count_error<1e-12
 if not card.exchanges and all(b.direction is not None for b in card.blocks):
  declared=sorted({b.direction for b in card.blocks if b.proton.polynomial() or b.neutron.polynomial()})
  assert result['active_chart_directions']==declared
 rows.append(dict(original=str(folder.relative_to(ROOT)),candidate=card.model_dump(mode='json'),old_reward=previous['reward'],new_reward=result['reward'],
                  reward_error=error,count_relative_error=count_error,old_active_directions=previous['active_chart_directions'],new_active_directions=result['active_chart_directions'],result=result))
 print(json.dumps({k:v for k,v in rows[-1].items() if k not in ('candidate','result')}),flush=True)
write(a.output/'summary.json',dict(status='passed',source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,contract=ev.contract,rows=rows))
