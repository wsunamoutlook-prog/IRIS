"""Verify the elastic Dirac AA six-coordinate identity in Proposal.tex.

The polynomial identities are reduced modulo the two on-shell energy
relations. This checks all 16 spin-matrix entries on the generic
center-of-mass patch; exceptional limits use the regular AA current.
Run: python verify_aa_symbolic.py
"""

import sympy as S
M,n,E,e,P,Q=S.symbols('M n E e P Q', nonzero=True, real=True)
I=S.I; I2=S.eye(2);sx=S.Matrix([[0,1],[1,0]]);sy=S.Matrix([[0,-I],[I,0]]);sz=S.diag(1,-1);sig=[sx,sy,sz]
def line(A,pin,pout):
  Pin=sum((sig[i]*pin[i] for i in range(3)),S.zeros(2));Pout=sum((sig[i]*pout[i] for i in range(3)),S.zeros(2))
  scalar=A*I2-Pout*Pin/A; pseudo=I*(Pin-Pout)
  v0=A*I2+Pout*Pin/A
  vi=[sig[i]*Pin+Pout*sig[i] for i in range(3)]
  a0=Pin+Pout
  ai=[A*sig[i]+Pout*sig[i]*Pin/A for i in range(3)]
  return scalar,pseudo,[v0]+vi,[a0]+ai
Xs,Xp,Vx,Ax=line(E+M,[P,0,Q],[P,0,-Q]);Ns,Np,Vn,An=line(e+n,[-P,0,-Q],[-P,0,Q])
Xv=(e*Vx[0]+P*Vx[1])/n;Xa=(e*Ax[0]+P*Ax[1])/n
Nv=(E*Vn[0]-P*Vn[1])/M;Na=(E*An[0]-P*An[1])/M
A={1:S.kronecker_product(Xs,Ns),3:S.kronecker_product(Xs,Nv),6:S.kronecker_product(Xp,Np),9:S.kronecker_product(Xv,Ns),11:S.kronecker_product(Xv,Nv),16:S.kronecker_product(Xa,Na)}
s=(E+e)**2; Z=E*e+P**2;F={1:M*n*Z**2/(s*P**2*Q**2),3:-M**2*Z*(n**2+Q**2)/(s*P**2*Q**2),9:-n**2*(M**2+Q**2)*Z/(s*P**2*Q**2),11:M*n*(M**2+Q**2)*(n**2+Q**2)/(s*P**2*Q**2),6:-M*n/Q**2,16:M*n*Z/(s*P**2)}
recon=sum((F[i]*A[i] for i in F),S.zeros(4));target=S.kronecker_product(Ax[0],An[0])-sum((S.kronecker_product(Ax[i],An[i]) for i in range(1,4)),S.zeros(4))
num_constraints=[E**2-M**2-P**2-Q**2,e**2-n**2-P**2-Q**2]
gb=S.groebner(num_constraints,E,e,M,n,P,Q,order='lex')
for i in range(4):
  for j in range(4):
    f=S.together(recon[i,j]-target[i,j]);num,den=S.fraction(f);num=S.cancel(num)
    if num!=0:
      _,rem=gb.reduce(S.Poly(num/S.I if num.has(S.I) else num,E,e,M,n,P,Q).as_expr())
      if rem!=0:
        print('FAIL',i,j,'num factors=',S.factor(num),'rem=',S.factor(rem));raise SystemExit(1)
print('PASS: all 16 spin components reduce to zero modulo the two on-shell constraints')
AyX=2*(M+Q**2/(E+M))*sy+2*I*P*Q/(E+M)*I2
AyN=2*(n+Q**2/(e+n))*sy+2*I*P*Q/(e+n)*I2
for B,W in [('dark',Ax[2]-AyX),('nucleon',An[2]-AyN)]:
  for a in W:
    f=S.together(a);num=S.fraction(f)[0]
    _,rem=gb.reduce(S.Poly(num/S.I if num.has(S.I) else num,E,e,M,n,P,Q).as_expr())
    assert rem==0,(B,S.factor(rem))
print('PASS: explicit y currents exact')
