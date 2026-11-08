"""Ordered process evaluation with one durable, coordinator-owned ledger.

The workers run the complete unchanged evaluator. Nested physics/profile work
requests are serviced over pipes by the coordinator, never by concurrent file
writers. Infrastructure failures preserve unknown reservations and stop work.
"""
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
import json
import multiprocessing as mp
from multiprocessing.connection import wait
import os
from pathlib import Path
import time

from .amplitude_agent import BudgetExceeded, IncompleteWork
from .schemas import digest
from .unified_schema import UnifiedCandidate, UnifiedConfig

VERSION='ordered-de-points-1'
THREAD_ENV=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
_worker_evaluator=None


@contextmanager
def worker_environment(key_env):
    """spawn inherits this environment before importing numpy or provider code."""
    overrides={k:'1' for k in THREAD_ENV}
    overrides.update(OPENAI_API_KEY=None,DM_OPENAI_ENV_FILE=None,
                     ANTHROPIC_API_KEY=None,DM_ANTHROPIC_ENV_FILE=None,
                     LANGSMITH_TRACING='false',LANGCHAIN_TRACING_V2='false')
    overrides[key_env]=None
    before={k:os.environ.get(k) for k in overrides}
    try:
        for key,value in overrides.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value
        yield
    finally:
        for key,value in before.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value


def worker_init(root,config_json,factory,contract_hash,null,shared_forward):
    global _worker_evaluator
    config=UnifiedConfig.model_validate_json(config_json)
    for key in (config.provider.key_env,'OPENAI_API_KEY','DM_OPENAI_ENV_FILE'):
        os.environ.pop(key,None)
    _worker_evaluator=factory(Path(root),config,None)
    if digest(_worker_evaluator.contract)!=contract_hash:
        raise RuntimeError('Worker frozen-input contract differs from coordinator')
    if null is not None:_worker_evaluator.null=null
    if shared_forward is not None:
        from .parallel_forward import attach
        attach(_worker_evaluator,shared_forward)


class RemoteLedger:
    """Worker facade. It has no append/complete method and performs no writes."""
    def __init__(self,connection,out):
        self.connection=connection;self.out=Path(out)

    def result_path(self,kind,key):
        return self.out/'work'/kind/(key+'.json')

    def exchange(self,message):
        self.connection.send(message)
        reply=self.connection.recv()
        if reply['action']=='error':
            cls=BudgetExceeded if reply['type']=='BudgetExceeded' else IncompleteWork
            raise cls(reply['reason'])
        return reply

    def perform(self,kind,identity,fn,units=0):
        reply=self.exchange(dict(op='reserve',kind=kind,identity=identity,units=units))
        if reply['action']=='cached':return reply['result']
        if reply['action']!='execute':raise IncompleteWork('Invalid ledger response')
        started=time.monotonic()
        try:result=dict(status='returned',value=fn())
        except (BudgetExceeded,IncompleteWork):raise
        except Exception as exc:
            result=dict(status='failed',error_type=type(exc).__name__,reason=str(exc)[:1200])
        result['duration_seconds']=time.monotonic()-started
        self.exchange(dict(op='complete',kind=kind,identity=identity,result=result))
        return result


def point_task(connection,out,item_json,x):
    started=time.monotonic()
    try:
        item=UnifiedCandidate.model_validate_json(item_json)
        _worker_evaluator.ledger=RemoteLedger(connection,out)
        try:card=item.at(x)
        except (ValueError,KeyError,TypeError) as exc:
            row=dict(status='invalid_parameter_point',reward=None,q=None,reason=str(exc)[:500])
        else:row=_worker_evaluator.evaluate(item,card)
        return dict(result=dict(status='returned',value=row,duration_seconds=time.monotonic()-started),
                    pid=os.getpid())
    except (BudgetExceeded,IncompleteWork) as exc:
        return dict(fatal=type(exc).__name__,reason=str(exc),pid=os.getpid())
    except Exception as exc:
        # A lost/buggy worker is not a physical or numerical model rejection.
        return dict(fatal='IncompleteWork',reason=type(exc).__name__+': '+str(exc),pid=os.getpid())
    finally:
        connection.close()


class ParallelDEPool:
    def __init__(self,root,config,ledger,evaluator):
        self.root=Path(root);self.config=config;self.ledger=ledger;self.evaluator=evaluator
        self.workers=config.de_workers;self.pool=None;self.broken=False
        self.context=mp.get_context('spawn');self.batches=[]
        allocated=int(os.environ.get('SLURM_CPUS_PER_TASK',os.cpu_count() or 1))
        if self.workers>allocated:raise ValueError('DE workers exceed allocated CPUs')

    def __enter__(self):return self

    def start(self):
        if self.pool is not None:return
        # The fitted null is shared, not independently optimized eight times.
        # This remains a single, budgeted profile in the coordinator ledger.
        null=self.evaluator.ensure_null() if hasattr(self.evaluator,'ensure_null') else None
        from .parallel_forward import prepare
        shared_forward=prepare(self.evaluator,self.ledger.out)
        self.pool=ProcessPoolExecutor(max_workers=self.workers,mp_context=self.context,
            initializer=worker_init,initargs=(str(self.root),self.config.model_dump_json(),
            type(self.evaluator),digest(self.evaluator.contract),null,shared_forward))

    def close(self,abort=False):
        if self.pool is None:return
        if abort:
            # Python 3.12 has no public terminate_workers method. Terminate only
            # this executor's child processes, then let its queues shut down.
            processes=list(getattr(self.pool,'_processes',{}).values())
            for process in processes:
                if process.is_alive():process.terminate()
            for process in processes:process.join(timeout=2.)
        self.pool.shutdown(wait=True,cancel_futures=abort);self.pool=None

    def __exit__(self,kind,value,tb):
        self.close(abort=self.broken or kind is not None)

    def evaluate(self,item,values,round_index,start_index=0,work_kind='de'):
        """Return wrapped DE results in input order, regardless of finish order."""
        if self.broken:raise IncompleteWork('Parallel runtime already failed')
        if work_kind not in ('de','point') or work_kind not in self.ledger.kinds:
            raise ValueError('Unsupported parameter evaluation ledger kind')
        values=[list(map(float,x)) for x in values]
        identities=[dict(round=round_index,candidate=item.identity,index=start_index+i,x=x)
                    for i,x in enumerate(values)]
        answers=[None]*len(values);pending=[]
        # Check cached/unknown reservations before dispatching any work.
        for i,identity in enumerate(identities):
            if (work_kind,digest(identity)) in self.ledger.reserved:
                answers[i]=self.ledger.reserve(work_kind,identity)
            else:pending.append(i)
        if self.ledger._counts[work_kind]+len(pending)>self.config.max_de_calls:
            raise BudgetExceeded('DE generation exceeds remaining point budget')
        if not pending:return answers
        try:self.start()
        except (BudgetExceeded,IncompleteWork):raise
        except Exception as exc:
            self.broken=True
            raise IncompleteWork('Parallel initialization failed: '+type(exc).__name__+': '+str(exc)) from exc
        started=time.monotonic();active={};pipes={};owners={};waiters={};pids=set()
        deferred_error=None
        try:
            with worker_environment(self.config.provider.key_env):
                for i in pending:
                    self.ledger.reserve(work_kind,identities[i])
                    parent,child=self.context.Pipe()
                    # Keep child open until the executor has pickled it. Closing
                    # it immediately after submit races the asynchronous feeder.
                    future=self.pool.submit(point_task,child,str(self.ledger.out),item.model_dump_json(),values[i])
                    active[future]=(i,parent,child,time.monotonic())
                    pipes[parent]=future
            while active:
                ready=wait(list(pipes),timeout=.05) if pipes else []
                for connection in ready:
                    try:message=connection.recv()
                    except EOFError:
                        pipes.pop(connection,None);continue
                    kind=message.get('kind');identity=message.get('identity');pair=(kind,digest(identity))
                    if kind not in ('physics','profile'):
                        raise IncompleteWork('Worker requested forbidden ledger kind')
                    if message['op']=='reserve':
                        if pair in owners:
                            if owners[pair] is connection:raise IncompleteWork('Recursive work dependency')
                            waiters.setdefault(pair,[]).append(connection);continue
                        try:cached=self.ledger.reserve(kind,identity,units=message['units'])
                        except (BudgetExceeded,IncompleteWork) as exc:
                            connection.send(dict(action='error',type=type(exc).__name__,reason=str(exc)))
                        else:
                            if cached is None:
                                owners[pair]=connection;connection.send(dict(action='execute'))
                            else:connection.send(dict(action='cached',result=cached))
                    elif message['op']=='complete':
                        if owners.get(pair) is not connection:
                            raise IncompleteWork('Worker completed work without ownership')
                        result=self.ledger.complete(kind,identity,message['result'])
                        owners.pop(pair);connection.send(dict(action='committed'))
                        for waiting in waiters.pop(pair,[]):waiting.send(dict(action='cached',result=result))
                    else:raise IncompleteWork('Unknown worker request')
                for future,(i,parent,child,submitted) in list(active.items()):
                    if not future.done():
                        if time.monotonic()-submitted>self.config.de_worker_timeout_seconds:
                            raise IncompleteWork('Parallel point batch timed out; reservations retained')
                        continue
                    try:packet=future.result()
                    except Exception as exc:
                        raise IncompleteWork('Worker process lost: '+type(exc).__name__) from exc
                    pids.add(packet['pid'])
                    if packet.get('fatal'):
                        cls=BudgetExceeded if packet['fatal']=='BudgetExceeded' else IncompleteWork
                        deferred_error=deferred_error or cls(packet['reason'])
                        # Dependents must not wait forever for abandoned work.
                        for pair,owner in list(owners.items()):
                            if owner is parent:
                                owners.pop(pair)
                                for waiting in waiters.pop(pair,[]):
                                    waiting.send(dict(action='error',type='IncompleteWork',reason='Owning worker did not complete reserved work'))
                    else:
                        answers[i]=self.ledger.complete(work_kind,identities[i],packet['result'])
                    pipes.pop(parent,None);parent.close();child.close();active.pop(future)
            if deferred_error is not None:raise deferred_error
        except BaseException:
            self.broken=True
            self.close(abort=True)
            raise
        finally:
            for _,parent,child,_ in active.values():parent.close();child.close()
            row=dict(version=VERSION,round=round_index,candidate=item.identity,start_index=start_index,
                     points=len(values),dispatched=len(pending),worker_pids=sorted(pids),
                     workers=self.workers,seconds=time.monotonic()-started,failed=self.broken)
            self.batches.append(row)
            with (self.ledger.out/'parallel_execution.jsonl').open('a') as f:
                f.write(json.dumps(row,allow_nan=False)+'\n')
        return answers
