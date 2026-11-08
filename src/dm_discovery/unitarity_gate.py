"""Finite-domain tree-level feasibility, with explicit minimal channel content.

Not an all-order, all-channel S-matrix certificate. The reference normalization
may be profiled only inside the returned feasible interval. Physical failures,
unresolved numerical calculations, and unsupported channel requests are distinct.
"""
from functools import lru_cache
import math
import numpy as np
from pydantic import Field, model_validator
from typing import Literal
from .schemas import Strict, digest
from .physics import MN_GEV
from .amplitude_extensions import TransitionPoint


class UnitarityPolicy(Strict):
    version: Literal['finite-coupled-tree-1'] = 'finite-coupled-tree-1'
    channels: Literal['minimal_nucleon_tree'] = 'minimal_nucleon_tree'
    energies_GeV: tuple[float, ...] = (.00001,.0001,.001,.003,.01,.03,.06,.1,.2,.3,.5)
    geometric_midpoints: bool = True
    limit: Literal[0.5] = .5
    comparison_rtol: Literal[1e-10] = 1e-10
    quadrature_rtol: Literal[2e-8] = 2e-8
    hermiticity_rtol: Literal[2e-8] = 2e-8
    reconstruction_rtol: Literal[2e-7] = 2e-7

    @model_validator(mode='after')
    def finite_domain(self):
        e=self.energies_GeV
        if not 1<=len(e)<=20 or any(not math.isfinite(x) or not 1e-6<=x<=1. for x in e):
            raise ValueError('Finite unitarity domain requires 1..20 energies between 1 keV and 1 GeV')
        if tuple(sorted(set(e)))!=e:raise ValueError('Unitarity energies must be unique and increasing')
        return self

    @property
    def nodes(self):
        e=list(self.energies_GeV)
        if self.geometric_midpoints:e += [math.sqrt(a*b) for a,b in zip(e,e[1:])]
        return sorted(e)


class GateFailure(Exception):
    def __init__(self,status,code,reason,**details):
        self.status=status
        self.feedback=dict(failure_class=status,code=code,stage='unitarity',reason=reason,**details)
        super().__init__(reason)


def is_transition(card):
    # Distinct species may be mass-degenerate. Delta=0 alone does not turn
    # their transition matrix into a diagonal elastic amplitude.
    return card.delta_keV!=0 or getattr(card,'species','').endswith('_transition')


def channel_contract(card):
    transition=is_transition(card)
    return dict(scope='minimal_nucleon_tree',separate_charge_sectors=['proton','neutron'],
        dark_states=2 if transition else 1,
        included=['chi_1 N -> chi_2 N','chi_2 N -> chi_1 N'] if transition else ['chi N -> chi N'],
        diagonal_tree_amplitudes='explicitly_zero_by_run_hypothesis' if transition else 'supplied_elastic_amplitude',
        omitted='additional elastic interactions, other species, hadronic production, crossed high-energy channels, radiation',
        loop_diagonal_zero_assumed=False,full_s_matrix_certificate=False)


def coupled_matrix(forward,reverse=None):
    """Keep independently evaluated reverse amplitude, never replace it silently."""
    if reverse is None:return forward
    z=np.zeros_like(forward)
    return np.block([[z,reverse],[forward,z]])


@lru_cache(maxsize=32)
def angular_tables(family,jmax,order):
    from .spin_zero import wigner_half
    from .partial_waves import wigner_d,HELICITY_DIFFERENCE
    fermion=family in ('fermion','fermion_local')
    mu=HELICITY_DIFFERENCE if fermion else ((-.5,.5) if family=='scalar' else (.5,1.5,-.5,.5,-1.5,-.5))
    js=np.arange(0 if fermion else .5,jmax+.1,1.)
    nodes,weights=np.polynomial.legendre.leggauss(order)
    dfunction=wigner_d if fermion else wigner_half
    tables=np.array([[[[dfunction(int(J) if fermion else J,mi,mf,np.arccos(z)) for mi in mu] for mf in mu] for J in js] for z in nodes])
    return js,nodes,weights,tables,mu,dfunction


def _project(matrix,family,m,mb,w,jmax,order):
    from .spin_zero import scalar_helicity
    from .spin_one import helicity_matrix as vector_helicity
    from .partial_waves import helicity_matrix
    rotate=scalar_helicity if family=='scalar' else vector_helicity if family=='vector' else helicity_matrix
    point=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=MN_GEV,sqrt_s=w,cos_theta=0.)
    beta=math.sqrt(2*point.momentum/w*2*point.momentum_out/w)
    if beta<=0:raise GateFailure('numerical_unresolved','unresolved_threshold','Open-channel flux not numerically resolved')
    js,nodes,weights,ds,mu,dfunction=angular_tables(family,jmax,order)
    matrices=np.array([rotate(matrix(point.model_copy(update={'cos_theta':float(z)})),np.arccos(z)) for z in nodes])
    if not np.isfinite(matrices).all():raise ArithmeticError('Nonfinite spin-resolved amplitude')
    partial=beta/(32*np.pi)*np.einsum('z,zjfi,zfi->jfi',weights,ds,matrices)
    return partial,beta,(point,rotate,js,mu,dfunction)


def _reconstruction(fine,beta,info,matrix,family):
    point,rotate,js,mu,dfunction=info
    errors=[]
    for z in (-.83,-.21,.37,.91):
        theta=np.arccos(z)
        d=np.array([[[dfunction(int(J) if family in ('fermion','fermion_local') else J,mi,mf,theta) for mi in mu] for mf in mu] for J in js])
        got=16*np.pi/beta*np.einsum('j,jfi,jfi->fi',2*js+1,fine,d)
        exact=rotate(matrix(point.model_copy(update={'cos_theta':z})),theta)
        errors.append(float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact),1e-300)))
    return max(errors)


def _point(card,family,N,energy,policy):
    from .pole_partials import eligible,resolved_point
    if eligible(card,family):return resolved_point(card,family,N,energy,policy)
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;w=max(m,mb)+MN_GEV+energy
    if family in ('scalar','vector'):
        matrix=lambda p:card.matrix(p,N,tree=True)
        inverse=lambda p:card.matrix(p,N,inverse=True,tree=True)
    else:
        from .f_loops import tree_card
        tree=tree_card(card)
        matrix=lambda p:tree.matrix(p,N)
        inverse=matrix
    fermion=family in ('fermion','fermion_local')
    attempts=[]
    for jmax,order in ((4 if fermion else 4.5,32),(8 if fermion else 8.5,64),(16 if fermion else 12.5,128)):
        coarse,_,_=_project(matrix,family,m,mb,w,jmax,order)
        fine,beta,info=_project(matrix,family,m,mb,w,jmax,order*2)
        reverse=None;revrec=None
        if is_transition(card):
            reverse,revbeta,revinfo=_project(inverse,family,mb,m,w,jmax,order*2)
            revrec=_reconstruction(reverse,revbeta,revinfo,inverse,family)
        size=max(float(np.max(abs(fine))),1e-300)
        quad=float(np.max(abs(coarse-fine))/size)
        forward_rec=_reconstruction(fine,beta,info,matrix,family)
        rec=max(forward_rec,revrec or 0.)
        # Reverse projection needs its own integration convergence, not just a
        # successful forward integral followed by an assumed conjugation.
        if reverse is not None:
            revcoarse,_,_=_project(inverse,family,mb,m,w,jmax,order)
            quad=max(quad,float(np.max(abs(reverse-revcoarse))/max(float(np.max(abs(reverse))),1e-300)))
        herm=float(np.max(abs((reverse if reverse is not None else fine)-fine.conj().transpose(0,2,1)))/size)
        attempts.append(dict(Jmax=jmax,quadrature_order=order*2,quadrature=quad,hermiticity=herm,reconstruction=rec,
            forward_reconstruction=forward_rec,reverse_reconstruction=revrec))
        if quad<=policy.quadrature_rtol and rec<=policy.reconstruction_rtol:break
    witness=dict(nucleon=N,kinetic_GeV=energy,sqrt_s_GeV=w,attempts=attempts)
    if quad>policy.quadrature_rtol or rec>policy.reconstruction_rtol:
        raise GateFailure('numerical_unresolved','partial_wave_not_converged','Partial-wave integral or angular reconstruction unresolved',**witness)
    if herm>policy.hermiticity_rtol:
        raise GateFailure('physical_rejection','inverse_channel_relation','Resolved forward/inverse amplitudes violate the required tree channel relation',**witness)
    eigenvalues=[]
    for a,J in enumerate(info[2]):
        block=coupled_matrix(fine[a],reverse[a] if reverse is not None else None)
        # Only remove the already bounded floating-point anti-Hermitian residue.
        eigenvalues.append(float(np.max(abs(np.linalg.eigvalsh((block+block.conj().T)/2)))))
    j=int(np.argmax(eigenvalues))
    return dict(nucleon=N,kinetic_GeV=energy,sqrt_s_GeV=w,J=float(info[2][j]),bound=eigenvalues[j],
        **attempts[-1],channel_dimension=len(fine[0])*(2 if reverse is not None else 1))


def audit(card,family,policy=None):
    policy=policy or UnitarityPolicy()
    if family not in ('scalar','fermion_local','fermion','vector'):
        raise GateFailure('unsupported_physics','unknown_channel_family','No validated projector for requested amplitude family')
    rows=[]
    for energy in policy.nodes:
        for N in ('proton','neutron'):
            try:row=_point(card,family,N,energy,policy)
            except GateFailure:raise
            except NotImplementedError as e:
                raise GateFailure('unsupported_physics','unsupported_amplitude',str(e),nucleon=N,kinetic_GeV=energy) from e
            except (ArithmeticError,np.linalg.LinAlgError) as e:
                raise GateFailure('numerical_unresolved','amplitude_numerics',str(e),nucleon=N,kinetic_GeV=energy) from e
            rows.append(row)
    worst=max(rows,key=lambda r:r['bound'])
    return dict(status='resolved',largest=worst['bound'],worst=worst,points=rows,
        policy=policy.model_dump(mode='json'),policy_hash=digest(policy.model_dump(mode='json')),nodes_GeV=policy.nodes,
        channels=channel_contract(card),full_s_matrix_certificate=False,continuous_energy_certificate=False,
        scope='necessary finite-node tree bound in explicitly declared minimal coupled nucleon sector',
        convention='S=I+2ia; sqrt(beta_in beta_out)/(32pi); Hermitian coupled matrix eigenvalues')


def enforce(wave,amplitude_scale=1.,policy=None):
    policy=policy or UnitarityPolicy.model_validate(wave.get('policy',{}))
    if wave.get('policy_hash') is not None and wave['policy_hash']!=digest(policy.model_dump(mode='json')):
        raise GateFailure('unsupported_physics','unitarity_policy_mismatch','Partial waves were computed under a different energy/channel policy')
    if not math.isfinite(amplitude_scale) or amplitude_scale<0:raise ArithmeticError('Invalid amplitude normalization')
    bound=wave['largest']*amplitude_scale
    if not math.isfinite(bound):raise ArithmeticError('Nonfinite normalized partial-wave bound')
    if bound>policy.limit*(1+policy.comparison_rtol):
        raise GateFailure('physical_rejection','partial_wave_bound','Resolved amplitude exceeds the predeclared tree unitarity bound',
            measured_norm=bound,limit=policy.limit,amplitude_scale=amplitude_scale,witness=wave.get('worst'),
            policy_hash=wave.get('policy_hash'),hint='Change continuous coefficients or submit a new validated F structure; do not shrink the run domain.')
    return dict(status='passed_tested_hard_gate',measured_norm=bound,limit=policy.limit,
        margin=policy.limit-bound,witness=wave.get('worst'),policy_hash=wave.get('policy_hash'),
        channels=wave.get('channels'),continuous_energy_certificate=False,full_s_matrix_certificate=False)
