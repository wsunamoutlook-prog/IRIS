"""Uniform sufficient tree partial-wave bound for the finite regular contacts.

An analytic triangle/norm bound, evaluated in floating point; not a proof of a
unitary S matrix. A large upper bound is inconclusive, never an exclusion.
"""
import numpy as np
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,LABELS
from dm_discovery.physics import MN_GEV

def bound(card,coefficient=None,low=.001,high=.1):
    if card.exchanges:return dict(status='not_applicable_nonlocal_sector')
    m=card.mass_GeV;mb=m+card.delta_keV*1e-6;n=MN_GEV;wmin=max(m,mb)+n+low;wmax=max(m,mb)+n+high
    def momentum(mm):return np.sqrt((wmax-mm-n)*(wmax+mm+n)*(wmax-mm+n)*(wmax+mm-n))/(2*wmax)
    p=max(momentum(m),momentum(mb))*(1+1e-12);EN=np.hypot(n,p)
    beta=min(1.,2*p/wmin)*(1+1e-12);k0=2*wmax-2*n;knorm=k0+2*p
    Dmax=4*wmax*p*p;ref=card.reference_GeV;X=4*p*p/ref**2;Y=(2*EN*k0+4*p*p)/ref**2
    norms=dict(S=m+mb,P=m+mb,V=knorm,A=knorm,DV=Dmax/ref**2,DA=Dmax/ref**2,DT=knorm*Dmax/ref**3)
    C=card.coefficient_GeV_minus2 if coefficient is None else coefficient;rows=[]
    for N in ('proton','neutron'):
        total=0.
        for term in card.terms:
            real=getattr(term,N).polynomial();imag=getattr(term,N+'_imag').polynomial()
            h=sum(abs(complex(real.get((a,b),0),imag.get((a,b),0)))*X**a*Y**b for a,b in set(real)|set(imag))
            total+=h*norms[term.direction]
        matrix_norm=float(C*2*np.sqrt(2)*EN*total*(1+1e-12));upper=float(beta*matrix_norm/(16*np.pi)*(1+1e-12))
        rows.append(dict(nucleon=N,spin_matrix_frobenius_upper=matrix_norm,all_J_partial_wave_norm_upper=upper))
    largest=max(r['all_J_partial_wave_norm_upper'] for r in rows)
    return dict(status='sufficient_tree_bound_passed' if largest<=.5 else 'inconclusive_triangle_bound',
         upper=largest,criterion=.5,kinetic_interval_GeV=[low,high],rows=rows,
         all_J=True,all_angles=True,all_energies_in_interval=True,
         exact_unitarity=False,UV_completion=False,formal_machine_interval_certificate=False)

def self_check():
    from dm_discovery.amplitude_extensions import TransitionPoint
    from dm_discovery.f_grammar import Expression
    rng=np.random.default_rng(20261016);rows=[]
    for m in (500.,1000.,5000.):
        for delta in (0.,350.,-350.):
            for label in LABELS:
                c=ScalarSpace(name='norm_bound',mass_GeV=m,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',
                    max_dimension=9,terms=(ScalarTerm(direction=label),))
                b=bound(c);N=b['rows'][0]['spin_matrix_frobenius_upper']
                for energy in (.001,.023,.1):
                    for cosine in (-1.,-.23,.79,1.):
                        p=TransitionPoint(m_chi=m,m_chi_out=m+delta*1e-6,m_target=MN_GEV,sqrt_s=max(m,m+delta*1e-6)+MN_GEV+energy,cos_theta=cosine)
                        value=float(np.linalg.norm(c.matrix(p)));assert value<=N
                        rows.append(dict(m=m,delta=delta,direction=label,energy=energy,cosine=cosine,ratio=value/N))
    return rows
