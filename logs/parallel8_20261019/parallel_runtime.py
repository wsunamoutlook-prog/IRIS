"""Audited execution adapter; scientific functions and their contract stay intact.

Only the pure unitarity point function is dispatched to spawned processes.
The original audit still validates the family, consumes points in its original
order, selects the witness and constructs the report. No worker writes a ledger.
"""
from concurrent.futures import ProcessPoolExecutor, TimeoutError
from concurrent.futures.process import BrokenProcessPool
from contextlib import AbstractContextManager
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import time

from dm_discovery import unitarity_gate as gate
from dm_discovery.schemas import digest

FILES = ('parallel_runtime.py', 'parallel_campaign.py', 'benchmark_parallel.py',
         'test_parallel_runtime.py', 'parallel8.sbatch', 'benchmark_parallel8.sbatch')


def adapter_hash(root):
    return digest({name: hashlib.sha256((Path(root)/'cluster'/name).read_bytes()).hexdigest()
                   for name in FILES})


def worker_init():
    # The coordinator alone needs credentials. This executor does pure physics.
    os.environ.pop('OPENAI_API_KEY', None)
    os.environ.pop('DM_OPENAI_ENV_FILE', None)


def point_task(card_json, family, nucleon, energy, policy_json):
    from dm_discovery.unified_schema import FAMILIES
    card = FAMILIES[family].model_validate_json(card_json)
    policy = gate.UnitarityPolicy.model_validate(policy_json)
    started = time.monotonic()
    try:
        outcome = dict(kind='value', value=gate._point(card, family, nucleon, energy, policy))
    except gate.GateFailure as exc:
        # Custom exceptions cannot safely cross a pickle boundary: preserve the
        # complete typed feedback explicitly and reconstruct in the coordinator.
        outcome = dict(kind='gate', status=exc.status, feedback=exc.feedback)
    except NotImplementedError as exc:
        outcome = dict(kind='unsupported', reason=str(exc))
    except (ArithmeticError, __import__('numpy').linalg.LinAlgError) as exc:
        outcome = dict(kind='numeric', reason=str(exc))
    except ValueError as exc:
        outcome = dict(kind='value_error', reason=str(exc))
    except Exception as exc:
        outcome = dict(kind='infrastructure', error_type=type(exc).__name__, reason=str(exc))
    return dict(outcome=outcome, pid=os.getpid(), seconds=time.monotonic()-started)


def unpack(result):
    result = result['outcome']
    if result['kind'] == 'value':
        return result['value']
    if result['kind'] == 'gate':
        feedback = dict(result['feedback'])
        code, reason = feedback.pop('code'), feedback.pop('reason')
        feedback.pop('failure_class')
        feedback.pop('stage')
        raise gate.GateFailure(result['status'], code, reason, **feedback)
    if result['kind'] == 'unsupported':
        raise NotImplementedError(result['reason'])
    if result['kind'] == 'numeric':
        raise ArithmeticError(result['reason'])
    if result['kind'] == 'value_error':
        raise ValueError(result['reason'])
    raise RuntimeError('Parallel worker failed: '+result.get('error_type', '')+': '+result['reason'])


class ParallelPoints(AbstractContextManager):
    """Dispatch batches, but return each point in serial order, never as_completed.

    At most one candidate batch is pending. Speculative work after a failed
    point is drained before the next batch, so rejected cards cannot accumulate
    background tasks. No scores or physics results are cached by this adapter.
    """
    def __init__(self, workers=8, *, journal=None, executor=None, timeout=600.):
        if not 1 <= workers <= 8:
            raise ValueError('Execution trial supports 1..8 workers')
        allocation = int(os.environ.get('SLURM_CPUS_PER_TASK', os.cpu_count() or 1))
        if workers > allocation:
            raise ValueError('Worker count exceeds allocated CPUs')
        self.workers, self.journal, self.timeout = workers, journal, timeout
        self.executor = executor
        self.own_executor = executor is None
        self.pending = {}
        self.key = None
        self.rows = []
        self.broken = False
        self.original = None

    def __enter__(self):
        if isinstance(gate._point, ParallelPoints):
            raise RuntimeError('Nested parallel adapter is not supported')
        if self.executor is None:
            self.executor = ProcessPoolExecutor(max_workers=self.workers,
                mp_context=multiprocessing.get_context('spawn'), initializer=worker_init)
        self.original = gate._point
        gate._point = self
        return self

    def _record(self, event):
        self.rows.append(event)
        if self.journal:
            with Path(self.journal).open('a') as stream:
                stream.write(json.dumps(event, allow_nan=False)+'\n')
                stream.flush()

    def _drain(self):
        for future in self.pending.values():
            if not future.cancel():
                try:
                    future.result(timeout=self.timeout)
                except Exception:
                    self.broken = True
                    raise RuntimeError('Unitarity worker pool unavailable; stop at round boundary')
        self.pending = {}

    def __call__(self, card, family, nucleon, energy, policy):
        if self.broken:
            raise RuntimeError('Unitarity worker infrastructure failed; no physical score')
        key = (card.identity, family, digest(policy.model_dump(mode='json')))
        if nucleon == 'proton' and energy == policy.nodes[0]:
            self._drain()
            self.key = key
            self.started = time.monotonic()
            self.pids = set()
            self.pending = {(n, e): self.executor.submit(point_task, card.model_dump_json(), family,
                                n, e, policy.model_dump(mode='json'))
                            for e in policy.nodes for n in ('proton', 'neutron')}
        if key != self.key or (nucleon, energy) not in self.pending:
            raise RuntimeError('Unexpected parallel point order')
        try:
            result = self.pending[(nucleon, energy)].result(timeout=self.timeout)
        except Exception as exc:
            self.broken = True
            self._record(dict(event='worker_failure', card=card.identity, error_type=type(exc).__name__))
            raise RuntimeError('Unitarity worker pool unavailable; not physical rejection') from exc
        self.pids.add(result['pid'])
        try:
            value = unpack(result)
        except Exception:
            if result['outcome']['kind'] == 'infrastructure':
                self.broken = True
            self._record(dict(event='audit_rejected', card=card.identity, family=family,
                seconds=time.monotonic()-self.started, pids=sorted(self.pids),
                outcome=result['outcome']))
            raise
        if nucleon == 'neutron' and energy == policy.nodes[-1]:
            self._record(dict(event='audit_completed', card=card.identity, family=family,
                seconds=time.monotonic()-self.started, pids=sorted(self.pids), points=len(self.pending)))
        return value

    def __exit__(self, *exc):
        gate._point = self.original
        if self.own_executor:
            # All jobs are bounded pure point calculations. A genuinely broken
            # pool must not make cleanup wait indefinitely.
            if self.broken and hasattr(self.executor, 'terminate_workers'):
                self.executor.terminate_workers()
            else:
                self.executor.shutdown(wait=not self.broken, cancel_futures=True)
        return False
