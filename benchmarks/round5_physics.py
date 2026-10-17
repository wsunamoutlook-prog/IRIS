"""Independent finite physics comparisons and directed archived failure diagnosis.

Reference SI/O11 implementation uses km/s quadrature, explicit trigonometric
Helm and a Pauli trace; it never calls production eta/speed_pdf/coherent_squared.
Nuclear input remains shared phenomenology, not an independent many-body model.
"""
from pathlib import Path
from decimal import Decimal, localcontext
import csv, json, math
import numpy as np
from scipy.integrate import quad
from scipy.special import erf
from dm_discovery.schemas import ModelSpec, Term, digest
from dm_discovery.physics import recoil_rate, MN_GEV, PhysicsError
from dm_discovery.matching import compile_model, exact_bilinear_amplitude
from dm_discovery.detector import convolve, synthetic_dataset
from dm_discovery.pipeline import evaluate_fixed
from dm_discovery.nuclear_backend import prepare_archive, amplitude_squared
from dm_discovery.search import source_fingerprint, parameter_model

ROOT=Path(__file__).resolve().parents[1]
# Frozen reference constants, NIST isotope input shared; formulas independently implemented.
ISOTOPES=[(124,123.9058920,.000952),(126,125.9042983,.000890),(128,127.9035310,.019102),
 (129,128.9047808611,.264006),(130,129.903509349,.040710),(131,130.90508406,.212324),
 (132,131.9041550856,.269086),(134,133.90539466,.104357),(136,135.907214484,.088573)]
TOLERANCES={'rate_relative':3e-7,'rate_absolute':1e-16,'counts_relative':.002,
 'counts_absolute':1e-10,'amplitude_relative':1e-6,'amplitude_absolute':1e-15}
SOURCE='Lewin-Smith doi:10.1016/S0927-6505(96)00047-3; Anand arXiv:1308.6288; independent km/s quadrature/Pauli trace'


def inverse_speed_kms(vm,halo):
    v0,ve,vl=halo.v0_kms,halo.vesc_kms,halo.vlab_kms
    z=ve/v0; norm=math.erf(z)-2*z*math.exp(-z*z)/math.sqrt(math.pi)
    def speed_density_over_speed(v):
        if v<=0:return 0.
        maxcos=min(1.,(ve*ve-v*v-vl*vl)/(2*v*vl))
        if maxcos<=-1:return 0.
        # Exact angular integral of the shifted Galactic Gaussian at fixed speed.
        a=2*v*vl/v0**2
        angular=math.exp(-((v-vl)/v0)**2)*(-math.expm1(-a*(maxcos+1)))/a
        return 2*math.pi*v*angular/(norm*math.pi**1.5*v0**3)
    hi=ve+vl
    if vm>=hi:return 0.
    split=ve-vl
    points=[split] if vm<split<hi else None
    return quad(speed_density_over_speed,vm,hi,epsabs=1e-14,epsrel=1e-10,points=points)[0]


def reference_rate(e,mass,cp,cn,op,halo):
    total=0.;mean=sum(u*f for _,u,f in ISOTOPES)
    for A,u,f in ISOTOPES:
        ma=u*.93149410242-54*.00051099895
        mu=ma*mass/(ma+mass);q=math.sqrt(2*ma*e*1e-6)
        vm=math.sqrt(ma*e*1e-6/(2*mu*mu))*299792.458
        c=1.23*A**(1/3)-.60;r=math.sqrt(c*c+7*math.pi**2*.52**2/3-5*.9**2)
        x=q*r/.1973269804
        helm=(3*(math.sin(x)-x*math.cos(x))/x**3)**2*math.exp(-(q*.9/.1973269804)**2)
        ca=54*cp+(A-54)*cn
        # Average explicit DM spin matrix; trace of O11 interference with identity is zero.
        amplitude=ca*np.eye(2) if op=='O1' else ca*1j*np.diag([.5,-.5])*q/.93891875434
        spin_average=float(np.trace(amplitude@amplitude.conj().T).real/2)
        number=f/(mean*.93149410242*1.7826619216279e-27)
        # eta in s/km, flux velocity converted with 1e5 cm/km; dσ uses v/c.
        total+=number*ma/(2*math.pi)*spin_average*helm*inverse_speed_kms(vm,halo)*299792.458**2
    return total*halo.rho_GeV_cm3/mass*1e5*86400*.3893793721e-27*1e-6


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    (out/'predeclared_tolerances.json').write_text(json.dumps(TOLERANCES,indent=2)+'\n')
    rows=[]
    def add(kind,x,actual,ref,rel,absolute,units,source=SOURCE):
        error=abs(actual-ref)
        rows.append(dict(benchmark=kind,input=x,units=units,source=source,calculated=actual,reference=ref,
          absolute_error=error,relative_error=error/abs(ref) if ref else None,relative_tolerance=rel,
          absolute_tolerance=absolute,status='pass' if error<=absolute+rel*abs(ref) else 'fail'))
    for op,scale in [('O1',1e-9),('O11',1e-7),('SS',1e-9)]:
        model=ModelSpec(model_level='relativistic_EFT' if op=='SS' else 'NR_EFT',
                        terms=(Term(operator=op,proton=scale,neutron=.8*scale),))
        nr,matching=compile_model(model)
        energies=[.1,1.,5.,10.,20.,35.,38.]
        rates=recoil_rate(energies,nr)
        for e,actual in zip(energies,rates):
            ref=reference_rate(e,50,scale,.8*scale,'O1' if op=='SS' else op,model.halo)
            add(op+'_rate',e,float(actual),ref,TOLERANCES['rate_relative'],TOLERANCES['rate_absolute'],'events/kg/day/keV_nr')
        if op=='SS':
            data=synthetic_dataset(51,10000,0,analysis_id='round5-SS-independent-forward')
            ev=evaluate_fixed(model,data)
            (out/'ss_model.json').write_text(model.model_dump_json(indent=2))
            (out/'ss_dataset.json').write_text(json.dumps(data,indent=2))
            (out/'ss_forward.json').write_text(json.dumps(ev,indent=2))
            for i in [0,6,13]:
                lo,hi=data['edges_keV'][i:i+2]
                def integrand(e):
                    migration=(erf((hi-e)/(.7*math.sqrt(2)))-erf((lo-e)/(.7*math.sqrt(2))))/2
                    eff=.8/(1+math.exp(-(e-3)/.6))
                    return reference_rate(e,50,scale,.8*scale,'O1',model.halo)*migration*eff*10000
                ref=quad(integrand,.05,38,epsabs=1e-10,epsrel=2e-7,points=[lo,hi])[0]
                add('SS_expected_bin',i,ev['signal_by_bin'][i],ref,.002,1e-10,'events; explicit finite synthetic true-energy support')
    for op in ['SS','VV','AA','SP','PS','PP']:
        # Independent NR spin matrix, not built from the production matching table.
        mass=50.;momentum=1e-4;angle=.83;q=momentum*np.array([-np.sin(angle),0,1-np.cos(angle)])
        pauli=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
        sc=[np.kron(s/2,np.eye(2)) for s in pauli];sn=[np.kron(np.eye(2),s/2) for s in pauli]
        cq=sum(q[i]*sc[i] for i in range(3));nq=sum(q[i]*sn[i] for i in range(3))
        expected={'SS':np.eye(4),'VV':np.eye(4),'AA':-4*sum(sc[i]@sn[i] for i in range(3)),
          'SP':-1j*nq/MN_GEV,'PS':1j*cq/mass,'PP':cq@nq/(MN_GEV*mass)}[op]
        actual=exact_bilinear_amplitude(op,mass,MN_GEV,momentum,angle)/(4*mass*MN_GEV)
        # norm difference checks complex signs, not merely squared magnitudes.
        add(op+'_complex_amplitude_error','m=50GeV;p=1e-4GeV;theta=.83',float(np.linalg.norm(actual-expected)),0.,0.,
            1e-6*float(np.linalg.norm(expected)),'normalized Frobenius error; leading nonzero order')
    with (out/'benchmark_comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    cancellation(out)
    summary=dict(status='passed' if all(r['status']=='pass' for r in rows) else 'failed',
      inference_tier='synthetic_test',analysis_id='round5-independent-physics',source_hash=source_fingerprint(ROOT),
      comparisons=len(rows),max_rate_relative_error=max(r['relative_error'] for r in rows if r['benchmark'].endswith('_rate')),
      max_count_relative_error=max(r['relative_error'] for r in rows if r['benchmark']=='SS_expected_bin'),
      dataset_hash=digest({'inputs':ISOTOPES,'tolerances':TOLERANCES,'rows':rows}),
      evidence='independent scalar/O11 implementation; shared NIST/Helm assumptions; no experimental/nuclear-many-body validation')
    from dm_discovery import EVALUATOR_VERSION
    summary['evaluator_version']=EVALUATOR_VERSION
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2));assert summary['status']=='passed'


def cancellation(out):
    old=ROOT/'runs/synthetic_test/20260913T220236Z-9cc0381f'
    failed=next(json.loads(s) for s in (old/'parameter_evaluations.jsonl').read_text().splitlines() if json.loads(s)['status']=='unreliable_nuclear_response')
    row=json.loads((old/f"attempts/{failed['attempt_id']:04d}.json").read_text())
    template=ModelSpec.model_validate(row['model'])
    candidate=parameter_model(template,list(failed['coordinates'].values()),'independent_pn')
    energy=np.linspace(.05,38,512);backend=prepare_archive(ROOT,energy,'Xe129')
    a=amplitude_squared(backend.W,backend.q,backend.spin,candidate.terms);ix=int(np.argmin(a))
    cases=[('historical_failure',candidate.terms[0].neutron/candidate.terms[0].proton),
           ('nearby_minus',candidate.terms[0].neutron/candidate.terms[0].proton-.0002),
           ('nearby_plus',candidate.terms[0].neutron/candidate.terms[0].proton+.0002),('ordinary',1.)]
    # A positive, suppressed full O11 response at this energy: approach the analytic coherent cancellation ratio.
    ratios=np.linspace(-.74,-.70,2001)
    for ratio in ratios:
        t=Term(operator='O11',proton=1e-7,neutron=ratio*1e-7)
        val=float(amplitude_squared(backend.W[ix],backend.q[ix],backend.spin,[t]))
        c=np.array([t.proton+t.neutron,t.proton-t.neutron]);W=backend.W[ix,0]
        denominator=float(np.sum(np.abs(np.outer(c,c)*W)))
        ratio_cancel=abs(float(c@W@c))/denominator
        if val>0 and ratio_cancel<1e-6:
            cases.append(('positive_small',float(ratio)));break
    # Also retain a spectrum that is positive at EVERY stored energy while
    # strongly cancelled. Local positivity alone is not a usable spectrum.
    positive=[]
    for ratio in ratios:
        t=Term(operator='O11',proton=1e-7,neutron=ratio*1e-7)
        values=amplitude_squared(backend.W,backend.q,backend.spin,[t])
        if np.all(values>0):
            c=np.array([t.proton+t.neutron,t.proton-t.neutron]);W=backend.W[:,0]
            denominator=np.einsum('i,nij,j->n',np.abs(c),np.abs(W),np.abs(c))
            ratio_cancel=np.abs(np.einsum('i,nij,j->n',c,W,c))/denominator
            j=int(np.argmin(ratio_cancel))
            positive.append((float(ratio_cancel[j]),float(ratio),j))
    if not positive:raise AssertionError('No positive full-grid diagnostic found')
    small_ratio,positive_ratio,positive_index=min(positive)
    assert small_ratio<1e-4
    cases.append(('positive_small_full_grid',positive_ratio))
    results=[]
    for label,ratio in cases:
        j=positive_index if label=='positive_small_full_grid' else ix
        cp=candidate.terms[0].proton if label=='historical_failure' else 1e-7;cn=ratio*cp
        m=ModelSpec.model_validate({**candidate.model_dump(),'terms':[dict(operator='O11',proton=cp,neutron=cn)]})
        val=float(amplitude_squared(backend.W[j],backend.q[j],backend.spin,m.terms))
        W=backend.W[j,0];c=np.array([cp+cn,cp-cn]);denom=float(np.sum(np.abs(np.outer(c,c)*W)))
        with localcontext() as ctx:
            ctx.prec=80;D=Decimal.from_float
            dc=[D(cp)+D(cn),D(cp)-D(cn)]
            quad80=sum(dc[i]*D(float(W[i,j]))*dc[j] for i in range(2) for j in range(2))
            result80=quad80*(D(float(backend.q[j]))/D(MN_GEV))**2/D(4.)*D(4*math.pi/(2*backend.spin+1))
        try:
            backend.rate(energy,m);status='positive_rate_but_accuracy_unverified' if abs(c@W@c)/denom<1e-4 else 'ordinary_numerically_valid'
        except PhysicsError as exc:status=exc.status
        results.append(dict(case=label,cp=cp,cn=cn,energy_keV=float(energy[j]),q_GeV=float(backend.q[j]),
          full_O11_amplitude=val,decimal80_amplitude=str(result80),same_sign_float_decimal=(val>0)==(result80>0),
          cancellation_ratio=abs(float(c@W@c))/denom,
          full_O11_kernel_min_eigenvalue=float(np.linalg.eigvalsh((W+W.T)/2).min())*(backend.q[j]/MN_GEV)**2/4*4*math.pi/(2*backend.spin+1),
          evaluation_status=status,accuracy_status='accuracy_unverified',error_bound=None))
    assert any(r['case']=='positive_small' and r['full_O11_amplitude']>0 for r in results)
    assert results[0]['evaluation_status']=='unreliable_nuclear_response' and Decimal(results[0]['decimal80_amplitude'])<0
    (out/'cancellation_diagnostic.json').write_text(json.dumps(dict(
      source_run=str(old.relative_to(ROOT)),source_failure=failed,model=candidate.model_dump(mode='json'),
      response_hash=backend.response_hash,rows=results,
      conclusions='80-digit arithmetic on stored inputs preserves the negative full O11 response. This rules out final double-precision quadratic arithmetic as the sole cause; it does not reconstruct lost polynomial/input precision. No justified coefficient-error bound, no precision exclusion in cancellation directions.'),indent=2)+'\n')


if __name__=='__main__':main()
