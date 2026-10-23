"""Evaluated elastic n--Xe spectra, not a detector neutron-transport model.

ENDF-6 MF=3/MT=2 cross sections and MF=4/MT=2 CM angular distributions.
This deliberately bounded reader supports the representations actually present
in the archived ENDF/B-VIII.0 natural-Xe files. No resonance reconstruction,
silent isotropy, angular clipping, incident-energy extrapolation or flux prior.
"""
from dataclasses import dataclass
from pathlib import Path
import re
import numpy as np
from numpy.polynomial import legendre as leg

VERSION = 'evaluated-xenon-elastic-1.0.0'
MN_MEV = 939.56542052
# Number abundances, same NIST convention used by the existing xenon engine.
ABUNDANCE = {124:.000952,126:.000890,128:.019102,129:.264006,
             130:.040710,131:.212324,132:.269086,134:.104357,136:.088573}


def endf_float(field):
    s=field.strip()
    if not s: return 0.
    return float(re.sub(r'(?<=[0-9.])([+-])(?=\d+$)',r'e\1',s))


class Records:
    def __init__(self, lines): self.lines=lines; self.i=0
    def record(self):
        line=self.lines[self.i]; self.i+=1
        return [endf_float(line[j:j+11]) for j in range(0,66,11)]
    def values(self,n):
        a=[]
        for _ in range((n+5)//6): a+=self.record()
        return np.asarray(a[:n])
    def interpolation(self,n):
        a=self.values(2*n).reshape(-1,2)
        if not np.equal(a,a.astype(int)).all():raise ValueError('Noninteger ENDF interpolation')
        return a.astype(int)


def interpolate(x, grid, values, regions):
    """ENDF interpolation laws; repeated nodes select their right-hand limit."""
    x=np.asarray(x,float)
    if not np.isfinite(x).all() or np.any(x<grid[0]) or np.any(x>grid[-1]):
        raise ValueError('No ENDF energy extrapolation')
    idx=np.searchsorted(grid,x,side='right')-1
    idx=np.minimum(idx,len(grid)-2)
    a,b=grid[idx],grid[idx+1];v,w=values[idx],values[idx+1]
    if np.any(b<=a):raise ValueError('Degenerate interpolation interval')
    codes=regions[np.searchsorted(regions[:,0],idx+2),1]
    out=np.empty_like(x)
    for code in np.unique(codes):
        m=codes==code
        if code==1:out[m]=v[m];continue
        if code in (2,4):r=(x[m]-a[m])/(b[m]-a[m])
        elif code in (3,5):r=np.log(x[m]/a[m])/np.log(b[m]/a[m])
        else:raise ValueError('Unsupported ENDF interpolation law')
        if code in (2,3):out[m]=(1-r)*v[m]+r*w[m]
        else:
            if np.any(v[m]<=0) or np.any(w[m]<=0):raise ValueError('Invalid logarithmic ordinate')
            out[m]=np.exp((1-r)*np.log(v[m])+r*np.log(w[m]))
    return out


@dataclass
class Elastic:
    A: int
    awr: float
    energy: np.ndarray
    xs: np.ndarray
    xs_regions: np.ndarray
    angular_energy: np.ndarray
    coefficients: np.ndarray
    angular_regions: np.ndarray
    min_energy_MeV: float=.5

    @classmethod
    def read(cls,path):
        lines=Path(path).read_text().splitlines()
        def section(mf):
            rows=[l for l in lines if l[70:72].strip()==str(mf) and l[72:75].strip()=='2']
            if not rows:raise ValueError('Missing elastic section')
            return Records(rows)
        s=section(3);h=s.record();za,awr=h[:2];t=s.record()
        rules=s.interpolation(int(t[4]));xy=s.values(2*int(t[5])).reshape(-1,2)
        if s.i!=len(s.lines):raise ValueError('Unconsumed cross section records')
        a=section(4);h=a.record();c=a.record()
        if h[0]!=za or h[1]!=awr or h[3]!=1 or c[2]!=0 or c[3]!=2:
            raise ValueError('Requires matching Xe and Legendre CM elastic data')
        t=a.record();ar=a.interpolation(int(t[4]));energies=[];coeff=[]
        if not set(ar[:,1])<={2,3}:raise ValueError('Unsupported coefficient interpolation')
        for _ in range(int(t[5])):
            row=a.record()
            if row[0]!=0 or row[2]!=0:raise ValueError('Temperature-dependent angular data unsupported')
            energies.append(row[1]);coeff.append(np.r_[1.,a.values(int(row[4]))])
        if a.i!=len(a.lines):raise ValueError('Unconsumed angular records')
        padded=np.zeros((len(coeff),max(map(len,coeff))))
        for i,z in enumerate(coeff):padded[i,:len(z)]=z
        obj=cls(int(za)-54000,awr,xy[:,0],xy[:,1],rules,np.array(energies),padded,ar)
        if obj.A not in ABUNDANCE or not np.isfinite(padded).all():raise ValueError('Invalid xenon evaluation')
        return obj

    def check_energy(self,k):
        if not np.isfinite(k) or not self.min_energy_MeV<=k<=min(self.energy[-1],self.angular_energy[-1])/1e6:
            raise ValueError('Supported neutron domain: 0.5 MeV to evaluated upper endpoint')

    def sigma(self,k):
        self.check_energy(k)
        s=float(interpolate(k*1e6,self.energy,self.xs,self.xs_regions))
        if s<=0:raise ArithmeticError('Nonpositive elastic cross section')
        return s

    def angular_coefficients(self,k):
        self.check_energy(k)
        return np.array([float(interpolate(k*1e6,self.angular_energy,c,self.angular_regions))
                         for c in self.coefficients.T])*(2*np.arange(self.coefficients.shape[1])+1)/2

    def angular(self,k,mu):
        mu=np.asarray(mu,float)
        if not np.isfinite(mu).all() or np.any(abs(mu)>1):raise ValueError('CM cosine outside domain')
        p=leg.legval(mu,self.angular_coefficients(k))
        if np.any(p<0):raise ArithmeticError('Negative evaluated angular density; not clipped')
        return p

    def angular_minimum(self,k):
        c=self.angular_coefficients(k);r=leg.legroots(leg.legder(c))
        r=r[(abs(r.imag)<1e-10)&(abs(r.real)<=1)].real
        return float(np.min(leg.legval(np.r_[-1.,r,1.],c)))

    def endpoint(self,k,relativistic=True):
        self.check_energy(k);m=self.awr*MN_MEV
        if relativistic:return 1e3*2*m*k*(k+2*MN_MEV)/((m+MN_MEV)**2+2*m*k)
        return 1e3*4*self.awr*k/(1+self.awr)**2

    def differential(self,k,recoil_keV):
        t=np.asarray(recoil_keV,float)
        if not np.isfinite(t).all() or np.any(t<0):raise ValueError('Nonnegative recoil required')
        endpoint=self.endpoint(k);valid=t<=endpoint;out=np.zeros_like(t)
        out[valid]=2*self.sigma(k)/endpoint*self.angular(k,1-2*t[valid]/endpoint)
        return out


def load_natural(directory):
    return [Elastic.read(Path(directory)/f'Xe{a}_endfb8.endf') for a in ABUNDANCE]


def recoil_spectrum(evaluations,k,recoil_keV):
    return sum(ABUNDANCE[e.A]*e.differential(k,recoil_keV) for e in evaluations)


def response_weights(evaluations,k,grid,order=20):
    """Integrate cross section against piecewise-linear detector energy basis.

    Endpoint splits are isotope-specific. Units barns; no exposure or flux
    supplied. Yields fitted later refer to selected elastic events, not source
    activity. Lost response outside grid is explicitly excluded, never folded
    into an invented high-energy detector continuation.
    """
    grid=np.asarray(grid,float)
    if np.any(np.diff(grid)<=0) or grid[0]<=0:raise ValueError('Positive ordered response grid')
    z,w=np.polynomial.legendre.leggauss(order);out=np.zeros_like(grid)
    for e in evaluations:
        hi=np.minimum(grid[1:],e.endpoint(k));lo=grid[:-1];valid=hi>lo
        ii=np.flatnonzero(valid);l,h=lo[valid],hi[valid]
        t=l[:,None]+(z+1)*(h-l)[:,None]/2
        ds=e.differential(k,t)*w*(h-l)[:,None]/2*ABUNDANCE[e.A]
        u=(t-grid[ii,None])/(grid[ii+1]-grid[ii])[:,None]
        np.add.at(out,ii,np.sum(ds*(1-u),axis=1));np.add.at(out,ii+1,np.sum(ds*u,axis=1))
    if np.any(out<0):raise ArithmeticError('Negative recoil weight')
    return out
