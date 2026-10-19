"""Read-only diagnostic of saved best cards; does not fit or modify the evaluator."""
import json, hashlib, time
from pathlib import Path
import numpy as np
from dm_discovery.unified_schema import FAMILIES
from dm_discovery.physics import MN_GEV
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.spin_zero import project_scalar, scalar_helicity, wigner_half
from dm_discovery.spin_one import project as project_vector, helicity_matrix as vector_helicity
from dm_discovery.f_transitions import transition_check

root=Path(__file__).resolve().parents[2]
source=root/'benchmarks/mass_profile_20261018/delivery/summary.json'
saved=json.loads(source.read_text())
from dm_discovery.search import source_fingerprint
assert source_fingerprint(root)==saved['source_hash'], 'Saved candidates require matching physics source'
out=Path(__file__).with_name('results.json')
energies=(.00001,.0003,.003,.03,.06,.1,.2,.5,1.)
result={k:saved[k] for k in ('dataset_hash','background_hash','source_hash','evaluator_version','inference_tier','global_pvalue')}
result.update(source_file=str(source),source_file_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
  diagnostic_only=True,refitted=False,full_s_matrix_certificate=False,
  energy_definition='sqrt(s)-max(m_in,m_out)-m_N in GeV',
  interpretation='Formal point-nucleon continuation; no assertion of physical validity at extended energies',
  tolerances=dict(quadrature=2e-8,hermiticity=2e-8,reconstruction=2e-7),rows=[])
started=time.monotonic()

def boson_check(card,N,energy,vector):
    m=card.mass_GeV; mb=m+card.delta_keV*1e-6; n=MN_GEV; w=max(m,mb)+n+energy
    project=project_vector if vector else project_scalar
    rotate=vector_helicity if vector else scalar_helicity
    mu=(.5,1.5,-.5,.5,-1.5,-.5) if vector else (-.5,.5)
    coarse_order=32 if vector else 64
    forward=lambda p:card.matrix(p,N,tree=True)
    reverse=lambda p:card.matrix(p,N,inverse=True,tree=True)
    for jmax in (4.5,8.5,12.5):
        coarse,beta=project(forward,m,mb,n,w,jmax,coarse_order)
        fine,_=project(forward,m,mb,n,w,jmax,coarse_order*2)
        rev,_=project(reverse,mb,m,n,w,jmax,coarse_order*2)
        scale=max(np.max(abs(fine)),1e-30)
        quad=float(np.max(abs(fine-coarse))/scale)
        herm=float(np.max(abs(rev-fine.conj().transpose(0,2,1)))/scale)
        errors=[]
        for z in (-.83,-.21,.37,.91):
            theta=np.arccos(z); reconstructed=np.zeros((len(mu),len(mu)),complex)
            for a,J in enumerate(np.arange(.5,jmax+.1,1)):
                d=np.array([[wigner_half(J,mi,mf,theta) for mi in mu] for mf in mu])
                reconstructed+=16*np.pi/beta*(2*J+1)*fine[a]*d
            point=TransitionPoint(m_chi=m,m_chi_out=mb,m_target=n,sqrt_s=w,cos_theta=z)
            exact=rotate(forward(point),theta)
            errors.append(float(np.linalg.norm(reconstructed-exact)/max(np.linalg.norm(exact),1e-30)))
        if quad<2e-8 and herm<2e-8 and max(errors)<2e-7:break
    converged=quad<2e-8 and herm<2e-8 and max(errors)<2e-7
    return dict(kinetic_GeV=energy,sqrt_s_GeV=w,Jmax=jmax,
      reference_bound=float(max(np.linalg.svd(a,compute_uv=False)[0] for a in fine)),
      quadrature=quad,hermiticity=herm,reconstruction=max(errors),numerically_resolved=converged)

for spin,best in saved['best'].items():
    card=FAMILIES[best['family']].model_validate(best['card'])
    assert not card.exchanges, 'This scratch diagnostic assumes the saved winners are local tree amplitudes'
    for energy in energies:
        for N in ('proton','neutron'):
            if spin=='s05':
                raw=transition_check(lambda p:card.matrix(p,N),card.mass_GeV,card.mass_GeV+card.delta_keV*1e-6,
                  MN_GEV,kinetics=(energy,),j_max=8,quadrature=32)['points'][0]
                row=dict(kinetic_GeV=energy,sqrt_s_GeV=raw['sqrt_s_GeV'],Jmax=8,reference_bound=raw['max_abs_eigenvalue'],
                  quadrature=raw['quadrature_relative_error'],hermiticity=raw['hermiticity_relative_error'],
                  reconstruction=raw['reconstruction_relative_error'],numerically_resolved=raw['status']!='numerical_unresolved')
            else:row=boson_check(card,N,energy,spin=='s1')
            row.update(spin=spin,nucleon=N,amplitude_scale=best['amplitude_scale'],fitted_bound=row['reference_bound']*best['amplitude_scale'])
            row['within_necessary_bound']=row['numerically_resolved'] and row['fitted_bound']<=.5
            result['rows'].append(row)
        out.write_text(json.dumps(result,indent=2)+'\n')
        last=result['rows'][-2:]
        print(json.dumps(dict(spin=spin,kinetic_GeV=energy,max_bound=max(r['fitted_bound'] for r in last),
          resolved=all(r['numerically_resolved'] for r in last),seconds=round(time.monotonic()-started,2))),flush=True)
result['elapsed_seconds']=time.monotonic()-started
result['baseline_reproduction_relative_error']={s:abs(max(r['fitted_bound'] for r in result['rows'] if r['spin']==s and r['kinetic_GeV']==.1)/b['fitted_partial_wave']-1) for s,b in saved['best'].items()}
out.write_text(json.dumps(result,indent=2)+'\n')
print(str(out),flush=True)
