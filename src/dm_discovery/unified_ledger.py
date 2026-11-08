"""Durable reservations under LangGraph checkpoints; unknown work is not replayed."""
import json
import os
import time
from pathlib import Path
from .schemas import digest
from .storage import read_jsonl
from .amplitude_agent import immutable, BudgetExceeded, IncompleteWork


class WorkLedger:
    kinds=('provider','de','physics','profile')
    def __init__(self,out,config):
        self.kinds=type(self).kinds + (('family_validation',) if config.family_reflection!='off' else ())
        self.out=Path(out);self.config=config;self.path=self.out/'work.jsonl'
        self.rows=read_jsonl(self.path);self.reserved={};self.completed={};previous='0'*64
        self._counts={k:0 for k in self.kinds};self._units={k:0 for k in self.kinds}
        self._provider_results=[];self._optimizer_evaluations=0;self._converged_profiles=0
        for row in self.rows:
            body={k:v for k,v in row.items() if k!='hash'}
            if row['previous']!=previous or digest(body)!=row['hash']:
                raise RuntimeError('Changed work journal')
            previous=row['hash'];key=(row['kind'],row['key'])
            if row['event']=='reserved':
                if key in self.reserved:raise RuntimeError('Duplicate reservation')
                self.reserved[key]=row
                self._counts[row['kind']]+=1;self._units[row['kind']]+=row['units']
            elif row['event']=='completed':
                if key not in self.reserved or key in self.completed:raise RuntimeError('Unpaired completion')
                p=self.result_path(*key)
                result=json.loads(p.read_text()) if p.exists() else None
                if result is None or digest(result)!=row['result_hash']:
                    raise RuntimeError('Changed immutable work result')
                self.completed[key]=row
                self._account_result(row['kind'],result)
            else:raise RuntimeError('Unknown journal event')
        self._journal_signature=self._signature()

    def _signature(self):
        if not self.path.exists():return None
        s=self.path.stat()
        return (s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

    def assert_unchanged(self):
        # One coordinator holds the run lock for its whole session. Detect an
        # external journal mutation at round boundaries without rereading all
        # immutable results. Real process restarts still verify every hash.
        if self._signature()!=self._journal_signature:
            raise RuntimeError('Work journal changed outside the active session; restart with full verification')

    def result_path(self,kind,key):
        if kind not in self.kinds or len(key)!=64:raise ValueError('Invalid work identity')
        int(key,16)
        return self.out/'work'/kind/(key+'.json')

    def append(self,**data):
        body=dict(previous=self.rows[-1]['hash'] if self.rows else '0'*64,**data)
        row=dict(body,hash=digest(body))
        with self.path.open('a') as f:
            f.write(json.dumps(row,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
        self.rows.append(row);self._journal_signature=self._signature();return row

    def _account_result(self,kind,result):
        if kind=='provider':self._provider_results.append(result)
        if kind=='profile' and result['status']=='returned':
            self._optimizer_evaluations+=result['value'].get('optimizer_evaluations',0)
            self._converged_profiles+=result['value'].get('converged',False)

    def reserve(self,kind,identity,units=0):
        """Coordinator-only. Return completed work, or None after reserving it.

        An unfinished reservation is never a permission to replay. The parallel
        dispatcher separately tracks work actually in flight in this process.
        """
        key=digest(identity);pair=(kind,key);path=self.result_path(kind,key)
        if pair in self.reserved:
            if not path.exists():
                raise IncompleteWork('Unknown '+kind+' outcome; no automatic retry: '+key)
            result=json.loads(path.read_text())
            if pair in self.completed and digest(result)!=self.completed[pair]['result_hash']:
                raise RuntimeError('Changed immutable work result')
            if pair not in self.completed:
                self.completed[pair]=self.append(event='completed',kind=kind,key=key,result_hash=digest(result))
                self._account_result(kind,result)
            return result
        limits=dict(provider=self.config.max_rounds,de=self.config.max_de_calls,
                    physics=self.config.max_physics_calls,profile=self.config.max_profile_calls)
        # Optional joint-search subclass records direct agent points separately
        # from DE. The base ledger's kinds and historical counters are unchanged.
        limits['point']=self.config.max_de_calls
        limits['family_validation']=self.config.max_family_validations
        if kind=='provider' and self.config.provider.kind=='openai_responses':
            limits[kind]=min(limits[kind],self.config.provider.max_api_calls)
        if self._counts[kind]>=limits[kind]:raise BudgetExceeded(kind+' budget exhausted')
        if kind=='profile' and self._units[kind]+units>self.config.max_total_reserved_evaluations:
            raise BudgetExceeded('Profile objective budget exhausted')
        self.reserved[pair]=self.append(event='reserved',kind=kind,key=key,identity=identity,units=units)
        self._counts[kind]+=1;self._units[kind]+=units
        return None

    def complete(self,kind,identity,result):
        """Coordinator-only durable completion, also used by worker RPC."""
        key=digest(identity);pair=(kind,key);path=self.result_path(kind,key)
        if pair not in self.reserved:raise RuntimeError('Completion without reservation')
        immutable(path,result)
        if pair not in self.completed:
            self.completed[pair]=self.append(event='completed',kind=kind,key=key,result_hash=digest(result))
            self._account_result(kind,result)
        return result

    def perform(self,kind,identity,fn,units=0):
        cached=self.reserve(kind,identity,units)
        if cached is not None:return cached
        started=time.monotonic()
        try:result=dict(status='returned',value=fn())
        except (BudgetExceeded,IncompleteWork):
            raise  # preserve the unfinished reservation, never grant free retry
        except Exception as exc:
            result=dict(status='failed',error_type=type(exc).__name__)
            if kind!='provider':result['reason']=str(exc)[:1200]
        result['duration_seconds']=time.monotonic()-started
        return self.complete(kind,identity,result)

    def counters(self):
        counts=dict(self._counts);replies=self._provider_results
        live=self.config.provider.kind=='openai_responses'
        ok=sum(r['status']=='returned' and not r['value'].get('provider_failure') for r in replies)
        received=sum(r['status']=='returned' and r['value'].get('response_received',False) for r in replies)
        attempted=sum(r['status']=='returned' and r['value'].get('transport_attempted',False) for r in replies)
        provider_failures=sum(r['status']!='returned' or bool(r['value'].get('provider_failure')) for r in replies)
        usage=[r['value'].get('usage') or {} for r in replies if r['status']=='returned']
        return dict(reserved=counts,completed=len(self.completed),unresolved=len(self.reserved)-len(self.completed),
            mock_calls=counts['provider'] if self.config.provider.kind=='mock' else 0,
            assistant_calls=counts['provider'] if self.config.provider.kind=='assistant_file' else 0,
            reserved_api_calls=counts['provider'] if live else 0,
            successful_api_responses=ok if live else 0,
            received_api_responses=received if live else 0,transport_attempts=attempted if live else 0,
            provider_failures=provider_failures,
            real_api_calls=(received if received==counts['provider'] else None) if live else 0,
            usage_incomplete=live and (len(usage)!=counts['provider'] or any(not {'input_tokens','output_tokens','total_tokens'}<=set(u) for u in usage)),
            reported_tokens={k:sum(u.get(k,0) for u in usage) for k in ('input_tokens','output_tokens','total_tokens')},
            reserved_output_tokens=self._units['provider'] if live else 0,
            reserved_profile_evaluations=self._units['profile'],
            optimizer_evaluations=self._optimizer_evaluations,
            converged_profiles=self._converged_profiles,toys=0)
