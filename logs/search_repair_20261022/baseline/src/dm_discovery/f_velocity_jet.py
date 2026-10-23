"""Finite free-nucleon NR jets for invariant-energy and higher-velocity F.

These are not nuclear response functions. Intrinsic velocity derivatives must
be embedded as operators, never replaced by the halo speed of a free nucleus.
u=q^2/mN^2, w=v_inel_perp^2; delta counts as two powers of velocity.
"""
from math import comb
import numpy as np
from .physics import MN_GEV
from .f_matching import block_match,nr_matrices,point_qv
from .f_transitions import transition_qv


def multiply(a,b):
    out={}
    for (i,j),c in a.items():
        for (k,l),d in b.items():out[i+k,j+l]=out.get((i+k,j+l),0)+c*d
    return {k:v for k,v in out.items() if v!=0}


def power(a,n):
    out={(0,0):1.}
    for _ in range(n):out=multiply(out,a)
    return out


def invariant_polynomial(expr,m,reference,delta=0.):
    """Leading invariant relation about the symmetric transition threshold.

    y = mn/ref^2*w + (m+n)^2*n/(4m ref^2)*u
        + m*delta^2/(n*ref^2)/u, up to the next NR order.
    The inverse u comes from on-shell transition coordinates, not a mediator.
    """
    n=MN_GEV;x={(1,0):n*n/reference**2}
    y={(0,1):m*n/reference**2,(1,0):(m+n)**2*n/(4*m*reference**2)}
    if delta:y[-1,0]=m*delta*delta/(n*reference**2)
    out={}
    for (i,j),c in expr.polynomial().items():
        for key,v in multiply(power(x,i),power(y,j)).items():out[key]=out.get(key,0)+c*v
    return {k:v for k,v in out.items() if v!=0}


def shifted_terms(op,delta):
    """Operator-level substitution v_el=v_inel+delta*q/q^2, all 16 spin directions."""
    a=delta/MN_GEV
    terms=[(op,0,1.)]
    if op==7:terms.append((10,-1,-1j*a))
    if op==8:terms.append((11,-1,-1j*a))
    if op==12:terms.append((9,-1,-1j*a))
    if op in (13,14):terms.append((6,-1,1j*a))
    if op==101:terms.extend([(13,-1,-1j*a),(14,-1,-1j*a),(6,-2,a*a)])
    if op==102:terms.extend([(15,-1,2j*a),(12,0,1j*a)])
    return [(o,i,c) for o,i,c in terms if c!=0]


def free_jet(card):
    if card.exchanges:raise NotImplementedError('Free polynomial jet requires contact blocks; registered poles retain their exact functions separately')
    if card.species!='Dirac':raise NotImplementedError('This free velocity jet has no Majorana crossing quotient')
    d=card.delta_keV*1e-6;m=card.mass_GeV;terms={};reports=[]
    for block in card.blocks:
        match=block_match(block,m,card.reference_GeV);reports.append(match)
        for label in ('proton','neutron'):
            f=invariant_polynomial(getattr(block,label),m,card.reference_GeV,d)
            for entry in match['terms']:
                # Scalar v_el^2 dressing also shifts, since q.v_inel=0.
                shifted_velocity={(0,1):1.}
                if d:shifted_velocity[-1,0]=(d/MN_GEV)**2
                dressing=multiply(f,power(shifted_velocity,entry['v2_power']))
                for op,shift,c in shifted_terms(entry['operator'],d):
                    for (i,j),fij in dressing.items():
                        key=(label,op,i+entry['q2_power']+shift,j)
                        terms[key]=terms.get(key,0)+entry['coefficient']*c*fij*card.coefficient_GeV_minus2
    terms={k:v for k,v in terms.items() if v!=0}
    # Highest intrinsic derivative order, before ground-state selection rules.
    velocity_order={1:0,3:1,4:0,5:1,6:0,7:1,8:1,9:0,10:0,11:0,12:1,13:1,14:1,15:1,101:2,102:2}
    required=sorted({velocity_order[op]+2*j for (n,op,i,j) in terms})
    missing=[]
    if any(j for (n,op,i,j) in terms):missing.append('scalar intrinsic kinetic-density and higher derivative multipoles from velocity-squared coefficient dressing')
    if any(op==101 for (n,op,i,j) in terms):missing.append('spin-weighted symmetric two-velocity nuclear tensor for U_vv')
    if any(op==102 for (n,op,i,j) in terms):missing.append('spin-weighted two-velocity cross tensor for U_vcross')
    if any(op in (3,12,15) for (n,op,i,j) in terms):missing.append('natural-Xe Phi-double-prime/current response for O3/O12/O15 in the current hybrid bank')
    return dict(terms=terms,block_reports=reports,intrinsic_derivative_orders=required,missing_nuclear_operators=missing,
                nuclear_scoring_eligible=not missing,scope='free-nucleon leading jet per regular block and F monomial; no all-orders or nuclear certificate')


def jet_matrix(jet,q,v,nucleon):
    u=(q/MN_GEV)**2;w=v*v;basis=nr_matrices([0,0,q],[v,0,0]);out=np.zeros((4,4),complex)
    for (n,op,i,j),c in jet['terms'].items():
        if n==nucleon:out+=c*u**i*w**j*basis[op]
    return out


def jet_audit(card):
    jet=free_jet(card);rows=[]
    for q,v in ((.003,.001),(.015,.002),(.08,.002),(.2,.001),(.4,.002)):
        k=transition_qv(card.mass_GeV,q,v,card.delta_keV*1e-6) if card.delta_keV else point_qv(card.mass_GeV,q,v)
        for n in ('proton','neutron'):
            exact=card.matrix(k,n)/(4*card.mass_GeV*MN_GEV);nr=jet_matrix(jet,q,v,n)
            rows.append(dict(q_GeV=q,v=v,nucleon=n,error=float(np.linalg.norm(exact-nr)/max(np.linalg.norm(exact),1e-30))))
    return dict(status='passed_free_spin_domain' if max(x['error'] for x in rows)<=.10 else 'unresolved_free_spin_remainder',
                points=rows,maximum_relative_error=max(x['error'] for x in rows),relative_tolerance=.10,
                terms=[dict(nucleon=n,operator=op,q2_power=i,v2_power=j,real=float(np.real(c)),imag=float(np.imag(c))) for (n,op,i,j),c in jet['terms'].items()],
                intrinsic_derivative_orders=jet['intrinsic_derivative_orders'],missing_nuclear_operators=jet['missing_nuclear_operators'],
                nuclear_scoring_eligible=jet['nuclear_scoring_eligible'] and max(x['error'] for x in rows)<=.10,scope=jet['scope'])
