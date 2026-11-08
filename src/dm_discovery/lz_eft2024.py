"""Versioned public EFT2024 quanta-moment recast, not official selected LZ PDFs.

All detector-dependent signal and background banks must change together. The
missing position/time maps, rare-event tail laws and selection covariance are
not supplied by the public NEST card and are not invented here.
"""
import json
from pathlib import Path
import numpy as np
from .f_nuclear import sha
from .schemas import digest
from .lz_ec_measured import LogTensor

VERSION='public-eft2024-moment-bundle-1'
BUNDLE='benchmarks/lz_eft2024_bundle_20261025'
MOMENTS='benchmarks/lz_eft2024_response_20261025'


def manifest(root, *, require_validation=True):
    root=Path(root);directory=root/BUNDLE
    m=json.loads((directory/'manifest.json').read_text())
    if m.get('version')!=VERSION:raise ValueError('Unknown EFT2024 response bundle')
    for name,h in m['inputs'].items():
        if sha(root/name)!=h:raise ValueError('Changed EFT2024 input: '+name)
    for name,h in m['outputs'].items():
        if sha(directory/name)!=h:raise ValueError('Changed EFT2024 response output: '+name)
    if require_validation:
        v=json.loads((directory/'validation.json').read_text())
        if v.get('status')!='passed_numerical_recast_checks' or v.get('manifest_hash')!=digest(m):
            raise ValueError('EFT2024 response validation missing or stale')
    return m


def install_experiment(exp,m):
    """Replace every affected response; retain observed counts and auxiliaries."""
    root=exp.root;directory=root/BUNDLE
    def tensor(name,dim=2):
        with np.load(directory/name,allow_pickle=False) as z:return LogTensor.from_coefficients(z['coefficients'],dim)
    bank=dict(exp.bank);bank['ordinary']=tensor('ordinary.npz');bank['lines']={}
    for iso,rows in exp.bank['lines'].items():
        bank['lines'][iso]=[dict(row,tensor=tensor(f'{iso}_{row["mode"]}.npz',3 if row['shell'] else 2)) for row in rows]
    bank['hash']=digest(dict(parent=exp.background_hash,response_manifest=digest(m)))
    exp.bank=bank;exp.background_hash=bank['hash']
    exp.cfg=json.loads((directory/'measured_config.json').read_text())
    exp.nt=[(name,tensor('neutron_'+name+'.npz')) for name,_ in exp.nt]
    exp.at={name:tensor('atmospheric_'+name+'.npz') for name in exp.at}
    exp.manifests={kind:dict(old,response_manifest_hash=digest(m)) for kind,old in exp.manifests.items()}
    return exp


def install_forwards(evaluator,m):
    from scipy.special import logsumexp
    from .scalar_search import ScalarForward
    from .spin_comparison import SharedForward
    from .vector_search import VectorForward
    from .f_nuclear import SpinBank
    from .amplitude_lz_evaluator import load_prepared
    directory=evaluator.root/BUNDLE
    logs=np.array([np.load(directory/f'node_{i}_{j}.npy',allow_pickle=False) for i in range(7) for j in range(7)])
    offset=logs.max(axis=1)
    state=dict(logs=logs,offset=offset,scaled=np.exp(logs-offset[:,None,:,:]).transpose(1,0,2,3).reshape(700,-1).copy(),
        grid=load_prepared(evaluator.root/'benchmarks/amplitude_campaign_20261011','moment_baseline')['nr_energy'],
        acceptance=np.exp(logsumexp(logs[24],axis=(1,2))),bank=SpinBank(evaluator.root/'benchmarks/f_spin_bank_20261013'),hash=digest(m))
    for family,cls in (('scalar',ScalarForward),('fermion',SharedForward),('fermion_local',SharedForward),('vector',VectorForward)):
        obj=object.__new__(cls);obj.__dict__.update(state);evaluator.forwards[family]=obj
    from .search_nuclear import install
    install(evaluator)
