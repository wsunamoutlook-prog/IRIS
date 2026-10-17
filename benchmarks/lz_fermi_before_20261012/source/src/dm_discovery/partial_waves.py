"""Massive elastic Jacob--Wick projection with explicit finite-domain diagnostics.

S_J=1+2i a_J, a_J=beta/(32pi) int dz d^J_{mu_in,mu_out}(theta) M_hel.
At tree level |eig Herm(a_J)| <= 1/2 is a necessary perturbative test on the
specified elastic block, not a proof about omitted channels or all energies.
"""
from math import factorial, sqrt
import numpy as np
from .amplitude_space import ElasticPoint

HELICITY_DIFFERENCE = (0, 1, -1, 0)  # (++,+-,-+,--)


def wigner_d(j, row, col, theta):
    if j < 0 or int(j) != j or abs(row) > j or abs(col) > j:
        return 0.
    pref = sqrt(factorial(j+col)*factorial(j-col)*factorial(j+row)*factorial(j-row))
    c, s = np.cos(theta/2), np.sin(theta/2)
    total = 0.
    for k in range(max(0, col-row), min(j+col, j-row)+1):
        total += ((-1)**(row-col+k)*pref*c**(2*j+col-row-2*k)*s**(row-col+2*k) /
                  (factorial(j+col-k)*factorial(k)*factorial(row-col+k)*factorial(j-row-k)))
    return total


def _rotation(theta):
    c, s = np.cos(theta/2), np.sin(theta/2)
    return np.array([[c, -s], [s, c]])


def helicity_matrix(canonical, theta):
    initial = np.kron(np.eye(2), _rotation(np.pi))
    final = np.kron(_rotation(theta), _rotation(theta)@_rotation(np.pi))
    return final.T.conj()@canonical@initial


def project(matrix_function, m_chi, m_target, momentum, j_max=5, quadrature=48):
    if not (isinstance(j_max, int) and 0 <= j_max <= 12 and isinstance(quadrature, int) and 8 <= quadrature <= 512):
        raise ValueError("Finite projection budget required: J<=12, 8<=quadrature<=512")
    if momentum <= 0:
        raise ValueError("Partial waves require an open channel with positive CM momentum")
    point = ElasticPoint(m_chi=m_chi, m_target=m_target, momentum=momentum, cos_theta=0)
    beta = 2*momentum/np.sqrt(point.s)
    result = np.zeros((j_max+1, 4, 4), complex)
    x, weights = np.polynomial.legendre.leggauss(quadrature)
    for z, weight in zip(x, weights):
        k = point.model_copy(update={"cos_theta": float(z)})
        theta = np.arccos(z)
        m = helicity_matrix(matrix_function(k), theta)
        if m.shape != (4, 4) or not np.isfinite(m).all():
            raise ArithmeticError("Nonfinite or malformed amplitude in partial-wave projection")
        for j in range(j_max+1):
            for f, muf in enumerate(HELICITY_DIFFERENCE):
                for i, mui in enumerate(HELICITY_DIFFERENCE):
                    result[j, f, i] += beta/(32*np.pi)*weight*wigner_d(j, mui, muf, theta)*m[f, i]
    return result


def reconstruct(partials, theta, beta):
    result = np.zeros((4, 4), complex)
    for j, a in enumerate(partials):
        for f, muf in enumerate(HELICITY_DIFFERENCE):
            for i, mui in enumerate(HELICITY_DIFFERENCE):
                result[f, i] += 16*np.pi/beta*(2*j+1)*a[f, i]*wigner_d(j, mui, muf, theta)
    return result


def tree_elastic_check(matrix_function, m_chi, m_target, momenta, j_max=5, quadrature=32,
                       numerical_tolerance=2e-8, reconstruction_tolerance=2e-7):
    """Doubled quadrature + off-grid angle reconstruction; no pass on nonconvergence.

    Finite angular test angles do not certify a tail bound for arbitrary poles.
    Reports the limited validation domain even when every tested bound passes.
    """
    if not 1 <= len(momenta) <= 16 or quadrature > 256:
        raise ValueError("Energy or quadrature budget exceeded")
    reports = []
    for p in momenta:
        coarse = project(matrix_function, m_chi, m_target, p, j_max, quadrature)
        fine = project(matrix_function, m_chi, m_target, p, j_max, 2*quadrature)
        size = max(float(np.max(abs(fine))), 1e-15)
        integration_error = float(np.max(abs(fine-coarse))/size)
        hermiticity_error = float(np.max(abs(fine-fine.conj().transpose(0, 2, 1)))/size)
        hermitian = (fine+fine.conj().transpose(0, 2, 1))/2
        eigenvalues = np.array([np.linalg.eigvalsh(a) for a in hermitian])
        max_eigenvalue = float(np.max(abs(eigenvalues)))
        errors = []
        for z in (-.83, -.21, .37, .91):
            k = ElasticPoint(m_chi=m_chi, m_target=m_target, momentum=p, cos_theta=z)
            exact = helicity_matrix(matrix_function(k), np.arccos(z))
            got = reconstruct(fine, np.arccos(z), 2*p/np.sqrt(k.s))
            errors.append(float(np.linalg.norm(got-exact)/max(np.linalg.norm(exact), 1e-15)))
        converged = (integration_error < numerical_tolerance and hermiticity_error < numerical_tolerance
                     and max(errors) < reconstruction_tolerance)
        status = "numerical_unresolved" if not converged else (
            "violates_tested_tree_bound" if max_eigenvalue > .5 else "within_tested_tree_bound")
        reports.append(dict(momentum_GeV=p, status=status, max_abs_eigenvalue=max_eigenvalue,
                            quadrature_relative_error=integration_error, hermiticity_relative_error=hermiticity_error,
                            reconstruction_relative_error=max(errors)))
    return dict(status="within_tested_tree_bound" if all(r["status"]=="within_tested_tree_bound" for r in reports)
                else "not_certified", points=reports, j_max=j_max, full_s_matrix_certificate=False,
                domain="tested elastic species/helicity block and discrete energies; omitted channels not tested",
                convention="S_J=1+2i*a_J; beta/(32pi) Jacob-Wick projection")
