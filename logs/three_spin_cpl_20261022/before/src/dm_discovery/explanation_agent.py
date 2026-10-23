"""Bounded explanation -> evaluator -> evidence memory -> next proposal loop."""
from pathlib import Path
import json
from .schemas import digest
from .storage import run_lock, write_json
from .search import source_fingerprint, snapshot_sources
from .amplitude_agent import Ledger, immutable, BudgetExceeded
from .agent_providers import AssistantFileProvider, strict_json
from .explanation_grammar import (Explanation, ExplanationProposal, ExplanationConfig,
                                  SCENARIOS, BLOCKERS, ResearchSpec)
from .f_grammar import FCandidate, FBlock
from .f_nuclear import sha
from . import EVALUATOR_VERSION

VERSION='explanation-agent-1.0.1'

def context_for(config,memory,round_number,data):
    return dict(round=round_number,memory_hash=digest(memory),memory=memory,
        schema=ExplanationProposal.model_json_schema(),candidate_budget=config.candidates_per_round,
        objective='Explain LZ with competing mechanisms; DM is optional. Propose next discriminating test.',
        data_contract=data,capabilities=dict(scored=['known_background','dm_nuclear'],
            scenarios=SCENARIOS,research_only=BLOCKERS,
            amplitude='existing full 16-direction FCandidate; only validated matching/nuclear subset scores'),
        reasoning_scope=['source and external states','correlated A/F structures','alternative explanation',
            'companion signatures','shared-assumption failure','next informative computation or missing input'],
        rules=['No Lagrangian required','No executable expressions','No altered observations, masks or covariance',
            'Use same-background H0 for DM comparison; do not confuse control gains with anomaly explanation',
            'No unsupported term ignored; numerical failure is not exclusion',
            'Cannot freely invent fluxes, broaden tails or add a bump centred on the known event',
            'External checks are applicable-process endpoint diagnostics; missing is not pass',
            'A changed source needs new evaluator; finite-domain unitarity is not UV certification'],
        reward=dict(formula='signed 2 Delta logLik - complexity_weight*C - parameter_weight*extra_parameters',
            complexity_weight=config.complexity_weight,parameter_weight=config.extra_parameter_weight,
            significance=False,global_pvalue=None),max_polynomial_degree=config.max_polynomial_degree)

class ExplanationMockProvider:
    kind='mock'
    def propose(self,context):
        rows=[r for r in context['memory']['candidates'] if r['result'].get('reward') is not None]
        base=dict(rationale='Deterministic mock policy; not an LLM science result',
            companion_prediction='All control counts must remain consistent',next_test='Inspect sample-resolved feedback')
        if not rows:
            card=Explanation(name='mock_background',mechanism='known_background',**base)
        else:
            best=max(rows,key=lambda r:r['result']['reward'])
            if best['hypothesis']['mechanism']=='known_background':
                card=Explanation(name='mock_nonSS',mechanism='dm_nuclear',
                    amplitude=FCandidate(name='mock_A2',blocks=(FBlock(direction=1),)),**base)
            else:
                card=Explanation(name='mock_background_challenge',mechanism='known_background',
                    scenario='split_selection',**base)
        return dict(text=ExplanationProposal(round=context['round'],memory_hash=context['memory_hash'],
            strategy='Respond to actual previous best mechanism',candidates=(card,)).model_dump_json(),
            source='deterministic_mock',usage=None)

def artifact_hashes(out):
    return {str(p.relative_to(out)):sha(p) for folder in ('shared',) for p in (out/folder).rglob('*') if p.is_file()}

def run(root,config,out,*,resume=False,proposal_path=None,evaluator=None,provider=None):
    root=Path(root).resolve();out=Path(out).resolve();validation=None
    # A missing local proposal is a caller/setup error, not a dispatched provider
    # request. Fail before writing a reservation that cannot be replayed safely.
    if config.provider.kind=='assistant_file' and proposal_path is not None:
        p=Path(proposal_path)
        if not p.is_file():raise FileNotFoundError('Proposal file does not exist: '+str(p))
        if p.stat().st_size>65536:raise ValueError('Proposal file exceeds 65536 bytes')
    if evaluator is None:
        validation=json.loads((root/'logs/validation_summary.json').read_text())
        if validation.get('status')!='passed' or validation.get('source_hash')!=source_fingerprint(root):
            raise ValueError('Run prescribed validation on current source before scanning')
        from .explanation_evaluator import ExplanationEvaluator
        evaluator=ExplanationEvaluator(root,out)
    provider=provider or (ExplanationMockProvider() if config.provider.kind=='mock' else AssistantFileProvider(proposal_path))
    if provider.kind!=config.provider.kind:raise ValueError('Provider kind mismatch')
    goal=root/'docs/EXPLANATION_AGENT_GOALS_20261015.md'
    contract=dict(version=VERSION,source_hash=source_fingerprint(root),evaluator_version=EVALUATOR_VERSION,
        config=config.model_dump(mode='json'),data=evaluator.contract,goal_hash=sha(goal) if goal.exists() else None)
    if resume:
        if json.loads((out/'contract.json').read_text())!=contract:raise ValueError('Changed source/config/data/goals; use new run')
        snapshot_sources(root,out)
    else:
        out.mkdir(parents=True,exist_ok=False);immutable(out/'contract.json',contract);snapshot_sources(root,out)
        if goal.exists():(out/'goals.md').write_bytes(goal.read_bytes())
        if validation:immutable(out/'validation.json',validation)
    with run_lock(out):
        ledger=Ledger(out,config);memory=dict(rounds=[],candidates=[]);status='completed'
        for number in range(1,config.max_rounds+1):
            rd=out/f'round_{number:02d}';rd.mkdir(exist_ok=True)
            context=context_for(config,memory,number,evaluator.contract);immutable(rd/'context.json',context)
            if (rd/'completion.json').exists():
                old=json.loads((rd/'completion.json').read_text())
                if old['previous_hash']!=digest(memory) or old['memory_hash']!=digest(old['memory']):raise RuntimeError('Memory chain changed')
                for p,h in old['artifacts'].items():
                    if sha(out/p)!=h:raise RuntimeError('Changed evidence artifact: '+p)
                memory=old['memory'];continue
            identity=dict(round=number,context_hash=digest(context),provider=provider.kind)
            if isinstance(provider,AssistantFileProvider) and not provider.available() and ('provider',digest(identity)) not in ledger.reserved:
                status='awaiting_assistant_proposal';break
            reply=ledger.perform('provider',identity,lambda:provider.propose(context))
            if reply['status']!='returned':status='provider_failed';break
            try:
                proposal=ExplanationProposal.model_validate(strict_json(reply['value']['text']))
                if proposal.round!=number or proposal.memory_hash!=context['memory_hash']:raise ValueError('Stale proposal')
                if len(proposal.candidates)>config.candidates_per_round:raise ValueError('Candidate budget exceeded')
                if any(c.amplitude and c.amplitude.max_degree>config.max_polynomial_degree for c in proposal.candidates):raise ValueError('Degree budget exceeded')
            except ValueError as exc:
                immutable(rd/'rejected_proposal.json',dict(status='invalid_proposal',reason=str(exc),reward=None))
                status='invalid_proposal';break
            immutable(rd/'proposal.json',proposal.model_dump(mode='json'));previous=digest(memory)
            for j,h in enumerate(proposal.candidates,1):
                duplicate=next((r for r in memory['candidates'] if r['identity']==h.identity),None)
                if duplicate:
                    result=dict(status='duplicate',reward=None,original_name=duplicate['hypothesis']['name'])
                else:
                    def evaluate():
                        try:return evaluator.evaluate(h,rd/f'candidate_{j:02d}',config,ledger=ledger)
                        except NotImplementedError as exc:return dict(status='not_evaluable',reward=None,blockers=[str(exc)])
                        except ArithmeticError as exc:return dict(status='numerical_unresolved',reward=None,reason=str(exc))
                        except ValueError as exc:return dict(status='validation_rejection',reward=None,reason=str(exc))
                    try:
                        job=ledger.perform('physics',dict(identity=h.identity,contract=digest(contract)),evaluate)
                        result=job['value'] if job['status']=='returned' else dict(
                            status='budget_exhausted' if job.get('error_type')=='BudgetExceeded' else 'execution_failed',
                            reward=None,reason=job.get('reason',job.get('error_type')))
                    except BudgetExceeded as exc:
                        result=dict(status='budget_exhausted',reward=None,reason=str(exc))
                immutable(rd/f'result_{j:02d}.json',result)
                memory['candidates'].append(dict(round=number,identity=h.identity,hypothesis=h.model_dump(mode='json'),result=result))
                print(json.dumps(dict(round=number,name=h.name,status=result['status'],reward=result.get('reward'))),flush=True)
            memory['rounds'].append(dict(round=number,strategy=proposal.strategy,context_hash=digest(context)))
            artifacts=artifact_hashes(out)
            artifacts.update({str(p.relative_to(out)):sha(p) for p in rd.rglob('*') if p.is_file() and p.name!='completion.json'})
            immutable(rd/'completion.json',dict(previous_hash=previous,memory_hash=digest(memory),memory=memory,artifacts=artifacts))
        if hasattr(evaluator,'verify_inputs'):evaluator.verify_inputs()
        write_json(out/'memory.json',dict(memory=memory,memory_hash=digest(memory)))
        scored=[r for r in memory['candidates'] if r['result'].get('reward') is not None]
        if any(r['result']['status']=='budget_exhausted' for r in memory['candidates']):status='budget_exhausted'
        summary=dict(status=status,version=VERSION,evaluator_version=EVALUATOR_VERSION,
            source_hash=contract['source_hash'],dataset_hash=evaluator.contract['dataset_hash'],
            inference_tier=evaluator.contract['inference_tier'],counters=ledger.counters(),
            candidates_submitted=len(memory['candidates']),distinct_hypotheses=len({r['identity'] for r in memory['candidates']}),
            scored_candidates=len(scored),not_evaluable=sum(r['result']['status']=='not_evaluable' for r in memory['candidates']),
            ranked=[dict(name=r['hypothesis']['name'],mechanism=r['hypothesis']['mechanism'],reward=r['result']['reward'])
                for r in sorted(scored,key=lambda r:r['result']['reward'],reverse=True)],
            external_api_quality_tested=False,joint_score=None,local_pvalue=None,global_pvalue=None,
            official_reproduction=False,all_constraints_satisfied=None)
        write_json(out/'summary.json',summary);return summary
