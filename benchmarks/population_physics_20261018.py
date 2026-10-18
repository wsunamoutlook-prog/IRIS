"""Independent arithmetic/lifetime references, plus labelled kinematic checks."""
import argparse,json,math,itertools
from pathlib import Path
import numpy as np
import mpmath as mp
from dm_discovery.f_grammar import Expression
from dm_discovery.incoming_population import higgsino_radiative_decay
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.f_nuclear import write

def reference(e,x,y):
    if e.op=='constant':return mp.mpf(e.value)
    if e.op=='x':return mp.mpf(float(x))
    if e.op=='y':return mp.mpf(float(y))
    args=[reference(a,x,y) for a in e.args]
    if e.op=='add':return sum(args)
    if e.op=='multiply':return mp.fprod(args)
    return args[0]**e.power

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[1];C=lambda x:Expression(op='constant',value=x);X=Expression(op='x');Y=Expression(op='y')
    add=lambda *a:Expression(op='add',args=a);mul=lambda *a:Expression(op='multiply',args=a)
    sq=lambda a:Expression(op='power',args=(a,),power=2)
    expressions=[add(*(C(v) for v in order)) for order in itertools.permutations([1e16,1,-1e16])]
    expressions += [add(sq(X),mul(C(-2),X),C(1)),mul(sq(add(X,C(-1))),add(Y,C(2))),
        add(mul(C(1e200),C(1e200)),mul(C(-1e200),C(1e200)),C(3))]
    numerics=[]
    with mp.workdps(600):
        for i,e in enumerate(expressions):
            for x,y in ((0.,0.),(.12,.6),(np.nextafter(1.,2.),-.8),(1.,3.),(20.,100.)):
                expected=float(reference(e,x,y));actual=e.evaluate(x,y)
                error=abs(actual/expected-1) if expected else abs(actual)
                numerics.append(dict(expression=i,x=x,y=y,expected=expected,actual=actual,relative_error=error,passed=error<1e-12))
    decays=[]
    with mp.workdps(80):
        for mass in (500.,1080.,1100.,5000.):
            r=(mp.mpf('80.379')/mass)**2
            # Alternative Feynman-parameter integral for atan(z)/z.
            c=1+(1-r)*mp.log(r)/2+(r-3)*mp.quad(lambda u:1/(1+(4/r-1)*u*u),[0,.01,.1,1])
            for d in (50.,100.,350.,400.):
                predicted=higgsino_radiative_decay(mass,d)
                width=c*c*(4*mp.pi/128)*(4*mp.sqrt(2)*mp.mpf('1.1663787e-5')*mp.mpf('80.379')**2)**2*(mp.mpf(d)*mp.mpf('1e-6'))**3/(256*mp.pi**5*mass**2)
                lifetime=mp.mpf('6.582119569e-25')/width;err=abs(predicted['lifetime_seconds']/float(lifetime)-1)
                decays.append(dict(mass_GeV=mass,delta_keV=d,**predicted,independent_lifetime_seconds=float(lifetime),relative_error=err,passed=err<1e-10))
    thresholds=[]
    for A in (16,56,131,208,238):
        m=1080.;n=A*.9315
        for speed in (776.,1400.):
            beta=speed/299792.458;gm=beta*beta/(math.sqrt(1-beta*beta)*(1+math.sqrt(1-beta*beta)))
            d=2*m*n*gm/(math.sqrt((m+n)**2+2*m*n*gm)+m+n)*1e6
            thresholds.append(dict(A=A,mass_approximation='A*0.9315 GeV',speed_kms=speed,delta_max_keV=d,
                upscattering_350keV_allowed=d>350,scope='kinematics only; no abundance, flux, capture or transport prediction'))
    write(a.output/'polynomial_points.json',numerics);write(a.output/'decay_points.json',decays);write(a.output/'regeneration_kinematics.json',thresholds)
    out=dict(status='passed' if all(r['passed'] for r in numerics+decays) else 'failed',
        evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(root),dataset_hash=None,inference_tier='synthetic_test',
        polynomial_points=len(numerics),decay_points=len(decays),maximum_polynomial_relative_error=max(x['relative_error'] for x in numerics),
        maximum_decay_relative_error=max(x['relative_error'] for x in decays),
        rounded_ctau_relative_error=abs(higgsino_radiative_decay(1100,350)['ctau_km']/8000-1),
        published_normalization_tolerance=.2,polynomial_tolerance=1e-12,decay_tolerance=1e-10,
        reference_scope='independent numerical algorithms for finite polynomial AST and published decay formula; no full EW loop amplitude recomputation',
        primary_sources=['https://arxiv.org/html/2609.01504v1#S6.SS2','https://doi.org/10.1016/0550-3213(89)90143-0'])
    write(a.output/'summary.json',out);print(json.dumps(out,indent=2))
    if out['status']!='passed':raise SystemExit(1)

if __name__=='__main__':main()
