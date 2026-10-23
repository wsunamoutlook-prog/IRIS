"""Finite vector coordinates and the existing immutable detector folding."""
import numpy as np
from .spin_one import VectorSpace,VectorTerm,rate
from .scalar_search import ScalarForward
from .f_grammar import Expression

class VectorForward(ScalarForward):
    rate_function=staticmethod(rate)


class Coordinates:
    def __init__(self,branch):
        if branch not in ('elastic','endothermic','exothermic'):raise ValueError('Unknown branch')
        self.branch=branch;self.offset=1 if branch=='elastic' else 2
        self.labels=[(a,b) for a in 'IRQ' for b in 'SPVA']+[('JA','S'),('JV','S'),('TA','S'),('TV','S')];self.slices=[];i=self.offset
        for a,b in self.labels:
            d=2 if a in ('I','JA','JV','TA','TV') else 1
            count=2*d*(1 if branch=='elastic' else 2);self.slices.append(slice(i,i+count));i+=count
        self.bounds=[(np.log10(500.),np.log10(5000.))]
        if branch!='elastic':self.bounds.append((0,400) if branch=='endothermic' else (-400,0))
        self.bounds += [(-1,1)]*(i-self.offset)
    def make(self,x):
        if len(x)!=len(self.bounds) or not np.isfinite(x).all() or any(not lo<=v<=hi for v,(lo,hi) in zip(x,self.bounds)):
            raise ValueError('Outside declared vector search coordinates')
        C=lambda x:Expression(op='constant',value=float(x))
        def expr(v):return C(v[0]) if len(v)==1 else Expression(op='add',args=(C(v[0]),Expression(op='multiply',args=(C(v[1]),Expression(op='x')))))
        terms=[]
        for (a,b),sl in zip(self.labels,self.slices):
            prior=1 if a=='JA' else 1000 if a=='JV' else 10 if a=='TA' else 100 if a=='TV' else dict(S=1,P=10,V=1,A=1000)[b]
            v=np.asarray(x[sl])*prior;d=2 if a in ('I','JA','JV','TA','TV') else 1
            if not np.any(v):continue
            kw=dict(proton=expr(v[:d]),neutron=expr(v[d:2*d]))
            if self.offset==2:kw.update(proton_imag=expr(v[2*d:3*d]),neutron_imag=expr(v[3*d:4*d]))
            terms.append(VectorTerm(tensor=a,direction=b,**kw))
        return VectorSpace(name='vector_'+self.branch,mass_GeV=float(10**x[0]),delta_keV=0 if self.offset==1 else float(x[1]),
            species='complex_elastic' if self.offset==1 else 'complex_transition',terms=tuple(terms))
    def seed(self,label_index=0,m=1000,delta=None,pn=(1,1)):
        x=np.zeros(len(self.bounds));x[0]=np.log10(m)
        if self.offset==2:x[1]=(350 if self.branch=='endothermic' else -100) if delta is None else delta
        a,b=self.labels[label_index];d=2 if a in ('I','JA','JV','TA','TV') else 1;sl=self.slices[label_index]
        x[sl.start]=pn[0];x[sl.start+d]=pn[1]
        return x
