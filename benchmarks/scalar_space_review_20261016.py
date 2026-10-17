"""Independent trace/unit scaling/loop-order and canonical-rank review."""
from pathlib import Path
from types import SimpleNamespace
import argparse,json,hashlib
import numpy as np
from dm_discovery.scalar_space import *
from dm_discovery.amplitude_space import CLIFFORD
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.f_nuclear import SpinBank,write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    write(a.output/'tolerances.json',dict(trace_relative=2e-9,mass_scaling=2e-10,loop_order=1e-8,scope='free amplitude and conditional one-body implementation, not experiment'))
    rng=np.random.default_rng(20261016);traces=[];scales=[]
    for delta in (0.,350.,-100.):
        for z in (-.73,.19,.81):
            p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.13,cos_theta=z);v=p.vectors();k,l,q,Z,d,k2=invariants(p)
            D=1j*np.einsum('mabc,a,b,c->m',EPSILON,METRIC*k,METRIC*l,METRIC*q);ref=.25;ms=p.m_chi+p.m_chi_out
            matrices=[ms*np.eye(4),ms*1j*G5,slash(k),slash(k)@G5,slash(D)/ref**2,slash(D)@G5/ref**2,
                .5j*(slash(k)@slash(D)-slash(D)@slash(k))/ref**3]
            for label,g in zip(LABELS,matrices):
                c=ScalarSpace(name='trace',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',max_dimension=9,terms=(ScalarTerm(direction=label),))
                adj=GAMMA[0]@g.conj().T@GAMMA[0]
                trace=(np.trace((slash(v[3])+MN_GEV*np.eye(4))@g@(slash(v[1])+MN_GEV*np.eye(4))@adj)/2).real*c.coefficient_GeV_minus2**2
                direct=np.sum(abs(c.matrix(p))**2)/2;err=float(abs(trace-direct)/max(direct,1e-100));assert err<2e-9
                traces.append(dict(direction=label,delta=delta,z=z,relative_error=err))
    for kind in ('scalar_t','vector_t','scalar_pair_loop_t','fermion_s','fermion_u'):
        d=dict(kind=kind,mass_GeV=1.3 if kind.endswith('_t') else 1500.,proton=(.4,.7),neutron=(.1,-.8))
        if kind.startswith('fermion'):d.update(proton_out=(.3,-.2),neutron_out=(.8,.2))
        if kind=='scalar_pair_loop_t':d.update(intermediate_GeV=(.4,.7),kappa_GeV=.2)
        e=ScalarExchange(**d);c=ScalarSpace(name='scale',mass_GeV=1000,delta_keV=350,species='complex_transition',exchanges=(e,))
        p=TransitionPoint(m_chi=1000,m_chi_out=1000.00035,m_target=MN_GEV,sqrt_s=1001.13,cos_theta=.19);v=p.vectors();fac=2.
        sp=SimpleNamespace(m_chi=fac*p.m_chi,m_chi_out=fac*p.m_chi_out,m_target=fac*p.m_target,s=fac**2*p.s,t=fac**2*p.t,vectors=lambda:fac*v)
        dd=e.model_dump();dd['mass_GeV']*=fac
        if e.intermediate_GeV:dd['intermediate_GeV']=tuple(fac*x for x in e.intermediate_GeV);dd['kappa_GeV']*=fac
        cc=c.model_copy(update=dict(mass_GeV=2000,delta_keV=700,reference_GeV=.5,coefficient_GeV_minus2=c.coefficient_GeV_minus2/fac**2,exchanges=(ScalarExchange(**dd),)))
        # Scaling units is not a physical scan; delta=700 here is outside the
        # production parameter domain but is a legitimate dimensional identity.
        err=float(np.linalg.norm(c.matrix(p)-cc.matrix(sp))/np.linalg.norm(c.matrix(p)));assert err<2e-10
        scales.append(dict(kind=kind,relative_error=err))
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');energy=np.linspace(1,700,71)
    base=ScalarExchange(kind='scalar_pair_loop_t',mass_GeV=1.3,proton=(.6,.7),neutron=(.1,-.4),intermediate_GeV=(.4,.7),kappa_GeV=.2)
    cards=[]
    for factor in (0.,1.,2.):
        ee=base.model_copy(update={'kappa_GeV':base.kappa_GeV*np.sqrt(factor)})
        cards.append(ScalarSpace(name='loop',mass_GeV=1000,delta_keV=350,species='complex_transition',terms=(ScalarTerm(direction='P',proton=Expression(op='constant',value=.3),neutron=Expression(op='constant',value=-.7)),),exchanges=(ee,)))
    rr=[rate(c,energy,bank) for c in cards];error=float(np.linalg.norm(rr[2]-(2*rr[1]-rr[0]))/np.linalg.norm(rr[0]));assert error<1e-8
    # All earlier physical source/test files unchanged apart from version.
    previous=json.loads((ROOT/'logs/spin_zero_completion_before_20261016/preservation.json').read_text());allowed={'src/dm_discovery/__init__.py','docs/PHYSICS.md','logs/validation_summary.json'}
    unexpected=[path for path,h in previous.items() if path not in allowed and sha(ROOT/path)!=h];assert not unexpected
    summary=dict(status='passed',source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,
        max_independent_trace_relative_error=max(r['relative_error'] for r in traces),max_mass_scaling_error=max(r['relative_error'] for r in scales),
        fixed_order_loop_linearity_error=error,preserved_preexisting_physics_and_tests=len(previous)-len(allowed),unexpected_changes=unexpected,
        independent_nuclear_validation=False)
    write(a.output/'traces.json',traces);write(a.output/'dimensions.json',scales);write(a.output/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
