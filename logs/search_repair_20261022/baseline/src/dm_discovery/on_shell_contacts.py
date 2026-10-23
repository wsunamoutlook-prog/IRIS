"""Exact on-shell own-line vector/axial reductions from the Dirac equations."""
from dm_discovery.amplitude_space import RANK


def reduce_contact(term,mi,mo,mn,reference):
    """Return factor, reduced tensor, and exact Dirac-equation steps.

    q=p_in,chi-p_out,chi=p_out,N-p_in,N; P=i gamma5. Each explicit
    q in regular_term already carries i. No tensor Gordon reduction here.
    """
    t=term;factor=1+0j;steps=[]
    while True:
        rl,rr=RANK[t.left],RANK[t.right];found=None
        for side,current,index in (('chi',t.left,0),('N',t.right,rl)):
            if current not in ('V','A'):continue
            for pair in t.pairs:
                if index not in pair:continue
                other=pair[1] if pair[0]==index else pair[0]
                j=other-rl-rr
                if j<0:continue
                key=t.momenta[j]
                own=('k','q') if side=='chi' else ('l','q')
                if key not in own:continue
                if side=='chi':
                    raw={('V','k'):mi+mo,('V','q'):mi-mo,('A','k'):1j*(mi-mo),('A','q'):1j*(mi+mo)}[current,key]
                else:
                    raw={('V','l'):2*mn,('V','q'):0.,('A','l'):0.,('A','q'):-2j*mn}[current,key]
                value=raw*(1j if key=='q' else 1)/reference
                found=(side,current,index,other,j,pair,value,key);break
            if found:break
        if not found:break
        side,current,index,other,j,pair,value,key=found
        factor*=value;steps.append(dict(side=side,current=current,momentum=key,factor_real=float(value.real),factor_imag=float(value.imag)))
        if not factor:return factor,t,steps
        removed={index,other};mapping={old:new for new,old in enumerate(i for i in range(rl+rr+len(t.momenta)) if i not in removed)}
        updates=dict(momenta=tuple(v for k,v in enumerate(t.momenta) if k!=j),
            pairs=tuple(tuple(mapping[i] for i in p) for p in t.pairs if p!=pair),epsilon=tuple(mapping[i] for i in t.epsilon))
        updates['left' if side=='chi' else 'right']='S' if current=='V' else 'P'
        t=type(t).model_validate(dict(t.model_dump(),**updates))
    return factor,t,steps
