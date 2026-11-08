#!/bin/bash
#SBATCH --job-name=AImplitude-C-explicit-check
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=08:00:00
set -euo pipefail
umask 077
root=${1:?isolated project}
parent_root=${2:?original project}
parent=${3:?closed checkpoint}
out=${4:?new checkpoint}
migration_tag=explicit_points_20261031
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root/src:$root:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
"$python" -m dm_discovery validate --config configs/validation.yaml --workers "${SLURM_CPUS_PER_TASK:?}"
"$python" -m pytest -q tests/test_novel_theory.py cluster/test_c_flexible_rows.py cluster/test_ac_sonnet_20261028.py --junitxml=logs/novelty_cluster_tests.xml
if [[ "$migration_tag" == named_coordinates_20261029 || "$migration_tag" == mandatory_feedback_20261029 || "$migration_tag" == schema_transport_20261029 || "$migration_tag" == transition_bracket_20261030 || "$migration_tag" == lossless_context_20261030 || "$migration_tag" == explicit_points_20261031 ]]; then
  "$python" -m pytest -q cluster/test_c_named_coordinates.py --junitxml=logs/named_coordinate_tests.xml
fi
if [[ "$migration_tag" == mandatory_feedback_20261029 || "$migration_tag" == schema_transport_20261029 || "$migration_tag" == transition_bracket_20261030 || "$migration_tag" == lossless_context_20261030 || "$migration_tag" == explicit_points_20261031 ]]; then
  "$python" -m pytest -q cluster/test_c_mandatory_feedback.py --junitxml=logs/mandatory_feedback_tests.xml
fi
if [[ "$migration_tag" == schema_transport_20261029 || "$migration_tag" == transition_bracket_20261030 || "$migration_tag" == lossless_context_20261030 || "$migration_tag" == explicit_points_20261031 ]]; then
  "$python" -m pytest -q cluster/test_c_schema_transport.py --junitxml=logs/schema_transport_tests.xml
fi
if [[ "$migration_tag" == transition_bracket_20261030 || "$migration_tag" == lossless_context_20261030 || "$migration_tag" == explicit_points_20261031 ]]; then
  "$python" -m pytest -q tests/test_transition_bracket.py cluster/test_c_transition_repair.py --junitxml=logs/transition_bracket_tests.xml
fi
if [[ "$migration_tag" == lossless_context_20261030 || "$migration_tag" == explicit_points_20261031 ]]; then
  "$python" -m pytest -q tests/test_lossless_diagnostics.py cluster/test_c_lossless_context.py --junitxml=logs/lossless_context_tests.xml
fi
"$python" -m pytest -q cluster/test_c_explicit750.py --junitxml=logs/explicit750_tests.xml
check_dir="benchmarks/continuation_checks/${SLURM_JOB_ID:?}"
mkdir -p benchmarks/continuation_checks
mkdir "$check_dir"
"$python" -m benchmarks.three_spin_joint_inventory_20261025 --output "$check_dir/inventory" --workers 8
"$python" -m benchmarks.three_spin_pole_checks_20261027 --output "$check_dir/poles"
"$python" -m benchmarks.ac_cluster_fixed_20261028 --output "$check_dir/fixed" --reference benchmarks/AC_sonnet55_20261028/fixed_local_v2/summary.json
if [[ "$migration_tag" == transition_bracket_20261030 ]]; then
  "$python" cluster/c_transition_repair_20261030.py --root "$root" --parent "$parent" --pause-parent "${6:?parent Slurm job}"
fi
"$python" cluster/c_explicit750_deploy.py --root "$root" --parent "$parent" --job "${6:?parent job}"
"$python" - "$root" "$parent_root" "$parent" "$out" "$migration_tag" "$check_dir" <<'PY' 
from pathlib import Path
import sys,json,sqlite3
from cluster.c_novelty_resume import clone
from cluster.c_novelty_20261029 import saved_config,context_factory,protocol,BoundaryPause
from dm_discovery import joint_search as js
root,prior,parent,out=map(Path,sys.argv[1:5]);migration_tag=sys.argv[5];check_dir=Path(sys.argv[6]);strict=True
inv=root/check_dir/'inventory';poles=root/check_dir/'poles'
record=clone(root,parent,out,parent_root=prior,inventory=inv,poles=poles,migration_tag=migration_tag)
cfg=saved_config(out,'sonnet')
contract=json.loads((out/'contract.json').read_text())
with sqlite3.connect(out/'checkpoints.sqlite',check_same_thread=False) as conn:
    saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
    graph=js.build_graph(root,cfg,out,[],None,None,None).compile(checkpointer=saver)
    state=graph.get_state(dict(configurable={'thread_id':'joint_C'}))
history=state.values['memory']
catalog=json.loads((inv/'matching_inventory.json').read_text())
ctx=context_factory(explicit_points=strict)(cfg,record['next_round'],catalog,history,out,contract['experiment'])
from dm_discovery.joint_context import bounded_context,unpack_diagnostics,encoded
ledger=js.JointLedger(out,js.runtime_config(cfg,True))
ctx=bounded_context(ctx,history,js.read_points(history,out,{}),
    js.latest_feedback(history,out,cfg.search_metric),cfg,
    dict(provider_used=ledger._counts['provider'],provider_limit=cfg.api_budget,
         points_used=ledger._counts['de']+ledger._counts['point'],points_limit=cfg.point_budget))
assert len(json.dumps(ctx,allow_nan=False,separators=(',',':')).encode())<=cfg.context_bytes
assert encoded(unpack_diagnostics(ctx['fit_diagnostics']))==encoded(js.latest_feedback(history,out,cfg.search_metric))
raw=js.MockProvider().propose(ctx,{})
from dm_discovery.joint_policy import validate_proposal
p,items,_=validate_proposal(json.loads(raw['text']),ctx,cfg,
    {r.get('structure_id') for r in history if r.get('points_ref')})
assert len(items)==750 and ctx['policy']['phase']=='unseen_theory'
if migration_tag in ('named_coordinates_20261029','mandatory_feedback_20261029','schema_transport_20261029','transition_bracket_20261030','lossless_context_20261030','explicit_points_20261031'):
    # Exercise the real saved memory/frontier through the NEW outbound schema
    # and a lossless mock reply. No network transport or physics call is used.
    from cluster.joint_sonnet import SonnetProvider,MODEL,group_rows,named_base_from_vector
    from dm_discovery.joint_transport import encode_proposal
    wire=named_base_from_vector(encode_proposal(json.loads(raw['text'])))
    def offline(path,key,payload=None):
        if payload is None:return {'id':MODEL}
        return dict(model=MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(wire))])
    tested=SonnetProvider('offline-coordinate-check',arm='C',transport=offline).propose(ctx,{})
    assert not tested.get('format_error') and not tested.get('provider_failure'), tested
    validate_proposal(json.loads(tested['text']),ctx,cfg,
        {r.get('structure_id') for r in history if r.get('points_ref')})
if migration_tag in ('mandatory_feedback_20261029','schema_transport_20261029','transition_bracket_20261030','lossless_context_20261030','explicit_points_20261031'):
    from cluster.c_novelty_20261029 import proposal_repair_feedback
    assert ctx['mandatory_proposal_repair_feedback']==proposal_repair_feedback(history)
    errors=[r for r in history if r.get('validation_error')]
    if errors:
        assert ctx['mandatory_proposal_repair_feedback']['examples'][0]['source_round']==errors[-1]['round']
(root/'logs/novelty_first_context_check.json').write_text(json.dumps(dict(
    status='passed',round=record['next_round'],history_rows=len(history),
    family=ctx['policy']['family'],branch=ctx['policy']['branch'],
    frontier_size=len(ctx['policy']['novelty']['frontier']),
    exploration=ctx['policy']['exploration'],mock_points_validated=len(items),
    provider_calls=0,physics_calls=0),indent=2)+'\n')
class NoCall:
    offline=False
    provider_id=contract['provider']
    max_output_tokens=contract['transport_output_token_limit']
    def propose(self,*args):raise AssertionError('Preflight must not make a provider call')
before=(out/'work.jsonl').read_bytes()
try:
    js.run(root,cfg,out,inventory=inv,pole_certificate=poles,physical=True,
           provider=NoCall(),allow_live=True,resume=True,
           context_factory=context_factory([True],strict),protocol=protocol(root,strict))
except BoundaryPause:pass
else:raise AssertionError('Expected pre-provider boundary stop')
assert before==(out/'work.jsonl').read_bytes()
record.update(status='passed',source_hash=js.source_fingerprint(root),provider_calls=0,
              prepared_output=str(out.resolve()),
              artifact_paths={name:(check_dir/name).as_posix() for name in ('inventory','poles','fixed')},
              startup_contract_verified=True,manifest_hash=js.digest(json.loads((root/'deployment_manifest.json').read_text())))
from cluster.c_preparation_paths import prepared_paths
prepared_paths(root,out,record)
(root/'logs/novelty_preparation.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2),flush=True)
PY
