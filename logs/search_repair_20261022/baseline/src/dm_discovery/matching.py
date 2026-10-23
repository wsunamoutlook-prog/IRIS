"""Six controlled dimension-six nucleon bilinear contact templates.
SS, VV, AA, SP, PS, PP; real C_N in GeV^-2, leading nonzero NR order.
This module alone does no quark/EW matching; sm_portal is a separate fixed model.
"""
import numpy as np
from .schemas import ModelSpec, Term, digest
from .physics import validate_physics, MN_GEV

TEMPLATE_VERSION = "nucleon-bilinear-tree-leading-nonzero-v2"


def matching_coefficients(operator, mass):
    # P = i gamma5; q is delivered TO nucleon. Common nucleon mass MN_GEV.
    return {"SS":("O1",1.), "VV":("O1",1.), "AA":("O4",-4.),
            "SP":("O10",-1.), "PS":("O11",MN_GEV/mass),
            "PP":("O6",MN_GEV/mass)}[operator]


def compile_model(m: ModelSpec):
    validate_physics(m)
    if m.model_level == "NR_EFT":
        return m, {"stage": "NR_baseline", "amplitude": None, "matching": "not_applicable",
                   "nr_hash": m.model_hash, "uv_hash": None}
    terms=[]
    mappings=[]
    for t in m.terms:
        op,factor=matching_coefficients(t.operator,m.mass_GeV)
        terms.append(Term(operator=op,proton=factor*t.proton,neutron=factor*t.neutron))
        mappings.append(dict(input_operator=t.operator,output_operator=op,factor=factor))
    nr=ModelSpec.model_validate({**m.model_dump(),"model_level":"NR_EFT", "terms":[t.model_dump() for t in terms]})
    artifact={"stage":"relativistic_nucleon_EFT", "template_version":TEMPLATE_VERSION,
        "input_hash":m.model_hash,"relativistic_eft_hash":m.model_hash,"uv_hash":None,
        "nr_hash":nr.model_hash,"operator_dimension":6,"mappings":mappings,
        "lorentz":"contracted scalar/pseudoscalar/vector/axial bilinears",
        "gauge":"nucleon U(1)_EM only, matching scale <= 2 GeV",
        "hermiticity":"real coefficients; P=i gamma5, A=gamma^mu gamma5",
        "stability":"assumed DM Z2; conditional local fraction, no cosmological abundance prediction",
        "amplitude":"sum C_N [ubar_chi Gamma_chi u_chi][ubar_N Gamma_N u_N]; Lorentz indices contracted (+---)",
        "matching":{t.operator:{"proton_GeV^-2":t.proton,"neutron_GeV^-2":t.neutron} for t in terms},
        "neglected_orders":"Leading NONZERO NR order per bilinear. Higher v and q orders, loops, two-body currents omitted; no accuracy near leading-amplitude cancellations.",
        "source":"https://arxiv.org/abs/1308.6288; independent complex spin-amplitude tests in test_pipeline.py"}
    artifact["artifact_hash"]=digest(artifact)
    return nr,artifact


def dirac_spinor(p, mass, spin):
    """u†u=2E, ubar u=2m; Dirac representation, hbar=c=1."""
    p = np.asarray(p, float)
    e = np.sqrt(mass**2 + p@p)
    sx = np.array([[0,1],[1,0]],complex)
    sy = np.array([[0,-1j],[1j,0]],complex)
    sz = np.diag([1,-1]).astype(complex)
    chi = np.eye(2, dtype=complex)[:,spin]
    lower = (p[0]*sx+p[1]*sy+p[2]*sz)@chi/(e+mass)
    return np.sqrt(e+mass)*np.concatenate([chi,lower])


def scalar_spin_average(mchi, mn, momentum, angle, coupling):
    """Independent exact Dirac spin sum in elastic CM kinematics."""
    p = np.array([0.,0.,momentum])
    pp = momentum*np.array([np.sin(angle),0.,np.cos(angle)])
    gamma0 = np.diag([1,1,-1,-1])
    total = 0.
    for si in range(2):
        for sf in range(2):
            for ni in range(2):
                for nf in range(2):
                    bchi = dirac_spinor(pp,mchi,sf).conj()@gamma0@dirac_spinor(p,mchi,si)
                    bn = dirac_spinor(-pp,mn,nf).conj()@gamma0@dirac_spinor(-p,mn,ni)
                    total += abs(coupling*bchi*bn)**2/4
    return total


def exact_bilinear_amplitude(operator, mchi, mn, momentum, angle):
    """4x4 outgoing/incoming two-spin amplitude, coefficient C_N=1.
    Independent relativistic reference; no matching table used here.
    """
    sig=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
    zero=np.zeros((2,2));g0=np.diag([1,1,-1,-1])
    gamma=[g0]+[np.block([[zero,x],[-x,zero]]) for x in sig]
    g5=1j*gamma[0]@gamma[1]@gamma[2]@gamma[3]
    p=np.array([0.,0.,momentum]);pp=momentum*np.array([np.sin(angle),0.,np.cos(angle)])
    incoming=[dirac_spinor(p,mchi,s) for s in range(2)]
    outgoing=[dirac_spinor(pp,mchi,s) for s in range(2)]
    ni=[dirac_spinor(-p,mn,s) for s in range(2)];no=[dirac_spinor(-pp,mn,s) for s in range(2)]
    def bilinear(out,mat,ins):
        return np.array([[o.conj()@g0@mat@i for i in ins] for o in out])
    matrices={"S":np.eye(4),"P":1j*g5}
    if operator in ("VV","AA"):
        mats=gamma if operator=="VV" else [g@g5 for g in gamma]
        return sum(sign*np.kron(bilinear(outgoing,g,incoming),bilinear(no,g,ni))
                   for sign,g in zip([1,-1,-1,-1],mats))
    return np.kron(bilinear(outgoing,matrices[operator[0]],incoming),
                   bilinear(no,matrices[operator[1]],ni))
