"""Reproducible bounded transition/velocity/loop audit. No likelihood search."""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.integrate import quad
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.physics import MN_GEV
from dm_discovery.f_grammar import FCandidate,FBlock,Expression,candidate_audit
from dm_discovery.f_matching import term,compile_nr,matching_audit,transition_block_check
from dm_discovery.f_transitions import transition_qv
from dm_discovery.f_velocity_jet import jet_audit
from dm_discovery.f_nuclear import SpinBank,recoil_rate,write
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.f_loops import ScalarPairSelfEnergy
from dm_discovery.amplitude_space import regular_term,chart,project_f
from dm_discovery.amplitude_extensions import TransitionPoint

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=False)
    protocol=dict(trace_relative=1e-8,scaled_match_relative=1e-4,physical_spin_remainder=.10,
                  loop_relative=1e-7,loop_absolute=1e-12,rank_singular_threshold=1e-10,
                  scope='Free-nucleon physics and numerical leading nuclear embedding; no high-q nuclear/experimental validation',
                  sources=['https://arxiv.org/abs/1409.0536 (Eq.5,10,13; Table I; Appendix C)',
                           'https://arxiv.org/abs/1308.6288 (one-body nuclear responses)'],
                  independent_checks=['Unequal-mass scalar/pseudoscalar trace identities',
                                      'Published AV transition coefficients with q-sign conversion',
                                      'Complex-log Feynman parameter integral vs analytic cut',
                                      'Twice-subtracted dispersion integral vs bubble integral'],
                  correlated_checks='Full spinor vs numerical leading jet shares spinor conventions; not an independent nuclear benchmark')
    write(out/'protocol.json',protocol)
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');traces=[];matching=[];bases=[];coverage=[]
    for delta_keV in (-350.,350.):
        d=delta_keV*1e-6;m=1000.;mb=m+d;n=MN_GEV
        for q,v in ((.005,.0005),(.15,.002),(.45,.002)):
            k=transition_qv(m,q,v,d)
            references={'SS':((m+mb)**2-k.t)*(4*n*n-k.t),'SP':((m+mb)**2-k.t)*(-k.t),
                        'PS':(d*d-k.t)*(4*n*n-k.t),'PP':(d*d-k.t)*(-k.t)}
            for name,ref in references.items():
                got=float(np.sum(abs(regular_term(term(name),k))**2)/4);err=abs(got/ref-1)
                traces.append(dict(delta_keV=delta_keV,q_GeV=q,v=v,structure=name,value=got,reference=ref,error=err))
                assert err<protocol['trace_relative']
        for name in ('SS','SP','PS','PP','VV','AA','AV','VA','TT'):
            c=FCandidate(name=name,delta_keV=delta_keV,blocks=(FBlock(contact=term(name)),))
            fn,_=compile_nr(c);r=matching_audit(c,fn);scaled=transition_block_check(c.blocks[0].model_dump_json(),m,1.,delta_keV)
            matching.append(dict(structure=name,delta_keV=delta_keV,physical=r,scaled=scaled))
            if name=='AV':
                q=.2;expected=np.zeros(15,complex);expected[7]=2;expected[8]=-2;expected[10]=-2j*n*d/q**2
                np.testing.assert_allclose(fn([-q*q])[0,:,0]/c.coefficient_GeV_minus2,expected,rtol=1e-7,atol=1e-12)
        k=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=1001.1,cos_theta=.2)
        B=chart(k);s=np.linalg.svd(B/np.linalg.norm(B,axis=0),compute_uv=False)
        rank=int(np.sum(s>protocol['rank_singular_threshold']));assert rank==16
        bases.append(dict(delta_keV=delta_keV,rank=rank,singular_values=s.tolist(),AA_projection_error=project_f(regular_term(term('AA'),k),k)['relative_error']))
        for direction in range(16):
            c=FCandidate(name=f'direction_{direction}',delta_keV=delta_keV,blocks=(FBlock(direction=direction),))
            row=dict(direction_zero_based=direction,delta_keV=delta_keV)
            try:
                fn,_=compile_nr(c);row['matching']=matching_audit(c,fn)['maximum_relative_error']
                rate,audit=recoil_rate(c,np.array([100.,200.,300.,400.]),bank,return_audit=True)
                row.update(status='nuclear_computable',operators=audit['operators'],nonzero_rate=bool(np.any(rate>0)))
            except (NotImplementedError,ValueError,ArithmeticError) as exc:row.update(status='unscored',reason=str(exc))
            coverage.append(row)
    write(out/'traces.json',traces);write(out/'matching.json',matching);write(out/'basis.json',bases);write(out/'direction_coverage.json',coverage)
    jets=[]
    for d in (-350.,0.,350.):
        for name,block in [('invariant_s_SS',FBlock(direction=0,proton=Expression(op='y'),neutron=Expression(op='y'))),('sixteenth_direction',FBlock(direction=15))]:
            c=FCandidate(name=name,delta_keV=d,reference_GeV=.25,blocks=(block,));r=jet_audit(c)
            assert r['status']=='passed_free_spin_domain' and not r['nuclear_scoring_eligible']
            jets.append(dict(name=name,delta_keV=d,report=r))
    write(out/'velocity_jets.json',jets)
    loop=ScalarPairSelfEnergy(mediator_GeV=1,intermediate_GeV=.1,second_intermediate_GeV=.2,kappa_GeV=2)
    loops=[]
    for z in (-.01,-.07,-.2,-.5):
        value=loop.self_energy(z).real;reference=loop.spacelike_dispersion(z);err=abs(value-reference)
        assert err<=protocol['loop_absolute']+protocol['loop_relative']*abs(reference)
        loops.append(dict(t_GeV2=z,bubble=value,dispersion=reference,absolute_error=err,relative_error=err/max(abs(reference),1e-30)))
    cuts=[]
    for z in (.12,.3,1.):
        # Numerical imaginary part of the complex logarithm; separate from the
        # production analytic imaginary part and phase-space formula.
        m1,m2=.1,.2
        roots=np.roots([z,m1*m1-m2*m2-z,m2*m2]);points=sorted(float(x) for x in roots if np.isreal(x) and 0<x<1)
        imaginary=quad(lambda x:-np.angle(1-z*x*(1-x)/(m1*m1*x+m2*m2*(1-x))-1e-12j),0.,1.,points=points,epsabs=1e-10)[0]
        numeric=2*loop.kappa_GeV**2/(16*np.pi**2)*imaginary;ref=loop.cut_check(z)['phase_space_cut'];err=abs(numeric-ref)
        assert err<=protocol['loop_absolute']+protocol['loop_relative']*abs(ref)
        cuts.append(dict(t_GeV2=z,complex_log_cut=numeric,phase_space_cut=ref,absolute_error=err))
    write(out/'loop_dispersion.json',loops);write(out/'loop_cuts.json',cuts)
    ev=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013')
    summary=dict(status='passed',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),dataset_hash=ev.contract['dataset_hash'],
                 inference_tier='synthetic_test',experimental_fit=False,trace_points=len(traces),maximum_trace_error=max(r['error'] for r in traces),
                 transition_matches=len(matching),maximum_leading_match_error=max(r['scaled']['maximum_error'] for r in matching),
                 maximum_physical_spin_remainder=max(r['physical']['maximum_relative_error'] for r in matching),
                 maximum_loop_dispersion_relative_error=max(r['relative_error'] for r in loops),
                 maximum_loop_cut_absolute_error=max(r['absolute_error'] for r in cuts),
                 directional_checks=len(coverage),nuclear_computable_directions_per_delta={str(d):sum(r['status']=='nuclear_computable' and r['delta_keV']==d for r in coverage) for d in (-350.,350.)},
                 missing_nuclear_validation='Intrinsic higher-derivative multipoles, high-q uncertainties, complete natural-Xe Phi response',
                 full_s_matrix_certificate=False,external_api_calls=0,toys=0)
    write(out/'summary.json',summary);print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
