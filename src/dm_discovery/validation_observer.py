"""Controller-only pytest progress and exact coverage records (no physics)."""
import json,time
from pathlib import Path
import pytest

_audit=None
_collected=None
_finished=[]
_workers=set()


def pytest_addoption(parser):
    parser.addoption('--validation-audit-dir',default=None)


def save(name,value):
    if _audit is None:return
    target=_audit/name;temp=target.with_suffix(target.suffix+'.tmp')
    temp.write_text(json.dumps(value,indent=2)+'\n');temp.replace(target)


def pytest_configure(config):
    global _audit,_collected,_finished,_workers
    _collected=None;_finished=[];_workers=set();_audit=None
    path=config.getoption('--validation-audit-dir')
    if path and not hasattr(config,'workerinput'):
        _audit=Path(path);_audit.mkdir(parents=True,exist_ok=True)


def collection(ids):
    global _collected
    if _audit is None:return
    if _collected is not None and _collected!=ids:
        save('collection_mismatch.json',dict(expected=_collected,received=ids))
        raise pytest.UsageError('Parallel workers collected different tests')
    _collected=ids;save('collected.json',ids)


def pytest_collection_finish(session):
    if session.items:collection([item.nodeid for item in session.items])


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_node_collection_finished(node,ids):collection(list(ids))


def pytest_runtest_logreport(report):
    if _audit is None:return
    worker=getattr(report,'worker_id','main');_workers.add(worker)
    with (_audit/'events.jsonl').open('a') as f:
        f.write(json.dumps(dict(time=time.time(),nodeid=report.nodeid,when=report.when,
            outcome=report.outcome,duration=report.duration,worker=worker))+'\n')
    if report.when=='teardown':
        _finished.append(report.nodeid)
        save('progress.json',dict(collected=len(_collected or []),completed=len(_finished),
            workers_seen=sorted(_workers),last_test=report.nodeid,time=time.time()))


def pytest_sessionfinish(session,exitstatus):
    save('finished.json',_finished)
    save('exit.json',dict(exitstatus=int(exitstatus),workers_seen=sorted(_workers)))
