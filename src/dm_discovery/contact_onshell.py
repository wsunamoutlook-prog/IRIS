"""Constructive on-shell identities, not a complete SCT/Fierz quotient.

Regular tensors include i for each q and are divided by ref**n_mom.
Every rewrite is a Dirac/Gordon or momentum-conservation identity. No rank
sampling, small-value deletion, mass division or equation fitting is used.
"""
from dataclasses import dataclass
from functools import lru_cache

from .amplitude_space import ContactTerm, RANK
from .local_contact_space import canonical_tensor, tensor_id, catalog

VERSION = 'local-onshell-dirac-gordon-1'


def invariant(name, ma, mb, mn, s, t):
    values = {'one': 1., 'sum': ma+mb, 'diff': ma-mb, '2mn': 2*mn,
              'kk': 2*(ma*ma+mb*mb)-t, 'll': 4*mn*mn-t,
              'qq': t, 'kq': (ma-mb)*(ma+mb), 'lq': 0.,
              'kl': 2*s+t-ma*ma-mb*mb-2*mn*mn}
    return values[name]


@dataclass(frozen=True)
class Factor:
    name: str
    phase: complex = 1.
    reference_power: int = 0

    def value(self, ma, mb, mn, s, t, reference):
        return self.phase*invariant(self.name,ma,mb,mn,s,t)*reference**self.reference_power


@dataclass(frozen=True)
class Leaf:
    tensor: ContactTerm
    factors: tuple[Factor, ...]
    steps: tuple[str, ...]

    def coefficient(self, point, reference):
        out=1.+0j
        for f in self.factors:
            out*=f.value(point.m_chi,getattr(point,'m_chi_out',point.m_chi),
                         point.m_target,point.s,point.t,reference)
        return out


def _layout(t):
    a,b=RANK[t.left],RANK[t.right]
    return list(range(a)),list(range(a,a+b)),[(a+b+i,k) for i,k in enumerate(t.momenta)]


def _build(t, left, right, lm, rm, momenta, removed_pair):
    labels=lm+rm+[i for i,_ in momenta]
    remap={old:new for new,old in enumerate(labels)}
    pairs=tuple(tuple(remap[i] for i in p) for p in t.pairs if p!=removed_pair)
    return ContactTerm(left=left,right=right,momenta=tuple(k for _,k in momenta),
        pairs=pairs,epsilon=tuple(remap[i] for i in t.epsilon),
        s_power=t.s_power,t_power=t.t_power)


def _phase(t, child):
    return 1j**(t.momenta.count('q')-child.momenta.count('q'))


def _step(t):
    """Return children (tensor, factor, identity), or None if unreduced."""
    lm,rm,mom=_layout(t);md=dict(mom)
    for pair in t.pairs:
        i,j=pair
        if i in md and j in md:
            key=''.join(sorted((md[i],md[j])))
            if key=='lq': return []
            child=_build(t,t.left,t.right,lm,rm,[(a,k) for a,k in mom if a not in pair],pair)
            return [(child,Factor(key,_phase(t,child),-2),'momentum_dot_'+key)]
    for side,current,indices in (('chi',t.left,lm),('N',t.right,rm)):
        own=('k','q') if side=='chi' else ('l','q')
        for index in indices:
            for pair in t.pairs:
                if index not in pair:continue
                other=pair[1] if pair[0]==index else pair[0]
                if other not in md or md[other] not in own:continue
                key=md[other];remaining=[(a,k) for a,k in mom if a!=other]
                if current in ('V','A'):
                    rule={('chi','V','k'):('sum',1),('chi','V','q'):('diff',1),
                          ('chi','A','k'):('diff',1j),('chi','A','q'):('sum',1j),
                          ('N','V','l'):('2mn',1),('N','V','q'):None,
                          ('N','A','l'):None,('N','A','q'):('2mn',-1j)}[side,current,key]
                    if rule is None:return []
                    new='S' if current=='V' else 'P'
                    child=_build(t,new if side=='chi' else t.left,new if side=='N' else t.right,
                        [] if side=='chi' else lm,[] if side=='N' else rm,remaining,pair)
                    return [(child,Factor(rule[0],rule[1]*_phase(t,child),-1),'Dirac_'+side+current+key)]
                if current=='T':
                    # T^{mu nu} w_nu identities; first-index contraction changes sign.
                    free=next(a for a in indices if a!=index)
                    orientation=1 if index==indices[1] else -1
                    # scalar coefficient, replacement momentum, vector coefficient/name.
                    sc,wp,vc,vn={('chi','q'):(-1j,'k',1j,'sum'),
                                  ('chi','k'):(-1j,'q',1j,'diff'),
                                  ('N','q'):(1j,'l',-1j,'2mn'),
                                  ('N','l'):(1j,'q',0,'one')}[side,key]
                    scalar=_build(t,'S' if side=='chi' else t.left,'S' if side=='N' else t.right,
                        [] if side=='chi' else lm,[] if side=='N' else rm,remaining+[(free,wp)],pair)
                    children=[(scalar,Factor('one',orientation*sc*_phase(t,scalar),0),'Gordon_'+side+key+'_S')]
                    if vc:
                        vector=_build(t,'V' if side=='chi' else t.left,'V' if side=='N' else t.right,
                            [free] if side=='chi' else lm,[free] if side=='N' else rm,remaining,pair)
                        children.append((vector,Factor(vn,orientation*vc*_phase(t,vector),-1),'Gordon_'+side+key+'_V'))
                    return children
    # epsilon_{mu nu rho sigma} T^{mu nu} w^rho X^sigma
    # = -2 (T5^{sigma rho} w_rho) X_sigma, T5=i sigma gamma5.
    # Exact four-dimensional duality; reduce own-line T5 Ward contractions.
    for side,current,indices in (('chi',t.left,lm),('N',t.right,rm)):
        if current!='T' or not all(a in t.epsilon for a in indices):continue
        own=('k','q') if side=='chi' else ('l','q')
        for other,key in mom:
            if other not in t.epsilon or key not in own:continue
            free=next(a for a in t.epsilon if a not in indices and a!=other)
            order=indices+[other,free]
            perm=[t.epsilon.index(a) for a in order]
            parity=(-1)**sum(a>b for j,a in enumerate(perm) for b in perm[j+1:])
            sc,wp,vc,vn={('chi','q'):(-1j,'k',1,'diff'),
                          ('chi','k'):(-1j,'q',1,'sum'),
                          ('N','q'):(1j,'l',0,'one'),
                          ('N','l'):(1j,'q',1,'2mn')}[side,key]
            remaining=[(a,k) for a,k in mom if a!=other]
            # Build labels directly, since the epsilon is replaced by a metric.
            anchor=indices[0]
            def dual_child(kind,momentum=None):
                left=kind if side=='chi' else t.left
                right=kind if side=='N' else t.right
                al=([anchor] if kind=='A' else []) if side=='chi' else lm
                ar=([anchor] if kind=='A' else []) if side=='N' else rm
                mm=remaining+([(anchor,momentum)] if momentum else [])
                labels=al+ar+[a for a,_ in mm];remap={a:j for j,a in enumerate(labels)}
                return ContactTerm(left=left,right=right,momenta=tuple(k for _,k in mm),
                    pairs=tuple(tuple(remap[a] for a in p) for p in t.pairs+((anchor,free),)),
                    s_power=t.s_power,t_power=t.t_power)
            scalar=dual_child('P',wp)
            children=[(scalar,Factor('one',-2*parity*sc*_phase(t,scalar)),'dual_Gordon_'+side+key+'_P')]
            if vc:
                axial=dual_child('A')
                children.append((axial,Factor(vn,-2*parity*vc*_phase(t,axial),-1),'dual_Gordon_'+side+key+'_A'))
            return children
    return None


@lru_cache(maxsize=2048)
def reduce_tensor(encoded):
    """Finite exact rewrite tree for a ContactTerm JSON, with residual leaves.

    A zero tuple is a proved all-mass zero. No merging of numerically cancelling
    leaves takes place. Remaining Schouten/Fierz/epsilon identities are explicit
    unfinished work, not a claim of independence.
    """
    source=ContactTerm.model_validate_json(encoded)
    source,sign=canonical_tensor(source)
    if not sign:return ()
    def walk(t,factors,steps):
        t,sgn=canonical_tensor(t)
        if not sgn:return []
        if sgn!=1:factors=factors+(Factor('one',sgn),)
        children=_step(t)
        if children is None:return [Leaf(t,factors,steps)]
        return [leaf for child,f,step in children for leaf in walk(child,factors+(f,),steps+(step,))]
    return tuple(walk(source,(Factor('one',sign),),()))


@lru_cache(maxsize=1)
def regular_remainders():
    """Unreduced bare tensors, preserving old nine. Not an independent basis."""
    out={}
    for _,t in catalog():
        for leaf in reduce_tensor(t.model_dump_json()):
            bare=leaf.tensor.model_copy(update={'s_power':0,'t_power':0})
            out[tensor_id(bare)]=bare
    return tuple(sorted(out.items()))


def relation_record(t):
    leaves=reduce_tensor(t.model_dump_json())
    return dict(source_id=tensor_id(t),source=t.model_dump(mode='json'),
        exact_zero=not leaves,relation='normalized_regular_tensor=sum(coefficient*leaf)',
        leaves=[dict(tensor=x.tensor.model_dump(mode='json'),tensor_id=tensor_id(x.tensor),
            factors=[dict(name=f.name,real=float(complex(f.phase).real),imag=float(complex(f.phase).imag),
                          reference_power=f.reference_power) for f in x.factors],steps=x.steps) for x in leaves],
        complete_quotient=False)
