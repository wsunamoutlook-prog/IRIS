"""Expanded regular Dirac construction bridge; all native gates still apply.

Registration concerns the finite construction coordinates, not blanket nuclear
validity. compile_nr, transition jets, full-amplitude remainder, nuclear response
and the unitarity hard gate execute at EVERY scored point, without relaxed cuts.
"""
from fractions import Fraction
import numpy as np

from .bootstrap_adapter import (UnsupportedAdapter, G_REFERENCE, species_coefficient,
    _coefficient, polynomial, from_native as legacy_from_native)
from .bootstrap_f import CorrelatedF,CoupledContact
from .contact_onshell import regular_remainders, VERSION as ONSHELL_VERSION
from .local_contact_space import tensor_id,canonical_tensor
from .f_grammar import FCandidate,FBlock
from .physics import MN_GEV
from .schemas import Halo
from .incoming_population import IncomingPopulation
from .polynomial_numerics import exact_polynomial,rounded
from .unified_evaluator import UnifiedEvaluator

VERSION='local-contact-nuclear-bridge-1'


def coverage():
    return dict(version=VERSION,onshell=ONSHELL_VERSION,
        regular_tensors=len(regular_remainders()),independent_basis=False,
        spin=.5,species='Dirac, real elastic or minimal two-state transition',
        dimension_max=8,s_dressing=False,complex_transitions=False,
        poles='unchanged registered scalar tree poles',new_loops=False,
        nuclear_validity='conditional on unchanged per-point matching and hard gates',
        full_SCT_quotient=False,global_pvalue=None)


def _checked(t):
    bare=t.model_copy(update={'s_power':0,'t_power':0})
    rep,sign=canonical_tensor(bare)
    if not sign or tensor_id(rep) not in dict(regular_remainders()):
        raise UnsupportedAdapter('onshell_unreduced','Use an explicit on-shell remainder; unreduced or zero tensors are not scored')
    return rep,sign


def from_native(card):
    if type(card) is not FCandidate or card.species!='Dirac':
        raise UnsupportedAdapter('species','Expanded bridge registers real Dirac FCandidate only')
    if card.halo!=Halo() or card.population!=IncomingPopulation():
        raise UnsupportedAdapter('frozen_flux','Halo and conditional incoming population are frozen')
    mode='elastic' if card.delta_keV==0 else 'transition'
    if card.delta_keV and card.mass_GeV==card.mass_GeV+card.delta_keV*1e-6:
        raise ArithmeticError('Nonzero mass splitting unresolved in binary64')
    groups={}
    for b in card.blocks:
        if b.contact is None:raise UnsupportedAdapter('chart','Use regular contact coordinates')
        rep,sign=_checked(b.contact);key=tensor_id(rep)
        row=groups.setdefault(key,dict(tensor=rep,proton={},neutron={}))
        for n in ('proton','neutron'):
            for (power,spower),v in exact_polynomial(getattr(b,n)):
                if spower or len(rep.momenta)+2*power>2:
                    raise UnsupportedAdapter('dressing','s dressing or derivatives beyond d<=8 need additional matching')
                row[n][power]=row[n].get(power,Fraction(0))+sign*v
    contacts=[]
    for row in groups.values():
        for p in (0,1):
            values={n:rounded(row[n].get(p,Fraction(0))) for n in ('proton','neutron')}
            if not any(values.values()):continue
            scale=card.reference_GeV**2*card.coefficient_GeV_minus2*(-1)**p
            h={n:v*scale for n,v in values.items()}
            if any(v and (not np.isfinite(h[n]) or h[n]==0) for n,v in values.items()):
                raise ArithmeticError('Nonzero adapter coefficient outside binary64 range')
            contacts.append(CoupledContact(tensor=row['tensor'].model_copy(update={'t_power':p}),
                **{n:species_coefficient(v,mode) for n,v in h.items()}))
    # Reuse the old, separately validated pole registration without weakening it.
    poles=legacy_from_native(card.model_copy(update={'blocks':()})).construction.poles if card.exchanges else ()
    return CorrelatedF(masses_GeV=(card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6),
        reference_GeV=card.reference_GeV,contacts=tuple(contacts),poles=poles)


def to_native(model,delta_keV,coefficient=G_REFERENCE,name='expanded_contact'):
    model=CorrelatedF.model_validate(model.model_dump())
    if model.target_mass_GeV!=MN_GEV:raise UnsupportedAdapter('target','Frozen target mass required')
    if model.masses_GeV[1]!=model.masses_GeV[0]+delta_keV*1e-6:raise ValueError('Mass/splitting mismatch')
    if not 0<coefficient<=1:raise ValueError('Invalid reference coefficient')
    mode='elastic' if delta_keV==0 else 'transition';groups={}
    for c in model.contacts:
        rep,sign=_checked(c.tensor)
        if c.tensor.s_power:raise UnsupportedAdapter('s_dressing','No intrinsic nuclear-velocity response for general s')
        key=tensor_id(rep);row=groups.setdefault(key,dict(tensor=rep,proton=[Fraction(0),Fraction(0)],neutron=[Fraction(0),Fraction(0)]))
        for n in ('proton','neutron'):
            row[n][c.tensor.t_power]+=sign*(-1)**c.tensor.t_power*Fraction(_coefficient(getattr(c,n),mode))/(Fraction(model.reference_GeV)**2*Fraction(coefficient))
    blocks=tuple(FBlock(contact=r['tensor'],**{n:polynomial(*(rounded(v) for v in r[n])) for n in ('proton','neutron')})
                 for r in groups.values() if any(r['proton']+r['neutron']))
    if model.poles:
        from .bootstrap_adapter import NuclearChannel
        exchanges=NuclearChannel(construction=model.model_copy(update={'contacts':()}),mode=mode,
            delta_keV=delta_keV,coefficient_GeV_minus2=coefficient).native().exchanges
    else:exchanges=()
    if not blocks and not exchanges:raise UnsupportedAdapter('zero','Zero amplitude is a null model, not a normalized signal')
    return FCandidate(name=name,mass_GeV=model.masses_GeV[0],delta_keV=delta_keV,reference_GeV=model.reference_GeV,
        coefficient_GeV_minus2=coefficient,blocks=blocks,exchanges=exchanges,max_degree=1)


def roundtrip_audit(card):
    model=from_native(card);back=to_native(model,card.delta_keV,card.coefficient_GeV_minus2)
    errors=[]
    for i,j in ((0,0),) if not card.delta_keV else ((0,1),(1,0)):
        p=model.point(max(model.masses_GeV)+MN_GEV+.06,.23,i,j)
        for n in ('proton','neutron'):
            a=card.matrix(p,n);b=model.matrix(p,n,i,j);c=back.matrix(p,n)
            err=max(float(np.linalg.norm(a-b)),float(np.linalg.norm(a-c)))
            if err>1e-18+2e-10*np.linalg.norm(a):raise ArithmeticError('Expanded construction identity unresolved')
            errors.append(dict(incoming=i,outgoing=j,nucleon=n,absolute_error=err,reference_norm=float(np.linalg.norm(a))))
    return dict(status='passed_adapter_identity',version=VERSION,checks=errors,scope=coverage())


class ContactNuclearEvaluator(UnifiedEvaluator):
    def __init__(self,root,config,ledger):
        super().__init__(root,config,ledger)
        self.contract=dict(self.contract,contact_adapter=coverage())

    def _evaluate(self,item,card):
        if item.family!='fermion':raise UnsupportedAdapter('family','This bridge is Dirac only')
        check=roundtrip_audit(card)
        return dict(super()._evaluate(item,card),contact_adapter=check)


class PairedContactEvaluator(ContactNuclearEvaluator):
    """One persistent worker pool; old-arm cards also pass the old bridge."""
    def _evaluate(self,item,card):
        if item.id.startswith('old9_'):
            from .bootstrap_adapter import roundtrip_audit as old_audit
            old_check=old_audit(card)
        elif item.id.startswith('expanded_'):old_check=None
        else:raise UnsupportedAdapter('arm','Unrecognized paired-comparison arm')
        return dict(super()._evaluate(item,card),old_adapter=old_check)
