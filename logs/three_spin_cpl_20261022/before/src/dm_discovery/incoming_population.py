"""Incoming local mass density, separate from on-shell scattering amplitudes.

Two-state evolution is source-free, one heavy daughter -> one light daughter,
nonrelativistic, with a constant rest-frame lifetime. No freeze-out, transport,
regeneration, halo re-equilibration or abundance inference is performed.
"""
import math
from typing import Literal
from pydantic import Field, model_validator
from .schemas import Strict

HBAR_GEV_S=6.582119569e-25
HIGGSINO_DECAY_SOURCE='https://arxiv.org/html/2609.01504v1#S6.SS2 (47)-(48)'


def higgsino_radiative_decay(mass_GeV, splitting_keV):
    """Pure-doublet W-loop radiative benchmark, leading in delta/mu.

    Eq. (47) gives c*tau in natural units. Hbar converts GeV^-1 to seconds.
    Coupling convention: alpha=1/128, g^2=4 sqrt(2) GF mW^2.
    Only our declared massive-DM/small-splitting range is supported.
    """
    if not (499.9996<=mass_GeV<=5000.0004 and 0<abs(splitting_keV)<=400):
        raise NotImplementedError('Higgsino decay outside registered 500..5000 GeV, 0<|delta|<=400 keV range')
    mw=80.379;gf=1.1663787e-5;alpha=1/128
    r=(mw/mass_GeV)**2;z=math.sqrt(4/r-1)
    loop=1+.5*(1-r)*math.log(r)+(r-3)*math.atan(z)/z
    width=loop**2*(4*math.pi*alpha)*(4*math.sqrt(2)*gf*mw**2)**2*(abs(splitting_keV)*1e-6)**3/(256*math.pi**5*mass_GeV**2)
    if width<=0 or not math.isfinite(width):raise ArithmeticError('Unresolved Higgsino radiative width')
    lifetime=HBAR_GEV_S/width
    return dict(width_GeV=width,lifetime_seconds=lifetime,ctau_km=lifetime*299792.458,
        loop_function=loop,source=HIGGSINO_DECAY_SOURCE,alpha=alpha,mW_GeV=mw,
        approximation='pure-doublet radiative partial width; leading delta/m; no regeneration or full SUSY spectrum')


class IncomingPopulation(Strict):
    mode: Literal['conditional','source_free_two_state']='conditional'
    incoming_mass_fraction: float | None=Field(default=1.,ge=0,le=1)
    total_mass_fraction: float=Field(default=1.,ge=0,le=1)
    initial_excited_number_fraction: float=Field(default=.5,ge=0,le=1)
    age_seconds: float=Field(default=0.,ge=0)
    lifetime_seconds: float | None=Field(default=None,gt=0)
    decay_model: Literal['specified_lifetime','pure_higgsino_W_loop']='specified_lifetime'

    @model_validator(mode='after')
    def valid(self):
        if self.mode=='conditional':
            if self.incoming_mass_fraction is None or self.lifetime_seconds is not None or self.age_seconds or self.decay_model!='specified_lifetime' or self.total_mass_fraction!=1 or self.initial_excited_number_fraction!=.5:
                raise ValueError('Conditional fraction must not hide unused decay/population inputs')
        else:
            if self.incoming_mass_fraction is not None:raise ValueError('Two-state evolution computes the incoming mass fraction; set it to null')
            if (self.decay_model=='specified_lifetime')!=(self.lifetime_seconds is not None):
                raise ValueError('Supply a lifetime OR a registered decay model, not both')
        return self


def population_audit(card):
    p=getattr(card,'population',IncomingPopulation())
    if p.mode=='conditional':
        f=p.incoming_mass_fraction
        return dict(mode=p.mode,incoming_mass_fraction=f,log_incoming_mass_fraction=math.log(f) if f else None,
            status='conditional_assumption' if f else 'exact_zero_population',fixed_particle_normalization=False,
            relic_density_predicted=False)
    if not card.delta_keV:raise NotImplementedError('Two-state population requires a declared nondegenerate transition')
    lo=min(card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6);hi=lo+abs(card.delta_keV)*1e-6
    decay=None;tau=p.lifetime_seconds
    if p.decay_model=='pure_higgsino_W_loop':
        from .known_models import higgsino_transition
        expected=higgsino_transition(mass_GeV=card.mass_GeV,delta_keV=card.delta_keV)
        if getattr(card,'species',None)!='MajoranaTransition' or getattr(card,'blocks',None) or card.exchanges!=expected.exchanges:
            raise NotImplementedError('Pure-Higgsino lifetime requires the registered fixed-coupling Z amplitude')
        decay=higgsino_radiative_decay(lo,card.delta_keV);tau=decay['lifetime_seconds']
    ratio=p.age_seconds/tau
    if not math.isfinite(ratio):raise ArithmeticError('Unrepresentable age/lifetime; no population score')
    f0=p.initial_excited_number_fraction
    log_heavy=math.log(f0)-ratio if f0 else None
    heavy=math.exp(log_heavy) if log_heavy is not None else 0.
    # expm1 avoids loss of the newly generated ground population at tiny t/tau.
    light=(1-f0)+f0*(-math.expm1(-ratio))
    mean=lo*light+hi*heavy
    incoming_heavy=card.delta_keV<0;nf=heavy if incoming_heavy else light
    log_nf=log_heavy if incoming_heavy else (math.log(light) if light else None)
    lf=(math.log(p.total_mass_fraction)+math.log(card.mass_GeV/mean)+log_nf) if p.total_mass_fraction and log_nf is not None else None
    mass_fraction=math.exp(lf) if lf is not None else 0.
    status='resolved' if mass_fraction else ('below_float_range' if lf is not None else 'exact_zero_population')
    return dict(mode=p.mode,decay_model=p.decay_model,incoming_state='heavy' if incoming_heavy else 'light',
        lifetime_seconds=tau,age_seconds=p.age_seconds,log_excited_number_fraction=log_heavy,
        excited_number_fraction=heavy,ground_number_fraction=light,total_mass_fraction=p.total_mass_fraction,
        incoming_mass_fraction=mass_fraction,log_incoming_mass_fraction=lf,status=status,decay=decay,
        fixed_particle_normalization=p.decay_model=='pure_higgsino_W_loop',relic_density_predicted=False,
        assumptions='source-free one-to-one NR decay; present total density specified; exact daughter mass weighting; no regeneration')


def apply_population(card,rate,audit):
    pop=population_audit(card);audit['incoming_population']=pop
    if pop['status']=='below_float_range':
        raise NotImplementedError('Source-free incoming population below floating-point range; retain log survival; no free-normalization signal score')
    return rate*pop['incoming_mass_fraction']
