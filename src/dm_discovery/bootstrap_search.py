"""Small offline ablation of independent chart vs correlated local F proposals.

This policy tests an adapter; it is not a new live-LLM orchestration policy.
Prior, support and parameter counts differ and are recorded, not disguised.
"""
import numpy as np
from .schemas import Halo, digest
from .bootstrap_adapter import (REGISTERED, G_REFERENCE, from_native, polynomial,
                                NuclearChannel, species_coefficient)
from .bootstrap_f import CorrelatedF, CoupledContact, FactorizedScalar
from .f_grammar import FCandidate, FBlock, Exchange
from .f_matching import term
from .unified_schema import UnifiedCandidate, Coordinate
from .splitting_domain import endothermic_limit_keV

VERSION='bootstrap-adapter-pilot-1'
SECTORS=('C','CP','C','P','C','CP','C','P')
BRANCHES=('elastic','endo','exo','exo','endo','exo','elastic','endo')


def distribution(arm,memory,round_index):
    n=16 if arm=='indexed' else len(REGISTERED)
    uniform=round_index<=4 or (round_index-5)%4==0
    rows=[r for r in memory if r.get('best') and r['best'].get('status')=='scored'
          and 'C' in r['draw']['sector']]
    if uniform or not rows:
        return np.full(n,.5),True
    rewards=np.array([r['best']['reward'] for r in rows])
    w=np.exp((rewards-rewards.max())/2.);w/=w.sum()
    mean=sum((v*np.array(r['draw']['mask']) for r,v in zip(rows,w)),np.zeros(n))
    alpha=len(rows)/(len(rows)+32.)
    return (1-alpha)*.5+alpha*mean,False


def propose(arm,round_index,memory,seed=20261023):
    if arm not in ('indexed','correlated') or not 1<=round_index<=8:
        raise ValueError('This is the predeclared eight-proposal, two-arm local pilot')
    sector=SECTORS[round_index-1];branch=BRANCHES[round_index-1]
    # Identical branch, initial mass/splitting and pole draws for both arms.
    common_seed=int(digest(dict(seed=seed,round=round_index,part='shared'))[:16],16)
    rng=np.random.default_rng(common_seed)
    mass=float(10**rng.uniform(0,5));delta=0.
    if branch=='endo':delta=float(rng.uniform(1e-5,1)*endothermic_limit_keV(mass,Halo()))
    if branch=='exo':delta=-float(np.sinh(rng.uniform(1e-5,np.arcsinh(200000.))))
    mode='elastic' if branch=='elastic' else 'transition'
    ref=.25;poles=[]
    if 'P' in sector:
        poles=[Exchange(kind='scalar',mass_GeV=float(10**rng.uniform(-2,3)),
            chi=tuple(rng.uniform(-.001,.001,2)),proton=tuple(rng.uniform(-.001,.001,2)),
            neutron=tuple(rng.uniform(-.001,.001,2)))]
    probs,uniform=distribution(arm,memory,round_index)
    draw_seed=int(digest(dict(seed=seed,round=round_index,arm=arm,version=VERSION))[:16],16)
    rng=np.random.default_rng(draw_seed)
    mask=(rng.random(len(probs))<probs).tolist() if 'C' in sector else [False]*len(probs)
    blocks=[];contacts=[]
    for i,on in enumerate(mask):
        if not on:continue
        degree=int(rng.integers(2));values={n:[float(rng.uniform(-4,4)),float(rng.uniform(-4,4)) if degree else 0.]
                                         for n in ('proton','neutron')}
        if arm=='indexed':
            blocks.append(FBlock(direction=i,**{n:polynomial(*v) for n,v in values.items()}))
        else:
            for power in range(degree+1):
                contacts.append(CoupledContact(tensor=term(REGISTERED[i]).model_copy(update={'t_power':power}),
                    **{n:species_coefficient(v[power]*G_REFERENCE*ref**2*(-1)**power,mode)
                       for n,v in values.items()}))
    name=f'{arm}_r{round_index}'
    audit=dict(version=VERSION,arm=arm,round=round_index,sector=sector,branch=branch,
        seed=draw_seed,shared_seed=common_seed,uniform=uniform,mask=mask,probabilities=probs.tolist(),
        independent_switches=len(probs),active_constructions=sum(mask),mass_GeV=mass,delta_keV=delta,
        prehistory_used=False,real_llm=False,adapter_version='correlated-f-nuclear-adapter-1',
        counting='chart directions' if arm=='indexed' else 'regular constructions; correlated F support is not this count')
    if not any(mask) and not poles:
        return None,dict(audit,status='null_draw',reason='All contact switches off; no resampling')
    if arm=='correlated':
        pp=tuple(FactorizedScalar(mass_GeV=e.mass_GeV,
            dark_scalar=species_coefficient(e.chi[0],mode),dark_pseudo=species_coefficient(e.chi[1],mode),
            **{n+s:v for n in ('proton','neutron') for s,v in zip(('_scalar','_pseudo'),getattr(e,n))}) for e in poles)
        m=CorrelatedF(masses_GeV=(mass,mass+delta*1e-6),reference_GeV=ref,contacts=tuple(contacts),poles=pp)
        channel=NuclearChannel(construction=m,mode=mode,delta_keV=delta)
        card=channel.native(name)
        audit['construction']=channel.model_dump(mode='json')
    else:
        card=FCandidate(name=name,mass_GeV=mass,delta_keV=delta,reference_GeV=ref,
            coefficient_GeV_minus2=G_REFERENCE,blocks=tuple(blocks),exchanges=tuple(poles),max_degree=1)
    coords=[Coordinate(path='mass_GeV',lower=1,upper=100000,scale='log10')]
    if delta:
        coords.append(Coordinate(path='delta_keV',lower=0 if delta>0 else -200000,
            upper=1000 if delta>0 else 0,scale='endo_fraction' if delta>0 else 'asinh'))
    def leaves(e,path):
        if e.op=='constant':coords.append(Coordinate(path=path+'.value',lower=-4,upper=4))
        for j,a in enumerate(e.args):leaves(a,path+'.args.'+str(j))
    for j,b in enumerate(card.blocks):
        for n in ('proton','neutron'):leaves(getattr(b,n),f'blocks.{j}.{n}')
    for j,e in enumerate(card.exchanges):
        coords.append(Coordinate(path=f'exchanges.{j}.mass_GeV',lower=.01,upper=1000,scale='log10'))
        for n in ('chi','proton','neutron'):
            for k in range(2):coords.append(Coordinate(path=f'exchanges.{j}.{n}.{k}',lower=-.001,upper=.001))
    candidate=UnifiedCandidate(id=name,family='fermion',amplitude_json=card.model_dump_json(),coordinates=tuple(coords),
        rationale='Bounded offline comparison; '+audit['counting']+'; no historical candidate seed.')
    return candidate,dict(audit,status='constructed',coordinate_count=len(coords),candidate_identity=candidate.identity)


def audit_evaluated_result(row,config):
    """A higher reward never compensates a missing or failed physical check."""
    if row.get('status')=='scored':
        assert row['global_pvalue'] is None and row['inference_tier']=='approximate_recast'
        assert row['unitarity_summary']['status']=='passed_tested_hard_gate'
        assert abs(row['reward']-(row['q']-config.complexity_weight*row['complexity']['score']))<1e-8
        f=row['fit_feedback_summary'];assert abs(f['q_bins']+f['q_aux']-row['q'])<1e-7
    else:
        assert row.get('q') is None and row.get('reward') is None
