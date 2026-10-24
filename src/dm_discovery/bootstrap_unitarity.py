"""Explicit coupled tree partial waves and required two-body absorptive pieces.

These necessary finite-domain tests do not supply the real/dispersive loop,
crossed cuts or a complete S matrix. No K-matrix unitarization is used.
"""
from types import SimpleNamespace
import numpy as np
from .partial_waves import helicity_matrix, wigner_d, HELICITY_DIFFERENCE, reconstruct
from .unitarity_gate import GateFailure


def open_states(model, w):
    if not np.isfinite(w) or w <= 0:
        raise ValueError('Finite positive CM energy required')
    states = tuple(i for i,m in enumerate(model.masses_GeV) if w > m+model.target_mass_GeV)
    if not states:
        raise ValueError('No strictly open external two-body channel')
    return states


def phase_beta(model, w, state):
    return 2*model.point(w, 0., state, state).momentum/w


def coupled_partials(model, w, nucleon='proton', jmax=8, order=32):
    if type(jmax) is not int or not 0 <= jmax <= 16 or type(order) is not int or not 8 <= order <= 256:
        raise ValueError('Require 0<=Jmax<=16 and 8<=quadrature<=256')
    states = open_states(model, w)
    a = np.zeros((jmax+1, 4*len(states), 4*len(states)), complex)
    nodes, weights = np.polynomial.legendre.leggauss(order)
    for z,weight in zip(nodes,weights):
        theta = np.arccos(z)
        ds = np.array([[[wigner_d(j, mi, mf, theta) for mi in HELICITY_DIFFERENCE]
                       for mf in HELICITY_DIFFERENCE] for j in range(jmax+1)])
        for fi,f in enumerate(states):
            for ii,i in enumerate(states):
                p = model.point(w,float(z),i,f)
                m = helicity_matrix(model.matrix(p,nucleon,i,f,tree=True),theta)
                beta = np.sqrt(phase_beta(model,w,i)*phase_beta(model,w,f))
                a[:,4*fi:4*fi+4,4*ii:4*ii+4] += beta/(32*np.pi)*weight*ds*m
    if not np.isfinite(a).all():
        raise ArithmeticError('Nonfinite coupled partial wave')
    return a, states


def required_absorptive(partials):
    """Hermitian Im a^(1)=(a^(1)-a^(1)dagger)/(2i)=a0dagger a0.

    Returns the REQUIRED absorptive part, not a complete one-loop amplitude.
    In particular setting a1=i*result at arbitrary energies is not a dispersive
    or crossing-consistent completion.
    """
    a = np.asarray(partials, complex)
    if a.ndim != 3 or a.shape[1] != a.shape[2] or not np.isfinite(a).all():
        raise ArithmeticError('Finite square partial-wave blocks required')
    return a.conj().transpose(0,2,1)@a


def check_absorptive(partials, supplied, rtol=2e-7):
    expected = required_absorptive(partials)
    supplied = np.asarray(supplied,complex)
    if supplied.shape != expected.shape or not np.isfinite(supplied).all():
        raise GateFailure('numerical_unresolved','nonfinite_absorptive','Malformed or nonfinite absorptive input')
    scale = max(float(np.linalg.norm(expected)),1e-300)
    error = float(np.linalg.norm(supplied-expected)/scale)
    if error > rtol:
        raise GateFailure('physical_rejection','perturbative_cut_mismatch',
                          'Supplied absorptive part violates the declared complete two-body cut',relative_error=error)
    return dict(status='passed_declared_two_body_cut',relative_error=error,full_loop=False)


def tree_audit(model, energies_GeV, nucleon='proton', jmax=8, order=32):
    """Energies are absolute sqrt(s), not kinetic energies; no silent domain shrink."""
    if not 1 <= len(energies_GeV) <= 20 or order > 128:
        raise ValueError('A bounded domain and doubled quadrature <=256 are required')
    rows=[]
    for w in energies_GeV:
        coarse,states=coupled_partials(model,w,nucleon,jmax,order)
        fine,_=coupled_partials(model,w,nucleon,jmax,2*order)
        scale=max(float(np.linalg.norm(fine)),1e-300)
        quad=float(np.linalg.norm(coarse-fine)/scale)
        herm=float(np.linalg.norm(fine-fine.conj().transpose(0,2,1))/scale)
        reconstruction=0.
        for fi,f in enumerate(states):
            for ii,i in enumerate(states):
                block=fine[:,4*fi:4*fi+4,4*ii:4*ii+4]
                beta=np.sqrt(phase_beta(model,w,i)*phase_beta(model,w,f))
                for z in (-.83,-.21,.37,.91):
                    p=model.point(w,z,i,f)
                    exact=helicity_matrix(model.matrix(p,nucleon,i,f,tree=True),np.arccos(z))
                    got=reconstruct(block,np.arccos(z),beta)
                    reconstruction=max(reconstruction,float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact),1e-300)))
        witness=dict(sqrt_s_GeV=w,open_states=list(states),quadrature_error=quad,
                     inverse_channel_error=herm,reconstruction_error=reconstruction,Jmax=jmax,order=2*order)
        if quad>2e-8 or reconstruction>2e-7:
            raise GateFailure('numerical_unresolved','bootstrap_projection_unresolved',
                              'Partial-wave quadrature or finite-J reconstruction unresolved',**witness)
        if herm>2e-8:
            raise GateFailure('physical_rejection','bootstrap_inverse_channel',
                              'Resolved tree partial waves violate Hermiticity',**witness)
        bound=float(np.max(abs(np.linalg.eigvalsh((fine+fine.conj().transpose(0,2,1))/2))))
        if bound>.5*(1+1e-10):
            raise GateFailure('physical_rejection','bootstrap_tree_bound',
                              'Coupled tree eigenvalue exceeds 1/2',measured_norm=bound,**witness)
        rows.append(dict(**witness,largest_eigenvalue=bound,
            required_absorptive_norm=float(np.linalg.norm(required_absorptive(fine)))))
    return dict(status='passed_tested_tree_gate',points=rows,full_s_matrix_certificate=False,
                continuous_energy_certificate=False,full_loop=False,
                convention='S=I+2ia; a_fi=sqrt(beta_f beta_i)/(32pi) integral dz d M_fi')


def forward_phase_space_cut(model,w,nucleon='proton',order=24,azimuths=12):
    """Im M_ii at forward angle from 1/2 sum_k int dPhi_k M_ki^dagger M_ki.

    dPhi_2=beta_k dOmega/(32 pi^2), distinguishable chi_k,N. Return one
    spin-resolved 4x4 block per external species. This angular quadrature is
    independent of Wigner-d projection. Inter-species forward off-diagonal
    blocks and general nonforward cuts are not returned.
    """
    if type(order) is not int or not 8<=order<=128 or type(azimuths) is not int or not 4<=azimuths<=128:
        raise ValueError('Bounded angular quadrature required')
    states=open_states(model,w)
    nodes,weights=np.polynomial.legendre.leggauss(order)
    result={i:np.zeros((4,4),complex) for i in states}
    for k in states:
        prefactor=phase_beta(model,w,k)/(64*np.pi**2)
        for z,weight in zip(nodes,weights):
            for phi in 2*np.pi*np.arange(azimuths)/azimuths:
                for i in states:
                    p=model.point(w,float(z),i,k)
                    vectors=p.vectors()
                    rotation=np.array([[np.cos(phi),-np.sin(phi),0],
                                       [np.sin(phi),np.cos(phi),0],[0,0,1]])
                    vectors[:,1:]=vectors[:,1:]@rotation.T
                    frame=SimpleNamespace(m_chi=p.m_chi,m_chi_out=p.m_chi_out,m_target=p.m_target,
                                          s=p.s,t=p.t,vectors=lambda v=vectors:v)
                    m=model.matrix(frame,nucleon,i,k,tree=True)
                    result[i]+=prefactor*weight*(2*np.pi/azimuths)*(m.conj().T@m)
    return result


def forward_cut_from_partials(model,w,partials,states):
    absorptive=required_absorptive(partials)
    # At theta=0 only equal helicity differences contribute (d^J_mu,nu(0)).
    mask=np.equal.outer(HELICITY_DIFFERENCE,HELICITY_DIFFERENCE)
    initial=np.kron(np.eye(2),np.array([[0.,-1.],[1.,0.]]))
    result={}
    for ii,i in enumerate(states):
        block=absorptive[:,4*ii:4*ii+4,4*ii:4*ii+4]
        hel=16*np.pi/phase_beta(model,w,i)*np.einsum('j,jfi->fi',2*np.arange(len(block))+1,block)*mask
        result[i]=initial@hel@initial.conj().T
    return result
