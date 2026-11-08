"""Bounded independent theory benchmark. No likelihood, API or search calls."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse
from pathlib import Path
import json
import hashlib
import subprocess
import sys
from types import SimpleNamespace
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from benchmarks.bootstrap_reference_20261023 import contact,scalar_born,dispersion_self_energy
from dm_discovery.bootstrap_f import (CorrelatedF,CoupledContact,HermitianTwoState,FactorizedScalar,
    PairCut,contact_inventory,VERSION)
from dm_discovery.bootstrap_unitarity import (tree_audit,coupled_partials,required_absorptive,
    check_absorptive,forward_phase_space_cut,forward_cut_from_partials)
from dm_discovery.amplitude_space import ElasticPoint,ContactSpec,contact_matrix,ContactTerm,chart,aa_f
from dm_discovery.f_loops import ScalarPairSelfEnergy
from dm_discovery.partial_waves import project
from dm_discovery.unitarity_gate import GateFailure
from dm_discovery.amplitude_numerics import PhysicalPole
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

BASELINE='1ecb3a4bad0a24c0bc0e6ce3921a1f97966b03da'
DATASET='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
BACKGROUND='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'


def write(p,d):
    p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()


def tensor(name):
    return ContactTerm(left=name[0],right=name[1],pairs=((0,1),) if name in ('VV','AA','VA','AV')
                       else ((0,2),(1,3)) if name=='TT' else ())


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    protocol=dict(inference_tier='synthetic_test',dataset_hash=None,global_pvalue=None,
        frozen_experimental_contract=dict(dataset_hash=DATASET,background_hash=BACKGROUND,used_for_fitting=False),
        evaluator_version=EVALUATOR_VERSION,grammar_version=VERSION,source_hash=source_fingerprint(ROOT),
        baseline_commit=BASELINE,benchmark_sha256=sha(Path(__file__)),
        reference_sha256=sha(Path(__file__).with_name('bootstrap_reference_20261023.py')),
        amplitude_rtol=2e-10,amplitude_atol=2e-13,chart_rtol=2e-8,
        phase_space_rtol=2e-7,dispersion_rtol=2e-7,
        independent_reference='Weyl gamma representation, explicit index sums; subtracted spectral integral',
        interpretation='finite point-nucleon tests, no full unitarity or experimental certification')
    write(out/'protocol.json',protocol)
    rows=[];failures=[]
    def compare(category,label,got,reference,rtol=2e-10,atol=2e-13,**details):
        got=np.asarray(got);reference=np.asarray(reference)
        error=float(np.linalg.norm(got-reference));norm=float(np.linalg.norm(reference))
        ok=bool(np.isfinite(got).all() and np.isfinite(reference).all() and error<=atol+rtol*norm)
        row=dict(category=category,label=label,absolute_error=error,reference_norm=norm,
                 relative_error=error/norm if norm else None,near_zero_reference=norm<=atol,
                 rtol=rtol,atol=atol,passed=ok,**details)
        rows.append(row)
        if not ok:failures.append(row)

    # Independent amplitudes in all four species channels, elastic and unequal masses.
    for mass2 in (3.,3.00035,3.2):
        for name in ('SS','SP','PS','PP','VV','AA','VA','AV','TT'):
            h=HermitianTwoState(diagonal_1=.2,diagonal_2=-.1,transition_real=.3,transition_imag=.07)
            model=CorrelatedF(masses_GeV=(3.,mass2),target_mass_GeV=1.,reference_GeV=7.,
                contacts=(CoupledContact(tensor=tensor(name),proton=h,neutron=h),))
            for i,f in ((0,0),(0,1),(1,0),(1,1)):
                for w,z in ((max(3.,mass2)+1.0001,-.9),(5.2,.23),(6.,.99)):
                    point=model.point(w,z,i,f);weight=h.array()[f,i]/49
                    ref=weight*contact(tensor(name),point)
                    actual=model.matrix(point,incoming=i,outgoing=f)
                    details=dict(masses_GeV=list(model.masses_GeV),incoming=i,outgoing=f,sqrt_s_GeV=w,cos_theta=z)
                    compare('independent_born',name,actual,ref,**details)
                    rev=SimpleNamespace(m_chi=point.m_chi_out,m_chi_out=point.m_chi,m_target=point.m_target,
                        s=point.s,t=point.t,vectors=lambda p=point:p.vectors()[[2,3,0,1]])
                    compare('inverse_channel',name,model.matrix(rev,incoming=f,outgoing=i),actual.conj().T,**details)
                    result=model.f_vector(point,incoming=i,outgoing=f)
                    if result['F'] is not None:
                        compare('F_reconstruction',name,chart(point)@result['F'],ref.ravel(),rtol=2e-8,**details)
            compare('Lorentz_transport',name,contact(tensor(name),point,boost=.6),contact(tensor(name),point))

    # Exhaust the finite generator inventory at a generic point, not a rank certificate.
    point=ElasticPoint(m_chi=3,m_target=1,momentum=1.1,cos_theta=-.35)
    for index,t in enumerate(contact_inventory()):
        h=HermitianTwoState(diagonal_1=1.)
        model=CorrelatedF(masses_GeV=(3,3),target_mass_GeV=1,reference_GeV=7,
            contacts=(CoupledContact(tensor=t,proton=h),))
        weight=(point.s/49)**t.s_power*(point.t/49)**t.t_power/7**(2+len(t.momenta))
        actual=model.matrix(point)
        compare('independent_inventory',str(index),actual,weight*contact(t,point),dimension=t.operator_dimension)
        legacy=contact_matrix(ContactSpec(reference_GeV=7,terms=(t,)),point)
        compare('legacy_contact',str(index),actual,legacy,dimension=t.operator_dimension)

    # Analytic AA identity versus generic projection, plus regular singular limits.
    aa=CorrelatedF(masses_GeV=(3,3),target_mass_GeV=1,reference_GeV=7,
        contacts=(CoupledContact(tensor=tensor('AA'),proton=HermitianTwoState(diagonal_1=.2)),))
    f=aa.f_vector(point)['F'];compare('AA_analytic_F','six correlated directions',f,aa_f(point,.2/49))
    write(out/'aa_example.json',dict(s_GeV2=point.s,t_GeV2=point.t,F_GeV_minus2=[[v.real,v.imag] for v in f],
        nonzero_1based=[i+1 for i,v in enumerate(f) if abs(v)>1e-10],
        note='Six coefficients are linked; forward/threshold coordinate singularities are not mediator poles.'))
    limits=[]
    for momentum,z in ((0.,1.),(1e-10,.2),(.001,.2),(1.,1.),(1.,-1.)):
        pt=point.model_copy(update={'momentum':momentum,'cos_theta':z})
        coord=aa.f_vector(pt)
        compare('regular_limit','AA',aa.matrix(pt),.2/49*contact(tensor('AA'),pt),momentum=momentum,cos_theta=z)
        limits.append(dict(momentum=momentum,cos_theta=z,coordinate_status=coord['status'],finite_matrix=True))
    write(out/'coordinate_limits.json',limits)

    # Factorization and loop. External Born reference contracts the two vertices directly.
    pole=FactorizedScalar(mass_GeV=10,dark_scalar=HermitianTwoState(diagonal_1=.2,transition_real=.3,transition_imag=.1),
        dark_pseudo=HermitianTwoState(diagonal_1=.4,transition_real=-.2),proton_scalar=.7,proton_pseudo=-.4)
    model=CorrelatedF(masses_GeV=(3,3.2),target_mass_GeV=1,poles=(pole,))
    for i,f in ((0,0),(0,1),(1,0),(1,1)):
        pt=model.point(5.2,.3,i,f)
        compare('factorized_pole','S/P vertices',model.matrix(pt,incoming=i,outgoing=f),scalar_born(pole,pt,'proton',i,f))
        compare('residue_rank','rank <= 1',np.linalg.det(pole.residue('proton',i,f)),0.)
    tree_rows_pole=tree_audit(model,[4.4,5.2],jmax=8,order=32)
    a_p,states_p=coupled_partials(model,5.2,jmax=8,order=64)
    cut_p=forward_phase_space_cut(model,5.2,order=32,azimuths=8)
    rec_p=forward_cut_from_partials(model,5.2,a_p,states_p)
    for i in states_p:compare('two_body_unitarity_cut','factorized scalar',rec_p[i],cut_p[i],rtol=2e-7,atol=1e-15,incoming=i)
    write(out/'unitarity_pole.json',tree_rows_pole)
    threshold_repairs=[]
    for mx,my in ((.4,.7),(.01,3.),(1.,1.)):
        lp=pole.model_copy(update={'pair_cut':PairCut(mass_x_GeV=mx,mass_y_GeV=my,kappa_GeV=.2)})
        loop=lp.loop()
        for z in (-1e-6,-.2,-7.,.8*(mx+my)**2,(mx+my)**2):
            compare('dispersion','Pi_R',loop.self_energy(z).real,dispersion_self_energy(z,mx,my,.2),
                    rtol=2e-7,atol=0.,z_GeV2=z,mx_GeV=mx,my_GeV=my)
        for factor in (.8,1.,1.1,4.):
            cut=loop.cut_check(factor*(mx+my)**2)
            compare('self_energy_cut','2 Im Pi',cut['twice_imaginary_self_energy'],cut['phase_space_cut'])
        pt=model.point(5.2,.3,0,1);expected=scalar_born(pole,pt,'proton',0,1)
        expected*=1+dispersion_self_energy(pt.t,mx,my,.2)/(100-pt.t)
        compare('independent_loop_amplitude','Born plus declared self energy',
            model.model_copy(update={'poles':(lp,)}).matrix(pt,incoming=0,outgoing=1),expected,rtol=2e-7)
        old=ScalarPairSelfEnergy(mediator_GeV=10,intermediate_GeV=mx,second_intermediate_GeV=my,kappa_GeV=.2)
        try:
            value=old.self_energy((mx+my)**2)
            status='resolved';compare('legacy_threshold','old/new',loop.self_energy((mx+my)**2),value,rtol=2e-7)
        except ArithmeticError:status='numerical_unresolved'
        threshold_repairs.append(dict(mx_GeV=mx,my_GeV=my,legacy_status=status,new_status='resolved'))
    write(out/'threshold_repair.json',threshold_repairs)

    # Coupled channels and independent solid-angle optical theorem.
    tree_rows=[];absorptive_examples=[]
    for name in ('SS','SP','AA','VA','TT'):
        h=HermitianTwoState(diagonal_1=.2,diagonal_2=-.1,transition_real=.3,transition_imag=.07)
        model=CorrelatedF(masses_GeV=(3.,3.2),target_mass_GeV=1,reference_GeV=7,
             contacts=(CoupledContact(tensor=tensor(name),proton=h,neutron=h),))
        for N in ('proton','neutron'):
            tree_rows.append(dict(label=name,nucleon=N,**tree_audit(model,[4.1,4.4,5.2],N,jmax=6,order=24)))
        for w in (4.1,4.4,5.2):
            a,states=coupled_partials(model,w,jmax=6,order=48)
            phase=forward_phase_space_cut(model,w,order=24,azimuths=8)
            wave=forward_cut_from_partials(model,w,a,states)
            for i in states:compare('two_body_unitarity_cut',name,wave[i],phase[i],rtol=2e-7,atol=1e-15,
                                   sqrt_s_GeV=w,incoming=i,intermediate_states=list(states))
        # Actual old projector comparison in a strictly diagonal elastic sector.
        old=project(lambda p:model.matrix(p),3,1,point.momentum,j_max=6,quadrature=48)
        new,_=coupled_partials(model,np.sqrt(point.s),jmax=6,order=48)
        compare('legacy_partial_wave',name,new[:,:4,:4],old,rtol=2e-8,atol=1e-15)
    write(out/'unitarity_tree.json',tree_rows)

    transition=CorrelatedF(masses_GeV=(3.,3.2),target_mass_GeV=1,reference_GeV=7,
        contacts=(CoupledContact(tensor=tensor('SP'),proton=HermitianTwoState(transition_real=.5,transition_imag=.2)),))
    a,states=coupled_partials(transition,5.2,jmax=6,order=48);absorptive=required_absorptive(a)
    write(out/'coupled_absorptive_example.json',dict(tree_diagonal_norm=float(np.linalg.norm(a[:,:4,:4])),
        required_loop_diagonal_norm=float(np.linalg.norm(absorptive[:,:4,:4])),
        check=check_absorptive(a,absorptive),full_loop_constructed=False,
        missing='dispersive real part, subtractions, other cuts/coupling orders and crossing completion'))
    negatives=[]
    def negative(label,fn,expected):
        try:fn();status='unexpected_pass'
        except GateFailure as exc:status=exc.status
        except PhysicalPole:status='physical_pole'
        negatives.append(dict(label=label,status=status,expected=expected,passed=status==expected))
        if status!=expected:failures.append(negatives[-1])
    negative('missing required diagonal absorption',lambda:check_absorptive(a,np.zeros_like(a)),'physical_rejection')
    negative('NaN absorption',lambda:check_absorptive(a,np.full_like(a,np.nan)),'numerical_unresolved')
    negative('too few partial waves',lambda:tree_audit(transition,[5.2],jmax=0,order=24),'numerical_unresolved')
    strong=transition.model_copy(update={'contacts':(CoupledContact(tensor=tensor('SS'),proton=HermitianTwoState(diagonal_1=1e6)),)})
    negative('large physical tree eigenvalue',lambda:tree_audit(strong,[5.2],jmax=6,order=24),'physical_rejection')
    negative('declared mediator resonance',lambda:pole.propagator(100.),'physical_pole')
    zero_pole=FactorizedScalar(mass_GeV=10)
    formal_point=SimpleNamespace(m_chi=3.,m_chi_out=3.,m_target=1.,s=200.,t=100.)
    pole_only=CorrelatedF(masses_GeV=(3.,3.2),target_mass_GeV=1.)
    cancelled=pole_only.model_copy(update={'poles':(pole,pole.model_copy(update={'proton_scalar':-.7,'proton_pseudo':.4}))})
    compare('removable_pole','exact vertex-residue cancellation',cancelled.matrix(formal_point),np.zeros((4,4)))
    compare('removable_pole','zero coupling',pole_only.model_copy(update={'poles':(zero_pole,)}).matrix(formal_point),np.zeros((4,4)))
    tiny=cancelled.model_copy(update={'poles':(pole,pole.model_copy(update={'proton_scalar':np.nextafter(-.7,0.),'proton_pseudo':.4}))})
    negative('one-ulp nonzero residue remains a pole',lambda:tiny.matrix(formal_point),'physical_pole')
    write(out/'negative_controls.json',negatives)
    write(out/'comparisons.json',rows)

    legacy_paths=['src/dm_discovery/'+x+'.py' for x in ('amplitude_space','partial_waves','unitarity_gate','f_loops')]
    unchanged={p:hashlib.sha256(subprocess.check_output(['git','show',BASELINE+':'+p],cwd=ROOT)).hexdigest()==sha(ROOT/p) for p in legacy_paths}
    # Any change in these frozen surfaces aborts the intended comparison contract.
    frozen_diff=git('diff',BASELINE,'--','data','configs','src/dm_discovery/lz*','src/dm_discovery/detector*','src/dm_discovery/likelihood*')
    summary=dict(status='passed' if not failures and all(unchanged.values()) and not frozen_diff else 'failed',
        **protocol,comparisons=len(rows),negative_controls=len(negatives),raw_contact_generators=714,
        by_category={cat:dict(count=sum(r['category']==cat for r in rows),
           max_absolute_error=max(r['absolute_error'] for r in rows if r['category']==cat),
           near_zero_count=sum(r['category']==cat and r['near_zero_reference'] for r in rows),
           max_relative_error_nonzero=max([r['relative_error'] for r in rows if r['category']==cat and not r['near_zero_reference']]+[0.]),
           max_relative_error_raw=max((r['relative_error'] or 0.) for r in rows if r['category']==cat)) for cat in sorted({r['category'] for r in rows})},
        failures=failures,legacy_physics_files_unchanged=unchanged,frozen_inputs_unchanged=not bool(frozen_diff),
        scope=model.scope(),api_calls=0,search_proposals=0,likelihood_fits=0,toys=0,
        not_implemented=['general crossed/antiparticle channels','complete one-loop dispersive completion',
         'nonperturbative all-energy unitarity','new nuclear matching/search integration','new spin-0/vector bootstrap construction'])
    write(out/'summary.json',summary)
    print(json.dumps({k:summary[k] for k in ('status','comparisons','negative_controls','failures','frozen_inputs_unchanged')},indent=2))
    if summary['status']!='passed':raise SystemExit(1)


if __name__=='__main__':main()
