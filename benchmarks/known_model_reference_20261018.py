"""Independent reference algebra; no production spinor, gamma or polarization calls.
Weyl spinors + spectral square roots, analytic polarization spin trace;
120-digit pseudoscalar-pole/contact identity is independent of derivative sewing.
"""
import numpy as np
I=np.eye(2,dtype=complex);Z=np.zeros((2,2),complex)
P=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]],complex),np.diag([1.,-1.])]
G=[np.block([[Z,I],[I,Z]])]+[np.block([[Z,s],[-s,Z]]) for s in P]
G5=np.diag([-1.,-1.,1.,1.]); ETA=np.array([1.,-1.,-1.,-1.])
def root(a):
 d,u=np.linalg.eigh(a)
 if min(d)<=0:raise ArithmeticError('Reference root outside positive energy domain')
 return (u*np.sqrt(d))@u.conj().T
def spinor(p):
 sig=sum(p[i+1]*P[i] for i in range(3))
 return np.vstack([root(p[0]*I-sig),root(p[0]*I+sig)])
def bilinear(po,pi,g):return spinor(po).conj().T@G[0]@g@spinor(pi)
def polarization(p):
 # Boost a rest-frame spatial triad using rapidity, independently of the
 # production component formula; all three physical longitudinal/transverse modes.
 spatial=p[1:];r=np.linalg.norm(spatial)
 if r==0:return np.vstack([np.zeros(3),np.eye(3)])
 m=np.sqrt((p[0]-r)*(p[0]+r));axis=spatial/r;rapidity=np.arcsinh(r/m)
 L=np.eye(4);L[0,0]=np.cosh(rapidity);L[0,1:]=L[1:,0]=np.sinh(rapidity)*axis
 L[1:,1:]+=(np.cosh(rapidity)-1)*np.outer(axis,axis)
 return L[:,1:]
def vector(point,exchange,N):
 p=point.vectors();q=p[0]-p[2];a,b=exchange.chi;c,d=getattr(exchange,N)
 jc=[bilinear(p[2],p[0],a*g+b*g@G5) for g in G]
 jn=[bilinear(p[3],p[1],c*g+d*g@G5) for g in G]
 r=sum(ETA[i]*np.kron(jc[i],jn[i]) for i in range(4))
 r-=np.kron(sum(ETA[i]*q[i]*jc[i] for i in range(4)),sum(ETA[i]*q[i]*jn[i] for i in range(4)))/exchange.mass_GeV**2
 return r/(exchange.mass_GeV**2-point.t)

def axion_ps_reference(point,c,digits=120,*,diagnostics=False):
 import mpmath
 ctx=mpmath.mp.clone();ctx.dps=digits;mp=ctx.mpf
 m,a,p,z,c=map(lambda x:mp(str(x)),(point.m_target,point.m_chi,point.momentum,point.cos_theta,c))
 ident=ctx.eye(2);zero=ctx.zeros(2);ID=ctx.eye(4)
 pauli=[ctx.matrix([[0,1],[1,0]]),ctx.matrix([[0,-1j],[1j,0]]),ctx.diag([1,-1])]
 gam=[]
 for block in [ident]+pauli:
  g=ctx.zeros(4)
  for i in range(2):
   for j in range(2):g[i,j+2]=block[i,j];g[i+2,j]=block[i,j] if len(gam)==0 else -block[i,j]
  gam.append(g)
 g5=ctx.diag([-1,-1,1,1])
 def slash(v):return v[0]*gam[0]-sum((v[i]*gam[i] for i in range(1,4)),ctx.zeros(4))
 def u(v):
  sig=sum((v[i+1]*pauli[i] for i in range(3)),zero);den=ctx.sqrt(2*(v[0]+m));ans=ctx.zeros(4,2)
  lower=((v[0]+m)*ident+sig)/den;upper=((v[0]+m)*ident-sig)/den
  for i in range(2):
   for j in range(2):ans[i,j]=upper[i,j];ans[i+2,j]=lower[i,j]
  return ans
 ea,en=ctx.sqrt(a*a+p*p),ctx.sqrt(m*m+p*p);x=p*ctx.sqrt(1-z*z)
 ki,ni=ctx.matrix([ea,0,0,p]),ctx.matrix([en,0,0,-p])
 ko,no=ctx.matrix([ea,x,0,z*p]),ctx.matrix([en,-x,0,-z*p])
 ds=a*a+2*(ea*en+p*p);du=a*a-2*(ea*en+p*p*z);g=2*m*c
 # Complete correlated pseudoscalar representation, not derivative vertices.
 pieces=[g*g*g5*(slash(ki+ni)+m*ID)*g5/ds,g*g*g5*(slash(ni-ko)+m*ID)*g5/du,g*g*ID/m]
 op=sum(pieces,ctx.zeros(4))
 value=u(no).H*gam[0]*op*u(ni)
 result=np.array([[complex(value[i,j]) for j in range(2)] for i in range(2)])
 if not diagnostics:return result
 norm=lambda a:ctx.sqrt(sum(abs(v)**2 for v in a))
 diagram_norm=sum(norm(u(no).H*gam[0]*piece*u(ni)) for piece in pieces)
 return result,dict(diagram_norm=float(diagram_norm),total_norm=float(norm(value)),
                    cancellation_condition=float(diagram_norm/norm(value)))
