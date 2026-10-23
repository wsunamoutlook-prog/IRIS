"""Bounded full-F proposal/reward/memory loop. No default network calls.

An external provider can implement propose(context)->JSON under context.schema;
only the offline mock and assistant-file implementations are enabled here.
Existing legacy SS API runs stay reproducible and are not relabeled full-F.
"""
from pathlib import Path
from typing import Literal
import json
from pydantic import Field
from .schemas import Strict,digest,Halo
from .f_grammar import FCandidate,Expression,FBlock,VERSION as GRAMMAR_VERSION
from .agent_providers import ProviderConfig,AssistantFileProvider,strict_json
from .amplitude_agent import Ledger,immutable,IncompleteWork
from .storage import run_lock,write_json
from .search import source_fingerprint,snapshot_sources
from . import EVALUATOR_VERSION

VERSION='f-vector-agent-1.1.0'

class FSearchConfig(Strict):
    analysis_id: str=Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    provider: ProviderConfig=ProviderConfig(kind='assistant_file')
    max_rounds: int=Field(default=3,ge=1,le=10)
    candidates_per_round: int=Field(default=3,ge=1,le=4)
    max_profile_calls: int=Field(default=40,ge=1,le=100)
    max_total_reserved_evaluations: int=Field(default=200000,ge=1,le=500000)
    max_physics_calls: int=Field(default=16,ge=1,le=50)
    complexity_weight: float=Field(default=.15,ge=0,le=10)
    max_polynomial_degree: int=Field(default=8,ge=0,le=16)

class FProposal(Strict):
    round: int=Field(ge=1)
    memory_hash: str=Field(pattern=r'^[0-9a-f]{64}$')
    strategy: str=Field(min_length=1,max_length=4000)
    candidates: tuple[FCandidate,...]=Field(min_length=1,max_length=4)


def context_for(config,memory,r):
    return dict(round=r,memory_hash=digest(memory),memory=memory,schema=FProposal.model_json_schema(),
        objective='Search active directions and correlated invariant coefficient functions of the full 16-component amplitude. Use actual prior feedback.',
        grammar=dict(version=GRAMMAR_VERSION,basis='row-major Xi Nj, i,j=0..3; all 16 directions',
                     expression_nodes=['constant','x=-t/reference^2','y=(s-threshold^2)/reference^2','add','multiply','nonnegative_integer_power'],
                     correlated_covariants='any valid ContactTerm Lorentz contraction, not four named seeds',
                     poles_cuts='registered scalar/vector poles; identical or distinguishable scalar-pair self-energy cuts with declared subtractions and fixed-order rates',
                     transitions='Dirac elastic/endo/exothermic; registered MajoranaTransition off-diagonal vector poles with imaginary antisymmetric species phase; exact spin and unequal-mass matching gates',
                     invariant_energy='s-dependent free-nucleon velocity jet computed; nuclear scoring requires missing intrinsic derivative matrix elements',
                     max_degree=config.max_polynomial_degree,all_spin_directions_proposable=True,
                     all_directions_nuclear_scored=False,missing=['higher-velocity currents','natural-Xe Phi-double-prime in hybrid backend','generic s-dependent nuclear matching']),
        rules=['No P/C/CP assumption','No Lagrangian required','Dimension zero full amplitude','Full-spin Hermiticity and finite-domain partial waves',
               'IncomingPopulation is a separate local mass-density assumption; default fraction one predicts no relic abundance',
               'Source-free depleted states cannot earn a fitted signal reward; registered pure-Higgsino decay fixes scattering normalization',
               'No arbitrary denominator, executable text, detector/background edits, or ignored unsupported terms',
               'Data reward uses fixed latest measured-EC activity_selection likelihood; not discovery significance'],
        reward=dict(formula='2*(profile logLik - null profile logLik) - lambda*canonical complexity',lambda_value=config.complexity_weight),
        max_candidates=config.candidates_per_round)

class FMockProvider:
    kind='mock'
    def propose(self,context):
        scored=[r for r in context['memory']['candidates'] if r['result'].get('reward') is not None]
        if scored:
            best=max(scored,key=lambda r:r['result']['reward']);card=FCandidate.model_validate(best['card'])
            # Deliberately simple deterministic policy; tests establish feedback
            # dependence, not LLM performance or model-weight reinforcement learning.
            if best['result']['reward']<=0:
                card=FCandidate(name='mock_momentum',blocks=(FBlock(direction=1,proton=Expression(op='x'),neutron=Expression(op='x')),))
            else:card=card.model_copy(update={'name':'mock_mass','mass_GeV':min(card.mass_GeV+250,5000.)})
            why='Use highest prior reward; change mass if positive, otherwise test a non-SS momentum structure.'
        else:card=FCandidate(name='mock_SP',blocks=(FBlock(direction=1),));why='Start with a non-SS pseudoscalar-nucleon direction.'
        return dict(text=FProposal(round=context['round'],memory_hash=context['memory_hash'],strategy=why,candidates=(card,)).model_dump_json(),source='deterministic_mock',usage=None)


def run(root,config,out,*,resume=False,proposal_path=None,evaluator=None,provider=None):
    root=Path(root).resolve();out=Path(out)
    if config.provider.kind=='openai_responses':raise ValueError('Live full-F adapter not authorized/enabled; supply assistant files or mock')
    if evaluator is None:
        validation=json.loads((root/'logs/validation_summary.json').read_text())
        if validation.get('status')!='passed' or validation.get('source_hash')!=source_fingerprint(root):raise ValueError('Run validate on current source before real-data scans')
        from .f_lz_latest import LatestFEvaluator
        evaluator=LatestFEvaluator(root,root/'benchmarks/f_signal_kernels_20261013',root/'benchmarks/f_spin_bank_20261013')
    else:validation=None
    provider=provider or (FMockProvider() if config.provider.kind=='mock' else AssistantFileProvider(proposal_path))
    if provider.kind!=config.provider.kind:raise ValueError('Provider kind mismatch')
    contract=dict(version=VERSION,source_hash=source_fingerprint(root),evaluator_version=EVALUATOR_VERSION,
                  config=config.model_dump(mode='json'),data=evaluator.contract)
    if resume:
        if json.loads((out/'contract.json').read_text())!=contract:raise ValueError('Changed source/config/data; use new run directory')
    else:
        out.mkdir(parents=True,exist_ok=False);immutable(out/'contract.json',contract);snapshot_sources(root,out)
        if (root/'AMPLITUDE_F_SEARCH_SPEC.md').exists():(out/'goals.md').write_bytes((root/'AMPLITUDE_F_SEARCH_SPEC.md').read_bytes())
        if validation:immutable(out/'validation.json',validation)
    with run_lock(out):
        ledger=Ledger(out,config);memory=dict(rounds=[],candidates=[]);status='completed'
        for round_number in range(1,config.max_rounds+1):
            rd=out/f'round_{round_number:02d}';rd.mkdir(exist_ok=True);context=context_for(config,memory,round_number)
            immutable(rd/'context.json',context)
            if (rd/'completion.json').exists():
                saved=json.loads((rd/'completion.json').read_text())
                if saved['previous_hash']!=digest(memory) or saved['memory_hash']!=digest(saved['memory']):raise RuntimeError('Memory chain changed')
                for relative,h in saved['artifacts'].items():
                    if digest(json.loads((out/relative).read_text()))!=h:raise RuntimeError('Changed round artifact')
                memory=saved['memory'];continue
            identity=dict(round=round_number,context_hash=digest(context),provider=provider.kind)
            if isinstance(provider,AssistantFileProvider) and not provider.available() and ('provider',digest(identity)) not in ledger.reserved:
                status='awaiting_assistant_proposal';break
            reply=ledger.perform('provider',identity,lambda:provider.propose(context))
            if reply['status']!='returned':status='provider_failed';break
            proposal=FProposal.model_validate(strict_json(reply['value']['text']))
            if proposal.round!=round_number or proposal.memory_hash!=context['memory_hash']:raise ValueError('Stale or wrong-round proposal')
            if len(proposal.candidates)>config.candidates_per_round:raise ValueError('Round candidate budget exceeded')
            immutable(rd/'proposal.json',proposal.model_dump(mode='json'));previous=digest(memory);artifacts={}
            for j,card in enumerate(proposal.candidates):
                if card.halo!=Halo():raise ValueError('This run freezes the shared halo; an agent cannot alter it without a new analysis contract')
                if card.max_degree>config.max_polynomial_degree:raise ValueError('Candidate cannot expand the run degree budget')
                folder=rd/f'candidate_{j+1:02d}'
                duplicate=next((r for r in memory['candidates'] if r['identity']==card.identity),None)
                if duplicate:
                    result=dict(status='duplicate',reward=None,original_name=duplicate['card']['name'])
                else:
                    def evaluate():
                        try:return evaluator.evaluate(card,folder,config.complexity_weight,ledger=ledger)
                        except NotImplementedError as exc:return dict(status='unsupported',reward=None,reason=str(exc))
                        except ArithmeticError as exc:return dict(status='numerical_unresolved',reward=None,reason=str(exc))
                        except ValueError as exc:return dict(status='validation_rejection',reward=None,reason=str(exc))
                    job=ledger.perform('physics',dict(identity=card.identity,contract=digest(contract)),evaluate)
                    result=job['value'] if job['status']=='returned' else dict(status='execution_failed',reward=None,reason=job.get('reason',job.get('error_type')))
                path=rd/f'result_{j+1:02d}.json';immutable(path,result)
                artifacts[str(path.relative_to(out))]=digest(result)
                memory['candidates'].append(dict(round=round_number,identity=card.identity,card=card.model_dump(mode='json'),strategy=proposal.strategy,result=result))
                print(json.dumps(dict(round=round_number,candidate=card.name,status=result['status'],reward=result.get('reward'))),flush=True)
            artifacts[str((rd/'proposal.json').relative_to(out))]=digest(proposal.model_dump(mode='json'))
            memory['rounds'].append(dict(round=round_number,strategy=proposal.strategy,context_hash=digest(context)))
            immutable(rd/'completion.json',dict(previous_hash=previous,memory_hash=digest(memory),memory=memory,artifacts=artifacts))
        write_json(out/'memory.json',dict(memory=memory,memory_hash=digest(memory)))
        successful=[r for r in memory['candidates'] if r['result'].get('reward') is not None]
        summary=dict(status=status,version=VERSION,source_hash=contract['source_hash'],evaluator_version=EVALUATOR_VERSION,
            inference_tier=evaluator.contract['inference_tier'],dataset_hash=evaluator.contract['dataset_hash'],
            counters=ledger.counters(),candidates_submitted=len(memory['candidates']),distinct_candidates=len({r['identity'] for r in memory['candidates']}),
            scored_candidates=len(successful),best=max(successful,key=lambda r:r['result']['reward']) if successful else None,
            global_pvalue=None,local_pvalue=None,official_reproduction=False,
            all_16_directions_proposable=True,all_16_directions_nuclear_scored=False)
        write_json(out/'summary.json',summary);return summary
