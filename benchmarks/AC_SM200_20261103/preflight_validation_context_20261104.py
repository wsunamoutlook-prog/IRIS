"""Request construction only; no startup certificate, API or physics calls."""
import json
from pathlib import Path
from unittest.mock import patch
from dm_discovery.schemas import digest
from dm_discovery import joint_search as js
from dm_discovery.three_spin_policy import inventory
from dm_discovery.joint_context import bounded_context
from dm_discovery.joint_memory import read_points
from dm_discovery.fit_feedback import latest_feedback
from dm_discovery.agent_structure import mock_proposal,response_schema
from dm_discovery.sm_competition import wrap,envelope_schema,unwrap
from dm_discovery.joint_transport import encode_proposal
from cluster.ac_sm200_20261103 import config
from cluster import a_agent_structure as A,c_agent_structure as C
from cluster import ac_sm200_validation_repair as repair
from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
from cluster.c_agent_transport import wire_schema as c_schema
from cluster.sm_sonnet_transport import encode

root=Path(__file__).resolve().parents[2];b=root/'benchmarks/AC_SM200_20261103'
# Use the original matching witness rows, never relabel their old certificate.
inv=inventory(root/'benchmarks/SM_processes_20261103/matching',repair.OLD_SOURCE)
contract=json.loads((b/'validation_repair_inputs_20261104/new_expected_SM_experiment.json').read_text())
results=[]
for arm in ('A','C'):
 out=b/'prompt1_diagnostic_20261104'/arm
 history=[json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
 assert digest(history[-1])==repair.ROUND_HASH[arm]
 r=len(history)+1;cfg=config(arm);before=digest(history)
 # The copied-state repair receipt is checked only after fresh full validation.
 # This explicit zero-API fixture checks the resulting context with the known
 # fault acknowledged, without modifying or dropping the failed historical row.
 with patch.object(repair,'acknowledged_fault',lambda target,row:Path(target)==out and digest(row)==repair.ROUND_HASH[arm]):
  ctx=(A if arm=='A' else C).context_factory('54')(cfg,r,inv,history,out,contract)
 if arm=='C':
  ctx=bounded_context(ctx,history,read_points(history,out,{}),latest_feedback(history,out,cfg.search_metric),cfg,
   dict(provider_used=repair.CALLS[arm],provider_limit=200,points_used=repair.POINTS[arm],points_limit=cfg.point_budget))
 amp=mock_proposal(ctx);raw=wrap(ctx,named_base_from_vector(encode_proposal(amp)) if arm=='C' else amp)
 native=envelope_schema(c_schema(ctx) if arm=='C' else response_schema());sent=[]
 def transport(path,key,payload):
  sent.append(payload)
  return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(encode(raw,native)))])
 reply=SonnetProvider('offline-placeholder',arm=arm,sm_wire=True,sm_json_prompt=True,transport=transport).propose(ctx,envelope_schema(response_schema()))
 assert not reply.get('format_error') and not reply.get('provider_failure'),reply
 _,decoded=unwrap(json.loads(reply['text']),ctx);assert decoded==amp and digest(history)==before
 results.append(dict(arm=arm,next_round=r,history_hash=before,context_hash=digest(ctx),
  outbound_bytes=len(sent[0]['messages'][0]['content'].encode()),mock_points=len(amp['points']),
  original_failed_record_retained=True,actual_api_calls=0,physical_scores=0,
  startup_contract_verified=False,boundary_acknowledgement='isolated request-only fixture; production migration still required'))
print(json.dumps(results,indent=2))
(b/'validation_actual_context_preflight_20261104.json').write_text(json.dumps(results,indent=2)+'\n')
