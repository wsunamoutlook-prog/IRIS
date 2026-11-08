"""Bounded construction/coverage audit; no search, data fit, API, or cluster."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from benchmarks.bootstrap_reference_20261023 import contact, gamma, G, G5, ETA, spinor
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_space import ContactTerm, ElasticPoint, regular_term, chart
from dm_discovery.bootstrap_adapter import REGISTERED, from_native, NuclearChannel, polynomial, UnsupportedAdapter
from dm_discovery.bootstrap_f import CorrelatedF, CoupledContact, HermitianTwoState
from dm_discovery.bootstrap_unitarity import (tree_audit,coupled_partials,required_absorptive,
    check_absorptive,forward_phase_space_cut,forward_cut_from_partials)
from dm_discovery.f_grammar import FCandidate,FBlock
from dm_discovery.f_matching import term,compile_nr
from dm_discovery.local_contact_space import catalog,raw_relations,legacy_embedding,embed,scope,VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.unitarity_gate import GateFailure
from dm_discovery.physics import MN_GEV


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rank(columns):
    a=np.column_stack(columns)
    norms=np.linalg.norm(a,axis=0)
    # Diagnostic only: no catalog element is removed by this norm threshold.
    keep=norms>1e-11
    if not np.any(keep):return dict(rank=0,relative_singular_values=[])
    sv=np.linalg.svd(a[:,keep]/norms[keep],compute_uv=False)
    return dict(rank=int(np.sum(sv>sv[0]*1e-10)),relative_singular_values=(sv/sv[0]).tolist(),
                diagnostic_zero_columns=int(np.sum(~keep)),catalog_modified=False)


def new_terms():
    return (
        ContactTerm(left='T',right='T',epsilon=(0,1,2,3)),
        ContactTerm(left='V',right='S',momenta=('l',),pairs=((0,1),)),
        ContactTerm(left='S',right='A',momenta=('k',),pairs=((0,1),)),
        ContactTerm(left='V',right='A',momenta=('k','l'),epsilon=(0,1,2,3)),
        ContactTerm(left='V',right='V',momenta=('l','k'),pairs=((0,2),(1,3))),
        ContactTerm(left='P',right='P',s_power=1),
    )


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    frozen=json.loads((ROOT/'benchmarks/bootstrap_cold_search_20261023_run2/protocol.json').read_text())
    protocol=dict(inference_tier='synthetic_test',dataset_hash=None,global_pvalue=None,
        evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),grammar_version=VERSION,
        amplitude_rtol=2e-10,amplitude_atol=2e-13,chart_rtol=2e-8,
        rank_relative_tolerance=1e-10,rank_diagnostic_zero_norm=1e-11,
        phase_space_rtol=2e-7,benchmark_sha256=sha(Path(__file__)),
        reference_sha256=sha(ROOT/'benchmarks/bootstrap_reference_20261023.py'),
        frozen_experiment=dict(dataset_hash=frozen['dataset_hash'],background_hash=frozen['background_hash'],used_for_fitting=False),
        reference='independent Weyl gamma matrices and explicit Lorentz sums; phase-space versus helicity partial waves',
        claim='exact tensor-only quotient and legacy embedding; finite numerical tests, not a minimal SCT or all-energy certificate',
        independent_models_searched=0,likelihood_fits=0,real_api_calls=0)
    save(out/'protocol.json',protocol)
    entries=dict(catalog());relations=raw_relations();embedding=legacy_embedding()
    save(out/'catalog.json',dict(scope=scope(),entries=[dict(id=k,tensor=t.model_dump(mode='json')) for k,t in entries.items()]))
    save(out/'raw_relations.json',relations);save(out/'legacy_embedding.json',embedding)
    rows=[];negative=[]
    def check(kind,label,got,ref,rtol=2e-10,atol=2e-13,**extra):
        got=np.asarray(got);ref=np.asarray(ref)
        err=float(np.linalg.norm(got-ref));norm=float(np.linalg.norm(ref))
        passed=bool(np.isfinite(got).all() and np.isfinite(ref).all() and err<=atol+rtol*norm)
        rows.append(dict(kind=kind,label=label,absolute_error=err,reference_norm=norm,
            relative_error=err/norm if norm else None,rtol=rtol,atol=atol,passed=passed,**extra))

    # All raw generators remain represented, at three declared kinematic points.
    kin=CorrelatedF(masses_GeV=(3.,3.2),target_mass_GeV=1.,reference_GeV=7.)
    points=[ElasticPoint(m_chi=3,m_target=1,momentum=1.1,cos_theta=-.35),
            kin.point(5.5,.27,0,1),kin.point(5.5,-.43,1,0)]
    rank_rows=[]
    for pi,p in enumerate(points):
        for row in relations:
            t=ContactTerm.model_validate(row['tensor'])
            w=(p.s/49)**t.s_power*(p.t/49)**t.t_power/7**(2+len(t.momenta))
            expected=w*contact(t,p)
            got=w*row['sign']*regular_term(entries[row['representative_id']],p) if row['sign'] else np.zeros((4,4))
            check('raw_embedding_independent',str(row['raw_index']),got,expected,point_index=pi,dimension=t.operator_dimension)
        rank_rows.append(dict(point=p.model_dump(),old_nine=rank([regular_term(term(n),p).ravel() for n in REGISTERED]),
            by_dimension={str(d):rank([regular_term(t,p).ravel()*(p.s**t.s_power)*(p.t**t.t_power)
                for _,t in catalog(d)]) for d in (6,7,8)}))
        print(f'raw embedding point {pi+1}/3 complete',flush=True)
    save(out/'pointwise_rank.json',dict(scope='pointwise spin rank; not local-function-space dimension or completeness',rows=rank_rows))

    # Every canonical term: inverse relation, unit scaling, transported-spin boost,
    # and generic-F reconstruction. Coefficients are Hermitian in species space.
    p=points[1]
    rev=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,s=p.s,t=p.t,
                        vectors=lambda:p.vectors()[[2,3,0,1]])
    eta=.6;vectors=p.vectors();boosted=vectors.copy()
    boosted[:,0]=np.cosh(eta)*vectors[:,0]+np.sinh(eta)*vectors[:,3]
    boosted[:,3]=np.sinh(eta)*vectors[:,0]+np.cosh(eta)*vectors[:,3]
    frame=SimpleNamespace(m_chi=p.m_chi,m_chi_out=p.m_chi_out,m_target=p.m_target,s=p.s,t=p.t,
                          vectors=lambda:boosted)
    transport=np.cosh(eta/2)*np.eye(4)+np.sinh(eta/2)*G[0]@G[3]
    masses=(p.m_chi,p.m_target,p.m_chi_out,p.m_target)
    rotations=[spinor(b,mass).conj().T@G[0]@transport@spinor(a,mass)/(2*mass)
               for a,b,mass in zip(vectors,boosted,masses)]
    initial=np.kron(rotations[0],rotations[1]);final=np.kron(rotations[2],rotations[3])
    factor=1000.
    for key,t in entries.items():
        h=HermitianTwoState(diagonal_1=.02,diagonal_2=-.01,transition_real=.015,transition_imag=.003)
        model=CorrelatedF(masses_GeV=(3,3.2),target_mass_GeV=1,reference_GeV=7,
                         contacts=(CoupledContact(tensor=t,proton=h),))
        actual=model.matrix(p,incoming=0,outgoing=1)
        check('inverse_channel',key,model.matrix(rev,incoming=1,outgoing=0),actual.conj().T)
        w=next(model.pieces(p,'proton',0,1))[0]
        check('Lorentz_transport_reference',key,w*contact(t,p,boost=.6),w*contact(t,p))
        check('Lorentz_transport_production',key,final.conj().T@model.matrix(frame,incoming=0,outgoing=1)@initial,actual)
        scaled=model.model_copy(update={'masses_GeV':(3*factor,3.2*factor),'target_mass_GeV':factor,'reference_GeV':7*factor})
        check('dimension_zero',key,scaled.matrix(scaled.point(5.5*factor,.27,0,1),incoming=0,outgoing=1),actual)
        # On-shell zero or ill-conditioned combinations may have no resolvable F;
        # record this separately rather than interpreting it as a physical failure.
        try:
            f=model.f_vector(p,incoming=0,outgoing=1)
            check('generic_F',key,chart(p)@f['F'],actual.ravel(),rtol=2e-8)
        except ArithmeticError as exc:
            negative.append(dict(case='generic_F_'+key,classification='numerical_unresolved',expected=False,reason=str(exc)))
    print('canonical symmetry/dimension/chart checks complete',flush=True)

    # All nine old shapes, arbitrary signs, both p/n, and mixtures. No fit needed:
    # same input to the same registered nuclear evaluator is the compatibility test.
    for delta in (0.,150.,-700.):
        for names in [(n,) for n in REGISTERED]+[REGISTERED]:
            blocks=tuple(FBlock(contact=term(n),proton=polynomial(.31+.013*j,-.27+.003*j),
                         neutron=polynomial(-.41+.017*j,.19+.004*j)) for j,n in enumerate(names))
            card=FCandidate(name='legacy_control',mass_GeV=1000,delta_keV=delta,reference_GeV=.25,max_degree=1,blocks=blocks)
            old=from_native(card);new=embed(old.construction).compile()
            for i,j in ((0,0),) if delta==0 else ((0,1),(1,0)):
                for z in (-1.,-.37,1.):
                    pt=new.point(max(new.masses_GeV)+new.target_mass_GeV+.06,z,i,j)
                    for n in ('proton','neutron'):
                        expected=sum(w*contact(t,pt) for w,t in old.construction.pieces(pt,n,i,j))
                        check('legacy_full_spin',','.join(names),new.matrix(pt,n,i,j),expected,
                              delta_keV=delta,incoming=i,outgoing=j,nucleon=n,z=z)
                        check('legacy_direct_matrix',','.join(names),new.matrix(pt,n,i,j),old.construction.matrix(pt,n,i,j),
                              delta_keV=delta,incoming=i,outgoing=j,nucleon=n,z=z)
            back=NuclearChannel(construction=new,mode=old.mode,delta_keV=delta).native()
            fn,_=compile_nr(card);fn_new,_=compile_nr(back)
            check('legacy_nuclear_coefficients',','.join(names),fn_new(-np.array([.005,.05,.2,.45])**2),
                  fn(-np.array([.005,.05,.2,.45])**2),rtol=2e-8,atol=1e-23,delta_keV=delta)
    # Threshold and low-speed matrix evaluation remains regular, with no inverse chart.
    for mass in (1.,1000.,100000.):
        card=FCandidate(name='legacy_limits',mass_GeV=mass,reference_GeV=.25,max_degree=1,
            blocks=tuple(FBlock(contact=term(n),proton=polynomial(.1+.01*j,-.05),neutron=polynomial(-.2,.03))
                         for j,n in enumerate(REGISTERED)))
        old=from_native(card).construction;new=embed(old).compile()
        for momentum,z in ((0.,1.),(1e-8,.2),(.001,.2),(.15,1.),(.15,-1.)):
            pt=ElasticPoint(m_chi=mass,m_target=old.target_mass_GeV,momentum=momentum,cos_theta=z)
            for n in ('proton','neutron'):
                check('legacy_limits','all nine',new.matrix(pt,n),old.matrix(pt,n),mass_GeV=mass,p=momentum,z=z,nucleon=n)

    # An explicit direct i sigma gamma5 reference for the tenth no-derivative term.
    td=ContactTerm(left='T',right='T',epsilon=(0,1,2,3))
    for pi,pt in enumerate(points):
        pv=pt.vectors();masses=(pt.m_chi,pt.m_target,getattr(pt,'m_chi_out',pt.m_chi),pt.m_target)
        u=[spinor(v,m) for v,m in zip(pv,masses)]
        direct=sum(ETA[a]*ETA[b]*np.kron(u[2].conj().T@G[0]@(1j*gamma('T',(a,b))@G5)@u[0],
                           u[3].conj().T@G[0]@gamma('T',(a,b))@u[1]) for a in range(4) for b in range(4))/49
        check('tensor_pseudotensor','T5T=epsilon TT/2',regular_term(td,pt)/98,direct,point_index=pi)

    for j,t in enumerate(new_terms()):
        model=embed(CorrelatedF(masses_GeV=(3.,3.),target_mass_GeV=1.,reference_GeV=7.,
            contacts=(CoupledContact(tensor=t,proton=HermitianTwoState(diagonal_1=.02)),))).compile()
        for momentum,z in ((0.,1.),(1e-8,.2),(.001,.2),(.15,1.),(.15,-1.)):
            pt=ElasticPoint(m_chi=3,m_target=1,momentum=momentum,cos_theta=z)
            expected=.02/7**(2+len(t.momenta))*(pt.s/49)**t.s_power*(pt.t/49)**t.t_power*contact(t,pt)
            check('new_regular_limits',str(j),model.matrix(pt),expected,p=momentum,z=z)

    # Finite bootstrap tests on a mixture with six newly admitted coordinates.
    raw_model=CorrelatedF(masses_GeV=(3.,3.2),target_mass_GeV=1.,reference_GeV=7.,contacts=tuple(
        CoupledContact(tensor=t,proton=HermitianTwoState(diagonal_1=.02,diagonal_2=-.01,transition_real=.015,transition_imag=.003),
            neutron=HermitianTwoState(diagonal_1=-.01,diagonal_2=.02,transition_real=-.012,transition_imag=.002)) for t in new_terms()))
    expanded=embed(raw_model);model=expanded.compile();save(out/'expanded_example.json',expanded.model_dump(mode='json'))
    gates=[]
    for n in ('proton','neutron'):
        gates.append(dict(nucleon=n,result=tree_audit(model,[4.1,4.4,5.2],n,jmax=6,order=24)))
        a,states=coupled_partials(model,5.2,n,jmax=6,order=48)
        phase=forward_phase_space_cut(model,5.2,n,order=24,azimuths=8)
        wave=forward_cut_from_partials(model,5.2,a,states)
        for i in states:
            check('independent_cut','expanded mixture',wave[i],phase[i],rtol=2e-7,atol=1e-15,nucleon=n,incoming=i)
        check_absorptive(a,required_absorptive(a))
    save(out/'finite_unitarity.json',gates)
    def rejected(label,expected,fn):
        try:
            fn();negative.append(dict(case=label,classification='not_rejected',expected=False))
        except (GateFailure,UnsupportedAdapter,ValueError) as exc:
            status=getattr(exc,'status','unsupported_physics' if isinstance(exc,UnsupportedAdapter) else 'invalid_input')
            negative.append(dict(case=label,classification=status,expected=status==expected,reason=str(exc)))
    rejected('missing_absorptive','physical_rejection',lambda:check_absorptive(a,np.zeros_like(a)))
    rejected('NaN_absorptive','numerical_unresolved',lambda:check_absorptive(a,np.full_like(a,np.nan)))
    rejected('underresolved_J','numerical_unresolved',lambda:tree_audit(model,[5.2],jmax=0,order=24))
    c=model.contacts[0];bad=model.model_copy(update={'contacts':(c.model_copy(update={'proton':HermitianTwoState(diagonal_1=1e8)}),)})
    rejected('excess_coupling','physical_rejection',lambda:tree_audit(bad,[5.2],jmax=6,order=24))
    nuclear_mass=model.model_copy(update={'target_mass_GeV':MN_GEV})
    rejected('new_structure_into_old_adapter','unsupported_physics',lambda:NuclearChannel(construction=nuclear_mass,mode='transition',delta_keV=200000.))
    rejected('silent_dimension_truncation','invalid_input',lambda:embed(model,max_dimension=6))

    save(out/'comparisons.json',rows);save(out/'negative_controls.json',negative)
    groups={}
    for name in sorted({r['kind'] for r in rows}):
        group=[r for r in rows if r['kind']==name]
        reliable=[r['relative_error'] for r in group if r['reference_norm']>r['atol']]
        groups[name]=dict(comparisons=len(group),failures=sum(not r['passed'] for r in group),
            max_absolute_error=max(r['absolute_error'] for r in group),
            max_relative_error_nonzero_reference=max(reliable,default=None))
    summary=dict(status='passed' if all(r['passed'] for r in rows) and all(r['expected'] for r in negative) else 'failed',
        protocol=protocol,scope=scope(),groups=groups,comparisons=len(rows),negative_controls=len(negative),
        unexpected_negative_controls=sum(not r['expected'] for r in negative),legacy_entries=len(embedding),
        catalog_stable_under_unitarity=False,
        unitarity_note='each coefficient assignment must pass; not every catalog combination is admissible',
        full_on_shell_completeness_proven=False,new_likelihood_scores=False)
    save(out/'summary.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k in ('status','comparisons','negative_controls','unexpected_negative_controls','legacy_entries')},indent=2))
    if summary['status']!='passed':raise SystemExit(1)


if __name__=='__main__':main()
