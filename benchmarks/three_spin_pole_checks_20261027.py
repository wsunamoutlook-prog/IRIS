"""Finite scalar-pole Born and common-density response checks, not a search."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import argparse,json,math
import numpy as np
from benchmarks.bootstrap_reference_20261023 import spinor,G,G5,ETA
from dm_discovery.three_spin_poles import PolePoint,REFERENCE,G_REFERENCE,contract
from dm_discovery.three_spin_policy import materialize_point,catalog
from dm_discovery.f_matching import point_qv,matching_audit,compile_nr,term
from dm_discovery.f_transitions import transition_qv
from dm_discovery.spin_one import reverse_point
from dm_discovery.schemas import Halo,digest
from dm_discovery.splitting_domain import endothermic_limit_keV
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]


def control(family,kind='P',mediator=1.,delta=0.,mass=1000.,count=1):
    row=next(r for r in catalog() if r['family']==family and r['old_name']==dict(scalar='S',fermion='SS',vector='I_S')[family])
    f=0 if delta==0 else delta/endothermic_limit_keV(mass,Halo()) if delta>0 else math.asinh(-delta)/math.asinh(200000.)
    p=PolePoint(label='a0',mass_GeV=mass,splitting_coordinate=f,
        selected=[dict(tensor_id=row['id'],degree=1,proton0=.2,neutron0=-.1,proton1=.03,neutron1=.02)] if 'C' in kind else [],
        poles=[dict(id='phi'+str(i),mass_GeV=mediator,dark_s=.7/(i+1),dark_p=.3 if family=='fermion' else 0.,
            proton_s=.6,proton_p=.2,neutron_s=-.4,neutron_p=.1) for i in range(count)] if 'P' in kind else [])
    ctx=dict(pole_search=True,policy=dict(family=family,branch='elastic' if not delta else 'endo' if delta>0 else 'exo',allowed=[row],forced_support=None))
    return materialize_point(p,ctx,'pole_control','Finite independent control'),p


def independent_polarizations(p,m):
    columns=[]
    for axis in np.eye(3):
        projection=float(np.dot(p[1:],axis))
        columns.append(np.r_[projection/m,axis+p[1:]*projection/(m*(p[0]+m))])
    return np.column_stack(columns)


def born(point,parameters,family,n):
    """Weyl spinors and explicit physical polarizations, no native matrix code."""
    p=point.vectors();mi=point.m_chi;mo=getattr(point,'m_chi_out',mi)
    ui,uo=spinor(p[0],mi),spinor(p[2],mo)
    ni,no=spinor(p[1],point.m_target),spinor(p[3],point.m_target)
    ns=no.conj().T@G[0]@ni;npseudo=no.conj().T@G[0]@(1j*G5)@ni
    if family=='vector':
        ei,eo=independent_polarizations(p[0],mi),independent_polarizations(p[2],mo)
        identity=-sum(ETA[mu]*np.outer(eo[mu].conj(),ei[mu]) for mu in range(4))
    def tensor(ds,dp,gs,gp):
        nucleon=gs*ns+gp*npseudo
        if family=='fermion':
            dark=uo.conj().T@G[0]@(ds*np.eye(4)+dp*1j*G5)@ui
            return np.kron(dark,nucleon)
        result=(mi+mo)*ds*nucleon
        return np.kron(identity,result) if family=='vector' else result
    size={'scalar':2,'fermion':4,'vector':6}[family];result=np.zeros((size,size),complex)
    for s in parameters.selected:
        value=getattr(s,n+'0')+getattr(s,n+'1')*(-point.t/REFERENCE**2)
        result+=G_REFERENCE*value*tensor(1,0,1,0)
    for e in parameters.poles:
        result+=G_REFERENCE*REFERENCE**2/(e.mass_GeV**2-point.t)*tensor(e.dark_s,e.dark_p,getattr(e,n+'_s'),getattr(e,n+'_p'))
    return result


def equivalent_contact(card,t,family):
    """At this fixed physical t only: independent exact scalar-pole coefficients."""
    from dm_discovery.f_grammar import FBlock,Expression
    from dm_discovery.scalar_space import ScalarTerm
    from dm_discovery.spin_one import VectorTerm
    rows=[];coefficient=card.coefficient_GeV_minus2
    for e in card.exchanges:
        if family=='fermion':
            for a,left in enumerate(('S','P')):
                for b,right in enumerate(('S','P')):
                    kw={n:Expression(op='constant',value=e.chi[a]*getattr(e,n)[b]/((e.mass_GeV**2-t)*coefficient)) for n in ('proton','neutron')}
                    rows.append(FBlock(contact=term(left+right),**kw))
        else:
            for b,right in enumerate(('S','P')):
                kw={n:Expression(op='constant',value=REFERENCE**2*e.dark*getattr(e,n)[b]/(e.mass_GeV**2-t)) for n in ('proton','neutron')}
                rows.append(ScalarTerm(direction=right,**kw) if family=='scalar' else VectorTerm(tensor='I',direction=right,**kw))
    field='blocks' if family=='fermion' else 'terms'
    return card.model_copy(update={field:getattr(card,field)+tuple(rows),'exchanges':()})


def check(output):
    from dm_discovery.search_nuclear import compiler,isotope_response,rate,BANK_PATH
    from dm_discovery.complete_nuclear import Bank
    from dm_discovery.external_o1 import nuclei
    from dm_discovery.physics import KEV_GEV
    from dm_discovery.scalar_space import matching_check as scalar_matching
    from dm_discovery.spin_one import matching_check as vector_matching
    from dm_discovery.contact_adapter import roundtrip_audit
    rows=[];matching=[];nuclear=[];bank=Bank(ROOT/BANK_PATH)
    for family in ('scalar','fermion','vector'):
        for delta in (0.,100.,-100.):
            for kind in ('P','CP'):
                for mediator in (.01,1.,1000.):
                    item,params=control(family,kind,mediator,delta);card=item.card()
                    point=transition_qv(1000.,.17,.0013,delta*1e-6) if delta else point_qv(1000.,.17,.0013)
                    for n in ('proton','neutron'):
                        expected=born(point,params,family,n);actual=card.matrix(point,n)
                        error=float(np.linalg.norm(actual-expected)/max(np.linalg.norm(expected),1e-30))
                        inverse=card.matrix(reverse_point(point),n) if family=='fermion' else card.matrix(reverse_point(point),n,inverse=True)
                        inv=float(np.linalg.norm(actual-inverse.conj().T)/max(np.linalg.norm(actual),1e-30))
                        passed=np.allclose(actual,expected,rtol=2e-10,atol=1e-18) and inv<2e-10
                        rows.append(dict(family=family,delta_keV=delta,kind=kind,mediator_GeV=mediator,nucleon=n,error=error,inverse_error=inv,passed=bool(passed)))
                    # Independent exact propagation -> constant-at-t coefficients,
                    # then common nuclear density. Checks p/n & cross-term retention.
                    fn,spin=compiler(card)
                    for iso in [i for i in nuclei('Xe') if i['A'] in (129,131,136)]:
                        for er in (10.,100.,248.,500.):
                            t=-2*iso['nuclear_mass_GeV']*er*KEV_GEV
                            equivalent=equivalent_contact(card,t,family);ref_fn,_=compiler(equivalent)
                            e=np.array([er]);a=isotope_response(card,iso,e,fn([t]),spin,bank)
                            b=isotope_response(equivalent,iso,e,ref_fn([t]),spin,bank)
                            assert np.allclose(a,b,rtol=2e-10,atol=1e-30),(family,kind,mediator,iso['A'],er)
                            nuclear.append(dict(family=family,delta_keV=delta,kind=kind,mediator_GeV=mediator,
                                isotope=iso['A'],energy_keV=er,absolute_error=float(np.max(np.abs(np.asarray(a)-b))),
                                relative_error=float(np.linalg.norm(np.asarray(a)-b)/max(np.linalg.norm(b),1e-300))))
                    if mediator==1.:
                        try:
                            if family=='fermion':roundtrip_audit(card);m=matching_audit(card,compile_nr(card)[0])
                            else:m=(scalar_matching if family=='scalar' else vector_matching)(card)
                            matching.append(dict(family=family,delta_keV=delta,kind=kind,status='passed_finite_matching',error=m['maximum_relative_error']))
                        except (NotImplementedError,ArithmeticError,ValueError) as exc:
                            matching.append(dict(family=family,delta_keV=delta,kind=kind,status='unscored',reason=str(exc)))
    output.mkdir(parents=True,exist_ok=False)
    summary=dict(status='passed' if all(r['passed'] for r in rows) and all(r['status']=='passed_finite_matching' for r in matching) else 'failed',
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,pole_contract=contract(),
        pole_contract_hash=digest(contract()),inference_tier='synthetic_test',dataset_hash=None,global_pvalue=None,
        born_points=len(rows),max_matrix_relative_error=max(r['error'] for r in rows),max_inverse_error=max(r['inverse_error'] for r in rows),
        nuclear_response_comparisons=len(nuclear),nuclear_relative_tolerance=2e-10,
        max_nuclear_relative_error=max(r['relative_error'] for r in nuclear),matching=matching,
        scope='Independent point-particle Weyl Born matrices; exact fixed-t contact reduction into the same nuclear density, not independent many-body data or experimental validation')
    (output/'born.json').write_text(json.dumps(rows,indent=2)+'\n');(output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (output/'nuclear.json').write_text(json.dumps(nuclear,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)
    if summary['status']!='passed':raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    check(parser.parse_args().output)
