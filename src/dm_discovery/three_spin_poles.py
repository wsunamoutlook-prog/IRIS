"""Finite scalar t-pole coordinates; no arbitrary residues, loops or code."""
import math
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Strict
from .joint_policy import ParameterPoint
from .contact_search import Selection
from .unified_schema import Coordinate

VERSION = 'three-spin-factorized-scalar-poles-1'
MASS_BOUNDS = (.01, 1000.)
REFERENCE = .25
G_REFERENCE = 1e-8
FERMION_ENDPOINT_SCALE = math.sqrt(G_REFERENCE)*REFERENCE
FIELDS = ('mass_GeV', 'dark_s', 'dark_p', 'proton_s', 'proton_p', 'neutron_s', 'neutron_p')


class Pole(Strict):
    id: Literal['phi0', 'phi1']
    mass_GeV: float = Field(ge=MASS_BOUNDS[0], le=MASS_BOUNDS[1], allow_inf_nan=False)
    dark_s: float = Field(ge=-4, le=4, allow_inf_nan=False)
    dark_p: float = Field(default=0, ge=-4, le=4, allow_inf_nan=False)
    proton_s: float = Field(ge=-4, le=4, allow_inf_nan=False)
    proton_p: float = Field(ge=-4, le=4, allow_inf_nan=False)
    neutron_s: float = Field(ge=-4, le=4, allow_inf_nan=False)
    neutron_p: float = Field(ge=-4, le=4, allow_inf_nan=False)


class PolePoint(ParameterPoint):
    selected: tuple[Selection, ...] = Field(default=(), max_length=64)
    poles: tuple[Pole, ...] = Field(default=(), max_length=2)

    @model_validator(mode='after')
    def nonempty(self):
        if not self.selected and not self.poles:
            raise ValueError('Empty C/P support is a null draw, not a signal')
        if [p.id for p in self.poles] != ['phi'+str(i) for i in range(len(self.poles))]:
            raise ValueError('Pole slots must be unique ordered phi0, phi1')
        return self


def interaction_class(point):
    return ('C' if point.selected else '') + ('P' if point.poles else '')


def native(point, family):
    """All-spin normalized residue = G_REFERENCE*REFERENCE^2 times endpoints.

    Fermion native couplings are physical dimensionless vertex couplings before
    the separate common fitted amplitude scale. Bosonic cards already multiply
    by G_REFERENCE*REFERENCE^2 and their mass-normalized external density.
    """
    from .f_grammar import Exchange
    from .scalar_space import ScalarExchange
    from .spin_one import VectorExchange
    exchanges=[]; coordinates=[]
    for i,p in enumerate(point.poles):
        if family!='fermion' and p.dark_p:
            raise ValueError('Scalar/vector pole registers only the real scalar-density endpoint')
        scale=FERMION_ENDPOINT_SCALE if family=='fermion' else 1.
        common=dict(mass_GeV=p.mass_GeV,proton=(scale*p.proton_s,scale*p.proton_p),
                    neutron=(scale*p.neutron_s,scale*p.neutron_p))
        if family=='fermion':
            e=Exchange(kind='scalar',chi=(scale*p.dark_s,scale*p.dark_p),**common)
            paths={'dark_s':'chi.0','dark_p':'chi.1'}
        else:
            cls=ScalarExchange if family=='scalar' else VectorExchange
            e=cls(kind='scalar_t',dark=p.dark_s,**common)
            paths={'dark_s':'dark'}
        paths.update(proton_s='proton.0',proton_p='proton.1',neutron_s='neutron.0',neutron_p='neutron.1')
        coordinates.append(Coordinate(path=f'exchanges.{i}.mass_GeV',lower=MASS_BOUNDS[0],upper=MASS_BOUNDS[1],scale='log10'))
        coordinates.extend(Coordinate(path=f'exchanges.{i}.{path}',lower=-4*scale,upper=4*scale)
                           for path in paths.values())
        exchanges.append(e)
    return tuple(exchanges),coordinates


def parameters(card):
    from .f_grammar import FCandidate
    fermion=isinstance(card,FCandidate)
    scale=FERMION_ENDPOINT_SCALE if fermion else 1.
    result=[]
    for i,e in enumerate(card.exchanges):
        if e.kind!=('scalar' if fermion else 'scalar_t') or (hasattr(e,'tensor') and e.tensor!='I'):
            raise ValueError('Unregistered exchange in three-spin pole memory')
        dark=e.chi if fermion else (e.dark,0.)
        result.append(dict(id='phi'+str(i),mass_GeV=e.mass_GeV,dark_s=dark[0]/scale,dark_p=dark[1]/scale,
            proton_s=e.proton[0]/scale,proton_p=e.proton[1]/scale,
            neutron_s=e.neutron[0]/scale,neutron_p=e.neutron[1]/scale))
    return result


def contract():
    return dict(version=VERSION,classes=['C','P','CP'],max_scalar_t_poles=2,
        mediator_mass_GeV=list(MASS_BOUNDS),mass_measure='log10',endpoint_coordinate_bounds=[-4,4],
        fermion_native_endpoint_scale=FERMION_ENDPOINT_SCALE,
        scalar_vector_normalization='G_ref Lambda_ref^2 times mass-normalized scalar density; vector polarization I only',
        residue='outer product of shared dark S/P and independent proton/neutron S/P; real Hermitian minimal channels',
        normalization='Common fitted amplitude scale multiplies contact AND pole. Endpoint products, not individual couplings, are identifiable.',
        no_double_counting='Contacts are independent local remainders; never append the same pole Taylor series automatically.',
        omissions=['loops','massless exchange','vector/higher-spin mediators','s/u exchange','general complex species sectors'],
        certificate='Finite Born/matching controls; every actual point still passes native numerical/matching/unitarity gates')


def sample_poles(family,count,rng):
    rows=[]
    for i in range(count):
        row=dict(id='phi'+str(i),mass_GeV=float(10**rng.uniform(-2,3)))
        row.update({k:float(rng.uniform(-4,4)) for k in FIELDS[1:]})
        if family!='fermion':row['dark_p']=0.
        rows.append(row)
    return rows


def mock_proposal(context):
    """Scripted protocol fixture, never a real agent or evidence of discovery."""
    import copy
    pol=context['policy'];support=pol['forced_support']
    if support is None:support=pol['suggested_support']
    if not support and pol['suggested_interaction_class']!='P':return 'null_draw'
    count=pol['suggested_pole_count']
    previous=[p for p in context.get('parameter_memory',[]) if p['status']=='scored'
        and p.get('family')==pol['family'] and p['branch']==pol['branch']
        and {s['tensor_id'] for s in p['parameters']['selected']}==set(support)
        and len(p['parameters'].get('poles',[]))==count]
    if previous:base=copy.deepcopy(max(previous,key=lambda p:p['q'])['parameters'])
    else:
        base=dict(mass_GeV=1000.,splitting_coordinate=0. if pol['branch']=='elastic' else .3,
            selected=[dict(tensor_id=k,degree=0,proton0=.5,neutron0=.5,proton1=0.,neutron1=0.) for k in sorted(support)],
            poles=[dict(id='phi'+str(i),mass_GeV=10.*(i+1),dark_s=.7,dark_p=.2 if pol['family']=='fermion' else 0.,
                        proton_s=.6,proton_p=.1,neutron_s=-.2,neutron_p=.3) for i in range(count)])
    base.setdefault('poles',[]);points=[]
    for i in range(context['optimizer']['agent_batch']):
        point=copy.deepcopy(base);point['label']='a'+str(i)
        if i:
            if point['poles']:
                point['poles'][0]['mass_GeV']=max(MASS_BOUNDS[0],point['poles'][0]['mass_GeV']*(1-i*.001))
            else:point['mass_GeV']=max(1.,point['mass_GeV']*(1-i*.001))
        points.append(point)
    return dict(round=context['round'],memory_hash=context['memory_hash'],
        rationale='Scripted finite C/P/CP fixture using only this-run feedback; no API and no learning-performance claim',
        mode='new',revisit_structure=None,points=points,k_weights=[],structure_weights=[],allocation_update=None,
        relationships=[dict(hypothesis='Local parameter probe changes q',left='batch:a1',right='batch:a0',metric='q',expected='greater')])


def require_registered(card):
    """Typed capability boundary for the common nuclear dispatcher."""
    from .f_grammar import FCandidate
    from .scalar_space import ScalarSpace
    from .spin_one import VectorSpace
    from .response_capability import MissingNuclearResponse
    for e in card.exchanges:
        ok=(isinstance(card,FCandidate) and card.species=='Dirac' and e.kind=='scalar') or (
            isinstance(card,(ScalarSpace,VectorSpace)) and card.species.startswith('complex_') and e.kind=='scalar_t'
            and (not isinstance(card,VectorSpace) or e.tensor=='I') and e.dark_imag==0.)
        if not ok or not MASS_BOUNDS[0]<=e.mass_GeV<=MASS_BOUNDS[1]:
            raise MissingNuclearResponse('Pole/loop outside registered scalar t-pole nuclear route',
                required_support='exchange_response_validation',
                exchange=e.model_dump(mode='json') if hasattr(e,'model_dump') else type(e).__name__,pole_policy=VERSION)


def load_certificate(path,source):
    import json
    from pathlib import Path
    from .schemas import digest
    if path is None:raise ValueError('Current-source pole Born/matching certificate required; run benchmarks.three_spin_pole_checks_20261027')
    row=json.loads((Path(path)/'summary.json').read_text())
    expected={(f,d,k) for f in ('scalar','fermion','vector') for d in (0.,100.,-100.) for k in ('P','CP')}
    if (row.get('status')!='passed' or row.get('source_hash')!=source or row.get('pole_contract_hash')!=digest(contract())
        or {(r['family'],r['delta_keV'],r['kind']) for r in row.get('matching',[]) if r['status']=='passed_finite_matching'}!=expected):
        raise ValueError('Pole certificate failed, incomplete or stale')
    return row
