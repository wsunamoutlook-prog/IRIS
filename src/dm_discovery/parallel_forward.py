"""Read-only, exact array sharing for the existing frozen forward evaluator."""
import gc
import hashlib
import json
from pathlib import Path

import numpy as np

from .schemas import digest

ARRAYS=('logs','offset','scaled','grid','acceptance')


def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def attach(evaluator,manifest):
    from .scalar_search import ScalarForward
    from .spin_comparison import SharedForward
    from .vector_search import VectorForward
    from .f_nuclear import SpinBank
    if manifest['experiment_hash']!=digest(evaluator.contract):
        raise ValueError('Shared forward arrays belong to different frozen inputs')
    arrays={}
    for name,row in manifest['arrays'].items():
        if name not in ARRAYS or file_hash(row['path'])!=row['sha256']:
            raise ValueError('Changed shared forward array')
        arrays[name]=np.load(row['path'],mmap_mode='r',allow_pickle=False)
    if set(arrays)!=set(ARRAYS):raise ValueError('Incomplete shared forward arrays')
    state=dict(arrays,bank=SpinBank(evaluator.root/'benchmarks/f_spin_bank_20261013'),hash=manifest['forward_hash'])
    evaluator.forwards={}
    for family,cls in (('scalar',ScalarForward),('fermion',SharedForward),('fermion_local',SharedForward),('vector',VectorForward)):
        obj=object.__new__(cls);obj.__dict__.update(state);evaluator.forwards[family]=obj
    from .search_nuclear import install
    install(evaluator)


def prepare(evaluator,out):
    """Coordinator only. No approximation or change to rate/response formulas."""
    from .unified_evaluator import UnifiedEvaluator
    if not isinstance(evaluator,UnifiedEvaluator):return None
    directory=Path(out)/'parallel_forward_arrays';path=directory/'manifest.json'
    if path.exists():
        manifest=json.loads(path.read_text());attach(evaluator,manifest);return manifest
    if directory.exists():raise ValueError('Incomplete shared-array setup; inspect before retrying')
    evaluator.load_forward();first=evaluator.forwards['scalar']
    directory.mkdir()
    manifest=dict(version='exact-readonly-forward-1',experiment_hash=digest(evaluator.contract),
                  forward_hash=first.hash,arrays={})
    for name in ARRAYS:
        destination=(directory/(name+'.npy')).resolve()
        np.save(destination,getattr(first,name),allow_pickle=False)
        manifest['arrays'][name]=dict(path=str(destination),sha256=file_hash(destination))
    path.write_text(json.dumps(manifest,indent=2)+'\n')
    # Discard private heap copies in the coordinator; mmap pages are shared by
    # workers through the OS page cache. These arrays are never modified.
    del first
    evaluator.forwards.clear();gc.collect();attach(evaluator,manifest)
    return manifest
