"""Reproduce the proposal's low-speed generic-basis condition number.

Run with a Python environment containing mpmath. This uses the Dirac
representation, canonical spin basis, 80-digit precision, and individually
normalized basis columns. The product-basis condition number equals the
product of the two 4x4 single-line condition numbers by the Kronecker
identity.
"""

import mpmath as mp
mp.mp.dps = 80
I=mp.j
Z=mp.zeros(2)
I2=mp.eye(2)
sx=mp.matrix([[0,1],[1,0]])
sy=mp.matrix([[0,-I],[I,0]])
sz=mp.matrix([[1,0],[0,-1]])
sigma=[sx,sy,sz]
def block(A,B,C,D):
    out=mp.zeros(4)
    for i in range(2):
      for j in range(2):
        out[i,j]=A[i,j];out[i,j+2]=B[i,j]
        out[i+2,j]=C[i,j];out[i+2,j+2]=D[i,j]
    return out
g0=block(I2,Z,Z,-I2)
gv=[block(Z,s,-s,Z) for s in sigma]
g5=I*g0*gv[0]*gv[1]*gv[2]
def slash(v):
    return g0*v[0]-sum((gv[i]*v[i+1] for i in range(3)),mp.zeros(4))
def spinor(m,p,s):
    E=mp.sqrt(m*m+sum(x*x for x in p));ch=mp.matrix([[1],[0]]) if s==0 else mp.matrix([[0],[1]])
    sp=sum((sigma[i]*p[i] for i in range(3)),mp.zeros(2))
    fac=mp.sqrt(E+m)
    low=sp*ch/(E+m)
    return fac*mp.matrix([[ch[0]],[ch[1]],[low[0]],[low[1]]])
def bar(u):
    return u.conjugate().transpose()*g0
def mat_bilinear(m,pin,pout,op):
    ret=mp.zeros(2)
    for so in range(2):
      for si in range(2):
        ret[so,si]=(bar(spinor(m,pout,so))*op*spinor(m,pin,si))[0]
    return ret
def make_B(m,pin,pout,other_sum,other_mass):
    ops=[mp.eye(4),I*g5,slash(other_sum)/other_mass,slash(other_sum)*g5/other_mass]
    out=mp.zeros(4)
    for j,op in enumerate(ops):
      M=mat_bilinear(m,pin,pout,op)
      for a in range(2):
        for b in range(2): out[2*a+b,j]=M[a,b]
    for j in range(4):
      norm=mp.sqrt(sum(abs(out[i,j])**2 for i in range(4)))
      for i in range(4):out[i,j]/=norm
    return out
mc=mp.mpf('500'); mn=mp.mpf('0.939');p=mp.mpf('0.001');theta=mp.mpf('1.1')
p1=[0,0,p];p2=[0,0,-p];p3=[p*mp.sin(theta),0,p*mp.cos(theta)];p4=[-p*mp.sin(theta),0,-p*mp.cos(theta)]
Ec=mp.sqrt(mc*mc+p*p);En=mp.sqrt(mn*mn+p*p)
k=[2*Ec]+[p1[i]+p3[i] for i in range(3)]
ell=[2*En]+[p2[i]+p4[i] for i in range(3)]
BX=make_B(mc,p1,p3,ell,2*mn)
BN=make_B(mn,p2,p4,k,2*mc)
svX=mp.svd(BX,compute_uv=False)
svN=mp.svd(BN,compute_uv=False)
condX=svX[0]/svX[3]
condN=svN[0]/svN[3]
print('condX=',mp.nstr(condX,20))
print('condN=',mp.nstr(condN,20))
print('condB=',mp.nstr(condX*condN,20))
print('condGram=',mp.nstr((condX*condN)**2,20))
