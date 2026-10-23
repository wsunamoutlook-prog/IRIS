"""Hermitian coordinates for the existing generic 36-column vector chart.

This is an invertible constant change of spin coordinates, not a new nuclear
response. No inverse Gram matrix is used to evaluate a proposed amplitude.
The raw dyads have reverse parities eta=(+,-,-). Off-diagonal pairs are
combined into two Hermitian directions. Existing raw chart IDs remain intact.
"""
import numpy as np

VERSION = 'vector-hermitian-dyads-1'
ETA = (1, -1, -1)


def conversion():
    R = np.zeros((36, 36), complex)
    for a in range(36):
        d, n = divmod(a, 4); i, j = divmod(d, 3)
        if i == j:
            R[a, a] = 1
        elif i < j:
            R[a, a] = 1/np.sqrt(2)
            R[4*(3*j+i)+n, a] = ETA[i]*ETA[j]/np.sqrt(2)
        else:
            # The lower-triangle slot is the anti-symmetric partner of j,i.
            R[4*(3*j+i)+n, a] = 1/(1j*np.sqrt(2))
            R[a, a] = -ETA[i]*ETA[j]/(1j*np.sqrt(2))
    return R


CONVERSION = conversion()


def matrix(point, reference, direction):
    from .spin_one import chart
    if not 0 <= direction < 36:
        raise ValueError('Unknown vector chart direction')
    return (chart(point, reference) @ CONVERSION[:, direction]).reshape(6, 6)


def dimension(direction):
    d, n = divmod(direction, 4); i, j = divmod(d, 3)
    return 5 + (1, 1, 3)[i] + (1, 1, 3)[j] + int(n >= 2)
