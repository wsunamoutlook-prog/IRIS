"""Independent Gauss integration and fitted-candidate stability checks for transition spectra."""
from pathlib import Path
from types import SimpleNamespace
import argparse,json
import numpy as np
from scipy.special import logsumexp
from dm_discovery.amplitude_space import spinors,current,GAMMA,G5,SIGMA,METRIC,chart
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.f_nuclear import recoil_rate
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    protocol=dict(pauli_map_relative=1e-12,restart_nll_absolute=1e-3,energy_total_variation=1e-4,energy_count_relative=1e-4,
                  interpretation='Numerical/coordinate checks only; no experimental or high-q nuclear validation')
    (a.output/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
    maps=[]
    for m,n,x,z in ((3.,2.,1.3,.7),(1000.,.93891875434,.01,.2),(1.,1.,.4,.6)):
        E=np.sqrt(m*m+x*x+z*z);e=np.sqrt(n*n+x*x+z*z)
        vectors=np.array([[E,x,0,z],[e,-x,0,-z],[E,x,0,-z],[e,-x,0,z]])
        co,ci=spinors(vectors[2],m),spinors(vectors[0],m)
        sl=np.einsum('m,mij->ij',METRIC*(vectors[1]+vectors[3]),GAMMA)/(2*n)
        B=np.array([[np.trace(s@current(co,g,ci))/2 for g in (np.eye(4),1j*G5,sl,sl@G5)] for s in (np.eye(2),*SIGMA)])
        expected=np.zeros((4,4),complex)
        expected[0,0]=2*m+2*z*z/(E+m);expected[2,0]=2j*x*z/(E+m);expected[3,1]=2j*z
        expected[0,2]=2/n*(e*E-e*z*z/(E+m)+x*x)
        expected[2,2]=-2j*x*z*(E+e+m)/(n*(E+m));expected[1,3]=2*x*(E+e)/n
        error=float(np.linalg.norm(B-expected)/np.linalg.norm(expected));assert error<protocol['pauli_map_relative']
        maps.append(dict(m=m,n=n,x=x,z=z,relative_error=error))
    ev=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013')
    base=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    coarse=base['nr_energy'];kernel=np.load(ROOT/'benchmarks/f_signal_kernels_20261013/node_3_3.npy')
    rows=[]
    for folder in sorted(a.run.glob('round_03/candidate_*')):
        card=FCandidate.model_validate_json((folder/'candidate.json').read_text());result=json.loads((folder/'result.json').read_text())
        fit=next(f for f in reversed(json.loads((folder/'fits.json').read_text())) if f['converged'])
        with np.load(folder/'signal.npz') as f:signal=LogTensor.from_coefficients(f['coefficients'],2)
        e=ev.make(signal);e.upper[e.index['signal_strength']]=min(e.upper[e.index['signal_strength']],result['signal_upper_from_unitarity'])
        warm=dict(fit['evaluation']['parameters']);warm['signal_strength']=2.5;warm['gain1_z']=-.35;warm['gain2_z']=.35
        attempts=[]
        for trial in range(3):
            rerun=e.profile(warm=warm);attempts.append(rerun)
            (a.output/(card.name+f'_restart_attempt_{trial}.json')).write_text(json.dumps(rerun,indent=2)+'\n')
            if rerun['converged']:break
            warm=rerun['evaluation']['parameters']
        err=abs(rerun['evaluation']['nll']-result['best_nll'])
        assert rerun['converged'] and err<protocol['restart_nll_absolute']
        # Independent composite Gauss quadrature, including response/nuclear
        # knots and exact endpoints of each isotope's halo kinematic support.
        from dm_discovery.external_o1 import nuclei
        from dm_discovery.physics import C_KMS
        knots=list(coarse[(coarse>=1)&(coarse<=700)])+list(ev.spinbank.energy)+[1.,700.]
        vmax=(card.halo.vesc_kms+card.halo.vlab_kms)/C_KMS
        for iso in nuclei('Xe'):
            mass=iso['nuclear_mass_GeV'];mu=card.mass_GeV*mass/(card.mass_GeV+mass);d=card.delta_keV*1e-6
            rad=vmax*vmax-2*d/mu
            if rad>=0:knots.extend(mu*mu/mass*(vmax*vmax-d/mu+sgn*vmax*np.sqrt(rad))*1e6 for sgn in (-1,1))
        knots=np.unique([k for k in knots if 1<=k<=700]);nodes,weights=np.polynomial.legendre.leggauss(8)
        lo,hi=knots[:-1],knots[1:];energies=((lo+hi)[:,None]/2+(hi-lo)[:,None]*nodes/2).ravel()
        weights=((hi-lo)[:,None]*weights/2).ravel();rate=recoil_rate(card,energies,ev.spinbank)
        indices=np.minimum(np.searchsorted(coarse,energies,side='right')-1,len(coarse)-2)
        fraction=(energies-coarse[indices])/(coarse[indices+1]-coarse[indices]);agg=np.zeros(len(coarse))
        np.add.at(agg,indices,rate*weights*(1-fraction));np.add.at(agg,indices+1,rate*weights*fraction)
        with np.errstate(divide='ignore'):weighted=kernel+np.log(agg)[:,None,None]
        fine=logsumexp(weighted,axis=0);norm=logsumexp(fine);fine_pdf=np.exp(fine-norm)
        # LogTensor stores log coefficients but evaluate returns probabilities.
        old,_=signal.evaluate([0.,0.]);old_pdf=old/old.sum()
        tv=float(np.sum(abs(fine_pdf-old_pdf))/2);count=float(np.exp(norm)*220*4710)
        relative=abs(count/result['reference_selected_count']-1)
        assert tv<protocol['energy_total_variation'] and relative<protocol['energy_count_relative']
        rows.append(dict(name=card.name,restart_converged=rerun['converged'],restart_nll_error=err,
                         restart_attempts=len(attempts),restart_optimizer_calls=sum(r['optimizer_evaluations'] for r in attempts),energy_total_variation=tv,energy_count_relative=relative))
    summary=dict(status='passed',pauli_map_checks=maps,candidates=rows,source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
                 dataset_hash=ev.contract['dataset_hash'],inference_tier='approximate_recast',global_pvalue=None,external_api_calls=0)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
