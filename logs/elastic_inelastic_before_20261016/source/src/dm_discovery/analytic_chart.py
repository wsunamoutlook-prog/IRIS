"""Analytic elastic chart inverse, using Pauli components in a symmetric CM frame.

This changes coordinates only: admissibility still comes from a certified
contact grammar or declared pole/cut construction. It cannot make an arbitrary
spin matrix local, crossing symmetric, or unitary. Singular charts return no F.
"""
import numpy as np
from .amplitude_space import ElasticPoint, SIGMA, chart


def analytic_f(matrix, point, condition_limit=1e8):
    if not isinstance(point, ElasticPoint):
        raise ValueError('The analytic inverse is certified only for elastic kinematics')
    matrix = np.asarray(matrix, complex)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ArithmeticError('A finite complete spin matrix is required')
    m, n, p, c = point.m_chi, point.m_target, point.momentum, point.cos_theta
    x, z = p*np.sqrt((1+c)/2), p*np.sqrt((1-c)/2)
    if x*z == 0:
        return dict(status='coordinate_singular', F=None, condition=None, relative_error=None)
    E, e = np.hypot(m, p), np.hypot(n, p)

    def pauli_columns(m, n, E, e, sign):
        b = np.zeros((4, 4), complex)
        b[0, 0] = 2*m+2*z*z/(E+m)
        b[2, 0] = 2j*x*z/(E+m)
        b[3, 1] = sign*2j*z
        b[0, 2] = 2/n*(e*E-e*z*z/(E+m)+x*x)
        b[2, 2] = -2j*x*z*(E+e+m)/(n*(E+m))
        b[1, 3] = sign*2*x*(E+e)/n
        norms = np.linalg.norm(b, axis=0)
        cond = float(np.linalg.cond(b/norms))
        # The SV determinant is known analytically; no subtracting near equal products.
        det = -4j*x*z*(E+e)/n
        inverse = np.zeros_like(b)
        inverse[0, 0], inverse[0, 2] = b[2, 2]/det, -b[0, 2]/det
        inverse[2, 0], inverse[2, 2] = -b[2, 0]/det, b[0, 0]/det
        inverse[1, 3], inverse[3, 1] = 1/b[3, 1], 1/b[1, 3]
        return inverse, cond

    bx, cx = pauli_columns(m, n, E, e, 1)
    bn, cn = pauli_columns(n, m, e, E, -1)
    condition = cx*cn  # Kronecker product condition, normalized columns.
    if not np.isfinite(condition) or condition > condition_limit:
        return dict(status='coordinate_ill_conditioned', F=None,
                    condition=condition if np.isfinite(condition) else None, relative_error=None)
    # Rotate p1=(0,0,p), p3=(p sin(theta),0,p cos(theta)) to (x,0,+/-z).
    angle = np.pi/2-np.arccos(c)/2
    co, si = np.cos(angle/2), np.sin(angle/2)
    u = np.array([[co, -si], [si, co]])
    rotation = np.kron(u, u)
    symmetric = rotation@matrix@rotation.T
    pauli = [np.eye(2), *SIGMA]
    k = np.array([[np.trace(np.kron(a, b)@symmetric)/4 for b in pauli] for a in pauli])
    f = (bx@k@bn.T).ravel()
    error = float(np.linalg.norm(chart(point)@f-matrix.ravel())/max(np.linalg.norm(matrix), 1e-300))
    if error > 1e-8:
        raise ArithmeticError('Analytic F reconstruction failed; use the regular amplitude')
    return dict(status='ok', F=f, condition=condition, relative_error=error)
