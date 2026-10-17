"""Small exact checks for the Spradlin note; no search or data fitting.

Requires SymPy. Run from the repository root:
    python docs/spradlin_outreach/verify_expert_revision.py
"""
from pathlib import Path
import runpy
import sympy as sp

ROOT = Path(__file__).resolve().parents[2]
ns = runpy.run_path(str(ROOT / 'docs/proposal_v6/verify_aa_symbolic.py'))
M, n, E, e, P, Q = (ns[k] for k in ('M', 'n', 'E', 'e', 'P', 'Q'))
gb = ns['gb']
s_com = (E + e)**2
t_com = -4*Q**2
D_com = 4*s_com*P**2
for label, currents, mass in (
    ('dark', ['Xs', 'Xp', 'Xv', 'Xa'], n),
    ('nucleon', ['Ns', 'Np', 'Nv', 'Na'], M),
):
    mat = sp.Matrix.hstack(*(sp.Matrix(list(ns[name])) for name in currents))
    residual = sp.together(mat.det() + 4*sp.I*t_com*D_com/mass**2)
    num = sp.fraction(residual)[0]
    remainder = gb.reduce(sp.expand(num/sp.I))[1] if num != 0 else 0
    assert remainder == 0, (label, sp.factor(remainder))
    print(f'PASS: elastic {label} chart determinant on shell')

s, t, g, z, lam = sp.symbols('s t g z Lambda', nonzero=True, real=True)
U = s-M**2-n**2
D = s**2+M**4+n**4-2*s*M**2-2*s*n**2-2*M**2*n**2+s*t
F = {
    1: -g*M*n*(2*U+t)**2/(t*D),
    3: g*M**2*(2*U+t)*(4*n**2-t)/(t*D),
    9: g*n**2*(4*M**2-t)*(2*U+t)/(t*D),
    11: -g*M*n*(4*M**2-t)*(4*n**2-t)/(t*D),
    6: 4*g*M*n/t,
    16: g*M*n*(2*U+t)/D,
}
scale = {M:z*M, n:z*n, s:z**2*s, t:z**2*t, g:g/z**2}
for i, f in F.items():
    assert sp.cancel(f.subs(scale, simultaneous=True)-f/z**2) == 0
print('PASS: all six AA coefficient dimensions are -2')

# Directly link the invariant formulas printed in the note to the COM
# expressions checked by verify_aa_symbolic.py, modulo both on-shell laws.
for i, f in F.items():
    residual = sp.together(f.subs({s:s_com, t:t_com, g:1})-ns['F'][i])
    num = sp.fraction(residual)[0]
    assert gb.reduce(sp.expand(num))[1] == 0
print('PASS: printed invariant AA formulas equal the verified COM formulas')

qchart = t*D/lam**6
numerators = {i:sp.cancel(lam**2*qchart*f) for i,f in F.items()}
degrees = {i:sp.Poly(v,s,t).total_degree() for i,v in numerators.items()}
assert max(degrees.values()) == 2
assert sp.Poly(g*lam**2*qchart,s,t).total_degree() == 3
print('PASS: AA numerator degrees with Q=tD/Lambda^6:', degrees)
print('PASS: constant SS needs degree 3 in that common-denominator chart')

# Threshold current identities in the reduced convention Mhat=Mrel/(4Mn).
threshold = {P:0,Q:0,E:M,e:n}
zero = sp.zeros(4)
def kron(a,b): return sp.kronecker_product(a,b)
ss = kron(ns['Xs'],ns['Ns'])
vv = kron(ns['Vx'][0],ns['Vn'][0])-sum((kron(ns['Vx'][i],ns['Vn'][i]) for i in range(1,4)),zero)
aa = ns['target']
spin_dot = sum((kron(v,v) for v in ns['sig']),zero)
for label, current, expected in (
    ('SS',ss,sp.eye(4)), ('VV',vv,sp.eye(4)), ('AA',aa,-spin_dot)
):
    assert (current.subs(threshold)/(4*M*n)-expected).applyfunc(sp.simplify) == zero
    print(f'PASS: {label} threshold normalization')
# q delivered to nucleon is (0,0,2Q) in this frame; O6=(sigma.q)^2/(4n^2).
pp = kron(ns['Xp'],ns['Np'])
o6 = Q**2/n**2*kron(ns['sz'],ns['sz'])
assert (pp/(4*M*n)-n/M*o6).applyfunc(sp.simplify) == zero
print('PASS: PP -> (n/M) O6 with q=p1-p3 and P=i gamma5')

# Elastic fixed-target exact kinematics gives lambda=4 M^2 mT^2 gamma^2 v^2.
mT,v,H,er = sp.symbols('mT v H ER', positive=True)
gamma = 1/sp.sqrt(1-v**2)
slab = M**2+mT**2+2*mT*M*gamma
lam_lab = sp.expand((slab-M**2-mT**2)**2-4*M**2*mT**2)
assert sp.simplify(lam_lab-4*M**2*mT**2*v**2/(1-v**2)) == 0
rate = 2*mT*(4*M*mT)**2*H/(16*sp.pi*lam_lab)
assert sp.simplify(rate-mT*(1-v**2)*H/(2*sp.pi*v**2)) == 0
# Leading coherent scalar total cross section: Emax=2 mu^2 v^2/mT.
mu = M*mT/(M+mT)
scalar_total = sp.integrate(mT*H/(2*sp.pi*v**2),(er,0,2*mu**2*v**2/mT))
assert sp.simplify(scalar_total-mu**2*H/sp.pi) == 0
print('PASS: exact cross-section Jacobian and leading coherent normalization')
print('Scope: identities and normalizations only; no complete contact quotient, nuclear calculation, unitarity scan, or data fit.')
