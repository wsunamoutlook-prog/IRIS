"""Execute only fixed numerical probes in the isolated legacy environment.
No model code strings, experiment files supplied by an LLM, or user expressions.
"""
import json
import sys
from pathlib import Path
import warnings
import importlib.metadata
import numpy as np


def spin_trace(ops,q,cp,cn):
    # Point proton: neutron coefficient is irrelevant. Upstream q normalization
    # uses 0.931 GeV; constants intentionally match for this convention test.
    mN=.931
    pauli=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
    chi=[np.kron(s/2,np.eye(2)) for s in pauli]
    nuc=[np.kron(np.eye(2),s/2) for s in pauli]
    sq=sum(q[i]*chi[i] for i in range(3));nq=sum(q[i]*nuc[i] for i in range(3))
    basis={1:np.eye(4),4:sum(chi[i]@nuc[i] for i in range(3)),
           6:sq@nq/mN**2,10:1j*nq/mN,11:1j*sq/mN}
    amp=sum(cp[i]*basis[op] for i,op in enumerate(ops))
    return float(np.trace(amp@amp.conj().T).real/4)


def main():
    request=json.loads(Path(sys.argv[1]).read_text())
    sys.path.insert(0,str(Path.cwd()))
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        import WimPyDD as WD
        rows=[]
        for ops in ([1],[4],[6],[10],[11],[4,6],[1,11]):
            for qnorm in (1e-6,1e-5,1e-4):
                cp=[1e-9 if op!=6 else -1e-8 for op in ops]
                cn=[-.4*x for x in cp]
                coeff=np.zeros((18,2))
                for i,op in enumerate(ops):coeff[op-1]=[cp[i]+cn[i],cp[i]-cn[i]]
                actual=float(WD.eft_amplitude_squared(coeff,qnorm,WD.H,0,j_chi=.5))
                expect=spin_trace(ops,np.array([0.,0.,qnorm]),cp,cn)
                rel=abs(actual/expect-1)
                rows.append(dict(operators=ops,q_GeV=qnorm,actual=actual,expected=expect,
                                 relative_difference=rel,tolerance=2e-5,passed=bool(rel<2e-5)))
        # Independent two-body phase-space thresholds against upstream get_vmin.
        endpoints=[]
        for delta in (-20.,0.,20.):
            mass,A,speed=50.,.931*131,500.
            mu=mass*A/(mass+A);vc=speed/3e5
            rad=1-2*delta*1e-6/(mu*vc**2)
            low,high=[mu**2*vc**2/(2*A)*(1+s*np.sqrt(rad))**2/1e-6 for s in (-1,1)]
            err=abs(float(WD.get_vmin(high,A,mass,delta))/speed-1)
            endpoints.append(dict(delta_keV=delta,relative_error=err,passed=bool(err<1e-12)))
        spectra=[]
        for op in [1,4,6,10,11]:
            ham=WD.eft_hamiltonian('fixed_probe_'+str(op),{op:lambda:[2e-9,0.]})
            for energy in request['energies_keV']:
                xs=WD.dsigma_der(WD.Xe,ham,50.,700.,energy)
                spectra.append(dict(operator=op,energy_keV=energy,velocity_kms=700.,mass_GeV=50.,
                    differential_cross_section_cm2_keV=[float(x) if WD.Xe.itar[i]!=0 else None for i,x in enumerate(xs)]))
        missing=[str(WD.Xe.isotopes[i]) for i in range(len(WD.Xe.itar)) if WD.Xe.itar[i]==0]
        checks=[dict(name="point_proton_spin_trace_21_points",passed=all(r['passed'] for r in rows)),
                dict(name="O1_transition_endpoint_3_points",passed=all(r['passed'] for r in endpoints)),
                dict(name="available_xe_cross_sections_nonnegative",passed=all(x is None or (np.isfinite(x) and x>=0) for r in spectra for x in r['differential_cross_section_cm2_keV']))]
    result=dict(checks=checks,point_proton_rows=rows,endpoint_rows=endpoints,xenon_probe=spectra,
        xenon_isotopes=[str(x) for x in WD.Xe.isotopes],missing_response_isotopes=missing,
        missing_atom_fraction=float(sum(WD.Xe.abundance[i] for i,t in enumerate(WD.Xe.itar) if t==0)),
        warnings=[dict(category=w.category.__name__,message=str(w.message)) for w in captured],
        dependencies={n:importlib.metadata.version(n) for n in ['numpy','scipy','matplotlib']},
        public_nuclear_response_source="Anand et al. arXiv:1308.6288 and Catena/Schwabe arXiv:1501.03729 as archived; NOT LZ modified GCN5082",
        conclusions="Limited normalization/kinematics checks only. Missing isotope table entries are null, not physical zero. No natural-xenon total, experimental fit or validated high-q response.")
    Path(sys.argv[2]).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'checks':checks,'missing_response_isotopes':missing}))


if __name__=='__main__':main()
