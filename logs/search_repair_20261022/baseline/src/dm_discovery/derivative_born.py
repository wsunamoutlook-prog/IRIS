"""Registered point-nucleon derivative scalar Born amplitude, elastic only.

Not a complete QCD axion model or a light-DM detector/search extension.
Derivative vertices are sewn directly; equivalently two pseudoscalar poles
PLUS their fixed field-redefinition contact must be used. High precision is
local to this construction and never changes the process-wide mpmath context.
"""
import numpy as np
import mpmath
from pydantic import Field
from .schemas import Strict
from .amplitude_space import ElasticPoint
from .amplitude_numerics import NumericalAmplitudeError, PhysicalPole


def _evaluate(point, coupling, digits):
    ctx = mpmath.mp.clone()
    ctx.dps = digits
    mp = ctx.mpf
    m, a, p, z, c = map(lambda x: mp(str(x)),
        (point.m_target, point.m_chi, point.momentum, point.cos_theta, coupling))
    I = ctx.eye(4)
    pauli = [ctx.matrix([[0,1],[1,0]]), ctx.matrix([[0,-1j],[1j,0]]), ctx.diag([1,-1])]
    gamma = [ctx.diag([1,1,-1,-1])]
    for sig in pauli:
        mat = ctx.zeros(4)
        for i in range(2):
            for j in range(2):
                mat[i,j+2], mat[i+2,j] = sig[i,j], -sig[i,j]
        gamma.append(mat)
    g5 = 1j*gamma[0]*gamma[1]*gamma[2]*gamma[3]
    def slash(v):
        return v[0]*gamma[0]-sum((v[i]*gamma[i] for i in range(1,4)),ctx.zeros(4))
    def u(v):
        res = ctx.zeros(4,2); root = ctx.sqrt(v[0]+m)
        s = sum((v[i+1]*pauli[i] for i in range(3)),ctx.zeros(2))
        for i in range(2):
            for j in range(2):
                res[i,j] = root*(i==j); res[i+2,j] = s[i,j]/root
        return res
    ea, en = ctx.sqrt(a*a+p*p), ctx.sqrt(m*m+p*p)
    x = p*ctx.sqrt((1-z)*(1+z))
    ki, ni = ctx.matrix([ea,0,0,p]), ctx.matrix([en,0,0,-p])
    kf, nf = ctx.matrix([ea,x,0,p*z]), ctx.matrix([en,-x,0,-p*z])
    # Stable on-shell denominators, including ultralight halo momenta.
    ds = a*a+2*(ea*en+p*p)
    du = a*a-2*(ea*en+p*p*z)
    if ds == 0 or du == 0:
        raise PhysicalPole('Registered derivative Born denominator vanishes')
    operator = -c*c*(slash(kf)*g5*(slash(ki+ni)+m*I)*slash(ki)*g5/ds
                    + slash(ki)*g5*(slash(ni-kf)+m*I)*slash(kf)*g5/du)
    return u(nf).H*gamma[0]*operator*u(ni)


class DerivativeScalarBorn(Strict):
    """Vertex c_N slash(k) gamma5; c_N=C_N/(2 f_a), dimension -1."""
    proton_GeV_inv: float
    neutron_GeV_inv: float
    precision: int = Field(default=80,ge=80,le=160,strict=True)

    def matrix_with_audit(self, point, nucleon='proton'):
        if not isinstance(point, ElasticPoint):
            raise NotImplementedError('Derivative Born construction requires elastic CM kinematics')
        if nucleon not in ('proton','neutron'):
            raise ValueError('Unknown nucleon')
        c = getattr(self,nucleon+'_GeV_inv')
        if c == 0:
            return np.zeros((2,2),complex), dict(status='exact_zero_coupling',relative_precision_change=0.)
        low = _evaluate(point,c,self.precision)
        high = _evaluate(point,c,self.precision+30)
        norm = max(abs(v) for v in high)
        if norm == 0:
            raise NumericalAmplitudeError('Uncertified derivative Born zero')
        error = float(max(abs(high[i,j]-low[i,j]) for i in range(2) for j in range(2))/norm)
        if error>1e-20:
            raise NumericalAmplitudeError('Derivative Born precision refinement unresolved')
        out = np.array([[complex(high[i,j]) for j in range(2)] for i in range(2)])
        if not np.isfinite(out).all() or not np.any(out):
            raise NumericalAmplitudeError('Derivative Born cannot be represented in output precision')
        return out, dict(status='precision_verified',digits=(self.precision,self.precision+30),
                         relative_precision_change=error,full_QCD_model=False,nuclear_scoring=False)

    def matrix(self,point,nucleon='proton'):
        return self.matrix_with_audit(point,nucleon)[0]
