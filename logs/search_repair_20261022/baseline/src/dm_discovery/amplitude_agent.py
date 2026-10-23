"""Bounded proposal -> deterministic evaluator -> memory -> proposal loop.

Every work reservation is durable. An interrupted unknown call is not silently
replayed. Mock, in-session assistant and external API sources are distinct.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Literal
from pydantic import Field

from . import EVALUATOR_VERSION
from .schemas import Strict, digest
from .storage import write_json, read_jsonl, run_lock
from .search import source_fingerprint, snapshot_sources
from .agent_providers import (ProviderConfig, MockProvider, AssistantFileProvider,
                              OpenAIResponsesProvider, Proposal, parse_proposal)

AGENT_VERSION='amplitude-agent-loop-1.0.1'


class AgentConfig(Strict):
    analysis_id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    provider: ProviderConfig = ProviderConfig()
    max_rounds: int = Field(default=3,ge=1,le=20,strict=True)
    candidates_per_round: int = Field(default=2,ge=1,le=4,strict=True)
    max_profile_calls: int = Field(default=80,ge=1,le=200,strict=True)
    max_profile_evaluations: int = Field(default=1800,ge=3,le=10000,strict=True)
    max_total_reserved_evaluations: int = Field(default=144000,ge=3,le=1000000,strict=True)
    max_profile_attempts: int = Field(default=3,ge=1,le=3,strict=True)
    max_profile_iterations: int = Field(default=600,ge=1,le=5000,strict=True)
    kkt_tolerance: float = Field(default=5e-5,gt=0,le=1e-4)
    max_physics_calls: int = Field(default=60,ge=1,le=200,strict=True)
    conditions: tuple[Literal['public_rates','ER_broad_tail_1pct','rare_shapes_broad'],...] = (
        'public_rates','ER_broad_tail_1pct','rare_shapes_broad')
    inference_tier: Literal['approximate_recast'] = 'approximate_recast'


class IncompleteWork(RuntimeError):pass
class BudgetExceeded(RuntimeError):pass


def immutable(path,value):
    path=Path(path)
    if path.exists():
        if json.loads(path.read_text())!=value:raise RuntimeError('Immutable artifact mismatch: '+str(path))
    else:write_json(path,value,exclusive=True)


class Ledger:
    """Hash-chained append-only reservations and immutable result artifacts."""
    def __init__(self,out,config):
        self.out=Path(out);self.config=config;self.path=self.out/'journal.jsonl'
        self.rows=read_jsonl(self.path);previous='0'*64;self.reserved={};self.completed={}
        for r in self.rows:
            body={k:v for k,v in r.items() if k!='event_hash'}
            if r['previous_hash']!=previous or digest(body)!=r['event_hash']:
                raise RuntimeError('Journal hash chain mismatch')
            previous=r['event_hash'];k=(r['kind'],r['key'])
            if r['event']=='reserved':
                if k in self.reserved:raise RuntimeError('Duplicate reservation')
                self.reserved[k]=r
            elif r['event']=='completed':
                if k not in self.reserved or k in self.completed:raise RuntimeError('Invalid completion')
                self.completed[k]=r
                p=self.result_path(*k)
                if not p.exists() or digest(json.loads(p.read_text()))!=r['result_hash']:
                    raise RuntimeError('Completed work artifact changed')
            else:raise RuntimeError('Invalid journal event')

    def append(self,**data):
        body=dict(previous_hash=self.rows[-1]['event_hash'] if self.rows else '0'*64,**data)
        record=body|{'event_hash':digest(body)}
        with self.path.open('a') as f:
            f.write(json.dumps(record,allow_nan=False,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
        self.rows.append(record)
        return record

    def result_path(self,kind,key):
        if kind not in ('provider','profile','physics') or not isinstance(key,str) or len(key)!=64:
            raise ValueError('Invalid work identity')
        int(key,16)
        return self.out/'jobs'/kind/(key+'.json')

    def perform(self,kind,identity,fn,*,units=1):
        key=digest(identity);pair=(kind,key);path=self.result_path(kind,key)
        if pair in self.reserved:
            if path.exists():
                result=json.loads(path.read_text())
                if pair not in self.completed:
                    self.completed[pair]=self.append(event='completed',kind=kind,key=key,result_hash=digest(result))
                return result
            raise IncompleteWork(f'Unresolved {kind} reservation; preserve it and recover explicitly. No automatic replay.')
        entries=[r for (k,_),r in self.reserved.items() if k==kind]
        limit={'provider':self.config.max_rounds,'profile':self.config.max_profile_calls,
               'physics':self.config.max_physics_calls}[kind]
        if kind=='provider' and self.config.provider.kind=='openai_responses':
            limit=min(limit,self.config.provider.max_api_calls)
        if len(entries)>=limit:raise BudgetExceeded(kind+' call budget exhausted')
        if kind=='profile' and sum(r['units'] for r in entries)+units>self.config.max_total_reserved_evaluations:
            raise BudgetExceeded('Total reserved objective budget exhausted')
        if kind=='provider' and units>self.config.provider.max_output_tokens:
            raise BudgetExceeded('Output token reservation exceeds limit')
        self.reserved[pair]=self.append(event='reserved',kind=kind,key=key,units=units,identity=identity)
        started=time.monotonic()
        try:value=fn();result=dict(status='returned',value=value)
        except Exception as exc:
            # Exceptions from a provider may contain credentials; store only type.
            result=dict(status='failed',error_type=type(exc).__name__)
            if kind!='provider':result['reason']=str(exc)[:1200]
        result['duration_seconds']=time.monotonic()-started
        immutable(path,result)
        self.completed[pair]=self.append(event='completed',kind=kind,key=key,result_hash=digest(result))
        return result

    def counters(self):
        kinds={k:sum(kind==k for kind,_ in self.reserved) for k in ('provider','profile','physics')}
        results=[json.loads(self.result_path(*k).read_text()) for k in self.completed]
        fits=[r['value'] for (kind,key) in self.completed if kind=='profile'
              for r in [json.loads(self.result_path(kind,key).read_text())]
              if r['status']=='returned' and 'optimizer_evaluations' in r['value']]
        api_reservations=kinds['provider'] if self.config.provider.kind=='openai_responses' else 0
        replies=[r for (kind,key),_ in self.completed.items() if kind=='provider'
                 for r in [json.loads(self.result_path(kind,key).read_text())]]
        api_responses=sum(r['status']=='returned' for r in replies) if api_reservations else 0
        # A reservation precedes credential checks/dispatch; a failed or torn
        # call has an unknown billing/dispatch outcome. Do not report it as a
        # confirmed actual API call. Keep the conservative consumed budget.
        api_calls=(api_responses if api_responses==api_reservations else None) if api_reservations else 0
        return dict(proposal_requests=kinds['provider'],mock_calls=kinds['provider'] if self.config.provider.kind=='mock' else 0,
            assistant_proposals=kinds['provider'] if self.config.provider.kind=='assistant_file' else 0,
            external_api_calls=api_calls,reserved_api_calls=api_reservations,successful_api_responses=api_responses,
            profile_attempts=kinds['profile'],converged_profiles=sum(r['converged'] for r in fits),
            optimizer_objective_calls=sum(r['optimizer_evaluations'] for r in fits),
            reserved_optimizer_evaluations=sum(r['units'] for (k,_),r in self.reserved.items() if k=='profile'),
            physics_work_calls=kinds['physics'],unresolved_work=len(self.reserved)-len(self.completed),toys=0)


def initial_memory():return dict(version=AGENT_VERSION,rounds=[],candidates=[],failures=[])


def context_for(config,memory,round_number):
    compact=dict(rounds=memory['rounds'],failures=memory['failures'],candidates=[])
    for r in memory['candidates']:
        result=r['result']
        compact['candidates'].append({k:r[k] for k in ('round','id','card','shape_hash','rationale')}|dict(
            result={k:result[k] for k in ('status','feedback','reason','same_as') if k in result}))
    return dict(round=round_number,memory_hash=digest(memory),candidate_budget=config.candidates_per_round,
        grammar=dict(representation='M_N = F_N(t) [ubar_b u_a][ubar_N u_N]',
            forms=['polynomial','scalar_pole','scalar_loop'],
            polynomial='F_N(t)=1e-8 GeV^-2 * r_N * (a0+a1*(-t)/(.25 GeV)^2)',
            pole='F_N(t)=1e-8 GeV^-2 * r_N * M^2/(M^2-t)',
            loop='same pole times [1+Pi_R(t)/(M^2-t)]; specified scalar self-energy only',
            boundaries='fixed SHM, real Hermitian Dirac scalar density; loop ratio <=0.1; no arbitrary function/code',
            mass_GeV=[500,5000],delta_keV=[0,400],neutron_ratio=[-4,4],polynomial_coefficients=[-16,16],
            exchange_mass_GeV=[.05,10000],kappa_GeV=[0,1000],
            all_spin_directions_supported=False,halo_search=False,
            instructions='Set unused exchange fields to null; exchange requires a0=1,a1=0. '
              'The common coefficient is profiled by deterministic likelihood, not a distinct spectral proposal.'),
        scoring=dict(conditions=list(config.conditions),objective='Inspect baseline improvement, stress sensitivity, '
            'signal outside the candidate cell and complementary response coverage. Do not call q0 significance.',
            official_reproduction=False,local_pvalue=None,global_pvalue=None),
        proposal_schema=Proposal.model_json_schema(),memory=compact)


def run_agent(root,config,out,*,resume=False,proposal_path=None,allow_live=False,evaluator=None,provider=None):
    root=Path(root);out=Path(out)
    if len(set(config.conditions))!=len(config.conditions) or config.conditions[0]!='public_rates' or len(config.conditions)<2:
        raise ValueError('Distinct conditions must include baseline and at least one background stress')
    if provider is None:
        provider=(MockProvider() if config.provider.kind=='mock' else
            AssistantFileProvider(proposal_path) if config.provider.kind=='assistant_file' else
            OpenAIResponsesProvider(config.provider,allow_live=allow_live))
    if provider.kind!=config.provider.kind:raise ValueError('Provider/config mismatch')
    if evaluator is None:
        from .amplitude_lz_evaluator import ConditionalLZEvaluator
        validation=json.loads((root/'logs/validation_summary.json').read_text())
        if validation.get('status')!='passed' or validation.get('source_hash')!=source_fingerprint(root):
            raise ValueError('Run full validate for current source before fitting real data')
        evaluator=ConditionalLZEvaluator(root,config)
    else:validation=None
    contract=dict(version=AGENT_VERSION,source_hash=source_fingerprint(root),evaluator_version=EVALUATOR_VERSION,
        config=config.model_dump(mode='json'),evaluation_inputs=evaluator.contract,
        provider_kind=provider.kind,local_pvalue=None,global_pvalue=None)
    if resume:
        if json.loads((out/'contract.json').read_text())!=contract:raise ValueError('Cannot resume changed source/config/data/provider')
    else:
        out.mkdir(parents=True,exist_ok=False);immutable(out/'contract.json',contract)
        snapshot_sources(root,out)
        if validation:immutable(out/'validation_summary.json',validation)
        goal=root/'AMPLITUDE_AGENT_LOOP_GOALS_20261011.md'
        if goal.exists():(out/'goals.md').write_bytes(goal.read_bytes())
    with run_lock(out):
        ledger=Ledger(out,config);memory=initial_memory();status='completed'
        for round_number in range(1,config.max_rounds+1):
            rd=out/f'round_{round_number:02d}';rd.mkdir(exist_ok=True)
            context=context_for(config,memory,round_number);immutable(rd/'context.json',context)
            completion=rd/'memory.json'
            if completion.exists():
                saved=json.loads(completion.read_text())
                if saved['previous_memory_hash']!=digest(memory) or saved['memory_hash']!=digest(saved['memory']):
                    raise RuntimeError('Memory hash chain mismatch')
                # Every referenced proposal/result artifact is immutable evidence.
                for relative,h in saved['artifacts'].items():
                    if digest(json.loads((out/relative).read_text()))!=h:raise RuntimeError('Memory evidence changed')
                memory=saved['memory']
                if provider.kind=='openai_responses' and saved['memory']['rounds'][-1]['status']=='provider_failed':
                    status='provider_failed_no_automatic_retry';break
                continue
            provider_identity=dict(round=round_number,context_hash=digest(context),provider=provider.kind)
            provider_key=('provider',digest(provider_identity))
            if isinstance(provider,AssistantFileProvider) and not provider.available() and provider_key not in ledger.reserved:
                status='awaiting_assistant_proposal';break
            print(json.dumps(dict(stage='proposal',round=round_number,provider=provider.kind)),flush=True)
            reply=ledger.perform('provider',provider_identity,lambda:provider.propose(context),
                                 units=config.provider.max_output_tokens)
            artifact_paths=[ledger.result_path(*provider_key)]
            next_memory=json.loads(json.dumps(memory))
            if reply['status']=='failed':
                next_memory['failures'].append(dict(round=round_number,stage='provider',error_type=reply['error_type']))
                next_memory['rounds'].append(dict(round=round_number,status='provider_failed'))
            else:
                try:proposal=parse_proposal(reply['value']['text'],context)
                except ValueError:
                    next_memory['failures'].append(dict(round=round_number,stage='proposal',reason='strict_schema_or_memory_rejection'))
                    next_memory['rounds'].append(dict(round=round_number,status='proposal_rejected'))
                else:
                    immutable(rd/'proposal.json',proposal.model_dump(mode='json'));artifact_paths.append(rd/'proposal.json')
                    next_memory['rounds'].append(dict(round=round_number,status='evaluated',strategy=proposal.strategy,
                        proposal_source=reply['value']['source']))
                    for i,candidate in enumerate(proposal.candidates,1):
                        cd=rd/f'candidate_{i:02d}';cd.mkdir(exist_ok=True)
                        record=cd/'result.json';card=candidate.card
                        tried={r['shape_hash']:r for r in next_memory['candidates']}
                        if record.exists():result=json.loads(record.read_text())
                        elif card.shape_identity in tried:
                            result=dict(status='duplicate_spectral_shape',same_as=tried[card.shape_identity]['id'],
                                reason='Common normalization/sign already profiled; not new spectrum',global_pvalue=None)
                            immutable(record,result)
                        else:
                            print(json.dumps(dict(stage='evaluate',round=round_number,candidate=candidate.id)),flush=True)
                            result=evaluator.evaluate(card.amplitude(),cd,ledger)
                            immutable(record,result)
                        artifact_paths.append(record)
                        next_memory['candidates'].append(dict(round=round_number,id=candidate.id,card=card.model_dump(mode='json'),
                            shape_hash=card.shape_identity,rationale=candidate.rationale,result=result))
            memory=next_memory
            saved=dict(previous_memory_hash=context['memory_hash'],memory_hash=digest(memory),memory=memory,
                artifacts={str(p.relative_to(out)):digest(json.loads(p.read_text())) for p in artifact_paths})
            immutable(completion,saved)
            if reply['status']=='failed' and provider.kind=='openai_responses':status='provider_failed_no_automatic_retry';break
        write_json(out/'memory.json',dict(memory_hash=digest(memory),memory=memory))
        if status=='completed' and (memory['failures'] or any(c['result']['status'] not in
                ('conditional_completed','duplicate_spectral_shape') for c in memory['candidates'])):
            status='completed_with_failures'
        summary=dict(status=status,agent_version=AGENT_VERSION,source_hash=contract['source_hash'],
            dataset_hash=evaluator.contract['dataset_hash'],evaluator_version=EVALUATOR_VERSION,
            inference_tier=evaluator.contract['inference_tier'],provider_kind=provider.kind,
            rounds_completed=len(memory['rounds']),submitted_cards=len(memory['candidates']),
            unique_spectral_cards=len({c['shape_hash'] for c in memory['candidates']}),
            independent_spin_structures=1 if memory['candidates'] else 0,
            conditions=list(config.conditions),local_pvalue=None,global_pvalue=None,official_reproduction=False,
            counters=ledger.counters(),memory_hash=digest(memory),output=str(out),
            automatic_provider_loop=provider.kind!='assistant_file',
            external_provider_quality_validated=False)
        write_json(out/'summary.json',summary)
        return summary
