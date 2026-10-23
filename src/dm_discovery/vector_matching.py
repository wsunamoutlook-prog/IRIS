"""Numerically verified leading homogeneous match of regular vector contacts.

This attempts the five-current, <=linear-velocity sector. It is NOT a proof
that this sector spans all 36 relativistic spin directions. Unsupported
structures, near-zero tensors and unstable extrapolations raise explicitly.
"""
from functools import lru_cache
import numpy as np
from .irreducible_response import labels,matrices
from .physics import MN_GEV
from .f_matching import point_qv

SAMPLES=((.5,.4),(.7,1.1),(1.3,.8),(1.7,1.6),(1.,2.),(2.,.6))

@lru_cache(maxsize=16)
def design(order):
    slots=[(key,a) for key in labels(1) for a in range(4)
           if key[2]+(key[0] in ('O','D','P'))+2*a==order]
    X=np.concatenate([np.column_stack([(matrices([0,0,MN_GEV*q],[v,0,0],1)[key]*q**(2*a)).ravel()
                                      for key,a in slots]) for q,v in SAMPLES])
    scale=np.linalg.norm(X,axis=0)
    return slots,X,scale


@lru_cache(maxsize=8192)
def match_contact(encoded,mass,reference,delta_keV=0.):
    from .spin_one import VectorContact
    from .f_transitions import transition_qv
    import json
    payload=json.loads(encoded)
    if set(payload)=={'chart_direction'}:
        from .spin_one import VectorTerm
        from .vector_chart import matrix
        direction=VectorTerm(chart_direction=payload['chart_direction']).chart_direction
        from types import SimpleNamespace
        contact=SimpleNamespace(matrix=lambda point,reference:matrix(point,reference,direction))
    else:
        contact=VectorContact.model_validate_json(encoded)
    exact=lambda a,r,e:contact.matrix(point_qv(mass,MN_GEV*a*e,r*e),reference)/(4*mass*MN_GEV)
    n1,n2=(np.linalg.norm(exact(1.,.8,e)) for e in (.004,.002))
    if min(n1,n2)<1e-24:raise NotImplementedError('Zero/small contact needs algebraic identity; not a certified zero')
    d=int(round(np.log2(n1/n2)))
    if d not in range(7) or abs(np.log2(n1/n2)-d)>5e-3:raise NotImplementedError('Unresolved homogeneous order <=6')
    slots,X,scale=design(d);ys=[];errs=[]
    for a,r in SAMPLES:
        vals=[exact(a,r,e)/e**d for e in (.004,.002,.001)]
        coarse=(4*vals[1]-vals[0])/3;fine=(4*vals[2]-vals[1])/3
        ys.append(fine.ravel());errs.append(np.linalg.norm(fine-coarse)/max(np.linalg.norm(fine),1e-30))
    Y=np.concatenate(ys);A=np.vstack((X.real,X.imag))/scale
    h,_,rank,_=np.linalg.lstsq(A,np.r_[Y.real,Y.imag],rcond=1e-12);h/=scale
    if rank!=len(slots):raise NotImplementedError('Dependent five-current homogeneous coordinates')
    residual=float(np.linalg.norm(X@h-Y)/np.linalg.norm(Y))
    if residual>2e-5 or max(errs)>2e-5:raise NotImplementedError(f'Outside verified five-current match: residual={residual:.6g}, extrapolation={max(errs):.6g}')
    keep=abs(h)*scale>max(abs(h)*scale)*1e-8;omission=float(np.linalg.norm(X@(h*(~keep)))/np.linalg.norm(Y));h*=keep
    if omission>1e-7:raise ArithmeticError('Coefficient omission exceeds amplitude budget')
    report=dict(order=d,terms=[dict(current=key,q2_power=a,coefficient=float(v)) for (key,a),v in zip(slots,h) if v],
        fit_residual=residual,extrapolation_error=float(max(errs)),omission_norm=omission,
        classification='numerically_verified_leading_match_not_symbolic_certificate')
    errors=[]
    for e in (.0007,.0004):
        for a,r in ((.83,.53),(1.43,1.27)):
            q=MN_GEV*a*e;v=r*e;delta=delta_keV*1e-6*e**2
            p=transition_qv(mass,q,v,delta) if delta_keV else point_qv(mass,q,v)
            ex=contact.matrix(p,reference)/(4*mass*MN_GEV)
            cc=coefficients(report,np.array([q]),delta);basis=matrices([0,0,q],[v,0,0],1)
            got=sum(value[0]*basis[key] for key,value in cc.items())
            errors.append(float(np.linalg.norm(ex-got)/max(np.linalg.norm(ex),1e-30)))
    if max(errors)>3e-5:raise NotImplementedError(f'Off-grid/transition contact match unresolved: {max(errors):.6g}')
    report['off_grid_errors']=errors
    return report


def coefficients(report,q,delta=0.):
    """Shift v_el = v_inel + delta*q/q² at the amplitude level."""
    out={};q=np.asarray(q)
    def add(key,value):out[key]=out.get(key,np.zeros_like(q,dtype=complex))+value
    for item in report['terms']:
        key=tuple(item['current']);g=item['coefficient']*(q/MN_GEV)**(2*item['q2_power']);add(key,g)
        x,s,l=key;shift=-1j*delta*MN_GEV/q**2*g
        if x=='O':add(('S',s,s+1),shift)
        elif x=='D' and l==s-1:add(('M',s,s),shift)
        elif x=='P' and l==s-1:add(('S',s,s),shift)
        elif x=='P' and l==s:add(('S',s,s+1),shift)
    return out
